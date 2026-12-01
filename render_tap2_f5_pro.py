#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Render Tập 2 (BẢN MỚI — F5-TTS ADAM TỐP TỐP + ĐỜI ZALO CÔNG SỞ + BÓNG BÀN 1-1):
- Engine giọng đọc: F5-TTS Vietnamese 6000h (`hynt/F5-TTS-Vietnamese-ViVoice`) chạy GPU GTX 1660 (FP32)
  với mẫu gốc 48kHz `adam_top_top_ref_hq.wav` xuyên suốt 100% nhân vật.
- Kịch bản: Đời công sở Zalo thật 100%, móc xích bóng bàn 1-1, Sếp giảng đạo lý rồi nhắn nhầm group
  và chốt mặt lạnh "Thầy tên Em" — cắt cụt ngay đỉnh cười (bỏ End Card).
- Hình ảnh & Âm thanh: Hook banner 3.5s đầu cho kênh mới, nền sạch không BGM, tiết chế GIF/SFX đắt giá,
  master 2-pass chuẩn -12.8 LUFS, 1080x1920 @ 60fps.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, List

import librosa
import numpy as np
import soundfile as sf
import torch
import torchaudio
from huggingface_hub import hf_hub_download
from scipy.signal import butter, sosfiltfilt

WORKSPACE = Path(__file__).resolve().parent

# Tự nạp ffmpeg (CapCut Apps) cho pydub/f5-tts và quá trình dựng MP4
if not shutil.which("ffmpeg"):
    _cc_apps = Path(os.path.expandvars(r"%LOCALAPPDATA%\CapCut\Apps"))
    if _cc_apps.is_dir():
        for _exe in sorted(_cc_apps.rglob("ffmpeg.exe"), reverse=True):
            os.environ["PATH"] = str(_exe.parent) + os.pathsep + os.environ.get("PATH", "")
            break


def _sf_load(filepath, *args, **kwargs):
    data, sr = sf.read(str(filepath), dtype="float32", always_2d=True)
    return torch.from_numpy(data.T.copy()), sr


torchaudio.load = _sf_load

REF_AUDIO = str(WORKSPACE / "adam_top_top_ref_hq.wav")
REF_TEXT = (
    "hello các con vợ, hôm nay adam lại lên đồ ngon cho cả nhà đây. "
    "coi hết clip rồi hãy lướt nha."
)

VOICES_DIR = WORKSPACE / "f5_tap2_voices"
FRAMES_DIR = WORKSPACE / "f5_tap2_frames"
STAGE_HTML = WORKSPACE / "render_tap2_f5_stage.html"
OUTPUT_MP4 = WORKSPACE / "Van_Phong_Khung_Long_Tap_02_F5_DoiCongSo.mp4"

ITEMS: List[Dict] = [
    # 1. Mở màn Hook 3.5s đầu (câu hỏi tò mò + ảnh Porsche trắng cổng xưởng)
    {
        "idx": 1, "kind": "msg", "side": "left", "code": "TG",
        "sender": "Trang (CSKH)", "color": "#db2777",
        "show_header": True, "stack_mode": "clear",
        "text": "Nay khách VIP bên nào đi hẳn Porsche trắng ghé xưởng thế anh Tùng?",
        "tts": "nay khách víp bên nào đi hẳn póc sơ trắng ghé xưởng thế anh tùng?",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.18,
    },
    {
        "idx": 2, "kind": "media_shot", "code": "TG",
        "sender": "Trang (CSKH)", "color": "#db2777",
        "show_header": False, "hide_sender": True,
        "img": "assets/ep_ho_ca_koi/doi_tac_nu_cua_xuong.jpg",
        "pop_sfx": "assets/sfx_pop.mp3",
        "hold": 1.05,
    },
    {
        "idx": 3, "kind": "msg", "side": "left", "code": "TA",
        "sender": "Tùng anh (Xưởng)", "color": "#0d9488",
        "show_header": False, "stack_mode": "clear",
        "text": "Đối tác dự án Cổ Loa đấy. Đứng ngoài cổng chỉ trỏ cái hố móng với Sếp nãy giờ.",
        "tts": "đối tác dự án cổ loa đấy. đứng ngoài cổng chỉ trỏ cái hố móng với sếp nãy giờ.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.26,
    },

    # 2. Chuyển cảnh gọn 15 phút sau
    {
        "idx": 4, "kind": "sys_time",
        "card_title": "15 MINUTES LATER...",
        "after_sfx": "assets/ep_ho_ca_koi/a_few_moments_later_tight.wav",
        "after_sfx_dur": 1.32, "after_sfx_vol": 0.85,
        "hold": 1.42,
    },

    # 3. Chuỗi bóng bàn 1-1 trơn tuột giữa Sếp và Nhân viên
    {
        "idx": 5, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": True, "stack_mode": "clear",
        "text": "@Tùng anh Bảo thợ dừng lắp trạm cân ngoài cổng nhé. Đổi sang xây hồ cá Koi cho anh.",
        "tts": "tùng anh bảo thợ dừng lắp trạm cân ngoài cổng nhé. đổi sang xây hồ cá coi cho anh.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.24,
    },
    {
        "idx": 6, "kind": "msg", "side": "left", "code": "TA",
        "sender": "Tùng anh (Xưởng)", "color": "#0d9488",
        "show_header": True, "stack_mode": "append_new",
        "text": "Ủa anh ơi, lấp trạm cân thì mai xe sắt về cân kiểu gì ạ?",
        "tts": "ủa anh ơi, lấp trạm cân thì mai xe sắt về cân kiểu gì ạ?",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.24,
    },
    {
        "idx": 7, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": False, "stack_mode": "clear",
        "text": "Cho ra trạm cân dịch vụ đầu khu. Cổng xưởng phải có nước mới tụ tài lộc.",
        "tts": "cho ra trạm cân dịch vụ đầu khu. cổng xưởng phải có nước mới tụ tài lộc.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.24,
    },
    {
        "idx": 8, "kind": "msg", "side": "left", "code": "KT",
        "sender": "Thanh Hải (Kế toán)", "color": "#ea580c",
        "show_header": True, "stack_mode": "clear",
        "text": "Em vừa chuyển cọc 50 triệu bên trạm cân sáng nay rồi anh. Hủy là mất cọc đấy ạ.",
        "tts": "em vừa chuyển cọc năm mươi triệu bên trạm cân sáng nay rồi anh. hủy là mất cọc đấy ạ.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.24,
    },
    {
        "idx": 9, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": True, "stack_mode": "append_new",
        "text": "Tiền cọc là chi phí ngắn hạn. Phong thủy vượng khí là tầm nhìn dài hạn.",
        "tts": "tiền cọc là chi phí ngắn hạn. phong thủy vượng khí là tầm nhìn dài hạn.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.26,
    },
    {
        "idx": 10, "kind": "msg", "side": "left", "code": "TE",
        "sender": "Tùng em (Thiết kế)", "color": "#16a34a",
        "show_header": False, "stack_mode": "clear",
        "text": "Chứ không phải tại chị đi Porsche thích ngắm cá hả sếp?",
        "tts": "chứ không phải tại chị đi póc sơ thích ngắm cá hả sếp?",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.04, "post_gap": 0.20,
    },
    {
        "idx": 11, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": False, "stack_mode": "append_new",
        "text": "Vớ vẩn. Anh làm việc bằng lý trí chứ không làm việc theo cảm xúc.",
        "tts": "vớ vẩn. anh làm việc bằng lý trí chứ không làm việc theo cảm xúc.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.28,
    },

    # 4. Đỉnh cao trào: Sếp nhắn nhầm vào group công ty -> Thu hồi -> Kế toán cap màn hình
    {
        "idx": 12, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": True, "stack_mode": "clear",
        "text": "Em yên tâm nhé, anh bảo tụi nhỏ dẹp cái trạm cân thô kệch đổi sang hồ Koi đúng mệnh Thủy của em rồi",
        "tts": "em yên tâm nhé, anh bảo tụi nhỏ dẹp cái trạm cân thô kệch đổi sang hồ coi đúng mệnh thủy của em rồi.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.22,
    },
    {
        "idx": 13, "kind": "sys_recall",
        "show_header": True,
        "text": "Sếp đã thu hồi một tin nhắn",
        "after_sfx": "assets/meme_library/sfx_voice/vine_boom.mp3",
        "after_sfx_dur": 0.85, "after_sfx_vol": 0.80,
        "hold": 0.96,
    },
    {
        "idx": 14, "kind": "msg", "side": "left", "code": "KT",
        "sender": "Thanh Hải (Kế toán)", "color": "#ea580c",
        "show_header": True, "stack_mode": "clear",
        "text": "Dạ lý trí của anh em xin phép lưu làm chứng từ giải trình mất cọc nhé 🙂",
        "tts": "dạ lý trí của anh, em xin phép lưu làm chứng từ giải trình mất cọc nhé.",
        "screenshot_quote": {
            "sender": "Sếp",
            "time": "14:22",
            "text": "Em yên tâm nhé, anh bảo tụi nhỏ dẹp cái trạm cân thô kệch đổi sang hồ Koi đúng mệnh Thủy của em rồi",
        },
        "pop_sfx": "assets/sfx_pop.mp3",
        "after_sfx": "assets/sfx_pack/ding.mp3",
        "after_sfx_dur": 0.65, "after_sfx_vol": 0.48,
        "voice_delay": 0.05, "post_gap": 0.72,
    },

    # 5. Chốt hạ mặt lạnh chuẩn Con Bò Đi Làm -> Đứng hình cắt phụt ngay đỉnh!
    {
        "idx": 15, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": False, "stack_mode": "clear",
        "text": "Anh nhắn cho thầy phong thủy.",
        "tts": "anh nhắn cho thầy phong thủy.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.22,
    },
    {
        "idx": 16, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": False, "stack_mode": "append_same",
        "text": "Thầy tên Em.",
        "tts": "thầy tên em.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.18,
    },
    {
        "idx": 17, "kind": "media_shot", "code": "KT",
        "sender": "Thanh Hải (Kế toán)", "color": "#ea580c",
        "show_header": False,
        "meme_gif": "assets/memes_ep2/cat_stare.gif",
        "after_sfx": "assets/sfx_pack/bruh.mp3",
        "after_sfx_dur": 0.84, "after_sfx_vol": 0.82,
        "hold": 1.05,
    },
]


def master_clip_f5(wav: np.ndarray, sr: int, target_rms: float = 0.18) -> np.ndarray:
    """Mastering từng câu F5-TTS khớp đúng màu âm ấm-sáng của Adam Tốp Tốp."""
    wav = np.asarray(wav, dtype=np.float32).squeeze()
    sos_hp = butter(2, 75.0 / (0.5 * sr), btype="highpass", output="sos")
    wav = sosfiltfilt(sos_hp, wav).astype(np.float32)

    sos_pres = butter(2, [2400.0 / (0.5 * sr), 5500.0 / (0.5 * sr)], btype="bandpass", output="sos")
    wav = wav + 0.12 * sosfiltfilt(sos_pres, wav).astype(np.float32)

    rms = float(np.sqrt(np.mean(wav**2)) + 1e-8)
    wav = wav * (target_rms / rms)
    wav = np.tanh(wav * 1.05) / np.tanh(1.05)
    peak = float(np.max(np.abs(wav)) + 1e-8)
    if peak > 0.94:
        wav = wav * (0.94 / peak)
    return wav.astype(np.float32)


def probe_duration(path: Path) -> float:
    return float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ]
        )
        .decode()
        .strip()
    )


def synthesize_f5_items(items: List[Dict], out_dir: Path, reuse_cache: bool = True) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    prev_map: Dict[int, Dict] = {}
    if reuse_cache and manifest_path.exists():
        try:
            for prev in json.loads(manifest_path.read_text(encoding="utf-8")):
                prev_map[prev.get("idx")] = prev
        except Exception:
            prev_map = {}

    f5 = None

    def get_f5():
        nonlocal f5
        if f5 is None:
            print("  [F5-TTS] Đang nạp model F5-TTS-Vietnamese-6000h trên GPU...")
            ckpt_path = hf_hub_download("hynt/F5-TTS-Vietnamese-ViVoice", "model_last_6000h.pt")
            vocab_path = hf_hub_download("hynt/F5-TTS-Vietnamese-ViVoice", "config_6000h.json")
            from f5_tts.api import F5TTS

            device = "cuda" if torch.cuda.is_available() else "cpu"
            f5 = F5TTS(
                model="F5TTS_Base",
                ckpt_file=ckpt_path,
                vocab_file=vocab_path,
                device=device,
            )
        return f5

    manifest_out: List[Dict] = []
    for it in items:
        row = dict(it)
        if not (it.get("kind") == "msg" and it.get("tts")):
            manifest_out.append(row)
            continue

        final_wav = out_dir / f"voice_{it['idx']:02d}_{it['code']}.wav"
        prev = prev_map.get(it["idx"])
        if (
            reuse_cache
            and prev
            and final_wav.exists()
            and prev.get("tts") == it["tts"]
            and prev.get("audio_file") == final_wav.name
        ):
            dur = probe_duration(final_wav)
            eff_dur = round(dur / 1.10, 4) if int(it["idx"]) <= 14 else round(dur, 4)
            row["audio_file"] = final_wav.name
            row["voice_name"] = "f5_adam_toptop"
            row["duration_sec"] = eff_dur
            manifest_out.append(row)
            print(f"  [CACHE] #{it['idx']:02d} ({eff_dur:.2f}s) — {it['tts']}")
            continue

        t0 = time.time()
        engine = get_f5()
        text = it["tts"].strip().lower()
        # Câu chốt ngắn (<= 4 từ) giữ speed 1.00 để có độ rơi đĩnh đạc, câu đối đáp chạy 1.07 trơn giòn
        n_words = len(text.split())
        spd = 1.00 if n_words <= 5 else 1.07

        wav, sr, _ = engine.infer(
            ref_file=REF_AUDIO,
            ref_text=REF_TEXT,
            gen_text=text,
            nfe_step=32,
            cfg_strength=2.1,
            target_rms=0.18,
            speed=spd,
            seed=100 + int(it["idx"]),
        )
        wav = np.asarray(wav, dtype=np.float32).squeeze()
        # Trim nhẹ ở -38dB kèm đệm đuôi 30ms để không bao giờ bị cụt âm cuối
        _, idx_bounds = librosa.effects.trim(wav, top_db=38)
        s_i = max(0, int(idx_bounds[0]) - int(0.010 * sr))
        e_i = min(len(wav), int(idx_bounds[1]) + int(0.030 * sr))
        wav = wav[s_i:e_i]

        fade_in = min(int(sr * 0.008), len(wav) // 4)
        fade_out = min(int(sr * 0.020), len(wav) // 4)
        if fade_in > 0:
            wav[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
        if fade_out > 0:
            wav[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

        wav = master_clip_f5(wav, sr=sr, target_rms=0.18)
        sf.write(str(final_wav), wav, sr)
        raw_dur = len(wav) / sr
        dur = round(raw_dur / 1.10, 4) if int(it["idx"]) <= 14 else round(raw_dur, 4)

        row["audio_file"] = final_wav.name
        row["voice_name"] = "f5_adam_toptop"
        row["duration_sec"] = dur
        manifest_out.append(row)
        print(f"  [OK] #{it['idx']:02d} ({dur:.2f}s trong {time.time()-t0:.1f}s) — {text}")

    manifest_path.write_text(json.dumps(manifest_out, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest_path


def mix_f5_timeline_audio(
    items_by_idx: Dict[int, Dict],
    events: List[Dict],
    voices_dir: Path,
    output_wav: Path,
    total_dur: float,
    target_lufs: float = -12.8,
) -> Path:
    inputs: List[str] = []
    filter_parts: List[str] = []
    mix_labels: List[str] = []
    in_idx = 0

    for ev in events:
        if ev["action"] != "item":
            continue
        it = items_by_idx[ev["item_idx"]]
        start_s = float(ev["time"])
        ev_dur = float(ev["duration"])
        start_ms = int(round(start_s * 1000))
        v_delay_s = float(it.get("voice_delay", 0.05))
        v_end_ms = start_ms + int(round(v_delay_s * 1000))

        pop_rel = it.get("pop_sfx")
        if pop_rel:
            pop_p = WORKSPACE / pop_rel
            if pop_p.exists():
                inputs.extend(["-i", str(pop_p)])
                filter_parts.append(
                    f"[{in_idx}:a]atrim=0:0.14,afade=t=out:st=0.08:d=0.06,"
                    f"adelay={start_ms}|{start_ms},volume=0.24[pop_{it['idx']}];"
                )
                mix_labels.append(f"[pop_{it['idx']}]")
                in_idx += 1

        if it.get("audio_file"):
            v_p = voices_dir / it["audio_file"]
            inputs.extend(["-i", str(v_p)])
            v_ms = start_ms + int(round(v_delay_s * 1000))
            v_end_ms = v_ms + int(round(float(it.get("duration_sec", 0.0)) * 1000))
            tempo_f = "atempo=1.10," if int(it["idx"]) <= 14 else ""
            filter_parts.append(
                f"[{in_idx}:a]{tempo_f}aresample=44100,adelay={v_ms}|{v_ms},volume=1.05[voc_{it['idx']}];"
            )
            mix_labels.append(f"[voc_{it['idx']}]")
            in_idx += 1

        after_rel = it.get("after_sfx")
        if after_rel:
            sfx_p = WORKSPACE / after_rel
            if sfx_p.exists():
                inputs.extend(["-i", str(sfx_p)])
                sfx_ms = start_ms if it.get("kind") in ("sys_time", "sys_recall", "media_shot") else (v_end_ms + 25)
                nat_dur = probe_duration(sfx_p)
                sfx_dur = min(nat_dur, float(it.get("after_sfx_dur", min(nat_dur, ev_dur))))
                sfx_vol = float(it.get("after_sfx_vol", 0.75))
                fade_d = min(0.16, sfx_dur * 0.16)
                fade_st = max(0.05, sfx_dur - fade_d)
                filter_parts.append(
                    f"[{in_idx}:a]atrim=0:{sfx_dur:.3f},afade=t=out:st={fade_st:.3f}:d={fade_d:.3f},"
                    f"aresample=44100,adelay={sfx_ms}|{sfx_ms},volume={sfx_vol:.2f}[asfx_{it['idx']}];"
                )
                mix_labels.append(f"[asfx_{it['idx']}]")
                in_idx += 1

    pre_wav = output_wav.with_name(output_wav.stem + "_premaster.wav")
    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=longest:normalize=0,"
        f"alimiter=limit=0.92[preout]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", "".join(filter_parts),
            "-map", "[preout]",
            "-t", f"{total_dur:.3f}",
            "-ar", "44100", "-ac", "2",
            str(pre_wav),
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )

    err = subprocess.run(
        ["ffmpeg", "-nostats", "-i", str(pre_wav), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    m_lufs = re.findall(r"I:\s*([-\d\.]+)\s*LUFS", err)
    cur_lufs = float(m_lufs[-1]) if m_lufs else -16.0
    gain_db = target_lufs - cur_lufs

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(pre_wav),
            "-af", f"volume={gain_db:.2f}dB,alimiter=limit=0.86:level=false",
            "-ar", "44100", "-ac", "2",
            str(output_wav),
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )
    pre_wav.unlink(missing_ok=True)
    return output_wav


def _pick_h264_codec_args() -> List[str]:
    try:
        enc_out = subprocess.check_output(["ffmpeg", "-encoders"], stderr=subprocess.STDOUT).decode(errors="ignore")
    except Exception:
        enc_out = ""
    if "libx264" in enc_out:
        return ["-c:v", "libx264", "-preset", "medium", "-crf", "19"]
    if "h264_mf" in enc_out:
        return ["-c:v", "h264_mf", "-b:v", "6M"]
    return ["-c:v", "mpeg4", "-q:v", "3"]


def main() -> None:
    t_all = time.time()
    print("=" * 72)
    print("🎬 RENDER TẬP 2 (F5-TTS ADAM TỐP TỐP + ĐỜI ZALO CÔNG SỞ + BÓNG BÀN 1-1)")
    print("=" * 72)

    manifest_path = synthesize_f5_items(ITEMS, VOICES_DIR, reuse_cache=True)
    manifest_rows = json.loads(manifest_path.read_text(encoding="utf-8"))

    if FRAMES_DIR.exists():
        shutil.rmtree(FRAMES_DIR, ignore_errors=True)
    subprocess.check_call(
        [
            "node",
            str(WORKSPACE / "render_ho_ca_koi_frames.js"),
            str(FRAMES_DIR),
            str(manifest_path),
            str(STAGE_HTML),
        ]
    )

    items_by_idx = {it["idx"]: it for it in manifest_rows}
    events = json.loads((FRAMES_DIR / "events_timeline.json").read_text(encoding="utf-8"))
    total_dur = sum(ev["duration"] for ev in events)
    print(f"  Tổng thời lượng Tập 2 F5-TTS: {total_dur:.2f}s ({len(events)} sự kiện)")

    mixed_wav = FRAMES_DIR / "tap2_f5_mixed.wav"
    mix_f5_timeline_audio(
        items_by_idx=items_by_idx,
        events=events,
        voices_dir=VOICES_DIR,
        output_wav=mixed_wav,
        total_dur=total_dur,
        target_lufs=-12.8,
    )

    concat_txt = FRAMES_DIR / "concat_tap2_f5.txt"
    tick = 0.085
    last_img = None
    with open(concat_txt, "w", encoding="utf-8") as f:
        f.write("ffconcat version 1.0\n")
        for ev in events:
            fs = ev["frames"]
            if len(fs) == 1:
                p = (FRAMES_DIR / fs[0]).as_posix()
                f.write(f"file '{p}'\n")
                f.write(f"duration {ev['duration']:.3f}\n")
                last_img = p
            else:
                rem = ev["duration"]
                fi = 0
                while rem > 0.005:
                    dt = min(tick, rem)
                    p = (FRAMES_DIR / fs[fi % len(fs)]).as_posix()
                    f.write(f"file '{p}'\n")
                    f.write(f"duration {dt:.3f}\n")
                    last_img = p
                    rem -= dt
                    fi += 1
        f.write(f"file '{last_img}'\n")

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-i", str(mixed_wav),
            *_pick_h264_codec_args(),
            "-pix_fmt", "yuv420p",
            "-r", "60",
            "-c:a", "aac", "-b:a", "192k",
            "-t", f"{total_dur:.2f}",
            "-movflags", "+faststart",
            str(OUTPUT_MP4),
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )

    dur = probe_duration(OUTPUT_MP4)
    size_mb = OUTPUT_MP4.stat().st_size / (1024 * 1024)
    print(f"\n✅ HOÀN TẤT VIDEO TẬP 2 F5-TTS: {OUTPUT_MP4} ({dur:.2f}s, {size_mb:.2f} MB) trong {time.time()-t_all:.1f}s")


if __name__ == "__main__":
    main()
