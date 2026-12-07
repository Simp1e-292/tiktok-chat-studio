#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pipeline giọng đọc chuẩn `CONBO_CHUAN_V2` dùng chung cho mọi tập:
1. Đọc cấu hình từ `assets/voice_presets/CONBO_CHUAN_V2.json`.
2. Sinh giọng diễn xuất gốc qua `gemini_key_pool.py` (`gemini-3.8-flash-tts`, `vi-vn-advisor-2`).
3. Chuyển màu giọng sang Con Bò qua `conbo_vc_engine.py` (`Seed-VC f0_44k`, `steps=55`, `cfg=0.50`,
   `compute_smart_semitone_shift` chống tụt sàn <103Hz) + `apply_conbo_ab07_eq_and_master(..., gentle=True)`.
4. Trộn SFX + giọng thoại theo timeline sự kiện và chuẩn hóa đầu ra `-12.8 LUFS`.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

import librosa
import numpy as np
import soundfile as sf

from conbo_vc_engine import (
    WORKSPACE,
    ConBoVoiceConverter,
    apply_conbo_ab07_eq_and_master,
    compute_smart_semitone_shift,
    load_voice_preset,
    measure_f0_median,
    setup_ffmpeg,
)
from gemini_key_pool import GeminiKeyPool


def probe_duration(path: Path) -> float:
    setup_ffmpeg()
    return float(
        subprocess.check_output(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ]
        ).decode().strip()
    )


def _trim_fade_mono(wav: np.ndarray, sr: int, top_db: int = 42) -> np.ndarray:
    if wav.ndim > 1:
        wav = np.mean(wav, axis=1)
    wav = np.asarray(wav, dtype=np.float32).squeeze()
    if len(wav) == 0:
        raise ValueError("Clip âm thanh rỗng.")
    _, idx = librosa.effects.trim(wav, top_db=top_db)
    s_i = max(0, int(idx[0]) - int(0.015 * sr))
    e_i = min(len(wav), int(idx[1]) + int(0.030 * sr))
    if e_i > s_i:
        wav = wav[s_i:e_i].copy()
    fi = min(int(0.008 * sr), len(wav) // 4)
    fo = min(int(0.015 * sr), len(wav) // 4)
    if fi > 1:
        wav[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 1:
        wav[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return wav.astype(np.float32)


def _cache_hash(preset_id: str, voice_id: str, tts: str, style: str, ref_audio: str) -> str:
    raw = f"{preset_id}|{voice_id}|{tts.strip()}|{style.strip()}|{ref_audio}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def synthesize_conbo_chuan_v2(
    items: List[Dict],
    out_dir: Path,
    preset_id: str = "CONBO_CHUAN_V2",
    reuse_cache: bool = True,
) -> Path:
    setup_ffmpeg()
    preset = load_voice_preset(preset_id)
    tts_cfg = preset["tts_stage"]
    vc_cfg = preset["vc_stage"]
    post_cfg = preset["post_stage"]

    voice_id = str(tts_cfg["voice_id"])
    ref_wav = WORKSPACE / str(vc_cfg["ref_audio"])
    if not ref_wav.exists():
        raise FileNotFoundError(f"Thiếu file mẫu đích Seed-VC: {ref_wav}")

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "_gemini_raw"
    tmp_dir = out_dir / "_vc_tmp"
    raw_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = out_dir / "manifest.json"
    prev_map: Dict[int, Dict] = {}
    if reuse_cache and manifest_path.exists():
        try:
            for prev in json.loads(manifest_path.read_text(encoding="utf-8")):
                if "idx" in prev:
                    prev_map[int(prev["idx"])] = prev
        except Exception:
            prev_map = {}

    pool: Optional[GeminiKeyPool] = None
    pending_vc: List[Dict] = []
    manifest_out: List[Dict] = []

    # Bước 1: Kiểm tra cache + sinh Gemini 3.8 Flash TTS cho các câu chưa có
    for it in items:
        row = dict(it)
        if not (it.get("kind") == "msg" and it.get("tts")):
            if it.get("kind") == "msg":
                row["duration_sec"] = 0.0
            manifest_out.append(row)
            continue

        idx = int(it["idx"])
        style = str(it.get("style", "natural Vietnamese conversational storytelling"))
        h = _cache_hash(preset_id, voice_id, it["tts"], style, vc_cfg["ref_audio"])
        final_wav = out_dir / f"voice_{idx:02d}_{it['code']}.wav"
        raw_wav = raw_dir / f"raw_{idx:02d}_{h[:8]}.wav"

        prev = prev_map.get(idx)
        if (
            reuse_cache
            and prev
            and final_wav.exists()
            and prev.get("cache_hash") == h
            and prev.get("audio_file") == final_wav.name
        ):
            dur = round(probe_duration(final_wav), 4)
            row["audio_file"] = final_wav.name
            row["cache_hash"] = h
            row["duration_sec"] = dur
            row["f0_out_hz"] = prev.get("f0_out_hz", 0.0)
            row["semi_tone_shift"] = prev.get("semi_tone_shift", 0.0)
            manifest_out.append(row)
            print(f"  [CACHE] #{idx:02d} ({dur:.2f}s | F0={row['f0_out_hz']}Hz) — {it['tts']}")
            continue

        if not (reuse_cache and raw_wav.exists()):
            if pool is None:
                pool = GeminiKeyPool()
                if not pool.get_pool_status():
                    raise RuntimeError("Thiếu GEMINI_API_KEYS trong .env để chạy CONBO_CHUAN_V2")
            wav_bytes, meta = pool.synthesize_tts(
                text=it["tts"],
                voice=voice_id,
                style=style,
            )
            g_arr, g_sr = sf.read(io.BytesIO(wav_bytes), dtype="float32")
            g_arr = _trim_fade_mono(g_arr, g_sr, top_db=40)
            sf.write(str(raw_wav), g_arr, g_sr)
            print(
                f"  [TTS] #{idx:02d} ({len(g_arr)/g_sr:.2f}s) | key=#{meta['key_index']} "
                f"model={meta['model']} — {it['tts']}"
            )
        else:
            print(f"  [TTS-CACHE] #{idx:02d} dùng lại {raw_wav.name}")

        row["audio_file"] = final_wav.name
        row["cache_hash"] = h
        manifest_out.append(row)
        pending_vc.append({
            "row": row,
            "raw_wav": raw_wav,
            "vc_wav": tmp_dir / f"vc_{idx:02d}.wav",
            "final_wav": final_wav,
        })

    # Bước 2 & 3: Convert qua Seed-VC F0-44k + Smart Semitone Shift + EQ gentle -12.8 LUFS
    if pending_vc:
        print(
            f"\n[VC] Nạp ConBoVoiceConverter(mode={vc_cfg['mode']}, device={vc_cfg['device']}) "
            f"cho {len(pending_vc)} câu..."
        )
        conv = ConBoVoiceConverter(mode=vc_cfg["mode"], device=vc_cfg["device"])
        try:
            for job in pending_vc:
                row = job["row"]
                raw_arr, raw_sr = sf.read(str(job["raw_wav"]), dtype="float32")
                f0_src_hz = measure_f0_median(raw_arr, raw_sr)
                shift = compute_smart_semitone_shift(f0_src_hz, preset)
                vc_meta = conv.convert_file(
                    source_wav=job["raw_wav"],
                    target_ref_wav=ref_wav,
                    out_wav=job["vc_wav"],
                    diffusion_steps=int(vc_cfg["diffusion_steps"]),
                    inference_cfg_rate=float(vc_cfg["inference_cfg_rate"]),
                    semi_tone_shift=float(shift),
                    auto_f0_adjust=bool(vc_cfg.get("auto_f0_adjust", False)),
                )
                vc_arr, vc_sr = sf.read(str(job["vc_wav"]), dtype="float32")
                vc_clean = _trim_fade_mono(vc_arr, vc_sr, top_db=42)
                sf.write(str(job["vc_wav"]), vc_clean, vc_sr)

                clip_target_lufs = min(-13.8, float(post_cfg["target_lufs"]) - 1.0)
                eq_meta = apply_conbo_ab07_eq_and_master(
                    input_wav=job["vc_wav"],
                    output_wav=job["final_wav"],
                    target_lufs=clip_target_lufs,
                    gentle=bool(post_cfg.get("gentle", True)),
                )
                dur = round(probe_duration(job["final_wav"]), 4)
                row["duration_sec"] = dur
                row["f0_src_hz"] = vc_meta["f0_src_hz"]
                row["f0_out_hz"] = vc_meta["f0_out_hz"]
                row["semi_tone_shift"] = shift
                row["lufs"] = eq_meta["lufs"]
                print(
                    f"  [VC-OK] #{int(row['idx']):02d} {vc_meta['f0_src_hz']:5.1f}Hz "
                    f"--({shift:+.1f}st)--> {vc_meta['f0_out_hz']:5.1f}Hz | "
                    f"dur={dur:.2f}s | {eq_meta['lufs']:.1f} LUFS ({vc_meta['elapsed_s']:.1f}s)"
                )
        finally:
            conv.unload()

    manifest_path.write_text(json.dumps(manifest_out, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest_path


def mix_conbo_v2_timeline_audio(
    items_by_idx: Dict[int, Dict],
    events: List[Dict],
    voices_dir: Path,
    output_wav: Path,
    total_dur: float,
    target_lufs: float = -12.8,
) -> Path:
    setup_ffmpeg()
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
                    f"aresample=44100,adelay={start_ms}|{start_ms},volume=0.24[pop_{it['idx']}];"
                )
                mix_labels.append(f"[pop_{it['idx']}]")
                in_idx += 1

        if it.get("audio_file"):
            v_p = voices_dir / it["audio_file"]
            inputs.extend(["-i", str(v_p)])
            v_ms = start_ms + int(round(v_delay_s * 1000))
            v_end_ms = v_ms + int(round(float(it.get("duration_sec", 0.0)) * 1000))
            rel_vol = float(it.get("voice_vol", 1.0))
            filter_parts.append(
                f"[{in_idx}:a]aresample=44100,adelay={v_ms}|{v_ms},volume={rel_vol:.2f}[voc_{it['idx']}];"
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
                sfx_vol = float(it.get("after_sfx_vol", 0.72))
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
            "-af", f"volume={gain_db:.2f}dB,alimiter=limit=0.88:level=false",
            "-ar", "44100", "-ac", "2",
            str(output_wav),
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )
    pre_wav.unlink(missing_ok=True)
    return output_wav
