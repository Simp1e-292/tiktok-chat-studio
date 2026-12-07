#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Render Tập 04: "Sếp Khóa Điều Hòa 28 Độ Mùa Đông & Pha Bóc Phốt Dàn Điện Mặt Trời"
- Hỗ trợ `--voice-only`: chỉ sinh giọng CONBO_CHUAN_V2 + xuất file audio trộn nghe thử `tap04_voice_preview.wav`
- Khi duyệt voice xong chạy không có `--voice-only`: tận dụng 100% cache voice để chụp khung hình & ghép MP4 siêu nhanh.
"""

import argparse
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
VOICES_DIR = WORKSPACE / "conbo_v2_tap04_dieu_hoa_voices"
FRAMES_DIR = WORKSPACE / "tap04_dieu_hoa_frames"
STAGE_HTML = WORKSPACE / "render_tap03_stage.html"
PREVIEW_WAV = WORKSPACE / "tap04_voice_preview.wav"
OUTPUT_MP4 = WORKSPACE / "video_tap_04_dieu_hoa_28_do.mp4"


def _load_cast_map():
    cfg = json.loads(CAST_JSON.read_text(encoding="utf-8"))
    return {c["id"]: c for c in cfg["characters"]}


CAST = _load_cast_map()


def _msg(idx, char_id, text, tts, style, *, show_header=True,
         stack_mode="clear", pop_sfx="assets/sfx_pop.mp3", post_gap=0.18,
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
    _msg(1, "trang_cskh",
         "NÓNG THẾ!!!!!",
         "Nóng thế!",
         "bright, dramatic, loud surprised exclamation",
         show_header=True, stack_mode="clear", post_gap=0.14, voice_vol=1.04),

    _msg(2, "trang_cskh",
         "Mùa đông năm nay mà cứ như mùa hè năm ngoái vậy.",
         "Mùa đông năm nay <short pause> mà cứ như mùa hè năm ngoái vậy.",
         "clear, lively, playful complaining",
         show_header=True, stack_mode="append_same", post_gap=0.18),

    _msg(3, "kim_hr",
         "Không phải đâu, mà do điều hòa để 28 độ á.",
         "Không phải đâu, <short pause> mà do điều hòa để hai mươi tám độ á.",
         "clear, bright, casual informative office chat",
         show_header=False, stack_mode="clear", post_gap=0.18),

    _msg(4, "hai_ke_toan",
         "Vừa sáng chị bật 20 độ mà, thằng nào chỉnh của bà?!",
         "Vừa sáng chị bật hai mươi độ mà, <short pause> thằng nào chỉnh của bà?!",
         "clear, fiery, loud indignant questioning",
         show_header=True, stack_mode="clear", post_gap=0.18, voice_vol=1.03),

    _msg(5, "sep",
         "Thằng này. Có làm sao không?",
         "Thằng này. <short pause> Có làm sao không?",
         "clear, confident, crisp challenging boss tone",
         show_header=False, stack_mode="clear", post_gap=0.22, voice_vol=1.04,
         after_sfx="assets/sfx_pack/ding.mp3", after_sfx_dur=0.50, after_sfx_vol=0.55),

    _msg(6, "lan_chinh_thuc",
         "Có, nó bị nóng ý anh!",
         "Có, <short pause> nó bị nóng ý anh!",
         "bright, cheeky, quick deadpan comeback",
         show_header=True, stack_mode="clear", post_gap=0.18),

    _msg(7, "sep",
         "Mấy đứa chúng mày nóng 1 tí là không chịu được nhiệt, cũng vào mùa đông rồi mà.",
         "Mấy đứa chúng mày nóng một tí là không chịu được nhiệt, <short pause> cũng vào mùa đông rồi mà.",
         "clear, articulate, lively scolding boss, medium-fast pace",
         show_header=True, stack_mode="clear", post_gap=0.16, voice_vol=1.03),

    _msg(8, "sep",
         "Anh ra quy định mới, mùa đông chỉ để điều hòa 28 độ thôi nhé.",
         "Anh ra quy định mới, <short pause> mùa đông chỉ để điều hòa hai tám độ thôi nhé.",
         "clear, decisive, confident boss announcement",
         show_header=True, stack_mode="append_same", post_gap=0.18, voice_vol=1.03),

    _msg(9, "tung_tts",
         "Dạ em cũng thấy bình thường mà, có nóng đâu nhỉ.",
         "Dạ em cũng thấy bình thường mà, <short pause> có nóng đâu nhỉ.",
         "clear, bright, polite innocent casual tone",
         show_header=False, stack_mode="clear", post_gap=0.18),

    _msg(10, "sep",
         "Thấy chưa! Cỡ thực tập sinh mới vào còn chả kêu câu nào kìa!",
         "Thấy chưa! <short pause> Cỡ thực tập sinh mới vào còn chả kêu câu nào kìa!",
         "bright, proud, triumphant boss tone",
         show_header=True, stack_mode="clear", post_gap=0.18, voice_vol=1.04),

    _msg(11, "tung_tts",
         "Vâng, tại em ở bên châu Âu từ hồi cấp 2 nên quen thời tiết này rồi, bên họ cũng đâu có lắp điều hòa đâu.",
         "Vâng, tại em ở bên châu Âu từ hồi cấp hai nên quen thời tiết này rồi, <short pause> bên họ cũng đâu có lắp điều hòa đâu.",
         "clear, articulate, cheerful casual storytelling, medium-fast pace",
         show_header=False, stack_mode="clear", post_gap=0.20,
         after_sfx="assets/sfx_pack/wait_a_minute.mp3", after_sfx_dur=0.72, after_sfx_vol=0.58),

    _msg(12, "sep",
         "Đấy nghe chưa!! Tây văn minh người ta còn chả thèm bật điều hòa!",
         "Đấy nghe chưa!! <short pause> Tây văn minh người ta còn chả thèm bật điều hòa!",
         "bright, excited, boastful boss preaching",
         show_header=True, stack_mode="clear", post_gap=0.18, voice_vol=1.04),

    _msg(13, "lan_chinh_thuc",
         "Không bật điều hòa thì sếp mua cho mấy cái quạt cũng được mà!",
         "Không bật điều hòa <short pause> thì sếp mua cho mấy cái quạt cũng được mà!",
         "bright, lively, playful pleading tone",
         show_header=False, stack_mode="clear", post_gap=0.18),

    _msg(14, "hai_ke_toan",
         "Quạt cái gì! Tôi vừa thanh toán hóa đơn tiền điện tháng này xong — hiểu luôn rồi!",
         "Quạt cái gì! <short pause> Tôi vừa thanh toán hóa đơn tiền điện tháng này xong, hiểu luôn rồi!",
         "clear, crisp, sharp excited realization",
         show_header=True, stack_mode="clear", post_gap=0.16, voice_vol=1.03),

    _msg(15, "hai_ke_toan",
         "Mùa đông âm u ít nắng, cái dàn điện mặt trời trên mái nhà ông ấy có đẻ ra điện đâu!!",
         "Mùa đông âm u ít nắng, <short pause> cái dàn điện mặt trời trên mái nhà ông ấy có đẻ ra điện đâu!!",
         "clear, lively, savage triumphant exposing tone",
         show_header=True, stack_mode="append_same", post_gap=0.22, voice_vol=1.04,
         after_sfx="assets/meme_library/sfx_voice/vine_boom.mp3", after_sfx_dur=0.70, after_sfx_vol=0.68),

    _msg(16, "kim_hr",
         "Hóa ra không phải Tây văn minh, mà hết điện miễn phí nên sếp xót ruột chứ gì?! 🤣",
         "Hóa ra không phải Tây văn minh, <short pause> mà hết điện miễn phí nên sếp xót ruột chứ gì?!",
         "clear, crisp, witty playful teasing tone, fast pace",
         show_header=False, stack_mode="clear", post_gap=0.22,
         after_sfx="assets/sfx_pack/bruh.mp3", after_sfx_dur=0.58, after_sfx_vol=0.62),

    _msg(17, "sep",
         "...",
         "",
         "",
         show_header=True, stack_mode="clear", post_gap=1.10,
         after_sfx="assets/meme_library/sfx_voice/spongebob_boowomp.mp3", after_sfx_dur=0.95, after_sfx_vol=0.72),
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


def _build_preview_events(manifest_rows):
    events = []
    curr = 0.0
    for i, it in enumerate(manifest_rows):
        v_delay = float(it.get("voice_delay", 0.05))
        dur_sec = float(it.get("duration_sec", 0.0))
        post_gap = float(it.get("post_gap", 0.18))
        item_dur = round(v_delay + dur_sec + post_gap, 3)
        events.append({
            "ev_index": i,
            "time": round(curr, 3),
            "duration": item_dur,
            "action": "item",
            "item_idx": it["idx"],
        })
        curr += item_dur
    return events, round(curr, 3)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice-only", action="store_true", help="Chỉ xuất voice + file nghe thử WAV, chưa render video")
    args = parser.parse_args()

    setup_ffmpeg()
    print("=" * 68)
    print("🎙️ TẬP 04 (CONBO_CHUAN_V2): ĐIỀU HÒA 28 ĐỘ & DÀN ĐIỆN MẶT TRỜI")
    print("=" * 68)

    manifest_path = synthesize_conbo_chuan_v2(
        items=ITEMS,
        out_dir=VOICES_DIR,
        preset_id="CONBO_CHUAN_V2",
        reuse_cache=True,
    )
    manifest_rows = json.loads(manifest_path.read_text(encoding="utf-8"))
    items_by_idx = {it["idx"]: it for it in manifest_rows}

    if args.voice_only:
        events, total_dur = _build_preview_events(manifest_rows)
        mix_conbo_v2_timeline_audio(
            items_by_idx=items_by_idx,
            events=events,
            voices_dir=VOICES_DIR,
            output_wav=PREVIEW_WAV,
            total_dur=total_dur,
            target_lufs=-12.8,
        )
        size_mb = PREVIEW_WAV.stat().st_size / (1024 * 1024)
        print(f"\n✅ ĐÃ XUẤT VOICE NGHE THỬ TẬP 04: {PREVIEW_WAV} ({total_dur:.2f}s, {size_mb:.2f} MB)")
        return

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

    events = json.loads((FRAMES_DIR / "events_timeline.json").read_text(encoding="utf-8"))
    total_dur = sum(ev["duration"] for ev in events)
    print(f"  Tổng thời lượng Tập 04 (CONBO_CHUAN_V2): {total_dur:.2f}s ({len(events)} sự kiện)")

    mixed_wav = FRAMES_DIR / "tap04_conbo_v2_mixed.wav"
    mix_conbo_v2_timeline_audio(
        items_by_idx=items_by_idx,
        events=events,
        voices_dir=VOICES_DIR,
        output_wav=mixed_wav,
        total_dur=total_dur,
        target_lufs=-12.8,
    )

    concat_txt = FRAMES_DIR / "concat_tap04.txt"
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
    print(f"\n✅ HOÀN TẤT TẬP 04 (CONBO_CHUAN_V2): {OUTPUT_MP4} ({dur:.2f}s, {size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
