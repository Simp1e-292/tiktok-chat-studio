#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Render Tập 01 (Mở màn Series): "Chào Mừng Tùng TTS — Quà Làm Quen 'Hơi Rẻ' & Kèo Ăn Lẩu Tan Ca"
- Hình ảnh: 6/6 nhân vật lõi từ cast_khung_long.json + bg_chat_khung_long.jpg + 2 ảnh quà hiệu
- Giọng đọc chuẩn CONBO_CHUAN_V2:
  Gemini 3.8 Flash TTS (`vi-vn-advisor-2`, diễn xuất theo câu) -> Seed-VC f0_44k (`ref_TELL.wav`,
  steps=55, cfg=0.50, `compute_smart_semitone_shift`) -> EQ AB_07 `gentle=True` (-12.8 LUFS)
- Kết thúc cắt rụp ngay sau punchline (Zero End Card)
"""

import json
import shutil
import subprocess
from pathlib import Path

from conbo_v2_pipeline import (
    mix_conbo_v2_timeline_audio,
    probe_duration,
    synthesize_conbo_chuan_v2,
)
from conbo_vc_engine import setup_ffmpeg

WORKSPACE = Path(__file__).resolve().parent
CAST_JSON = WORKSPACE / "cast_khung_long.json"
VOICES_DIR = WORKSPACE / "conbo_v2_tap01_voices"
FRAMES_DIR = WORKSPACE / "tap01_frames"
STAGE_HTML = WORKSPACE / "render_tap03_stage.html"
OUTPUT_MP4 = WORKSPACE / "video_tap_01_chao_mung_tung_tts.mp4"


def _load_cast_map():
    cfg = json.loads(CAST_JSON.read_text(encoding="utf-8"))
    return {c["id"]: c for c in cfg["characters"]}


CAST = _load_cast_map()


def _msg(idx, char_id, text, tts, style, *, show_header=True,
         stack_mode="clear", pop_sfx="assets/sfx_pop.mp3", post_gap=0.24,
         voice_vol=1.0, after_sfx=None, after_sfx_dur=0.75, after_sfx_vol=0.65):
    c = CAST[char_id]
    row = {
        "idx": idx,
        "kind": "msg",
        "side": "left",
        "code": c["short_code"],
        "gender": c["gender"],
        "sender": c["display_name"],
        "color": c["accent_color"],
        "avatar": c["avatar_path"],
        "show_header": show_header,
        "stack_mode": stack_mode,
        "text": text,
        "tts": tts,
        "style": style,
        "voice_vol": voice_vol,
        "pop_sfx": pop_sfx,
        "typing": False,
        "voice_delay": 0.05,
        "post_gap": post_gap,
    }
    if after_sfx:
        row["after_sfx"] = after_sfx
        row["after_sfx_dur"] = after_sfx_dur
        row["after_sfx_vol"] = after_sfx_vol
    return row


ITEMS = [
    _msg(1, "kim_hr",
         "Chào mừng Tùng TTS mới vào công ty nha cả nhà! 🎉",
         "Chào mừng Tùng thực tập sinh mới vào công ty nha cả nhà!",
         "cheerful, warm, lively office welcome",
         show_header=True, stack_mode="clear", post_gap=0.20),

    _msg(2, "tung_tts",
         "Em xin chào mọi người, buổi đầu đi làm em có chút quà quê tặng mọi người ngày mới ra mắt ạ.",
         "Em xin chào mọi người, <short pause> buổi đầu đi làm em có chút quà quê tặng mọi người ngày mới ra mắt ạ.",
         "humble, polite, cheerful young intern greeting office colleagues",
         show_header=False, stack_mode="clear", post_gap=0.20),

    _msg(3, "lan_chinh_thuc",
         "Khoan! Bé Tùng, em tặng chị cái gì thế này?!",
         "Khoan! <short pause> Bé Tùng, em tặng chị cái gì thế này?!",
         "shocked, surprised, excited questioning",
         show_header=True, stack_mode="clear", post_gap=0.20, voice_vol=1.04),

    {
        "idx": 4, "kind": "media_shot", "code": CAST["lan_chinh_thuc"]["short_code"],
        "sender": CAST["lan_chinh_thuc"]["display_name"],
        "color": CAST["lan_chinh_thuc"]["accent_color"],
        "show_header": False,
        "img": "assets/ep_tap01/qua_hieu_ban_lam_viec.jpg",
        "pop_sfx": "assets/sfx_pop.mp3",
        "after_sfx": "assets/sfx_pack/wow.mp3", "after_sfx_dur": 1.05, "after_sfx_vol": 0.65,
        "hold": 1.55,
    },

    _msg(5, "tung_tts",
         "Ơ... không hợp hả chị? Hay cái này rẻ quá ạ?",
         "Ơ... không hợp hả chị? <short pause> Hay cái này rẻ quá ạ?",
         "innocent, polite, slightly shy youthful tone",
         show_header=True, stack_mode="clear", post_gap=0.24),

    _msg(6, "trang_cskh",
         "Rẻ cái gì mà rẻ?!",
         "Rẻ cái gì mà rẻ?!",
         "disbelieving, urgent, shocked punchy exclamation",
         show_header=False, stack_mode="clear", post_gap=0.16, voice_vol=1.06),

    _msg(7, "trang_cskh",
         "Em vừa check giá, chai nước hoa 5 củ, cái túi 30 củ kia kìa!",
         "Em vừa check giá, <short pause> chai nước hoa năm củ, cái túi ba mươi củ kia kìa!",
         "excited, gossipy, wide-eyed amazement",
         show_header=False, stack_mode="append_same", post_gap=0.24),

    {
        "idx": 8, "kind": "media_shot", "code": CAST["trang_cskh"]["short_code"],
        "sender": CAST["trang_cskh"]["display_name"],
        "color": CAST["trang_cskh"]["accent_color"],
        "show_header": False,
        "meme_gif": "assets/memes_ep2/cat_stare.gif",
        "pop_sfx": "assets/sfx_pop.mp3",
        "after_sfx": "assets/sfx_pack/huh.mp3", "after_sfx_dur": 0.90, "after_sfx_vol": 0.72,
        "hold": 1.10,
    },

    _msg(9, "hai_ke_toan",
         "Quà em bằng cả quý lương phòng kế toán rồi đấy Tùng 🙂",
         "Quà em bằng cả quý lương phòng kế toán rồi đấy Tùng.",
         "deadpan, calm, dryly sarcastic accountant tone",
         show_header=True, stack_mode="clear", post_gap=0.28, voice_vol=0.98),

    _msg(10, "tung_tts",
         "Dạ không có gì đâu, toàn đồ công ty mẹ em thôi mà.",
         "Dạ không có gì đâu, <short pause> toàn đồ công ty mẹ em thôi mà.",
         "humble, casual, matter-of-fact innocent",
         show_header=False, stack_mode="clear", post_gap=0.30),

    _msg(11, "lan_chinh_thuc",
         "Ôi bé Tùng ngoan thế, sau này có việc gì cứ để chị lo!",
         "Ôi bé Tùng ngoan thế! <short pause> Sau này có việc gì cứ để chị lo!",
         "sweet, flattering, playful enthusiastic",
         show_header=True, stack_mode="clear", post_gap=0.24),

    _msg(12, "sep",
         "Các em đừng ghen tị, nhìn quà Tùng tặng anh này! 😎",
         "Các em đừng ghen tị, <short pause> nhìn quà Tùng tặng anh này!",
         "smug, proud, boastful boss showing off",
         show_header=False, stack_mode="clear", post_gap=0.22, voice_vol=1.04),

    {
        "idx": 13, "kind": "media_shot", "code": CAST["sep"]["short_code"],
        "sender": CAST["sep"]["display_name"],
        "color": CAST["sep"]["accent_color"],
        "show_header": False,
        "img": "assets/ep_tap01/qua_sep_dong_ho.jpg",
        "pop_sfx": "assets/sfx_pop.mp3",
        "after_sfx": "assets/sfx_pack/ding.mp3", "after_sfx_dur": 0.75, "after_sfx_vol": 0.65,
        "hold": 1.45,
    },

    _msg(14, "tung_tts",
         "Dạ có gì đâu ạ, mọi người vui là được.",
         "Dạ có gì đâu ạ, mọi người vui là được.",
         "polite, cheerful, easygoing",
         show_header=True, stack_mode="clear", post_gap=0.18),

    _msg(15, "tung_tts",
         "Chiều tan ca em mời cả công ty đi ăn lẩu làm quen nha!",
         "Chiều tan ca, <short pause> em mời cả công ty đi ăn lẩu làm quen nha!",
         "friendly, upbeat, generous invitation",
         show_header=True, stack_mode="append_same",
         pop_sfx="assets/sfx_ting.mp3", post_gap=0.24),

    _msg(16, "trang_cskh",
         "Chốt đơn! Nay không về sớm nữa, đi ăn lẩu với sếp Tùng thôi!",
         "Chốt đơn! <short pause> Nay không về sớm nữa, đi ăn lẩu với sếp Tùng thôi!",
         "hyper-excited, celebratory, teasing punchline",
         show_header=False, stack_mode="clear",
         after_sfx="assets/sfx_pack/rimshot.mp3", after_sfx_dur=0.75, after_sfx_vol=0.80,
         post_gap=0.78, voice_vol=1.05),
]


def _pick_h264_codec_args():
    try:
        res = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True, text=True, timeout=5,
        )
        if "h264_nvenc" in res.stdout:
            return ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20"]
    except Exception:
        pass
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "18"]


def main():
    setup_ffmpeg()
    print("=" * 68)
    print("🎬 RENDER TẬP 01 (GIỌNG CHUẨN CONBO_CHUAN_V2): CHÀO MỪNG TÙNG TTS")
    print("=" * 68)

    manifest_path = synthesize_conbo_chuan_v2(
        items=ITEMS,
        out_dir=VOICES_DIR,
        preset_id="CONBO_CHUAN_V2",
        reuse_cache=True,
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
    print(f"  Tổng thời lượng Tập 01 (CONBO_CHUAN_V2): {total_dur:.2f}s ({len(events)} sự kiện)")

    mixed_wav = FRAMES_DIR / "tap01_conbo_v2_mixed.wav"
    mix_conbo_v2_timeline_audio(
        items_by_idx=items_by_idx,
        events=events,
        voices_dir=VOICES_DIR,
        output_wav=mixed_wav,
        total_dur=total_dur,
        target_lufs=-12.8,
    )

    concat_txt = FRAMES_DIR / "concat_tap01.txt"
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
            "ffmpeg",
            "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-i", str(mixed_wav),
            *_pick_h264_codec_args(),
            "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "192k",
            "-t", f"{total_dur:.2f}",
            "-movflags", "+faststart",
            str(OUTPUT_MP4),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )

    dur = probe_duration(OUTPUT_MP4)
    size_mb = OUTPUT_MP4.stat().st_size / (1024 * 1024)
    print(f"\n✅ HOÀN TẤT TẬP 01 (CONBO_CHUAN_V2): {OUTPUT_MP4} ({dur:.2f}s, {size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
