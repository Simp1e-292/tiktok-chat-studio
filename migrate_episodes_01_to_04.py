#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gom đồng bộ Tập 01–04 vào D:\\LISP CAD\\TEST\\MAKE DEFFIRENT\\chuyen gia con ten\\08_du_an_tap\\

An toàn: chỉ copy file (không xóa file gốc trong 07_kich_ban\\ hoặc workspace).
"""

import shutil
from pathlib import Path

from episode_project import EPISODES_ROOT, WORKSPACE, get_episode_paths

SCRIPTS_DIR = Path(r"D:\LISP CAD\TEST\MAKE DEFFIRENT\chuyen gia con ten\07_kich_ban")

EPISODES = [
    {
        "num": "01",
        "ep_slug": "tap_01_chao_mung_tung_tts",
        "title": 'Chào Mừng Tùng TTS: Quà Làm Quen "Hơi Rẻ" & Kèo Ăn Lẩu Tan Ca',
        "duration": "54.28s",
        "src_mp4": WORKSPACE / "video_tap_01_chao_mung_tung_tts.mp4",
        "src_cover": WORKSPACE / "tap01_frames" / "ev_03.png",
        "src_voices": WORKSPACE / "conbo_v2_tap01_voices",
        "src_frames": WORKSPACE / "tap01_frames",
        "src_render": WORKSPACE / "render_tap01_pro.py",
        "src_md": SCRIPTS_DIR / "2026-12-03_tap01_chao_mung_tung_tts_tang_qua_hieu.md",
        "src_xlsx": None,
        "src_preview": None,
        "tiktok_url": "https://www.tiktok.com/@kysuhonghot/video/7714930820598861076",
        "tiktok_caption": "Khi thực tập sinh mới vào công ty tưởng túi 30 củ là… rẻ quá 💀😂 #haicongso #vanphongkhunglong #thuctapsinh #richkid #chuyenvanphong",
        "tiktok_comment": "Mọi người đoán xem chiều nay Tùng dẫn cả công ty đi ăn lẩu ở đâu? 😂🍲 Ai hóng Tập 2 điểm danh 👇",
        "yt_title": "Thực tập sinh mới vào công ty tưởng túi 30 củ là rẻ quá 💀 #Shorts",
        "yt_desc": "Văn Phòng Khủng Long - Tập 01: Ngày đầu tiên của Tùng thực tập sinh mang chút quà quê làm cả phòng kế toán đứng hình.\n\n#Shorts #HaiCongSo #VanPhongKhungLong #ChuyenVanPhong #ThucTapSinh",
        "yt_comment": "Công ty bạn mà có một bạn thực tập sinh như Tùng thì bạn có xin đi làm cả thứ 7 không? 😂👇",
        "fb_caption": "Ngày đầu đi làm thực tập sinh mang chút 'quà quê' lên bàn mà chị Kế toán tính nhẩm bằng cả quý lương 😂 Công ty mọi người đã từng gặp quả thực tập sinh nào chất thế này chưa? Tag ngay đồng nghiệp vào xem cho vui!\n\n#VanPhongKhungLong #HaiCongSo #ChuyenVanPhong #DiLamCoGiVui #Reels",
        "fb_comment": "Ai hóng tối nay Tùng dẫn cả công ty đi ăn lẩu ở đâu comment bên dưới nhé 👇🍲",
    },
    {
        "num": "02",
        "ep_slug": "tap_02_di_an_lau_nha_tung",
        "title": 'Đi Ăn Lẩu Tan Ca: "Của Nhà Trồng Được" & Quán Hát Của Cậu',
        "duration": "42.63s",
        "src_mp4": WORKSPACE / "video_tap_02_di_an_lau_nha_tung.mp4",
        "src_cover": WORKSPACE / "tap02_frames" / "ev_07.png",
        "src_voices": WORKSPACE / "conbo_v2_tap02_voices",
        "src_frames": WORKSPACE / "tap02_frames",
        "src_render": WORKSPACE / "render_tap02_pro.py",
        "src_md": SCRIPTS_DIR / "2026-12-03_tap02_di_an_lau_nha_tung.md",
        "src_xlsx": SCRIPTS_DIR / "2026-12-03_tap02_di_an_lau_nha_tung.xlsx",
        "src_preview": None,
        "tiktok_url": "https://www.tiktok.com/@kysuhonghot/video/7715754714125667604",
        "tiktok_caption": "Sếp dặn gọi vừa thôi kẻo Tùng tốn kém… ai ngờ chuỗi nhà hàng nhà nó 💀🍲 #haicongso #vanphongkhunglong #chuyenvanphong #dilamcogivui #richkid",
        "tiktok_comment": "Sếp tưởng hôm nay được thể hiện ai ngờ rớt hàm ngay tập 2 😂 Theo các bác tập sau sếp còn dám lên mặt với Tùng không? 👇",
        "yt_title": "Sếp dặn gọi ít thôi ai ngờ cả chuỗi nhà hàng lẩu là của nhà Tùng 💀 #Shorts",
        "yt_desc": "Văn Phòng Khủng Long - Tập 02: Đi ăn lẩu tan ca tưởng tốn kém cho thực tập sinh, hóa ra 'của nhà trồng được' lẫn quán hát tăng 2 của cậu.\n\n#Shorts #HaiCongSo #VanPhongKhungLong #ChuyenVanPhong #DiLamCoGiVui",
        "yt_comment": "Tăng 1 chuỗi lẩu nhà em, tăng 2 quán hát của cậu — làm đồng nghiệp với Tùng đúng là số hưởng 😂👇",
        "fb_caption": "Sếp dặn cả phòng gọi ít thôi kẻo cậu thực tập sinh mới tốn kém... Xong cuối bữa Tùng bảo 'của nhà trồng được' luôn ạ 😭🍲 Đỉnh cao sếp tưởng mình bao tăng 2 nhưng ai ngờ cũng vào quán nhà người ta!\n\n#VanPhongKhungLong #HaiCongSo #ChuyenVanPhong #DiLamCoGiVui #Reels",
        "fb_comment": "Chuyện gì sẽ xảy ra nếu Tùng lỡ đi làm muộn 5 phút ở Tập 3? Đón xem phần tiếp theo nhé 😂👇",
    },
    {
        "num": "03",
        "ep_slug": "tap_03_cham_cong_di_muon",
        "title": 'Chấm Công Đi Muộn 5 Phút: "Mẹc Taxi Đức" & Cuộc Hẹn Đối Tác',
        "duration": "63.70s",
        "src_mp4": WORKSPACE / "video_tap_03_cham_cong_di_muon.mp4",
        "src_cover": WORKSPACE / "tap03_cham_cong_frames" / "ev_07.png",
        "src_voices": WORKSPACE / "conbo_v2_tap03_cham_cong_voices",
        "src_frames": WORKSPACE / "tap03_cham_cong_frames",
        "src_render": WORKSPACE / "render_tap03_cham_cong_pro.py",
        "src_md": SCRIPTS_DIR / "2026-12-06_tap03_cham_cong_di_muon.md",
        "src_xlsx": SCRIPTS_DIR / "2026-12-06_tap03_cham_cong_di_muon.xlsx",
        "src_preview": None,
        "tiktok_url": "https://www.tiktok.com/@kysuhonghot/video/7716026469721427220",
        "tiktok_caption": 'Đi muộn 5 phút bị phạt 50k… ai ngờ thực tập sinh lái "taxi Đức" đi làm 💀🚗 #haicongso #vanphongkhunglong #chuyenvanphong #dilamcogivui #richkid',
        "tiktok_comment": "Ở Đức Mẹc chạy taxi thật không các bác? Với lại theo mọi người sang tuần sếp rủ Tùng đi gặp đối tác làm gì đấy 😂👇",
        "yt_title": 'Đi muộn 5 phút bị phạt 50k, ai ngờ thực tập sinh lái "taxi Đức" 💀🚗 #Shorts',
        "yt_desc": "Văn Phòng Khủng Long - Tập 03: Sếp đang giảng đạo lý tác phong quân đội thì phát hiện xe thực tập sinh đậu bên kia đường là Mẹc đen dài.\n\n#Shorts #HaiCongSo #VanPhongKhungLong #ChuyenVanPhong #DiLamCoGiVui",
        "yt_comment": "Đầu video: tác phong quân đội! Cuối video: sang tuần em đi gặp đối tác cùng anh nhé 😅👇",
        "fb_caption": "Đầu giờ sếp đang căng cực gắt vì Tùng đi muộn 5 phút phạt 50k... Đến lúc nghe bên Đức xe Mẹc người ta chỉ để chạy taxi thì sếp quay xe 180 độ luôn 😂🚗 Ai từng gặp cảnh sếp đổi thái độ nhanh như chớp thế này chưa?\n\n#VanPhongKhungLong #HaiCongSo #ChuyenVanPhong #DiLamCoGiVui #Reels",
        "fb_comment": "Ở Đức xe Mẹc chạy taxi thật hả các bác? Comment cho em kiểm chứng với 😂👇",
    },
    {
        "num": "04",
        "ep_slug": "tap_04_dieu_hoa_28_do",
        "title": "Sếp Khóa Điều Hòa 28 Độ Mùa Đông & Pha Bóc Phốt Dàn Điện Mặt Trời",
        "duration": "64.73s",
        "src_mp4": WORKSPACE / "video_tap_04_dieu_hoa_28_do.mp4",
        "src_cover": WORKSPACE / "tap04_dieu_hoa_frames" / "ev_14.png",
        "src_voices": WORKSPACE / "conbo_v2_tap04_dieu_hoa_voices",
        "src_frames": WORKSPACE / "tap04_dieu_hoa_frames",
        "src_render": WORKSPACE / "render_tap04_pro.py",
        "src_md": SCRIPTS_DIR / "2026-12-07_tap04_dieu_hoa_28_do.md",
        "src_xlsx": SCRIPTS_DIR / "2026-12-07_tap04_dieu_hoa_28_do.xlsx",
        "src_preview": WORKSPACE / "tap04_voice_preview.wav",
        "tiktok_url": None,
        "tiktok_caption": "Tập 4: Văn Phòng Khủng Long. Sếp ra quy định mùa đông bật điều hòa 28 độ và pha bóc phốt cực đau từ chị Kế toán 💀☀️ #dilamcogivui #vanphongkhunglong #haicongso #chuyenvanphong #dailymessages",
        "tiktok_comment": "Ở châu Âu không lắp điều hòa thật không các bác? Chứ công ty em mùa đông hết nắng là sếp bắt chịu nóng luôn rồi 😂👇",
        "yt_title": "Sếp khóa điều hòa 28 độ mùa đông và pha bóc phốt cực đau từ Kế toán 💀 #Shorts",
        "yt_desc": "Văn Phòng Khủng Long - Tập 04: Sếp lấy gương Tây văn minh ra giảng đạo lý tiết kiệm điện, cho đến khi chị Hải Kế toán thanh toán hóa đơn tiền điện tháng này.\n\n#Shorts #HaiCongSo #VanPhongKhungLong #ChuyenVanPhong #DiLamCoGiVui",
        "yt_comment": "Không gì qua nổi mắt chị Hải Kế toán giữ két công ty 😂 Công ty các bác mùa này bật điều hòa bao nhiêu độ?",
        "fb_caption": "Mùa đông nhưng trong văn phòng cứ hầm hập như cái lò vì sếp lén chỉnh điều hòa lên 28 độ... Sếp lấy lý do 'Tây văn minh' ra giảng, ai ngờ bị chị Hải Kế toán bóc phốt thẳng mặt do dàn điện mặt trời trên mái hết nắng 😂☀️ Tag ngay phòng kế toán nhà bạn vào đây!\n\n#VanPhongKhungLong #HaiCongSo #ChuyenVanPhong #DiLamCoGiVui #Reels",
        "fb_comment": "Ở châu Âu nhiều nhà không lắp điều hòa thật không mọi người? Hay chỉ là cái cớ để sếp tiết kiệm tiền điện 😂👇",
    },
]


def _render_publish_pack(ep: dict, video_name: str) -> str:
    tk_status = "✅ Đã đăng" if ep["tiktok_url"] else "⬜ Chờ đăng"
    tk_link = ep["tiktok_url"] if ep["tiktok_url"] else "-"
    return f"""# Gói Xuất Bản Đa Nền Tảng — Tập {ep["num"]}: {ep["title"]}

- **Mã thư mục:** `{ep["ep_slug"]}`
- **File video dùng chung:** `{video_name}` (`1080x1920`, `30fps`, `H.264/AAC`, `-12.8 LUFS`, `{ep["duration"]}`)
- **Ảnh bìa:** `cover.png`

---

## 1. TikTok (`@kysuhonghot` — Kỹ sư hóng hớt)
- **Caption + Hashtag:**
```text
{ep["tiktok_caption"]}
```
- **Comment ghim mồi (thả sau 3–5 phút khi đăng):**
```text
{ep["tiktok_comment"]}
```

---

## 2. YouTube Shorts
- **Tiêu đề (tối ưu tìm kiếm & CTR):**
```text
{ep["yt_title"]}
```
- **Mô tả + Hashtag:**
```text
{ep["yt_desc"]}
```
- **Comment ghim mồi:**
```text
{ep["yt_comment"]}
```

---

## 3. Facebook Reels / Page
- **Caption + Hashtag:**
```text
{ep["fb_caption"]}
```
- **Comment ghim mồi:**
```text
{ep["fb_comment"]}
```

---

## 4. Theo dõi trạng thái xuất bản

| Nền tảng | Trạng thái | Ngày đăng | Link bài đăng |
|---|---|---|---|
| TikTok (`@kysuhonghot`) | {tk_status} | - | {tk_link} |
| YouTube Shorts | ⬜ Chờ đăng | - | - |
| Facebook Reels / Page | ⬜ Chờ đăng | - | - |
"""


def migrate_all():
    EPISODES_ROOT.mkdir(parents=True, exist_ok=True)
    for ep in EPISODES:
        paths = get_episode_paths(ep["ep_slug"])
        paths.ensure_dirs()

        if ep["src_mp4"].is_file():
            shutil.copy2(ep["src_mp4"], paths.video_mp4)
        else:
            raise FileNotFoundError(f"Thiếu MP4 nguồn: {ep['src_mp4']}")

        if ep["src_cover"].is_file():
            shutil.copy2(ep["src_cover"], paths.cover_png)
        else:
            raise FileNotFoundError(f"Thiếu Cover nguồn: {ep['src_cover']}")

        if ep["src_md"] and ep["src_md"].is_file():
            shutil.copy2(ep["src_md"], paths.script_md)

        if ep["src_xlsx"] and ep["src_xlsx"].is_file():
            shutil.copy2(ep["src_xlsx"], paths.script_xlsx)

        if ep["src_preview"] and ep["src_preview"].is_file():
            shutil.copy2(ep["src_preview"], paths.preview_wav)

        if ep["src_render"].is_file():
            shutil.copy2(ep["src_render"], paths.render_script_copy)

        if ep["src_voices"].is_dir():
            shutil.copytree(ep["src_voices"], paths.voices_dir, dirs_exist_ok=True)

        if ep["src_frames"].is_dir():
            shutil.copytree(ep["src_frames"], paths.frames_dir, dirs_exist_ok=True)

        paths.publish_pack_md.write_text(
            _render_publish_pack(ep, paths.video_mp4.name),
            encoding="utf-8",
        )
        size_mb = paths.video_mp4.stat().st_size / (1024 * 1024)
        print(f"✅ Đã gom Tập {ep['num']} -> {paths.root} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    migrate_all()
