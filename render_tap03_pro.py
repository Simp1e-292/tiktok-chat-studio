#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Render Tập 03: "Sếp Hỏi Vay 200K, Thực Tập Sinh Hỏi Lại 200 Triệu Hay 200K?"
- Dùng dàn 5 nhân vật lõi + bg_chat_khung_long.jpg + avatar thật cho Sếp, Tùng TTS, Trang CSKH
- Giọng đọc Carbon AB_07 Tempo-Locked (100% VieNeu-TTS v3 Turbo offline)
- Kết thúc cắt rụp ngay sau punchline (Zero End Card)
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "cit_voice_integration"))
from carbon_voice_pipeline import (
    mix_carbon_ab07_audio,
    probe_duration,
    setup_ffmpeg,
    synthesize_carbon_voices,
)

WORKSPACE = Path(__file__).resolve().parent
VOICES_DIR = WORKSPACE / "carbon_tap03_voices"
FRAMES_DIR = WORKSPACE / "tap03_frames"
STAGE_HTML = WORKSPACE / "render_tap03_stage.html"
OUTPUT_MP4 = WORKSPACE / "video_tap_03_vay_200k.mp4"

AVATARS = {
    "SP": "assets/avatars_khung_long/sep.jpg",
    "TT": "assets/avatars_khung_long/tung_tts.jpg",
    "TC": "assets/avatars_khung_long/trang_cskh.jpg",
    "HK": "assets/avatars_khung_long/hai_ke_toan.jpg",
    "KH": "assets/avatars_khung_long/kim_hr.jpg",
}

ITEMS = [
    {
        "idx": 1, "kind": "msg", "side": "left", "code": "SP", "gender": "male", "register": "TELL",
        "sender": "Sếp", "color": "#1E3A8A", "avatar": AVATARS["SP"],
        "show_header": True, "stack_mode": "clear",
        "text": "Mọi người ơi, app ngân hàng anh lỗi. Bắn tạm anh 200 đi lát trả.",
        "tts": "Mọi người ơi, áp ngân hàng anh lỗi. Bắn tạm anh hai trăm đi, lát trả.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "typing": False, "voice_delay": 0.06, "post_gap": 0.28,
    },
    {
        "idx": 2, "kind": "msg", "side": "left", "code": "TT", "gender": "male", "register": "ASK",
        "sender": "Tùng TTS", "color": "#0284C7", "avatar": AVATARS["TT"],
        "show_header": False, "stack_mode": "clear",
        "text": "200 triệu hay 200k ạ sếp?",
        "tts": "Hai trăm triệu hay hai trăm ca ạ sếp?",
        "pop_sfx": "assets/sfx_pop.mp3",
        "typing": False, "voice_delay": 0.06, "post_gap": 0.24,
    },
    {
        "idx": 3, "kind": "media_shot", "code": "TT",
        "sender": "Tùng TTS", "color": "#0284C7",
        "show_header": False,
        "meme_gif": "assets/memes_ep2/cat_stare.gif",
        "pop_sfx": "assets/sfx_pop.mp3",
        "after_sfx": "assets/sfx_pack/huh.mp3", "after_sfx_dur": 0.90, "after_sfx_vol": 0.72,
        "hold": 1.15,
    },
    {
        "idx": 4, "kind": "msg", "side": "left", "code": "TC", "gender": "female", "register": "ASK",
        "sender": "Trang CSKH", "color": "#E11D48", "avatar": AVATARS["TC"],
        "show_header": True, "stack_mode": "clear",
        "text": "Lương thử việc 3 triệu rưỡi thôi đấy?!",
        "tts": "Lương thử việc ba triệu rưỡi thôi đấy?!",
        "pop_sfx": "assets/sfx_pop.mp3",
        "typing": False, "voice_delay": 0.06, "post_gap": 0.28,
    },
    {
        "idx": 5, "kind": "msg", "side": "left", "code": "TT", "gender": "male", "register": "TELL",
        "sender": "Tùng TTS", "color": "#0284C7", "avatar": AVATARS["TT"],
        "show_header": False, "stack_mode": "clear",
        "text": "Dạ tiền đối tác công ty mẹ em mới chuyển.",
        "tts": "Dạ, tiền đối tác công ty mẹ em mới chuyển.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "typing": False, "voice_delay": 0.06, "post_gap": 0.32,
    },
    {
        "idx": 6, "kind": "msg", "side": "left", "code": "SP", "gender": "male", "register": "ASK",
        "sender": "Sếp", "color": "#1E3A8A", "avatar": AVATARS["SP"],
        "show_header": True, "stack_mode": "clear",
        "text": "Anh vay 200 nghìn trả tiền bún đậu mà...",
        "tts": "Anh vay hai trăm nghìn trả tiền bún đậu mà...",
        "pop_sfx": "assets/sfx_pop.mp3",
        "typing": False, "voice_delay": 0.06, "post_gap": 0.22,
    },
    {
        "idx": 7, "kind": "msg", "side": "left", "code": "SP", "gender": "male", "register": "TELL",
        "sender": "Sếp", "color": "#1E3A8A", "avatar": AVATARS["SP"],
        "show_header": True, "stack_mode": "append_same",
        "text": "Mà có 200 triệu thì bắn luôn, dạo này anh đang cần vốn!",
        "tts": "Mà có hai trăm triệu thì bắn luôn, dạo này anh đang cần vốn!",
        "pop_sfx": "assets/sfx_pop.mp3",
        "typing": False, "voice_delay": 0.06, "post_gap": 0.28,
    },
    {
        "idx": 8, "kind": "msg", "side": "left", "code": "SP", "gender": "male", "register": "TELL",
        "sender": "Sếp", "color": "#1E3A8A", "avatar": AVATARS["SP"],
        "show_header": False, "stack_mode": "clear",
        "text": "Sếp đã thu hồi một tin nhắn",
        "recalled": True,
        "tts": "",
        "pop_sfx": "assets/sfx_pop.mp3",
        "after_sfx": "assets/sfx_pack/wait_a_minute.mp3", "after_sfx_dur": 0.70, "after_sfx_vol": 0.55,
        "typing": False, "voice_delay": 0.0, "post_gap": 0.90,
    },
    {
        "idx": 9, "kind": "msg", "side": "left", "code": "SP", "gender": "male", "register": "TELL",
        "sender": "Sếp", "color": "#1E3A8A", "avatar": AVATARS["SP"],
        "show_header": False, "stack_mode": "append_same",
        "text": "Ý anh là 200 nghìn thôi. Công ty mình minh bạch!",
        "tts": "Ý anh là hai trăm nghìn thôi. Công ty mình minh bạch!",
        "pop_sfx": "assets/sfx_pop.mp3",
        "typing": False, "voice_delay": 0.06, "post_gap": 0.28,
    },
    {
        "idx": 10, "kind": "msg", "side": "left", "code": "TT", "gender": "male", "register": "TELL",
        "sender": "Tùng TTS", "color": "#0284C7", "avatar": AVATARS["TT"],
        "show_header": True, "stack_mode": "clear",
        "text": "Dạ em đọc kịp câu trên rồi, em vừa chuyển đủ 200 triệu ạ.",
        "tts": "Dạ em đọc kịp câu trên rồi, em vừa chuyển đủ hai trăm triệu ạ.",
        "pop_sfx": "assets/sfx_ting.mp3",
        "typing": False, "voice_delay": 0.06, "post_gap": 0.30,
    },
    {
        "idx": 11, "kind": "media_shot", "code": "TT",
        "sender": "Tùng TTS", "color": "#0284C7",
        "show_header": False,
        "img": "assets/ep_tap03/bank_transfer_200m.png",
        "pop_sfx": "assets/sfx_ting.mp3",
        "after_sfx": "assets/sfx_pack/ding.mp3", "after_sfx_dur": 0.75, "after_sfx_vol": 0.65,
        "hold": 2.05,
    },
    {
        "idx": 12, "kind": "msg", "side": "left", "code": "HK", "gender": "female", "register": "DROP",
        "sender": "Hải Kế toán", "color": "#475569", "avatar": AVATARS["HK"],
        "show_header": True, "stack_mode": "clear",
        "text": "Em cũng chụp màn hình câu cần vốn kịp rồi nha sếp 🙂",
        "tts": "Em cũng chụp màn hình câu cần vốn kịp rồi nha sếp.",
        "screenshot_quote": {
            "sender": "Sếp",
            "time": "08:32",
            "text": "Mà có 200 triệu thì bắn luôn, dạo này anh đang cần vốn!",
        },
        "pop_sfx": "assets/sfx_pop.mp3",
        "after_sfx": "assets/sfx_pack/rimshot.mp3", "after_sfx_dur": 0.65, "after_sfx_vol": 0.60,
        "typing": False, "voice_delay": 0.06, "post_gap": 0.45,
    },
    {
        "idx": 13, "kind": "msg", "side": "left", "code": "TC", "gender": "female", "register": "TELL",
        "sender": "Trang CSKH", "color": "#E11D48", "avatar": AVATARS["TC"],
        "show_header": False, "stack_mode": "clear",
        "text": "200 củ luôn! Mai chia cổ phần cho Tùng luôn nha sếp!",
        "tts": "Hai trăm củ luôn! Mai chia cổ phần cho Tùng luôn nha sếp!",
        "pop_sfx": "assets/sfx_pop.mp3",
        "typing": False, "voice_delay": 0.06, "post_gap": 0.28,
    },
    {
        "idx": 14, "kind": "msg", "side": "left", "code": "KH", "gender": "female", "register": "TELL",
        "sender": "Kim HR", "color": "#059669", "avatar": AVATARS["KH"],
        "show_header": True, "stack_mode": "clear",
        "text": "Cả nhà bình tĩnh, theo đúng nội quy công ty...",
        "tts": "Cả nhà bình tĩnh, theo đúng nội quy công ty...",
        "pop_sfx": "assets/sfx_pop.mp3",
        "music_drop": True,
        "typing": False, "voice_delay": 0.06, "post_gap": 0.34,
    },
    {
        "idx": 15, "kind": "msg", "side": "left", "code": "KH", "gender": "female", "register": "DROP",
        "sender": "Kim HR", "color": "#059669", "avatar": AVATARS["KH"],
        "show_header": True, "stack_mode": "append_same",
        "text": "Cấm sếp vay tiền nhân viên, em gửi biên bản kỷ luật qua mail rồi ạ.",
        "tts": "Cấm sếp vay tiền nhân viên, em gửi biên bản kỷ luật qua meo rồi ạ.",
        "pop_sfx": "assets/sfx_pop.mp3",
        "after_sfx": "assets/sfx_pack/bruh.mp3", "after_sfx_dur": 0.85, "after_sfx_vol": 0.82,
        "typing": False, "voice_delay": 0.06, "post_gap": 0.85,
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
    print("🎬 RENDER TẬP 03: VAY 200K NHẦM 200 TRIỆU (VĂN PHÒNG KHỦNG LONG)")
    print("=" * 68)

    manifest_path = synthesize_carbon_voices(
        items=ITEMS,
        out_dir=VOICES_DIR,
        mode="all_conbo",
        end_card_female=False,
        n_candidates=6,
        reuse_cache=True,
        style_preset="Thanh Bình",
    )

    manifest_rows = json.loads(manifest_path.read_text(encoding="utf-8"))
    for row in manifest_rows:
        if row.get("kind") == "msg" and row.get("duration_sec") is None:
            row["duration_sec"] = 0.0
    manifest_path.write_text(json.dumps(manifest_rows, ensure_ascii=False, indent=2), encoding="utf-8")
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
    print(f"  Tổng thời lượng Tập 03: {total_dur:.2f}s ({len(events)} sự kiện)")

    mixed_wav = FRAMES_DIR / "tap03_mixed.wav"
    mix_carbon_ab07_audio(
        items_by_idx=items_by_idx,
        events=events,
        voices_dir=VOICES_DIR,
        output_wav=mixed_wav,
        total_dur=total_dur,
        bgm_path=None,
        voice_delay_sec=0.06,
        target_lufs=-12.8,
    )

    concat_txt = FRAMES_DIR / "concat_tap03.txt"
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
    print(f"\n✅ HOÀN TẤT TẬP 03: {OUTPUT_MP4} ({dur:.2f}s, {size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
