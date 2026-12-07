#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Demo nghe thử A/B chuyển đổi màu giọng Gemini 3.8 Flash TTS sang *Con Bò Đi Làm*:
- Giữ nguyên 100% cảm xúc, nhấn nhá, nhịp thở của 4 phân đoạn tiêu biểu (#06, #11, #12, #15+#16).
- Dùng 1 file giọng mẫu sạch duy nhất: `assets/voice_refs_carbon/ref_TELL.wav` (F0 = 133.0 Hz).
- Xuất 3 file đồng âm lượng -12.8 LUFS tại `demo_conbo_vc/`:
  1. `DEMO_0_Gemini_Goc.wav`               (Bản gốc Gemini 3.8 để đối chiếu)
  2. `DEMO_A_ConBo_SeedVC_Speech22k.wav`   (Seed-VC Speech 22.05kHz + EQ AB_07)
  3. `DEMO_B_ConBo_SeedVC_F0_44k.wav`      (Seed-VC F0-44.1kHz dịch -3.5 bán cung + EQ AB_07)
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List

import librosa
import numpy as np
import soundfile as sf

from conbo_vc_engine import (
    ConBoVoiceConverter,
    apply_conbo_ab07_eq_and_master,
    measure_f0_median,
    setup_ffmpeg,
)

WORKSPACE = Path(__file__).resolve().parent
VOICES_DIR = WORKSPACE / "gemini_tap2_voices"
REF_WAV = WORKSPACE / "assets" / "voice_refs_carbon" / "ref_TELL.wav"
OUT_DIR = WORKSPACE / "demo_conbo_vc"

SEGMENTS = [
    {
        "id": "06_TA",
        "label": "Tùng anh (Hốt hoảng)",
        "src_file": "voice_06_TA.wav",
        "gap_after_s": 0.42,
    },
    {
        "id": "11_SEP_GAT",
        "label": "Sếp (Gắt: VỚ VẨN!)",
        "src_file": "voice_11_SEP.wav",
        "gap_after_s": 0.42,
    },
    {
        "id": "12_SEP_NGOT",
        "label": "Sếp (Nhắn nhầm ngọt xớt)",
        "src_file": "voice_12_SEP.wav",
        "gap_after_s": 0.42,
    },
    {
        "id": "15_SEP_CHOT1",
        "label": "Sếp (Chốt 1: Thầy phong thủy)",
        "src_file": "voice_15_SEP.wav",
        "gap_after_s": 0.28,
    },
    {
        "id": "16_SEP_CHOT2",
        "label": "Sếp (Chốt 2: Thầy tên Em)",
        "src_file": "voice_16_SEP.wav",
        "gap_after_s": 0.0,
    },
]


def _rms(arr: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(arr))) + 1e-9)


def _concat_with_dynamic_contour(
    wav_paths: List[Path],
    src_rms_list: List[float],
    gaps_s: List[float],
    target_sr: int,
    out_wav: Path,
) -> Dict:
    """Ghép các đoạn thành 1 file liên hoàn, bảo toàn tỷ lệ âm lượng động giữa các câu gốc."""
    chunks: List[np.ndarray] = []
    per_seg_f0: List[Dict] = []

    base_src_rms = max(src_rms_list) if src_rms_list else 0.16
    for idx, (wp, src_rms, gap_s) in enumerate(zip(wav_paths, src_rms_list, gaps_s)):
        y, sr = sf.read(str(wp), dtype="float32")
        if y.ndim > 1:
            y = y.mean(axis=1)
        if sr != target_sr:
            y = librosa.resample(y, orig_sr=sr, target_sr=target_sr).astype(np.float32)

        # Khớp lại tỷ lệ RMS tương đối như bản Gemini gốc (câu gắt to hơn câu chốt mặt lạnh)
        cur_rms = _rms(y)
        desired_rms = 0.175 * (src_rms / base_src_rms)
        y = y * (desired_rms / cur_rms)

        # Fade cực nhẹ 8ms đầu/cuối chống click khi nối
        fi = min(int(0.008 * target_sr), len(y) // 4)
        fo = min(int(0.012 * target_sr), len(y) // 4)
        if fi > 2:
            y[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
        if fo > 2:
            y[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)

        per_seg_f0.append({
            "id": SEGMENTS[idx]["id"],
            "label": SEGMENTS[idx]["label"],
            "dur_s": round(len(y) / float(target_sr), 3),
            "f0_med_hz": measure_f0_median(y, target_sr),
        })
        chunks.append(y.astype(np.float32))
        if gap_s > 0.0:
            chunks.append(np.zeros(int(round(gap_s * target_sr)), dtype=np.float32))

    combined = np.concatenate(chunks).astype(np.float32)
    peak = float(np.max(np.abs(combined)) + 1e-8)
    if peak > 0.94:
        combined = combined * (0.94 / peak)
    sf.write(str(out_wav), combined, target_sr)
    return {
        "duration_s": round(len(combined) / float(target_sr), 3),
        "segments": per_seg_f0,
    }


def main() -> None:
    t_start = time.time()
    setup_ffmpeg()

    if not REF_WAV.exists():
        raise FileNotFoundError(f"Thiếu file mẫu Con Bò: {REF_WAV}")
    for seg in SEGMENTS:
        p = VOICES_DIR / seg["src_file"]
        if not p.exists():
            raise FileNotFoundError(f"Thiếu file nguồn Gemini: {p}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = OUT_DIR / "_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    ref_np, ref_sr = sf.read(str(REF_WAV), dtype="float32")
    ref_f0 = measure_f0_median(ref_np, ref_sr)
    print("=" * 72)
    print(f"DEMO SEED-VC CON BÒ ĐI LÀM | Ref: {REF_WAV.name} (F0={ref_f0} Hz, sr={ref_sr})")
    print("=" * 72)

    src_paths = [VOICES_DIR / s["src_file"] for s in SEGMENTS]
    gaps = [float(s["gap_after_s"]) for s in SEGMENTS]
    src_rms_list: List[float] = []
    for sp in src_paths:
        y, _ = sf.read(str(sp), dtype="float32")
        if y.ndim > 1:
            y = y.mean(axis=1)
        src_rms_list.append(_rms(y))

    # 0. Bản gốc Gemini 3.8 (chuẩn hóa cùng -12.8 LUFS, giữ nguyên âm sắc gốc để so công bằng)
    raw_0 = tmp_dir / "raw_0_gemini.wav"
    info_0 = _concat_with_dynamic_contour(src_paths, src_rms_list, gaps, 44100, raw_0)
    out_0 = OUT_DIR / "DEMO_0_Gemini_Goc.wav"
    import re, subprocess
    err1 = subprocess.run(
        ["ffmpeg", "-nostats", "-i", str(raw_0), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    m_lufs = re.findall(r"I:\s*([-\d\.]+)\s*LUFS", err1)
    gain_db = -12.8 - (float(m_lufs[-1]) if m_lufs else -16.0)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(raw_0), "-af", f"volume={gain_db:.2f}dB,alimiter=limit=0.84:level=false", "-ar", "44100", "-ac", "1", str(out_0)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )
    err2 = subprocess.run(
        ["ffmpeg", "-nostats", "-i", str(out_0), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    m_0 = {
        "lufs": float(re.findall(r"I:\s*([-\d\.]+)\s*LUFS", err2)[-1]),
        "true_peak_dbfs": float(re.findall(r"Peak:\s*([-\d\.]+)\s*dBFS", err2)[-1]),
    }
    print(f"[0] Đã xuất {out_0.name} ({info_0['duration_s']}s, {m_0['lufs']} LUFS)")

    # A. Seed-VC Speech 22.05kHz (không ép F0)
    print("\n--- Chế độ A: Seed-VC Speech 22.05kHz (tự ánh xạ F0 & timbre) ---")
    conv_a = ConBoVoiceConverter(mode="speech_22k", device="cuda")
    paths_a: List[Path] = []
    times_a: List[float] = []
    for seg, sp in zip(SEGMENTS, src_paths):
        dst = tmp_dir / f"a_{seg['id']}.wav"
        res = conv_a.convert_file(
            source_wav=sp,
            target_ref_wav=REF_WAV,
            out_wav=dst,
            diffusion_steps=35,
            inference_cfg_rate=0.7,
        )
        paths_a.append(dst)
        times_a.append(res["elapsed_s"])
        print(f"  [A] {seg['id']:14s}: src_F0={res['f0_src_hz']:5.1f}Hz -> out_F0={res['f0_out_hz']:5.1f}Hz ({res['elapsed_s']:.1f}s)")
    conv_a.unload()

    raw_a = tmp_dir / "raw_a_speech22k.wav"
    info_a = _concat_with_dynamic_contour(paths_a, src_rms_list, gaps, 44100, raw_a)
    out_a = OUT_DIR / "DEMO_A_ConBo_SeedVC_Speech22k.wav"
    m_a = apply_conbo_ab07_eq_and_master(raw_a, out_a, target_lufs=-12.8)
    print(f"[A] Đã xuất {out_a.name} ({info_a['duration_s']}s, {m_a['lufs']} LUFS)")

    # B. Seed-VC F0-Preserved 44.1kHz (dịch -3.5 bán cung)
    print("\n--- Chế độ B: Seed-VC F0-44.1kHz (RMVPE giữ đường cảm xúc, -3.5 bán cung) ---")
    conv_b = ConBoVoiceConverter(mode="f0_44k", device="cuda")
    paths_b: List[Path] = []
    times_b: List[float] = []
    for seg, sp in zip(SEGMENTS, src_paths):
        dst = tmp_dir / f"b_{seg['id']}.wav"
        res = conv_b.convert_file(
            source_wav=sp,
            target_ref_wav=REF_WAV,
            out_wav=dst,
            diffusion_steps=35,
            inference_cfg_rate=0.7,
            semi_tone_shift=-3.5,
            auto_f0_adjust=False,
        )
        paths_b.append(dst)
        times_b.append(res["elapsed_s"])
        print(f"  [B] {seg['id']:14s}: src_F0={res['f0_src_hz']:5.1f}Hz -> out_F0={res['f0_out_hz']:5.1f}Hz ({res['elapsed_s']:.1f}s)")
    conv_b.unload()

    raw_b = tmp_dir / "raw_b_f044k.wav"
    info_b = _concat_with_dynamic_contour(paths_b, src_rms_list, gaps, 44100, raw_b)
    out_b = OUT_DIR / "DEMO_B_ConBo_SeedVC_F0_44k.wav"
    m_b = apply_conbo_ab07_eq_and_master(raw_b, out_b, target_lufs=-12.8)
    print(f"[B] Đã xuất {out_b.name} ({info_b['duration_s']}s, {m_b['lufs']} LUFS)")

    report = {
        "ref_wav": str(REF_WAV),
        "ref_f0_hz": ref_f0,
        "total_elapsed_s": round(time.time() - t_start, 2),
        "demo_0_gemini_goc": {**info_0, **m_0, "file": str(out_0)},
        "demo_a_speech22k": {**info_a, **m_a, "vc_elapsed_s": round(sum(times_a), 2), "file": str(out_a)},
        "demo_b_f0_44k": {**info_b, **m_b, "vc_elapsed_s": round(sum(times_b), 2), "file": str(out_b)},
    }
    report_path = OUT_DIR / "report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n✅ HOÀN TẤT DEMO A/B trong {report['total_elapsed_s']}s! Báo cáo: {report_path}")


if __name__ == "__main__":
    main()
