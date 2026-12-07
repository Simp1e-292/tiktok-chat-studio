# 🔄 HANDOFF BÀN GIAO CA — SERIES "VĂN PHÒNG KHỦNG LONG" (`@kysuhonghot`) & PIPELINE ĐA NỀN TẢNG

> **Thời điểm cập nhật:** 07/12/2026 16:55 (GMT+7)  
> **Workspace code (Git repo):** `d:\LISP CAD\TEST\MAKE DEFFIRENT\thuong mai dien tu`  
> **Repo GitHub:** `https://github.com/Simp1e-292/tiktok-chat-studio.git` (nhánh `main`)  
> **Thư mục sản phẩm từng tập (ngoài Git):** `D:\LISP CAD\TEST\MAKE DEFFIRENT\chuyen gia con ten\08_du_an_tap\tap_XX_<slug>\`  
> **Kho kịch bản & tư liệu content (ngoài Git):** `D:\LISP CAD\TEST\MAKE DEFFIRENT\chuyen gia con ten\` (`07_kich_ban\`, `03_giong_van_nhan_vat\`)  
> **Lưu ý Google Drive (`D:`):** Nếu `git` báo warning `ignoring broken ref refs/desktop.ini`, đó là file `desktop.ini` do Google Drive tạo trong `.git/`.  
> **Lưu ý bảo mật:** File `.env` chứa Gemini API Keys nằm trong `.gitignore` (chỉ lưu local, không đẩy lên GitHub).

---

## 1. TỔNG QUAN KIẾN TRÚC & ĐỊNH HƯỚNG KÊNH

### 1.1. Định vị nội dung & Giao diện (`Phương án 1`)
- **Kênh:** **Văn Phòng Khủng Long** (`@kysuhonghot` — *Kỹ sư hóng hớt*), định hướng **100% hài công sở đại chúng** (không gài bán hàng/xưởng).
- **Dàn nhân vật lõi (`6/6`):** `Sếp`, `Tùng TTS` (Rich Kid đi làm vì đam mê), `Hải Kế toán`, `Trang CSKH`, `Kim HR`, `Lan Chính thức` trong [cast_khung_long.json](file:///d:/LISP%20CAD/TEST/MAKE%20DEFFIRENT/thuong%20mai%20dien%20tu/cast_khung_long.json).
- **Sân khấu chat (`Phương án 1`):** [render_tap03_stage.html](file:///d:/LISP%20CAD/TEST/MAKE%20DEFFIRENT/thuong%20mai%20dien%20tu/render_tap03_stage.html) — nền đen 9:16 + khung chat nền `assets/bg_chat_khung_long.jpg` ở giữa, chữ bong bóng **`48px`**, tên nhóm `Văn Phòng Khủng Long` **`50px` bold**, tên nhân vật `#2b3442` **`35px`**, avatar **`74px`** (`margin-top: 46px`), lề phải an toàn TikTok **`~199px`**, **Zero End Card CTA** (cắt rụp ngay sau punchline/SFX cuối).

### 1.2. Hệ thống giọng đọc chuẩn (`CONBO_CHUAN_V2`)
- **Cấu hình:** [CONBO_CHUAN_V2.json](file:///d:/LISP%20CAD/TEST/MAKE%20DEFFIRENT/thuong%20mai%20dien%20tu/assets/voice_presets/CONBO_CHUAN_V2.json)
  - Stage 1 (TTS): `gemini_3_8_flash_tts` (`vi-vn-advisor-2`) qua [gemini_key_pool.py](file:///d:/LISP%20CAD/TEST/MAKE%20DEFFIRENT/thuong%20mai%20dien%20tu/gemini_key_pool.py).
  - Stage 2 (VC): [conbo_vc_engine.py](file:///d:/LISP%20CAD/TEST/MAKE%20DEFFIRENT/thuong%20mai%20dien%20tu/conbo_vc_engine.py) — Seed-VC `f0_44k` (CUDA FP32), ref **`assets/voice_refs_carbon/ref_ASK.wav`** (`158.5 Hz`), `diffusion_steps: 60`, `inference_cfg_rate: 0.45`, kèm **F0 floor clamp `>= 102.0 Hz`** chống rè/lè nhè và smart semitone shift (`<126Hz: +1.2st`, `126–145Hz: 0.0st`, `145–175Hz: -0.8st`, `>=175Hz: -1.8st`).
  - Stage 3 (Mix & Master): [conbo_v2_pipeline.py](file:///d:/LISP%20CAD/TEST/MAKE%20DEFFIRENT/thuong%20mai%20dien%20tu/conbo_v2_pipeline.py) — EQ `gentle=True` (`HPF 115Hz`, `LPF 8500Hz`, cắt `170Hz`/`340Hz`, sáng `2200Hz`), pre-level voice trước khi master tổng **`-12.8 LUFS`** (hỗ trợ cả bong bóng im lặng `tts=""` như cảnh `#17` Tập 04).
- **Quy tắc cấm trong Gemini TTS `style`:** TUYỆT ĐỐI KHÔNG dùng `"laughter"`, `"clearing throat"`, `"dry"`, `"pompous"` (dễ gây rè/slur hoặc chèn tiếng cười giả 4–5 giây).

### 1.3. Kiến trúc "Mỗi Tập 1 Thư Mục Dự Án" Đa Nền Tảng (TikTok · YouTube Shorts · Facebook Reels)
- **Thay đổi quan trọng:** Đã **bỏ xuất dự án CapCut Desktop mặc định** (`export_to_capcut.py` chỉ giữ lại cho nhu cầu thủ công). Video MP4 render trực tiếp đã đạt chuẩn âm lượng `-12.8 LUFS` và `1080×1920`, đăng thẳng lên TikTok Studio, YouTube Shorts và Facebook Reels.
- **Module quản lý dùng chung:** [episode_project.py](file:///d:/LISP%20CAD/TEST/MAKE%20DEFFIRENT/thuong%20mai%20dien%20tu/episode_project.py) (`get_episode_paths`, `run_episode_pipeline`), tự động ghi mọi đầu ra vào:
  `D:\LISP CAD\TEST\MAKE DEFFIRENT\chuyen gia con ten\08_du_an_tap\tap_XX_<slug>\`
  - Tầng ngoài: `video_tap_XX_<slug>.mp4`, `cover.png`, `publish_pack.md`, `kich_ban.md`, `kich_ban.xlsx`, `voice_preview.wav`.
  - Thư mục `_build\`: `voices\`, `frames\`, `render_script.py`.
- **Skill quy trình đã cập nhật:** [.agents/skills/khung-long-video-pipeline/SKILL.md](file:///d:/LISP%20CAD/TEST/MAKE%20DEFFIRENT/thuong%20mai%20dien%20tu/.agents/skills/khung-long-video-pipeline/SKILL.md).

---

## 2. RÀNG BUỘC MÔI TRƯỜNG PYTHON & SHELL (BẮT BUỘC NHỚ)

1. **Tách biệt 2 Python environment:**
   - **`.venv\Scripts\python.exe`** (kèm `$env:PYTHONUTF8 = "1"`): Dùng để chạy render voice (`--voice-only`), render MP4 (`episode_project.py` / `render_tapXX_pro.py`), và kiểm tra `ffprobe` / `ebur128` (chứa PyTorch CUDA, Seed-VC, librosa, soundfile).
   - **System `python`**: Dùng để chạy script `openpyxl` tạo Excel 3 cột và script migration file thuần stdlib (`pyJianYingDraft` và `openpyxl` nằm ở system `python`, không có trong `.venv`).
   - Lưu ý: `episode_project.py` dùng **lazy import** `conbo_v2_pipeline` nên cả hai môi trường đều import được `get_episode_paths` không lỗi.
2. **`ffmpeg` / `ffprobe`:** Không nằm trên PATH mặc định của PowerShell; luôn nạp qua `conbo_vc_engine.setup_ffmpeg()` bên trong Python (tìm bản `ffmpeg.exe` trong thư mục CapCut trên máy).
3. **PowerShell 5.1:** Không dùng `&&` hay multiline `python -c '...'`; dùng `;` hoặc ghi script tạm ra file rồi chạy.

---

## 3. TRẠNG THÁI TẬP 01 – TẬP 04 & SỐ LIỆU KÊNH TIKTOK (`@kysuhonghot`)

### 3.1. Trạng thái sản phẩm đã đóng gói trong `08_du_an_tap\`

| Tập | Chủ đề | Thời lượng / Size | TikTok (`@kysuhonghot`) | YouTube / Facebook |
|---|---|---|---|---|
| **Tập 01** (`tap_01_chao_mung_tung_tts`) | Chào mừng Tùng TTS & quà quê hàng hiệu | `54.28s` / `60.95 MB` | ✅ [Đã đăng](https://www.tiktok.com/@kysuhonghot/video/7714930820598861076) (`1,193` views, `21` likes, `1` follow — 07/12) | ⬜ Chờ đăng (`publish_pack.md` sẵn) |
| **Tập 02** (`tap_02_di_an_lau_nha_tung`) | Đi ăn lẩu nhà Tùng & quán hát của cậu | `42.63s` / `52.25 MB` | ✅ [Đã đăng](https://www.tiktok.com/@kysuhonghot/video/7715754714125667604) (`19K` views, `283` likes, `8` saves, `28.8%` full — 07/12) | ⬜ Chờ đăng (`publish_pack.md` sẵn) |
| **Tập 03** (`tap_03_cham_cong_di_muon`) | Đi muộn 5 phút phạt 50K & Mẹc "taxi Đức" | `63.70s` / `92.00 MB` | ✅ [Đã đăng](https://www.tiktok.com/@kysuhonghot/video/7716026469721427220) (`6,696` views, Avg `26.57s`, `26.7%` full — sau 21h) | ⬜ Chờ đăng (`publish_pack.md` sẵn) |
| **Tập 04** (`tap_04_dieu_hoa_28_do`) | Sếp khóa điều hòa 28 độ & bóc phốt điện mặt trời | `64.73s` / `88.49 MB` | ⬜ **Đã render xong + nghiệm thu OK, chờ đăng** | ⬜ Chờ đăng (`publish_pack.md` sẵn) |

*(Kênh `@kysuhonghot` tính tới 07/12/2026: `7` Followers, `413` Total Likes; `75–79%` người xem là dân văn phòng thật `25–44` tuổi tại Việt Nam.)*

### 3.2. Kịch bản dự kiến giữ lại cho tuần sau
- File `D:\LISP CAD\TEST\MAKE DEFFIRENT\chuyen gia con ten\07_kich_ban\2026-12-07_tap04_di_gap_doi_tac_vip.xlsx` (tuyến Sếp dắt Tùng TTS đi gặp đối tác VIP với xe Mẹc Đức) đã được giữ lại để triển khai ở tuần tiếp theo (Tập 06/07), không tua thẳng trước mạch sự kiện trong tuần.

---

## 4. VIỆC CẦN LÀM TIẾP Ở CA SAU (NEXT STEPS)

1. **Đăng Tập 04 (`tap_04_dieu_hoa_28_do`) đa nền tảng:**
   - Lấy `video_tap_04_dieu_hoa_28_do.mp4`, `cover.png`, và copy Caption / Comment ghim mồi từ `publish_pack.md` để đăng lên **TikTok**, **YouTube Shorts**, và **Facebook Reels** (cũng có thể đăng chéo lại Tập 01–03 lên YouTube & Facebook từ `08_du_an_tap\`).
2. **Mở rộng Tập 05+ theo đúng quy trình 4 bước chuẩn:**
   - Bước 1: Xuất Excel 3 cột (`Cảnh` | `Nhân vật` | `Thoại trên màn hình`) vào `08_du_an_tap\tap_05_<slug>\kich_ban.xlsx` để người dùng chỉnh.
   - Bước 2: Phản biện cắt gọt các câu `>6s` (tránh tụt retention giữa video), chốt `kich_ban.md` & `publish_pack.md` 3 nền tảng.
   - Bước 3: Chạy `.venv\Scripts\python.exe -u render_tap05_pro.py --voice-only` ra `voice_preview.wav` cho người dùng nghe duyệt.
   - Bước 4: Chạy `.venv\Scripts\python.exe -u render_tap05_pro.py` render thẳng MP4 + `cover.png` từ voice cache, kiểm tra `ffprobe`/`ebur128` + soi mắt `read_file`.
