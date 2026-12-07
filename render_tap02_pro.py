#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Render Tập 02: "Đi Ăn Lẩu Tan Ca — Quản Lý Cúi Chào 'Cậu Chủ Tùng'"
- Hình ảnh: 6/6 nhân vật lõi từ cast_khung_long.json + bg_chat_khung_long.jpg + ảnh bàn lẩu Wagyu
- Giọng đọc chuẩn CONBO_CHUAN_V2:
  Gemini 3.8 Flash TTS (`vi-vn-advisor-2`) -> Seed-VC f0_44k (`ref_TELL.wav`, steps=55, cfg=0.50)
  -> EQ AB_07 `gentle=True` (-12.8 LUFS)
- Kết thúc cắt rụp ngay sau câu punchline gài mượt sang Tập 03 (Zero End Card)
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
VOICES_DIR = WORKSPACE / "conbo_v2_tap02_voices"
FRAMES_DIR = WORKSPACE / "tap02_frames"
STAGE_HTML = WORKSPACE / "render_tap03_stage.html"
OUTPUT_MP4 = WORKSPACE / "video_tap_02_di_an_lau_nha_tung.mp4"


def _load_cast_map():
    cfg = json.loads(CAST_JSON.read_text(encoding="utf-8"))
    return {c["id"]: c for c in cfg["characters"]}


CAST = _load_cast_map()


def _msg(idx, char_id, text, tts, style, *, show_header=True,
         stack_mode="clear", pop_sfx="assets/sfx_pop.mp3", post_gap=0.22,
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
    _msg(1, "sep",
         "Hôm qua anh đã bảo rồi, Tùng nó mới vào thực tập, anh dặn chúng mày gọi vừa vừa thôi sao mấy đứa gọi lắm thế?!",
         "Hôm qua anh đã bảo rồi, <short pause> Tùng nó mới vào thực tập, anh dặn chúng mày gọi vừa vừa thôi sao mấy đứa gọi lắm thế?!",
         "annoyed, scolding, urgent boss questioning",
         show_header=True, stack_mode="clear", post_gap=0.20, voice_vol=1.04),

    _msg(2, "tung_tts",
         "Dạ không sao đâu ạ, chả mấy khi mọi người đi ăn với nhau, gọi thoải mái không sao đâu anh.",
         "Dạ không sao đâu ạ, <short pause> chả mấy khi mọi người đi ăn với nhau, gọi thoải mái không sao đâu anh.",
         "polite, calm, casual innocent",
         show_header=False, stack_mode="clear", post_gap=0.20),

    _msg(3, "hai_ke_toan",
         "Anh có phải là người trả tiền đâu mà.",
         "Anh có phải là người trả tiền đâu mà.",
         "deadpan, dry, sarcastic accountant tone",
         show_header=True, stack_mode="clear", post_gap=0.22, voice_vol=0.98,
         after_sfx="assets/sfx_pack/bruh.mp3", after_sfx_dur=0.55, after_sfx_vol=0.55),

    _msg(4, "lan_chinh_thuc",
         "Thế hôm qua hết bao nhiêu Tùng để mọi người Campuchia?",
         "Thế hôm qua hết bao nhiêu Tùng để mọi người cam pu chia?",
         "curious, polite questioning",
         show_header=True, stack_mode="clear", post_gap=0.20),

    _msg(5, "tung_tts",
         "Ui không đáng gì đâu anh chị, của nhà trồng được ấy mà.",
         "Ui không đáng gì đâu anh chị, <short pause> của nhà trồng được ấy mà.",
         "casual, humble, cheerful innocent",
         show_header=False, stack_mode="clear", post_gap=0.20),

    _msg(6, "sep",
         "Qua tăng 2 anh là người thanh toán đấy nhé Hải!",
         "Qua tăng hai anh là người thanh toán đấy nhé Hải!",
         "proud, boastful, confident boss flexing",
         show_header=True, stack_mode="clear", post_gap=0.20, voice_vol=1.04,
         after_sfx="assets/sfx_pack/ding.mp3", after_sfx_dur=0.55, after_sfx_vol=0.55),

    _msg(7, "trang_cskh",
         "Của nhà trồng được?! Này mày đừng bảo cái nhà hàng ấy là của nhà mày đấy nhé Tùng.",
         "Của nhà trồng được?! <short pause> Này mày đừng bảo cái nhà hàng ấy là của nhà mày đấy nhé Tùng.",
         "suspicious, shocked, urgent questioning",
         show_header=True, stack_mode="clear", post_gap=0.22,
         after_sfx="assets/sfx_pack/wait_a_minute.mp3", after_sfx_dur=0.80, after_sfx_vol=0.60),

    _msg(8, "tung_tts",
         "À đây là 1 nhà hàng trong chuỗi lẩu nhà em thôi.",
         "À đây là một nhà hàng trong chuỗi lẩu nhà em thôi.",
         "calm, casual, matter-of-fact",
         show_header=False, stack_mode="clear", post_gap=0.20,
         after_sfx="assets/meme_library/sfx_voice/vine_boom.mp3", after_sfx_dur=0.70, after_sfx_vol=0.65),

    {
        "idx": 9, "kind": "media_shot", "code": CAST["trang_cskh"]["short_code"],
        "sender": CAST["trang_cskh"]["display_name"],
        "color": CAST["trang_cskh"]["accent_color"],
        "show_header": False,
        "meme_gif": "assets/memes_ep2/leo_cheers.gif",
        "pop_sfx": "assets/sfx_pop.mp3",
        "after_sfx": "assets/sfx_pack/wow.mp3", "after_sfx_dur": 0.90, "after_sfx_vol": 0.60,
        "hold": 1.10,
    },

    _msg(10, "lan_chinh_thuc",
         "Hả?!",
         "Hả?!",
         "shocked, short gasp",
         show_header=True, stack_mode="clear", post_gap=0.14,
         after_sfx="assets/sfx_pack/huh.mp3", after_sfx_dur=0.45, after_sfx_vol=0.55),

    _msg(11, "sep",
         "Hả?!",
         "Hả?!",
         "disbelieving, stunned male gasp",
         show_header=True, stack_mode="clear", post_gap=0.14,
         after_sfx="assets/sfx_pack/huh.mp3", after_sfx_dur=0.45, after_sfx_vol=0.55),

    _msg(12, "kim_hr",
         "OMG 😱",
         "Ô mai gót!",
         "excited, dramatic shocked gasp",
         show_header=True, stack_mode="clear", post_gap=0.20,
         after_sfx="assets/meme_library/sfx_voice/nani_shock.mp3", after_sfx_dur=0.75, after_sfx_vol=0.65),

    _msg(13, "tung_tts",
         "Mọi người đừng bất ngờ thế chứ, qua đi hát cũng là quán nhà cậu em đấy ạ.",
         "Mọi người đừng bất ngờ thế chứ, <short pause> qua đi hát cũng là quán nhà cậu em đấy ạ.",
         "innocent, cheerful, casual punchline",
         show_header=False, stack_mode="clear", post_gap=0.22, voice_vol=1.02,
         after_sfx="assets/sfx_pack/metal_boom.mp3", after_sfx_dur=0.70, after_sfx_vol=0.65),

    {
        "idx": 14, "kind": "media_shot", "code": CAST["sep"]["short_code"],
        "sender": CAST["sep"]["display_name"],
        "color": CAST["sep"]["accent_color"],
        "show_header": False,
        "meme_gif": "assets/meme_library/gifs/mind_blown.gif",
        "pop_sfx": "assets/sfx_pop.mp3",
        "after_sfx": "assets/meme_library/sfx_voice/emotional_damage.mp3", "after_sfx_dur": 1.20, "after_sfx_vol": 0.72,
        "hold": 1.35,
    },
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
    print("🎬 RENDER TẬP 02 (GIỌNG CHUẨN CONBO_CHUAN_V2): ĐI ĂN LẨU NHÀ TÙNG")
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
    print(f"  Tổng thời lượng Tập 02 (CONBO_CHUAN_V2): {total_dur:.2f}s ({len(events)} sự kiện)")

    mixed_wav = FRAMES_DIR / "tap02_conbo_v2_mixed.wav"
    mix_conbo_v2_timeline_audio(
        items_by_idx=items_by_idx,
        events=events,
        voices_dir=VOICES_DIR,
        output_wav=mixed_wav,
        total_dur=total_dur,
        target_lufs=-12.8,
    )

    concat_txt = FRAMES_DIR / "concat_tap02.txt"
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
    print(f"\n✅ HOÀN TẤT TẬP 02 (CONBO_CHUAN_V2): {OUTPUT_MP4} ({dur:.2f}s, {size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
