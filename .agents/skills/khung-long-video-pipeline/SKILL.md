---
name: khung-long-video-pipeline
description: Quy trình chuẩn từ lúc lên kịch bản nháp Excel 3 cột, duyệt thoại, xuất audio nghe thử đến khi render video MP4 và đóng gói thư mục dự án đa nền tảng (TikTok, YouTube Shorts, Facebook Reels) cho kênh Văn Phòng Khủng Long (@kysuhonghot). Kích hoạt khi người dùng chốt kịch bản, yêu cầu render video, hoặc làm tập mới.
---

# Văn Phòng Khủng Long — Quy Trình Sản Xuất Video Đa Nền Tảng (TikTok · YouTube Shorts · Facebook Reels)

## 1. Tài Nguyên & Kiến Trúc Thư Mục Chuẩn
- **Thư mục dự án từng tập (bắt buộc):**
  `D:\LISP CAD\TEST\MAKE DEFFIRENT\chuyen gia con ten\08_du_an_tap\tap_XX_<slug>\`
  - Tầng ngoài cùng (sẵn sàng đăng ngay): `video_tap_XX_<slug>.mp4`, `cover.png`, `publish_pack.md` (3 nền tảng), `kich_ban.md`, `kich_ban.xlsx`, `voice_preview.wav`.
  - `_build/`: `voices/`, `frames/`, `render_script.py`.
- **Module quản lý dự án & pipeline tập mới:** `episode_project.py` (`get_episode_paths`, `run_episode_pipeline`).
- **Dàn nhân vật & Avatar (`6/6`):** `cast_khung_long.json` (tại workspace `d:\LISP CAD\TEST\MAKE DEFFIRENT\thuong mai dien tu`) và `D:\LISP CAD\TEST\MAKE DEFFIRENT\chuyen gia con ten\03_giong_van_nhan_vat\bang_nhan_vat.md`.
- **Sân khấu khung chat Messenger chuẩn (Phương án 1):** `render_tap03_stage.html` — nền đen sạch 9:16 + khung chat nền `assets/bg_chat_khung_long.jpg` ở giữa, tiêu đề nhóm `50px` bold, tên nhân vật 1 màu `#2b3442` cỡ `35px`, chữ bong bóng `48px`, avatar `74px` (`margin-top: 46px`), lề phải an toàn TikTok `~199px`, Zero End Card CTA (cắt rụp ngay sau punchline/SFX cuối).
- **Pipeline giọng đọc chuẩn (`CONBO_CHUAN_V2`):** `conbo_v2_pipeline.py` — đọc `assets/voice_presets/CONBO_CHUAN_V2.json` (`ref_ASK.wav` `158.5 Hz`, `diffusion_steps: 60`, `cfg: 0.45`), gọi `gemini_key_pool.py` `vi-vn-advisor-2` → `conbo_vc_engine.py` Seed-VC `f0_44k` + F0 floor `>= 102 Hz` → EQ `gentle=True` → master `-12.8 LUFS`.
  - **Cấm tuyệt đối trong trường `style` của Gemini TTS:** `"laughter"`, `"clearing throat"`, `"dry"`, `"pompous"` (gây rè/lè nhè hoặc chèn tiếng cười giả kéo dài 4–5 giây). Luôn dùng cue trong trẻo, rõ chữ như `"clear, crisp, lively..."`.
- **Trình chụp khung hình:** `render_ho_ca_koi_frames.js` (Puppeteer).
- **Môi trường Python (BẮT BUỘC phân tách):**
  - Render voice / render MP4 / kiểm tra `ffprobe` & `ebur128`: dùng **`.venv\Scripts\python.exe`** với `$env:PYTHONUTF8 = "1"` (chứa PyTorch CUDA, Seed-VC, librosa). `ffmpeg`/`ffprobe` nạp qua `conbo_vc_engine.setup_ffmpeg()`.
  - Xuất Excel (`openpyxl`): dùng **system `python`** (`py` / `python`).
  - **Không xuất CapCut Desktop** theo mặc định (`export_to_capcut.py` chỉ chạy khi người dùng yêu cầu riêng).

---

## 2. Quy Trình 4 Bước Bắt Buộc Cho Mỗi Tập Mới (`Tap XX`)

### Bước 1 — Lên kịch bản nháp (Excel 3 cột gọn nhẹ cho người dùng sửa)
1. Gọi `episode_project.get_episode_paths("tap_XX_<slug>").ensure_dirs()` để tạo sẵn thư mục dự án tập.
2. Xuất `kich_ban.xlsx` bằng **system `python`** + `openpyxl` chỉ gồm **3 cột hiển thị** ở sheet kịch bản:
   - `Cảnh` | `Nhân vật` | `Thoại trên màn hình (Bong bóng chat)`
   - (Không đưa cột kỹ thuật TTS/English `style`/SFX vào file Excel của người dùng) + 1 sheet `Metadata_3_Nen_Tang` gợi ý sơ bộ.
3. Lưu bản sao lưu `07_kich_ban\YYYY-MM-DD_tapXX_<slug>.xlsx` nếu cần đối chiếu kho kịch bản.

### Bước 2 — Phản biện, gọt chữ & chốt kịch bản + gói đăng 3 nền tảng
1. Khi người dùng gửi lại file Excel đã sửa → đọc lại toàn bộ, rà soát thẳng thắn lỗi chính tả/nhịp đọc, đề xuất chỗ cần gọt để tránh đoạn độc thoại `>6s` gây tụt retention.
2. Sau khi thống nhất → cập nhật `kich_ban.xlsx`, `kich_ban.md` (đầy đủ lời đọc TTS Việt hóa số/từ ngoại + `<short pause>` + `style` sạch) và tạo `publish_pack.md` chuẩn **3 nền tảng** (**TikTok** · **YouTube Shorts** · **Facebook Reels** + bảng checklist trạng thái) ngay trong thư mục tập.

### Bước 3 — Xuất voice nghe thử (`--voice-only`)
1. Tạo `render_tapXX_pro.py` (tại workspace hoặc `_build/render_script.py`) nạp `cast_khung_long.json` và gọi:
   ```python
   run_episode_pipeline(
       ep_slug="tap_XX_<slug>",
       title="...",
       items=ITEMS,
       cover_frame="ev_XX.png",
       voice_only=args.voice_only,
       source_script_path=__file__,
   )
   ```
2. Chạy chế độ nghe thử bằng `.venv\Scripts\python.exe`:
   ```powershell
   $env:PYTHONUTF8 = "1"; .\.venv\Scripts\python.exe -u render_tapXX_pro.py --voice-only
   ```
3. Kiểm tra log `F0 >= 102 Hz` mọi câu, xác nhận không có câu bị phình thời lượng bất thường, gửi `voice_preview.wav` trong thư mục tập cho người dùng nghe duyệt. (Nếu cần sửa câu nào, chỉ sửa câu đó và chạy lại `--voice-only` — các câu còn lại hit cache `_build/voices/` 100%).

### Bước 4 — Render MP4 + Cover & Nghiệm thu bắt buộc
1. Khi người dùng duyệt voice → chạy lại không có `--voice-only` để tái sử dụng 100% voice cache:
   ```powershell
   $env:PYTHONUTF8 = "1"; .\.venv\Scripts\python.exe -u render_tapXX_pro.py
   ```
   Lệnh tự động tạo `video_tap_XX_<slug>.mp4`, `cover.png`, `_build/frames/`, và lưu bản sao `render_script.py` vào `_build/`.
2. **Nghiệm thu bắt buộc:**
   - Chạy `ffprobe` + `ffmpeg ebur128` xác nhận: `1080×1920`, `h264/yuv420p`, `30 fps`, audio `aac`, Integrated Loudness quanh **`-12.8 LUFS`**, True Peak `< 0 dBFS`.
   - Mở soi trực tiếp `cover.png` và `2–3` khung hình trong `_build/frames/` bằng `read_file` (kiểm tra rõ chữ, avatar thẳng mép trên bong bóng, không tràn safe zone phải `~199px`).
3. Bàn giao cho người dùng: link `file:///` tới thư mục tập, `video_tap_XX_<slug>.mp4`, `cover.png`, và `publish_pack.md`.
