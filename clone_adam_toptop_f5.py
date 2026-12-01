import os
import shutil
import time
from pathlib import Path
import torch
import torchaudio
import numpy as np
import librosa
import soundfile as sf
from scipy.signal import butter, sosfiltfilt
from huggingface_hub import hf_hub_download

# Tự động nạp ffmpeg (CapCut Apps) vào PATH trên Windows cho pydub/f5-tts nếu chưa có sẵn
if not shutil.which("ffmpeg"):
    _cc_apps = Path(os.path.expandvars(r"%LOCALAPPDATA%\CapCut\Apps"))
    if _cc_apps.is_dir():
        for _exe in sorted(_cc_apps.rglob("ffmpeg.exe"), reverse=True):
            os.environ["PATH"] = str(_exe.parent) + os.pathsep + os.environ.get("PATH", "")
            break

# Soundfile-backed shim for torchaudio.load (torchaudio 2.11 defaults to torchcodec)
def _sf_load(filepath, *args, **kwargs):
    data, sr = sf.read(str(filepath), dtype="float32", always_2d=True)
    return torch.from_numpy(data.T.copy()), sr

torchaudio.load = _sf_load

REF_AUDIO = "adam_top_top_ref_hq.wav"
REF_TEXT = (
    "hello các con vợ, hôm nay adam lại lên đồ ngon cho cả nhà đây. "
    "coi hết clip rồi hãy lướt nha."
)

# Chia kịch bản thành các đoạn ngắn đồng đều (~15-28 từ) để giữ đúng nhịp tấu hề & ngữ điệu Adam Tốp Tốp
SEGMENTS = [
    (
        "tự làm xác thực thanh toán webhook miễn phí hoàn toàn. "
        "điều kiện: một, bạn có iphone chạy ai ô ét hai mươi bảy.",
        0.16,
    ),
    (
        "hai là cài áp bất kỳ ngân hàng nào. "
        "ba là có cài đặt áp sót cắt, miễn phí hết.",
        0.22,
    ),
    (
        "làm theo hướng dẫn là có pốt webhook tự động miễn phí, "
        "không phải đăng ký hay xác thực gì.",
        0.20,
    ),
    (
        "còn cái hook code như nào để xé nội dung chuyển khoản, "
        "anh em hỏi ây ai cho nhanh nhé, ha ha ha!",
        0.22,
    ),
    (
        "thích bảo mật hơn thì anh em có thể gán thêm ki vào hét đơ. "
        "hoặc thêm bất kỳ trường dữ liệu xác thực nào anh em thích.",
        0.22,
    ),
    (
        "phương thức làm việc: khi có tiền vào hoặc tiền ra, "
        "áp ngân hàng sẽ có thông báo.",
        0.14,
    ),
    (
        "sót cắt sẽ bắt cái thông báo đó gửi lên webhook cho anh em.",
        0.20,
    ),
    (
        "sau đấy thì anh em muốn dùng dữ liệu đó xác nhận đơn hàng, "
        "ghi sổ thu chi, quá nhiều ứng dụng khác tha hồ vai. "
        "chúc anh em thành công!",
        0.15,
    ),
]

OUTPUT_PATH = "output_adam_toptop.wav"


def master_audio(wav: np.ndarray, sr: int, target_rms: float = 0.18) -> np.ndarray:
    """Broadcast mastering nhẹ để khớp độ dày, sáng và lực giọng của mẫu Adam Tốp Tốp."""
    wav = np.asarray(wav, dtype=np.float32).squeeze()
    # 1. High-pass filter 75Hz loại ù nền
    sos_hp = butter(2, 75.0 / (0.5 * sr), btype="highpass", output="sos")
    wav = sosfiltfilt(sos_hp, wav).astype(np.float32)

    # 2. Nhấn nhẹ dải presence (~2.8kHz - 5kHz) cho giọng rõ và sáng hơn giống clip gốc
    sos_pres = butter(2, [2400.0 / (0.5 * sr), 5500.0 / (0.5 * sr)], btype="bandpass", output="sos")
    wav = wav + 0.12 * sosfiltfilt(sos_pres, wav).astype(np.float32)

    # 3. Soft compression + target RMS matching (~0.18 giống adam_top_top_sample.mp3)
    rms = float(np.sqrt(np.mean(wav ** 2)) + 1e-8)
    wav = wav * (target_rms / rms)
    # Soft tanh limiter mượt, tránh rè/clip
    wav = np.tanh(wav * 1.05) / np.tanh(1.05)
    peak = float(np.max(np.abs(wav)) + 1e-8)
    if peak > 0.94:
        wav = wav * (0.94 / peak)
    return wav.astype(np.float32)


def main():
    t_start = time.time()
    print("Đang tải/nạp model F5-TTS-Vietnamese-6000h...")
    ckpt_path = hf_hub_download("hynt/F5-TTS-Vietnamese-ViVoice", "model_last_6000h.pt")
    vocab_path = hf_hub_download("hynt/F5-TTS-Vietnamese-ViVoice", "config_6000h.json")

    from f5_tts.api import F5TTS
    device = "cuda" if torch.cuda.is_available() else "cpu"
    f5 = F5TTS(
        model="F5TTS_Base",
        ckpt_file=ckpt_path,
        vocab_file=vocab_path,
        device=device,
    )

    chunks = []
    sr = 24000
    for idx, (text, pause_sec) in enumerate(SEGMENTS, start=1):
        t0 = time.time()
        print(f"[{idx}/{len(SEGMENTS)}] Đang đọc: {text}")
        wav, sr, _ = f5.infer(
            ref_file=REF_AUDIO,
            ref_text=REF_TEXT,
            gen_text=text,
            nfe_step=32,
            cfg_strength=2.1,
            target_rms=0.18,
            speed=1.05,
            seed=42 + idx,
        )
        wav = np.asarray(wav, dtype=np.float32).squeeze()
        # Trim khoảng lặng thừa hai đầu để nhịp TikTok dứt khoát
        wav, _ = librosa.effects.trim(wav, top_db=35)
        # Fade in/out cực ngắn 5ms tránh click
        fade = min(int(sr * 0.005), len(wav) // 4)
        if fade > 0:
            wav[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
            wav[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        chunks.append(wav)
        if pause_sec > 0:
            chunks.append(np.zeros(int(sr * pause_sec), dtype=np.float32))
        print(f"   -> Xong đoạn {idx} ({len(wav)/sr:.2f}s) trong {time.time()-t0:.1f}s")

    full_audio = np.concatenate(chunks)
    full_audio = master_audio(full_audio, sr=sr, target_rms=0.18)

    sf.write(OUTPUT_PATH, full_audio, sr)
    dur = len(full_audio) / sr
    print(f"\nHOÀN TẤT! Đã lưu: {os.path.abspath(OUTPUT_PATH)} ({dur:.2f}s, {sr}Hz) — tổng {time.time()-t_start:.1f}s")


if __name__ == "__main__":
    main()
