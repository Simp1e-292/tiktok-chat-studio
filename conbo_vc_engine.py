#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Engine chuyển đổi màu giọng (Voice Conversion) sang *Con Bò Đi Làm* bằng Seed-VC (Plachtaa/seed-vc).
Tối ưu cho GPU NVIDIA GTX 1660 (6GB VRAM, chạy FP32 toàn bộ để tránh tràn số FP16) và PyTorch 2.11.
"""

from __future__ import annotations

import contextlib
import gc
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, Literal, Optional

import librosa
import numpy as np
import soundfile as sf
import torch
import torchaudio
import yaml
from huggingface_hub import hf_hub_download
from munch import Munch
from transformers import AutoFeatureExtractor, WhisperModel

WORKSPACE = Path(__file__).resolve().parent
SEED_VC_ROOT = WORKSPACE / "seed_vc_integration" / "seed-vc"
SEED_VC_CACHE = WORKSPACE / "seed_vc_integration" / "hf_cache"


def setup_ffmpeg() -> None:
    """Tự động nạp ffmpeg/ffprobe từ CapCut Apps nếu PATH hệ thống chưa có."""
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return
    local_apps = Path(os.path.expandvars(r"%LOCALAPPDATA%\CapCut\Apps"))
    if local_apps.is_dir():
        for exe in sorted(local_apps.rglob("ffmpeg.exe"), reverse=True):
            tool_dir = str(exe.parent)
            if tool_dir not in os.environ.get("PATH", ""):
                os.environ["PATH"] = tool_dir + os.pathsep + os.environ.get("PATH", "")
            break


def _ensure_torchaudio_load_shim() -> None:
    """Shim torchaudio.load bằng soundfile để tránh lỗi thiếu torchcodec trên torchaudio >= 2.11."""
    def _sf_load(filepath, *args, **kwargs):
        data, sr = sf.read(str(filepath), dtype="float32", always_2d=True)
        return torch.from_numpy(data.T.copy()), sr

    torchaudio.load = _sf_load


@contextlib.contextmanager
def _unsafe_torch_load_ctx():
    """Tạm thời đặt weights_only=False cho torch.load khi nạp checkpoint của Seed-VC/RMVPE trên PyTorch 2.11."""
    orig_load = torch.load

    def _patched_load(*args, **kwargs):
        kwargs.setdefault("weights_only", False)
        return orig_load(*args, **kwargs)

    torch.load = _patched_load
    try:
        yield
    finally:
        torch.load = orig_load


def _adjust_f0_semitones(f0_sequence: torch.Tensor, n_semitones: float) -> torch.Tensor:
    factor = 2.0 ** (float(n_semitones) / 12.0)
    return f0_sequence * factor


def _crossfade(chunk1: np.ndarray, chunk2: np.ndarray, overlap: int) -> np.ndarray:
    fade_out = np.cos(np.linspace(0, np.pi / 2, overlap)) ** 2
    fade_in = np.cos(np.linspace(np.pi / 2, 0, overlap)) ** 2
    if len(chunk2) < overlap:
        chunk2[:overlap] = chunk2[:overlap] * fade_in[: len(chunk2)] + (chunk1[-overlap:] * fade_out)[: len(chunk2)]
    else:
        chunk2[:overlap] = chunk2[:overlap] * fade_in + chunk1[-overlap:] * fade_out
    return chunk2


def measure_f0_median(wav: np.ndarray, sr: int) -> float:
    """Đo trung vị F0 (Hz) trên các khung có tiếng nói."""
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    wav = np.asarray(wav, dtype=np.float32)
    if len(wav) < int(0.08 * sr):
        return 0.0
    f0 = librosa.yin(wav, fmin=65, fmax=290, sr=sr)
    rms = librosa.feature.rms(y=wav)[0]
    n = min(len(f0), len(rms))
    f0, rms = f0[:n], rms[:n]
    thresh = float(np.sqrt(np.mean(wav ** 2)) * 0.35)
    mask = (rms > thresh) & (f0 > 70.0) & (f0 < 275.0)
    return round(float(np.median(f0[mask])), 1) if np.any(mask) else 0.0


def apply_conbo_ab07_eq_and_master(
    input_wav: Path,
    output_wav: Path,
    target_lufs: float = -12.8,
    gentle: bool = False,
) -> Dict:
    """
    Áp chuỗi EQ chuẩn âm thanh *Con Bò Đi Làm* (AB_07) và chuẩn hóa 2-pass EBU R128:
    - gentle=False: EQ đậm AB_07 (hợp Speech 22k).
    - gentle=True : EQ sạch mượt chống rè cho F0-44k (cắt rè >9kHz, chỉ +1.2dB @ 2.5kHz, nén nhẹ 2.0:1).
    """
    setup_ffmpeg()
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    eq_wav = output_wav.with_name(output_wav.stem + "_eq_pre.wav")

    if gentle:
        eq_chain = (
            "highpass=f=115,"
            "lowpass=f=8500,"
            "equalizer=f=170:t=q:w=1.1:g=-3.0,"
            "equalizer=f=340:t=q:w=1.0:g=-1.8,"
            "equalizer=f=2200:t=q:w=1.1:g=1.4,"
            "acompressor=threshold=-19dB:ratio=1.6:attack=10:release=115:makeup=1.1"
        )
    else:
        eq_chain = (
            "highpass=f=95,"
            "equalizer=f=180:t=q:w=1.0:g=-2.8,"
            "equalizer=f=750:t=q:w=1.0:g=1.6,"
            "equalizer=f=2500:t=q:w=1.1:g=3.6,"
            "acompressor=threshold=-20dB:ratio=3.0:attack=6:release=90:makeup=2.5"
        )
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(input_wav),
            "-af", eq_chain,
            "-ar", "44100", "-ac", "1",
            str(eq_wav),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )

    err1 = subprocess.run(
        ["ffmpeg", "-nostats", "-i", str(eq_wav), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
    ).stderr
    m_lufs = re.findall(r"I:\s*([-\d\.]+)\s*LUFS", err1)
    cur_lufs = float(m_lufs[-1]) if m_lufs else -16.0
    gain_db = target_lufs - cur_lufs

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(eq_wav),
            "-af", f"volume={gain_db:.2f}dB,alimiter=limit=0.88:level=false",
            "-ar", "44100", "-ac", "1",
            str(output_wav),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    eq_wav.unlink(missing_ok=True)

    err2 = subprocess.run(
        ["ffmpeg", "-nostats", "-i", str(output_wav), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
    ).stderr
    m_lufs2 = re.findall(r"I:\s*([-\d\.]+)\s*LUFS", err2)
    m_tp2 = re.findall(r"Peak:\s*([-\d\.]+)\s*dBFS", err2)
    return {
        "lufs": float(m_lufs2[-1]) if m_lufs2 else target_lufs,
        "true_peak_dbfs": float(m_tp2[-1]) if m_tp2 else -1.5,
    }


class ConBoVoiceConverter:
    """
    Wrapper Seed-VC tái sử dụng cho 2 chế độ:
    - `speech_22k`: Speech VC 22.05kHz (không ép F0, tự ánh xạ cao độ & âm sắc theo mẫu Con Bò).
    - `f0_44k`: F0-Preserved VC 44.1kHz (dùng RMVPE giữ nguyên đường cảm xúc F0 của Gemini + dịch bán cung).
    """

    def __init__(self, mode: Literal["speech_22k", "f0_44k"] = "speech_22k", device: str = "cuda"):
        if mode not in ("speech_22k", "f0_44k"):
            raise ValueError(f"Mode không hợp lệ: {mode}")
        if not SEED_VC_ROOT.is_dir():
            raise FileNotFoundError(f"Không thấy thư mục Seed-VC tại: {SEED_VC_ROOT}")

        self.mode = mode
        self.f0_condition = (mode == "f0_44k")
        self.device = torch.device(device if (device == "cuda" and torch.cuda.is_available()) else "cpu")

        _ensure_torchaudio_load_shim()
        SEED_VC_CACHE.mkdir(parents=True, exist_ok=True)
        os.environ["HF_HUB_CACHE"] = str(SEED_VC_CACHE)

        if str(SEED_VC_ROOT) not in sys.path:
            sys.path.insert(0, str(SEED_VC_ROOT))

        self._load_models()

    def _hf_get(self, repo_id: str, filename: str) -> str:
        return hf_hub_download(repo_id=repo_id, filename=filename, cache_dir=str(SEED_VC_CACHE))

    def _load_models(self) -> None:
        from modules.audio import mel_spectrogram
        from modules.bigvgan import bigvgan
        from modules.campplus.DTDNN import CAMPPlus
        from modules.commons import build_model, load_checkpoint, recursive_munch

        if not self.f0_condition:
            dit_ckpt = self._hf_get("Plachta/Seed-VC", "DiT_seed_v2_uvit_whisper_small_wavenet_bigvgan_pruned.pth")
            dit_cfg = self._hf_get("Plachta/Seed-VC", "config_dit_mel_seed_uvit_whisper_small_wavenet.yml")
            self.f0_fn = None
        else:
            dit_ckpt = self._hf_get("Plachta/Seed-VC", "DiT_seed_v2_uvit_whisper_base_f0_44k_bigvgan_pruned_ft_ema_v2.pth")
            dit_cfg = self._hf_get("Plachta/Seed-VC", "config_dit_mel_seed_uvit_whisper_base_f0_44k.yml")
            from modules.rmvpe import RMVPE

            rmvpe_path = self._hf_get("lj1995/VoiceConversionWebUI", "rmvpe.pt")
            with _unsafe_torch_load_ctx():
                f0_extractor = RMVPE(rmvpe_path, is_half=False, device=self.device)
            self.f0_fn = f0_extractor.infer_from_audio
            self._f0_extractor = f0_extractor

        config = yaml.safe_load(open(dit_cfg, "r", encoding="utf-8"))
        model_params = recursive_munch(config["model_params"])
        model_params.dit_type = "DiT"
        self.sr = int(config["preprocess_params"]["sr"])
        self.hop_length = int(config["preprocess_params"]["spect_params"]["hop_length"])

        with _unsafe_torch_load_ctx():
            model = build_model(model_params, stage="DiT")
            model, _, _, _ = load_checkpoint(
                model, None, dit_ckpt, load_only_params=True, ignore_modules=[], is_distributed=False
            )
        for key in model:
            model[key].eval().float().to(self.device)
        model.cfm.estimator.setup_caches(max_batch_size=1, max_seq_length=8192)
        self.model = model

        campplus_ckpt = self._hf_get("funasr/campplus", "campplus_cn_common.bin")
        campplus_model = CAMPPlus(feat_dim=80, embedding_size=192)
        with _unsafe_torch_load_ctx():
            campplus_model.load_state_dict(torch.load(campplus_ckpt, map_location="cpu"))
        campplus_model.eval().float().to(self.device)
        self.campplus_model = campplus_model

        bigvgan_name = model_params.vocoder.name
        with _unsafe_torch_load_ctx():
            bigvgan_model = bigvgan.BigVGAN.from_pretrained(bigvgan_name, use_cuda_kernel=False)
        bigvgan_model.remove_weight_norm()
        bigvgan_model.eval().float().to(self.device)
        self.vocoder_fn = bigvgan_model

        # Ép FP32 cho Whisper trên GTX 1660 để tránh lỗi tràn số FP16
        whisper_name = model_params.speech_tokenizer.name
        whisper_model = WhisperModel.from_pretrained(whisper_name, torch_dtype=torch.float32).to(self.device)
        del whisper_model.decoder
        whisper_model.eval()
        self.whisper_model = whisper_model
        self.whisper_feature_extractor = AutoFeatureExtractor.from_pretrained(whisper_name)

        spect_p = config["preprocess_params"]["spect_params"]
        mel_fn_args = {
            "n_fft": spect_p["n_fft"],
            "win_size": spect_p["win_length"],
            "hop_size": spect_p["hop_length"],
            "num_mels": spect_p["n_mels"],
            "sampling_rate": self.sr,
            "fmin": spect_p.get("fmin", 0),
            "fmax": None if spect_p.get("fmax", "None") == "None" else 8000,
            "center": False,
        }
        self.mel_fn = lambda x: mel_spectrogram(x, **mel_fn_args)

    @torch.no_grad()
    def _semantic_fn(self, waves_16k: torch.Tensor) -> torch.Tensor:
        ori_inputs = self.whisper_feature_extractor(
            [waves_16k.squeeze(0).cpu().numpy()],
            return_tensors="pt",
            return_attention_mask=True,
        )
        ori_input_features = self.whisper_model._mask_input_features(
            ori_inputs.input_features,
            attention_mask=ori_inputs.attention_mask,
        ).to(self.device)
        ori_outputs = self.whisper_model.encoder(
            ori_input_features.to(torch.float32),
            head_mask=None,
            output_attentions=False,
            output_hidden_states=False,
            return_dict=True,
        )
        s_ori = ori_outputs.last_hidden_state.to(torch.float32)
        return s_ori[:, : waves_16k.size(-1) // 320 + 1]

    @torch.no_grad()
    def convert_file(
        self,
        source_wav: Path,
        target_ref_wav: Path,
        out_wav: Path,
        diffusion_steps: int = 35,
        inference_cfg_rate: float = 0.7,
        semi_tone_shift: float = -3.5,
        auto_f0_adjust: bool = False,
        length_adjust: float = 1.0,
    ) -> Dict:
        t0 = time.time()
        sr = self.sr
        hop_length = self.hop_length
        max_context_window = sr // hop_length * 30
        overlap_frame_len = 16
        overlap_wave_len = overlap_frame_len * hop_length

        src_np, _ = librosa.load(str(source_wav), sr=sr)
        ref_np, _ = librosa.load(str(target_ref_wav), sr=sr)
        f0_src_hz = measure_f0_median(src_np, sr)

        source_audio = torch.tensor(src_np).unsqueeze(0).float().to(self.device)
        ref_audio = torch.tensor(ref_np[: sr * 25]).unsqueeze(0).float().to(self.device)

        converted_waves_16k = torchaudio.functional.resample(source_audio, sr, 16000)
        if converted_waves_16k.size(-1) <= 16000 * 30:
            s_alt = self._semantic_fn(converted_waves_16k)
        else:
            overlapping_time = 5
            s_alt_list = []
            buf = None
            traversed = 0
            while traversed < converted_waves_16k.size(-1):
                if buf is None:
                    chunk = converted_waves_16k[:, traversed : traversed + 16000 * 30]
                else:
                    chunk = torch.cat(
                        [buf, converted_waves_16k[:, traversed : traversed + 16000 * (30 - overlapping_time)]],
                        dim=-1,
                    )
                s_chunk = self._semantic_fn(chunk)
                s_alt_list.append(s_chunk if traversed == 0 else s_chunk[:, 50 * overlapping_time :])
                buf = chunk[:, -16000 * overlapping_time :]
                traversed += 30 * 16000 if traversed == 0 else chunk.size(-1) - 16000 * overlapping_time
            s_alt = torch.cat(s_alt_list, dim=1)

        ori_waves_16k = torchaudio.functional.resample(ref_audio, sr, 16000)
        s_ori = self._semantic_fn(ori_waves_16k)

        mel = self.mel_fn(source_audio)
        mel2 = self.mel_fn(ref_audio)
        target_lengths = torch.LongTensor([int(mel.size(2) * length_adjust)]).to(mel.device)
        target2_lengths = torch.LongTensor([mel2.size(2)]).to(mel2.device)

        feat2 = torchaudio.compliance.kaldi.fbank(
            ori_waves_16k, num_mel_bins=80, dither=0, sample_frequency=16000
        )
        feat2 = feat2 - feat2.mean(dim=0, keepdim=True)
        style2 = self.campplus_model(feat2.unsqueeze(0))

        if self.f0_condition:
            f0_ori_np = self.f0_fn(ori_waves_16k[0], thred=0.03)
            f0_alt_np = self.f0_fn(converted_waves_16k[0], thred=0.03)
            f0_ori = torch.from_numpy(f0_ori_np).to(self.device)[None]
            f0_alt = torch.from_numpy(f0_alt_np).to(self.device)[None]

            shifted_log_f0_alt = torch.log(f0_alt + 1e-5).clone()
            if auto_f0_adjust:
                voiced_ori = f0_ori[f0_ori > 1]
                voiced_alt = f0_alt[f0_alt > 1]
                if len(voiced_ori) > 0 and len(voiced_alt) > 0:
                    med_ori = torch.median(torch.log(voiced_ori + 1e-5))
                    med_alt = torch.median(torch.log(voiced_alt + 1e-5))
                    shifted_log_f0_alt[f0_alt > 1] = (
                        shifted_log_f0_alt[f0_alt > 1] - med_alt + med_ori
                    )
            shifted_f0_alt = torch.exp(shifted_log_f0_alt)
            if abs(semi_tone_shift) > 1e-3:
                shifted_f0_alt[f0_alt > 1] = _adjust_f0_semitones(shifted_f0_alt[f0_alt > 1], semi_tone_shift)
            # Chống tụt sàn cục bộ xuống vùng fry (<102Hz) gây rè hạt
            voiced_mask = f0_alt > 1
            if torch.any(voiced_mask):
                shifted_f0_alt[voiced_mask] = torch.clamp_min(shifted_f0_alt[voiced_mask], 102.0)
        else:
            f0_ori = None
            shifted_f0_alt = None

        cond, _, _, _, _ = self.model.length_regulator(
            s_alt, ylens=target_lengths, n_quantizers=3, f0=shifted_f0_alt
        )
        prompt_condition, _, _, _, _ = self.model.length_regulator(
            s_ori, ylens=target2_lengths, n_quantizers=3, f0=f0_ori
        )

        max_source_window = max_context_window - mel2.size(2)
        processed_frames = 0
        generated_chunks = []
        previous_chunk = None

        while processed_frames < cond.size(1):
            chunk_cond = cond[:, processed_frames : processed_frames + max_source_window]
            is_last = processed_frames + max_source_window >= cond.size(1)
            cat_cond = torch.cat([prompt_condition, chunk_cond], dim=1)

            # Ép FP32 hoàn toàn trên GTX 1660
            vc_target = self.model.cfm.inference(
                cat_cond,
                torch.LongTensor([cat_cond.size(1)]).to(mel2.device),
                mel2,
                style2,
                None,
                diffusion_steps,
                inference_cfg_rate=inference_cfg_rate,
            )
            vc_target = vc_target[:, :, mel2.size(-1) :]
            vc_wave = self.vocoder_fn(vc_target.float()).squeeze()
            vc_wave = vc_wave[None, :]

            if processed_frames == 0:
                if is_last:
                    generated_chunks.append(vc_wave[0].cpu().numpy())
                    break
                generated_chunks.append(vc_wave[0, :-overlap_wave_len].cpu().numpy())
                previous_chunk = vc_wave[0, -overlap_wave_len:]
                processed_frames += vc_target.size(2) - overlap_frame_len
            elif is_last:
                generated_chunks.append(_crossfade(previous_chunk.cpu().numpy(), vc_wave[0].cpu().numpy(), overlap_wave_len))
                break
            else:
                generated_chunks.append(
                    _crossfade(previous_chunk.cpu().numpy(), vc_wave[0, :-overlap_wave_len].cpu().numpy(), overlap_wave_len)
                )
                previous_chunk = vc_wave[0, -overlap_wave_len:]
                processed_frames += vc_target.size(2) - overlap_frame_len

        out_np = np.concatenate(generated_chunks).astype(np.float32)
        # Cắt bỏ đoạn thừa cực ngắn nếu cần & chuẩn hóa đỉnh an toàn trước khi xuất WAV thô
        peak = float(np.max(np.abs(out_np)) + 1e-8)
        if peak > 0.96:
            out_np = out_np * (0.96 / peak)

        out_wav.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(out_wav), out_np, sr)
        f0_out_hz = measure_f0_median(out_np, sr)
        return {
            "duration_s": round(len(out_np) / float(sr), 3),
            "sr": sr,
            "f0_src_hz": f0_src_hz,
            "f0_out_hz": f0_out_hz,
            "elapsed_s": round(time.time() - t0, 2),
        }

    def unload(self) -> None:
        """Giải phóng sạch VRAM trước khi chuyển sang model/mode khác trên GPU 6GB."""
        for attr in ("model", "campplus_model", "vocoder_fn", "whisper_model", "_f0_extractor"):
            if hasattr(self, attr):
                delattr(self, attr)
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


VOICE_PRESETS_DIR = WORKSPACE / "assets" / "voice_presets"


def load_voice_preset(preset_id: str = "CONBO_CHUAN_V2") -> Dict:
    """Nạp cấu hình giọng chuẩn từ `assets/voice_presets/<preset_id>.json`."""
    import json

    preset_path = VOICE_PRESETS_DIR / f"{preset_id}.json"
    if not preset_path.exists():
        raise FileNotFoundError(f"Không tìm thấy voice preset: {preset_path}")
    return json.loads(preset_path.read_text(encoding="utf-8"))


def compute_smart_semitone_shift(f0_src_hz: float, preset: Optional[Dict] = None) -> float:
    """Tính mức dịch bán cung theo quy tắc chống tụt sàn trầm <103Hz gây rè."""
    rules = (preset or load_voice_preset()).get("vc_stage", {}).get("smart_semitone_rules", [])
    for r in rules:
        if float(r["min_f0_hz"]) <= f0_src_hz < float(r["max_f0_hz"]):
            return float(r["semi_tone_shift"])
    return 0.0

