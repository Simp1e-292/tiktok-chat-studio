#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Helper quản lý thư mục dự án từng tập (đa nền tảng: TikTok, YouTube Shorts, Facebook Reels).

Mỗi tập nằm gọn trong:
    D:\\LISP CAD\\TEST\\MAKE DEFFIRENT\\chuyen gia con ten\\08_du_an_tap\\tap_XX_<slug>\\
Gồm tầng ngoài cùng (sản phẩm sẵn sàng đăng) và thư mục `_build/` (tệp kỹ thuật).
"""

from dataclasses import dataclass
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

WORKSPACE = Path(__file__).resolve().parent
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

EPISODES_ROOT = Path(r"D:\LISP CAD\TEST\MAKE DEFFIRENT\chuyen gia con ten\08_du_an_tap")
DEFAULT_STAGE_HTML = WORKSPACE / "render_tap03_stage.html"
FRAME_RENDERER_JS = WORKSPACE / "render_ho_ca_koi_frames.js"


@dataclass(frozen=True)
class EpisodePaths:
    ep_slug: str
    root: Path
    video_mp4: Path
    cover_png: Path
    publish_pack_md: Path
    script_md: Path
    script_xlsx: Path
    preview_wav: Path
    build_dir: Path
    voices_dir: Path
    frames_dir: Path
    render_script_copy: Path

    def ensure_dirs(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.build_dir.mkdir(parents=True, exist_ok=True)
        self.voices_dir.mkdir(parents=True, exist_ok=True)
        self.frames_dir.mkdir(parents=True, exist_ok=True)


def get_episode_paths(ep_slug: str, episodes_root: Path = EPISODES_ROOT) -> EpisodePaths:
    root = Path(episodes_root) / ep_slug
    build_dir = root / "_build"
    return EpisodePaths(
        ep_slug=ep_slug,
        root=root,
        video_mp4=root / f"video_{ep_slug}.mp4",
        cover_png=root / "cover.png",
        publish_pack_md=root / "publish_pack.md",
        script_md=root / "kich_ban.md",
        script_xlsx=root / "kich_ban.xlsx",
        preview_wav=root / "voice_preview.wav",
        build_dir=build_dir,
        voices_dir=build_dir / "voices",
        frames_dir=build_dir / "frames",
        render_script_copy=build_dir / "render_script.py",
    )


def pick_h264_codec_args() -> list[str]:
    try:
        res = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if "h264_nvenc" in res.stdout:
            return ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20"]
    except Exception:
        pass
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "18"]


def build_preview_events(manifest_rows: list[dict]) -> tuple[list[dict], float]:
    events = []
    curr = 0.0
    for i, it in enumerate(manifest_rows):
        v_delay = float(it.get("voice_delay", 0.05))
        dur_sec = float(it.get("duration_sec", 0.0))
        post_gap = float(it.get("post_gap", 0.18))
        item_dur = round(v_delay + dur_sec + post_gap, 3)
        events.append(
            {
                "ev_index": i,
                "time": round(curr, 3),
                "duration": item_dur,
                "action": "item",
                "item_idx": it["idx"],
            }
        )
        curr += item_dur
    return events, round(curr, 3)


def _write_concat_file(events: list[dict], frames_dir: Path, concat_txt: Path, tick: float = 0.085) -> None:
    last_img = None
    with open(concat_txt, "w", encoding="utf-8") as f:
        f.write("ffconcat version 1.0\n")
        for ev in events:
            fs = ev["frames"]
            if len(fs) == 1:
                p = (frames_dir / fs[0]).as_posix()
                f.write(f"file '{p}'\n")
                f.write(f"duration {ev['duration']:.3f}\n")
                last_img = p
            else:
                rem = ev["duration"]
                fi = 0
                while rem > 0.005:
                    dt = min(tick, rem)
                    p = (frames_dir / fs[fi % len(fs)]).as_posix()
                    f.write(f"file '{p}'\n")
                    f.write(f"duration {dt:.3f}\n")
                    last_img = p
                    rem -= dt
                    fi += 1
        if last_img:
            f.write(f"file '{last_img}'\n")


def run_episode_pipeline(
    ep_slug: str,
    title: str,
    items: list[dict],
    *,
    cover_frame: str = "ev_00.png",
    voice_only: bool = False,
    preset_id: str = "CONBO_CHUAN_V2",
    target_lufs: float = -12.8,
    stage_html: Path = DEFAULT_STAGE_HTML,
    source_script_path: Optional[str | Path] = None,
    episodes_root: Path = EPISODES_ROOT,
) -> EpisodePaths:
    """Chạy chuẩn --voice-only (xuất voice_preview.wav) hoặc render MP4 + cover.png thẳng vào thư mục tập."""
    from conbo_v2_pipeline import (
        mix_conbo_v2_timeline_audio,
        probe_duration,
        synthesize_conbo_chuan_v2,
    )
    from conbo_vc_engine import setup_ffmpeg

    setup_ffmpeg()
    paths = get_episode_paths(ep_slug, episodes_root=episodes_root)
    paths.ensure_dirs()

    if source_script_path:
        src = Path(source_script_path).resolve()
        if src.is_file() and src != paths.render_script_copy.resolve():
            shutil.copy2(src, paths.render_script_copy)

    print("=" * 68)
    print(f"🎙️ {ep_slug.upper()} ({preset_id}): {title}")
    print("=" * 68)

    manifest_path = synthesize_conbo_chuan_v2(
        items=items,
        out_dir=paths.voices_dir,
        preset_id=preset_id,
        reuse_cache=True,
    )
    manifest_rows = json.loads(manifest_path.read_text(encoding="utf-8"))
    items_by_idx = {it["idx"]: it for it in manifest_rows}

    if voice_only:
        events, total_dur = build_preview_events(manifest_rows)
        mix_conbo_v2_timeline_audio(
            items_by_idx=items_by_idx,
            events=events,
            voices_dir=paths.voices_dir,
            output_wav=paths.preview_wav,
            total_dur=total_dur,
            target_lufs=target_lufs,
        )
        size_mb = paths.preview_wav.stat().st_size / (1024 * 1024)
        print(f"\n✅ ĐÃ XUẤT VOICE NGHE THỬ: {paths.preview_wav} ({total_dur:.2f}s, {size_mb:.2f} MB)")
        return paths

    if paths.frames_dir.exists():
        shutil.rmtree(paths.frames_dir, ignore_errors=True)
    paths.frames_dir.mkdir(parents=True, exist_ok=True)

    subprocess.check_call(
        [
            "node",
            str(FRAME_RENDERER_JS),
            str(paths.frames_dir),
            str(manifest_path),
            str(stage_html),
        ],
        cwd=str(WORKSPACE),
    )

    events = json.loads((paths.frames_dir / "events_timeline.json").read_text(encoding="utf-8"))
    total_dur = sum(ev["duration"] for ev in events)
    print(f"  Tổng thời lượng ({preset_id}): {total_dur:.2f}s ({len(events)} sự kiện)")

    mixed_wav = paths.frames_dir / f"{ep_slug}_mixed.wav"
    mix_conbo_v2_timeline_audio(
        items_by_idx=items_by_idx,
        events=events,
        voices_dir=paths.voices_dir,
        output_wav=mixed_wav,
        total_dur=total_dur,
        target_lufs=target_lufs,
    )

    concat_txt = paths.frames_dir / f"concat_{ep_slug}.txt"
    _write_concat_file(events, paths.frames_dir, concat_txt)

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-i", str(mixed_wav),
            *pick_h264_codec_args(),
            "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "192k",
            "-t", f"{total_dur:.2f}",
            "-movflags", "+faststart",
            str(paths.video_mp4),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )

    cover_src = paths.frames_dir / cover_frame
    if not cover_src.exists():
        cover_src = paths.frames_dir / "ev_00.png"
    if cover_src.exists():
        shutil.copy2(cover_src, paths.cover_png)

    dur = probe_duration(paths.video_mp4)
    size_mb = paths.video_mp4.stat().st_size / (1024 * 1024)
    print(f"\n✅ HOÀN TẤT {ep_slug}: {paths.video_mp4} ({dur:.2f}s, {size_mb:.2f} MB)")
    if paths.cover_png.exists():
        print(f"🖼️ Ảnh bìa: {paths.cover_png}")
    return paths
