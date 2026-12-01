#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Render Tập 2 (BẢN BIỂU CẢM — GEMINI 3.8 FLASH TTS + XOAY TUA 5 API KEYS):
- Engine giọng đọc: Gemini 3.8 Flash TTS (`gemini-3.8-flash-tts`, fallback `gemini-3.8-flash-lite-tts`)
  qua module xoay tua 5 keys `gemini_key_pool.py` (Round-Robin + Smart Cooldown).
- Phong cách chuẩn *Con Bò Đi Làm*: 1 giọng nam tiếng Việt (`vi-VN`) bản địa duy nhất xuyên suốt
  mọi nhân vật, điều khiển diễn xuất chi tiết từng câu bằng `speech_metadata.style` + thẻ điểm rơi
  (`<short pause>`, `<chuckle>`, `<throat-clearing>`, `<sigh>`) và tương phản RMS động.
- Hình ảnh & Hậu kỳ: Tái sử dụng sân khấu `render_tap2_f5_stage.html` + Puppeteer `render_ho_ca_koi_frames.js`,
  không dùng `atempo` nhân tạo, master 2-pass chuẩn `-12.8 LUFS` (True Peak <= -1.5 dBFS),
  xuất `Van_Phong_Khung_Long_Tap_02_Gemini_BieuCam.mp4` (1080x1920 @ 60fps).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

from gemini_key_pool import GeminiKeyPool

WORKSPACE = Path(__file__).resolve().parent

# Tự nạp ffmpeg/ffprobe từ CapCut Apps nếu PATH chưa có
if not shutil.which("ffmpeg"):
    _cc_apps = Path(os.path.expandvars(r"%LOCALAPPDATA%\CapCut\Apps"))
    if _cc_apps.is_dir():
        for _exe in sorted(_cc_apps.rglob("ffmpeg.exe"), reverse=True):
            os.environ["PATH"] = str(_exe.parent) + os.pathsep + os.environ.get("PATH", "")
            break

AUDITION_VOICES = (
    "vi-vn-assistant-3",
    "vi-vn-advisor-2",
    "vi-vn-csagent-1",
)
DEFAULT_VOICE_ID = "vi-vn-advisor-2"

VOICES_DIR = WORKSPACE / "gemini_tap2_voices"
AUDITION_DIR = VOICES_DIR / "audition"
FRAMES_DIR = WORKSPACE / "gemini_tap2_frames"
STAGE_HTML = WORKSPACE / "render_tap2_f5_stage.html"
OUTPUT_MP4 = WORKSPACE / "Van_Phong_Khung_Long_Tap_02_Gemini_BieuCam.mp4"

ITEMS: List[Dict] = [
    # 1. Mở màn Hook 3.5s đầu (câu hỏi tò mò + ảnh Porsche trắng cổng xưởng)
    {
        "idx": 1, "kind": "msg", "side": "left", "code": "TG",
        "sender": "Trang (CSKH)", "color": "#db2777",
        "show_header": True, "stack_mode": "clear",
        "text": "Nay khách VIP bên nào đi hẳn Porsche trắng ghé xưởng thế anh Tùng?",
        "tts": "Nay khách VIP bên nào đi hẳn Porsche trắng ghé xưởng thế anh Tùng?",
        "style": "curious, gossipy, lively conversational pace",
        "target_rms": 0.170,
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
        "tts": "Đối tác dự án Cổ Loa đấy. <short pause> Đứng ngoài cổng chỉ trỏ cái hố móng với Sếp nãy giờ.",
        "style": "casual, matter-of-fact, slightly amused storytelling",
        "target_rms": 0.165,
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
        "tts": "Tùng anh bảo thợ dừng lắp trạm cân ngoài cổng nhé. Đổi sang xây hồ cá Koi cho anh.",
        "style": "calm, authoritative, commanding corporate boss",
        "target_rms": 0.170,
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.24,
    },
    {
        "idx": 6, "kind": "msg", "side": "left", "code": "TA",
        "sender": "Tùng anh (Xưởng)", "color": "#0d9488",
        "show_header": True, "stack_mode": "append_new",
        "text": "Ủa anh ơi, lấp trạm cân thì mai xe sắt về cân kiểu gì ạ?",
        "tts": "Ủa anh ơi?! <short pause> Lấp trạm cân thì mai xe sắt về cân kiểu gì ạ?",
        "style": "shocked, confused, urgent questioning, slightly higher pitch",
        "target_rms": 0.185,
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.24,
    },
    {
        "idx": 7, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": False, "stack_mode": "clear",
        "text": "Cho ra trạm cân dịch vụ đầu khu. Cổng xưởng phải có nước mới tụ tài lộc.",
        "tts": "Cho ra trạm cân dịch vụ đầu khu. <short pause> Cổng xưởng phải có nước mới tụ tài lộc.",
        "style": "composed, lecturing confidently, slightly condescending",
        "target_rms": 0.170,
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.24,
    },
    {
        "idx": 8, "kind": "msg", "side": "left", "code": "KT",
        "sender": "Thanh Hải (Kế toán)", "color": "#ea580c",
        "show_header": True, "stack_mode": "clear",
        "text": "Em vừa chuyển cọc 50 triệu bên trạm cân sáng nay rồi anh. Hủy là mất cọc đấy ạ.",
        "tts": "Em vừa chuyển cọc năm mươi triệu bên trạm cân sáng nay rồi anh. <short pause> Hủy là MẤT CỌC đấy ạ!",
        "style": "anxious, stressed, urgent warning, fast tense delivery",
        "target_rms": 0.185,
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.24,
    },
    {
        "idx": 9, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": True, "stack_mode": "append_new",
        "text": "Tiền cọc là chi phí ngắn hạn. Phong thủy vượng khí là tầm nhìn dài hạn.",
        "tts": "Tiền cọc là chi phí ngắn hạn. <short pause> Phong thủy vượng khí là tầm nhìn dài hạn.",
        "style": "pompous, serious corporate lecturing, deliberate cadence",
        "target_rms": 0.172,
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.26,
    },
    {
        "idx": 10, "kind": "msg", "side": "left", "code": "TE",
        "sender": "Tùng em (Thiết kế)", "color": "#16a34a",
        "show_header": False, "stack_mode": "clear",
        "text": "Chứ không phải tại chị đi Porsche thích ngắm cá hả sếp?",
        "tts": "<chuckle> Chứ không phải tại chị đi Porsche thích ngắm cá hả sếp?",
        "style": "sly, teasing, mildly sarcastic, playful knowing tone",
        "target_rms": 0.175,
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.04, "post_gap": 0.20,
    },
    {
        "idx": 11, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": False, "stack_mode": "append_new",
        "text": "Vớ vẩn. Anh làm việc bằng lý trí chứ không làm việc theo cảm xúc.",
        "tts": "VỚ VẨN! <short pause> Anh làm việc bằng lý trí chứ không làm việc theo cảm xúc.",
        "style": "sharp, defensive, irritated, snapping at the start then righteous",
        "target_rms": 0.190,
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.28,
    },

    # 4. Đỉnh cao trào: Sếp nhắn nhầm vào group công ty -> Thu hồi -> Kế toán cap màn hình
    {
        "idx": 12, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": True, "stack_mode": "clear",
        "text": "Em yên tâm nhé, anh bảo tụi nhỏ dẹp cái trạm cân thô kệch đổi sang hồ Koi đúng mệnh Thủy của em rồi",
        "tts": "Em yên tâm nhé... anh bảo tụi nhỏ dẹp cái trạm cân thô kệch, đổi sang hồ Koi đúng mệnh Thủy của em rồi.",
        "style": "warm, soft, overly sweet, gentle affectionate tone",
        "target_rms": 0.145,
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
        "tts": "<throat-clearing> Dạ lý trí của anh... <short pause> em xin phép lưu làm chứng từ giải trình mất cọc nhé.",
        "style": "polite on the surface, dryly sarcastic, calm and smug",
        "target_rms": 0.168,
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
        "tts": "<sigh> Anh nhắn cho thầy phong thủy.",
        "style": "deadpan, low pitch, flat, dry and guarded",
        "target_rms": 0.135,
        "pop_sfx": "assets/sfx_pop.mp3",
        "voice_delay": 0.05, "post_gap": 0.22,
    },
    {
        "idx": 16, "kind": "msg", "side": "left", "code": "SEP",
        "sender": "Sếp", "color": "#1e3a8a",
        "show_header": False, "stack_mode": "append_same",
        "text": "Thầy tên Em.",
        "tts": "Thầy tên Em.",
        "style": "ultra-deadpan, very low pitch, completely flat and emotionless, slow dry drop",
        "target_rms": 0.130,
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


def _make_cache_hash(voice_id: str, tts: str, style: str, target_rms: float) -> str:
    raw = f"{voice_id}|{tts.strip()}|{style.strip()}|{target_rms:.4f}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def master_clip_gemini(wav: np.ndarray, sr: int, target_rms: float) -> np.ndarray:
    """
    Hậu kỳ nhẹ cho giọng Gemini 3.8 Flash TTS:
    - Trim khoảng lặng thừa hai đầu ở -40 dB (đệm 15ms đầu / 35ms cuối, fade 8ms / 20ms).
    - Highpass 80Hz loại bỏ ồm + boost nhẹ độ rõ midrange cho loa điện thoại.
    - Giữ Dynamic Gain Contour theo `target_rms` từng câu (không atempo).
    """
    wav = np.asarray(wav, dtype=np.float32)
    if wav.ndim > 1:
        wav = np.mean(wav, axis=1).astype(np.float32)
    wav = wav.squeeze()

    if len(wav) == 0:
        raise ValueError("Clip âm thanh rỗng.")

    _, idx_bounds = librosa.effects.trim(wav, top_db=40)
    s_i = max(0, int(idx_bounds[0]) - int(0.015 * sr))
    e_i = min(len(wav), int(idx_bounds[1]) + int(0.035 * sr))
    if e_i > s_i:
        wav = wav[s_i:e_i].copy()

    fade_in = min(int(sr * 0.008), len(wav) // 4)
    fade_out = min(int(sr * 0.020), len(wav) // 4)
    if fade_in > 0:
        wav[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    if fade_out > 0:
        wav[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

    if len(wav) > 32:
        sos_hp = butter(2, 80.0 / (0.5 * sr), btype="highpass", output="sos")
        wav = sosfiltfilt(sos_hp, wav).astype(np.float32)

        sos_pres = butter(2, [2200.0 / (0.5 * sr), 5200.0 / (0.5 * sr)], btype="bandpass", output="sos")
        wav = wav + 0.10 * sosfiltfilt(sos_pres, wav).astype(np.float32)

    rms = float(np.sqrt(np.mean(wav ** 2)) + 1e-8)
    wav = wav * (float(target_rms) / rms)
    wav = np.tanh(wav * 1.03) / np.tanh(1.03)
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


def run_audition(pool: GeminiKeyPool) -> None:
    """Tạo mẫu nghe thử 3 giọng nam `vi-VN` (câu #06 hốt hoảng + #15/#16 mặt lạnh)."""
    AUDITION_DIR.mkdir(parents=True, exist_ok=True)
    items_by_idx = {it["idx"]: it for it in ITEMS}
    test_indices = (6, 15, 16)

    print("=" * 72)
    print("🎙️  AUDITION 3 GIỌNG NAM vi-VN (GEMINI 3.8 FLASH TTS)")
    print("=" * 72)

    for voice_id in AUDITION_VOICES:
        parts: List[np.ndarray] = []
        sample_sr: Optional[int] = None
        for idx in test_indices:
            it = items_by_idx[idx]
            out_wav = AUDITION_DIR / f"{voice_id}_#{idx:02d}.wav"
            wav_bytes, meta = pool.synthesize_tts(
                text=it["tts"],
                voice=voice_id,
                style=it["style"],
            )
            raw_wav, sr = sf.read(io.BytesIO(wav_bytes), dtype="float32")
            clean_wav = master_clip_gemini(raw_wav, sr=sr, target_rms=it["target_rms"])
            sf.write(str(out_wav), clean_wav, sr)
            sample_sr = sr
            dur = len(clean_wav) / sr
            print(
                f"  [AUDITION] {voice_id} #{idx:02d} ({dur:.2f}s) | "
                f"key=#{meta['key_index']}({meta['key_label']}) model={meta['model']} {meta['latency_s']:.2f}s"
            )
            parts.append(clean_wav)
            pause_s = 0.45 if idx == 6 else 0.22
            if idx != 16:
                parts.append(np.zeros(int(sr * pause_s), dtype=np.float32))

        if parts and sample_sr:
            combined = np.concatenate(parts)
            combo_path = AUDITION_DIR / f"audition_{voice_id}.wav"
            sf.write(str(combo_path), combined, sample_sr)
            print(f"  -> Đã lưu file ghép nghe thử: {combo_path}")

    print("\nStatus key pool sau audition:")
    for row in pool.get_pool_status():
        print(f"  Key #{row['index']} ({row['key_label']}): ok={row['ok_count']} err={row['err_count']}")


def synthesize_gemini_items(
    items: List[Dict],
    out_dir: Path,
    pool: GeminiKeyPool,
    voice_id: str,
    reuse_cache: bool = True,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    prev_map: Dict[int, Dict] = {}
    if reuse_cache and manifest_path.exists():
        try:
            for prev in json.loads(manifest_path.read_text(encoding="utf-8")):
                if "idx" in prev:
                    prev_map[int(prev["idx"])] = prev
        except Exception:
            prev_map = {}

    manifest_out: List[Dict] = []
    for it in items:
        row = dict(it)
        if not (it.get("kind") == "msg" and it.get("tts")):
            manifest_out.append(row)
            continue

        final_wav = out_dir / f"voice_{it['idx']:02d}_{it['code']}.wav"
        target_rms = float(it.get("target_rms", 0.168))
        style = str(it.get("style", ""))
        cache_hash = _make_cache_hash(voice_id, it["tts"], style, target_rms)

        prev = prev_map.get(int(it["idx"]))
        if (
            reuse_cache
            and prev
            and final_wav.exists()
            and prev.get("cache_hash") == cache_hash
            and prev.get("audio_file") == final_wav.name
        ):
            dur = round(probe_duration(final_wav), 4)
            row["audio_file"] = final_wav.name
            row["voice_name"] = voice_id
            row["cache_hash"] = cache_hash
            row["duration_sec"] = dur
            manifest_out.append(row)
            print(f"  [CACHE] #{it['idx']:02d} ({dur:.2f}s) [{voice_id}] — {it['tts']}")
            continue

        wav_bytes, meta = pool.synthesize_tts(
            text=it["tts"],
            voice=voice_id,
            style=style,
        )
        raw_wav, sr = sf.read(io.BytesIO(wav_bytes), dtype="float32")
        clean_wav = master_clip_gemini(raw_wav, sr=sr, target_rms=target_rms)
        sf.write(str(final_wav), clean_wav, sr)
        dur = round(len(clean_wav) / sr, 4)

        row["audio_file"] = final_wav.name
        row["voice_name"] = voice_id
        row["cache_hash"] = cache_hash
        row["duration_sec"] = dur
        row["tts_model"] = meta["model"]
        row["tts_key_label"] = meta["key_label"]
        manifest_out.append(row)
        print(
            f"  [OK] #{it['idx']:02d} ({dur:.2f}s) | key=#{meta['key_index']}({meta['key_label']}) "
            f"model={meta['model']} {meta['latency_s']:.2f}s — {it['tts']}"
        )

    manifest_path.write_text(json.dumps(manifest_out, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest_path


def mix_gemini_timeline_audio(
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
                    f"aresample=44100,adelay={start_ms}|{start_ms},volume=0.24[pop_{it['idx']}];"
                )
                mix_labels.append(f"[pop_{it['idx']}]")
                in_idx += 1

        if it.get("audio_file"):
            v_p = voices_dir / it["audio_file"]
            inputs.extend(["-i", str(v_p)])
            v_ms = start_ms + int(round(v_delay_s * 1000))
            v_end_ms = v_ms + int(round(float(it.get("duration_sec", 0.0)) * 1000))
            # Giữ nguyên 100% nhịp điệu tự nhiên của Gemini (không atempo)
            filter_parts.append(
                f"[{in_idx}:a]aresample=44100,adelay={v_ms}|{v_ms},volume=1.00[voc_{it['idx']}];"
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
            "-af", f"volume={gain_db:.2f}dB,alimiter=limit=0.84:level=false",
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Render Tập 2 biểu cảm bằng Gemini 3.8 Flash TTS")
    parser.add_argument("--audition", action="store_true", help="Tạo 3 mẫu nghe thử giọng nam vi-VN rồi thoát.")
    parser.add_argument("--voice", default=DEFAULT_VOICE_ID, help=f"Voice ID sử dụng (mặc định: {DEFAULT_VOICE_ID})")
    parser.add_argument("--no-cache", action="store_true", help="Bỏ qua cache WAV cũ và gọi lại TTS toàn bộ.")
    args = parser.parse_args()

    pool = GeminiKeyPool()
    if not pool.get_pool_status():
        print("Lỗi: Chưa cấu hình GEMINI_API_KEYS trong .env", file=sys.stderr)
        return 1

    if args.audition:
        run_audition(pool)
        return 0

    t_all = time.time()
    print("=" * 72)
    print(f"🎬 RENDER TẬP 2 BIỂU CẢM (GEMINI 3.8 FLASH TTS | VOICE: {args.voice})")
    print("=" * 72)

    manifest_path = synthesize_gemini_items(
        ITEMS,
        VOICES_DIR,
        pool=pool,
        voice_id=args.voice,
        reuse_cache=not args.no_cache,
    )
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
    print(f"  Tổng thời lượng Tập 2 Gemini Biểu Cảm: {total_dur:.2f}s ({len(events)} sự kiện)")

    mixed_wav = FRAMES_DIR / "tap2_gemini_mixed.wav"
    mix_gemini_timeline_audio(
        items_by_idx=items_by_idx,
        events=events,
        voices_dir=VOICES_DIR,
        output_wav=mixed_wav,
        total_dur=total_dur,
        target_lufs=-12.8,
    )

    concat_txt = FRAMES_DIR / "concat_tap2_gemini.txt"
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
    print("\nTrạng thái Gemini Key Pool sau khi render:")
    for row in pool.get_pool_status():
        print(f"  Key #{row['index']} ({row['key_label']}): ok={row['ok_count']} err={row['err_count']}")
    print(f"\n✅ HOÀN TẤT VIDEO TẬP 2 GEMINI BIỂU CẢM: {OUTPUT_MP4} ({dur:.2f}s, {size_mb:.2f} MB) trong {time.time()-t_all:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
