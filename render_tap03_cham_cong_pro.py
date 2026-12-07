#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Render Tập 03: "Chấm Công Đi Muộn 5 Phút — Mẹc Taxi Đức & Cuộc Hẹn Đối Tác"
- Hình ảnh: 6/6 nhân vật lõi từ cast_khung_long.json + bg_chat_khung_long.jpg + chữ 48px (an toàn UI TikTok)
- Giọng đọc chuẩn CONBO_CHUAN_V2:
  Gemini 3.8 Flash TTS (`vi-vn-advisor-2`) -> Seed-VC f0_44k (`ref_TELL.wav`, steps=55, cfg=0.50)
  -> EQ AB_07 `gentle=True` (-12.8 LUFS)
- Kết thúc cắt rụp ngay sau câu rủ đi gặp đối tác của Sếp (Zero End Card)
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
VOICES_DIR = WORKSPACE / "conbo_v2_tap03_cham_cong_voices"
FRAMES_DIR = WORKSPACE / "tap03_cham_cong_frames"
STAGE_HTML = WORKSPACE / "render_tap03_stage.html"
OUTPUT_MP4 = WORKSPACE / "video_tap_03_cham_cong_di_muon.mp4"


def _load_cast_map():
    cfg = json.loads(CAST_JSON.read_text(encoding="utf-8"))
    return {c["id"]: c for c in cfg["characters"]}


CAST = _load_cast_map()


def _msg(idx, char_id, text, tts, style, *, show_header=True,
         stack_mode="clear", pop_sfx="assets/sfx_pop.mp3", post_gap=0.20,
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
         "Tùng ơi hôm qua em đi muộn 5 phút, theo quy định công ty là nộp phạt 50k em nhé.",
         "Tùng ơi hôm qua em đi muộn năm phút, <short pause> theo quy định công ty là nộp phạt năm mươi ca em nhé.",
         "clear, crisp, polite friendly Vietnamese HR reminder, upbeat tempo",
         show_header=True, stack_mode="clear", post_gap=0.20),

    _msg(2, "sep",
         "Đi làm phải đúng giờ, tác phong phải quân đội lên chứ Tùng! Nhà anh mãi bên Long Biên đây còn chả đi muộn bao giờ!",
         "Đi làm phải đúng giờ, tác phong phải quân đội lên chứ Tùng! <short pause> Nhà anh mãi bên Long Biên đây còn chả đi muộn bao giờ!",
         "clear, articulate, lively confident boss speaking firmly, medium-fast pace",
         show_header=True, stack_mode="clear", post_gap=0.20, voice_vol=1.04),

    _msg(3, "tung_tts",
         "Dạ em xin lỗi ạ, tại sáng qua mẹ em có việc gấp, nên em phải chở mẹ em đi trước rồi mới qua công ty mình được.",
         "Dạ em xin lỗi ạ, tại sáng qua mẹ em có việc gấp, <short pause> nên em phải chở mẹ em đi trước rồi mới qua công ty mình được.",
         "clear, bright, polite apologetic Vietnamese speech, crisp diction",
         show_header=False, stack_mode="clear", post_gap=0.20),

    _msg(4, "trang_cskh",
         "Hả, đi chung xe với mẹ hả Tùng?",
         "Hả, đi chung xe với mẹ hả Tùng?",
         "bright, curious, snappy casual questioning",
         show_header=True, stack_mode="clear", post_gap=0.18),

    _msg(5, "tung_tts",
         "À không ạ, xe mẹ em đến lịch bảo dưỡng nên đi nhờ xe em.",
         "À không ạ, <short pause> xe mẹ em đến lịch bảo dưỡng nên đi nhờ xe em.",
         "clear, bright, casual cheerful conversational tone",
         show_header=False, stack_mode="clear", post_gap=0.20),

    _msg(6, "lan_chinh_thuc",
         "Em đừng bảo là con Mẹc đen dài dài qua đậu bên kia đường là xe của em đấy nhé.",
         "Em đừng bảo là con Mẹc đen dài dài qua đậu bên kia đường <short pause> là xe của em đấy nhé.",
         "clear, lively, surprised questioning, crisp diction",
         show_header=True, stack_mode="clear", post_gap=0.20,
         after_sfx="assets/sfx_pack/wait_a_minute.mp3", after_sfx_dur=0.75, after_sfx_vol=0.60),

    _msg(7, "kim_hr",
         "Ối giời ơi 😱",
         "Ối giời ơi!",
         "bright, excited startled exclamation",
         show_header=False, stack_mode="clear", post_gap=0.16,
         after_sfx="assets/sfx_pack/huh.mp3", after_sfx_dur=0.45, after_sfx_vol=0.55),

    _msg(8, "tung_tts",
         "À hồi du học bên Đức em chạy quen rồi nên về nước mới mua, chứ bên đấy họ toàn chạy taxi không à.",
         "À hồi du học bên Đức em chạy quen rồi nên về nước mới mua, <short pause> chứ bên đấy họ toàn chạy tắc xi không à.",
         "clear, articulate, cheerful casual conversational tone, medium-fast pace",
         show_header=False, stack_mode="clear", post_gap=0.22,
         after_sfx="assets/meme_library/sfx_voice/vine_boom.mp3", after_sfx_dur=0.70, after_sfx_vol=0.68),

    _msg(9, "hai_ke_toan",
         "Lại còn đi du học nữa hả em?!",
         "Lại còn đi du học nữa hả em?!",
         "clear, surprised, lively amazed reaction",
         show_header=True, stack_mode="clear", post_gap=0.20),

    _msg(10, "sep",
         "Có gì đâu các em, giờ tuổi trẻ phải ra ngoài học những điều mới, mang tri thức về xây dựng đất nước.",
         "Có gì đâu các em, <short pause> giờ tuổi trẻ phải ra ngoài học những điều mới, mang tri thức về xây dựng đất nước.",
         "clear, upbeat, confident conversational storytelling, crisp enunciation",
         show_header=True, stack_mode="clear", post_gap=0.18),

    _msg(11, "sep",
         "Hồi bạn anh đi XKLĐ bên châu Âu về cũng bảo như Tùng thôi, xe đó bên họ chỉ để chạy dịch vụ thôi mà.",
         "Hồi bạn anh đi xuất khẩu lao động bên châu Âu về cũng bảo như Tùng thôi, <short pause> xe đó bên họ chỉ để chạy dịch vụ thôi mà.",
         "clear, lively, casual bragging storytelling, medium-fast pace",
         show_header=True, stack_mode="append_same", post_gap=0.20),

    _msg(12, "hai_ke_toan",
         "À thì ra là sếp cũng chỉ được nghe kể lại.",
         "À thì ra là sếp cũng chỉ được nghe kể lại.",
         "clear, crisp, witty playful teasing tone",
         show_header=False, stack_mode="clear", post_gap=0.22, voice_vol=1.02,
         after_sfx="assets/sfx_pack/bruh.mp3", after_sfx_dur=0.58, after_sfx_vol=0.62),

    _msg(13, "sep",
         "Nhưng mà đi du học về thì vẫn phải chấp hành nội quy nha Tùng, tác phong phải quân đội nha em!",
         "Nhưng mà đi du học về thì vẫn phải chấp hành nội quy nha Tùng, <short pause> tác phong phải quân đội nha em!",
         "clear, lively, playful authoritative boss, crisp diction",
         show_header=True, stack_mode="clear", post_gap=0.18, voice_vol=1.04),

    _msg(14, "tung_tts",
         "Dạ em biết rồi ạ.",
         "Dạ em biết rồi ạ.",
         "bright, polite, crisp quick reply",
         show_header=False, stack_mode="clear", pop_sfx="assets/sfx_ting.mp3", post_gap=0.16),

    _msg(15, "sep",
         "OK em, sang tuần anh đi gặp đối tác em đi cùng anh với nhé!",
         "Ô kê em, <short pause> sang tuần anh đi gặp đối tác em đi cùng anh với nhé!",
         "bright, cheerful, warm friendly invitation, crisp enunciation",
         show_header=True, stack_mode="clear", post_gap=0.80, voice_vol=1.04,
         after_sfx="assets/sfx_pack/rimshot.mp3", after_sfx_dur=0.78, after_sfx_vol=0.75),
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
    print("🎬 RENDER TẬP 03 (CONBO_CHUAN_V2): CHẤM CÔNG ĐI MUỘN 5 PHÚT")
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
    print(f"  Tổng thời lượng Tập 03 (CONBO_CHUAN_V2): {total_dur:.2f}s ({len(events)} sự kiện)")

    mixed_wav = FRAMES_DIR / "tap03_conbo_v2_mixed.wav"
    mix_conbo_v2_timeline_audio(
        items_by_idx=items_by_idx,
        events=events,
        voices_dir=VOICES_DIR,
        output_wav=mixed_wav,
        total_dur=total_dur,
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
    print(f"\n✅ HOÀN TẤT TẬP 03 (CONBO_CHUAN_V2): {OUTPUT_MP4} ({dur:.2f}s, {size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
