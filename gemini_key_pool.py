#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module xoay tua Gemini API Keys dùng chung cho toàn bộ Backend Python:
- Đọc danh sách key từ `.env` (`GEMINI_API_KEYS` / `GEMINI_API_KEY`) và biến môi trường.
- Xoay vòng Round-Robin thread-safe qua tất cả các key khả dụng.
- Smart Cooldown theo từng cặp `(key, model)`:
  + 429 / 503 / 500 / Timeout -> cooldown riêng cặp `(key, model)` (mặc định 60s,
    hoặc theo header `Retry-After`, hoặc 600s nếu hết hạn mức RPD trong ngày).
  + 401 / 403 -> vô hiệu hóa key trong phiên (`disabled=True`).
- Tự động fallback model (ví dụ `gemini-3.8-flash-tts` -> `gemini-3.8-flash-lite-tts`).
- Tuyệt đối che mã key trong log, status và thông báo lỗi (`...wavQoQ`).
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import requests

INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODELS_LIST_URL = "https://generativelanguage.googleapis.com/v1beta/models"
API_REVISION = "2026-05-20"

DEFAULT_TTS_MODELS: Tuple[str, ...] = (
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
)
DEFAULT_TEXT_MODELS: Tuple[str, ...] = (
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
)

_KEY_SPLIT_RE = re.compile(r"[,;\s]+")
_RAW_KEY_PATTERN = re.compile(r"(?:AQ\.[A-Za-z0-9_-]{12,}|AIza[A-Za-z0-9_-]{12,})")


def mask_key(key: str) -> str:
    """Che API key, chỉ giữ lại 6 ký tự cuối dạng `...wavQoQ`."""
    cleaned = (key or "").strip()
    if not cleaned:
        return "<empty>"
    if len(cleaned) <= 6:
        return "..." + cleaned
    return "..." + cleaned[-6:]


def _parse_env_file(env_path: Path) -> Dict[str, str]:
    """Đọc file .env tối giản không cần python-dotenv."""
    parsed: Dict[str, str] = {}
    if not env_path.is_file():
        return parsed
    for raw_line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip()
        if len(v) >= 2 and ((v[0] == v[-1] == '"') or (v[0] == v[-1] == "'")):
            v = v[1:-1]
        if k:
            parsed[k] = v
    return parsed


def _split_keys(raw_value: Optional[str]) -> List[str]:
    if not raw_value:
        return []
    out: List[str] = []
    for part in _KEY_SPLIT_RE.split(raw_value.strip()):
        token = part.strip().strip('"').strip("'")
        if token:
            out.append(token)
    return out


def load_gemini_keys(env_path: Optional[Path] = None) -> List[str]:
    """
    Hợp nhất danh sách Gemini API Keys từ file `.env` và biến môi trường hệ thống.
    Tự khử trùng lặp và giữ nguyên thứ tự ưu tiên.
    """
    target_env = env_path if env_path is not None else (Path(__file__).resolve().parent / ".env")
    env_map = _parse_env_file(target_env)

    candidates: List[str] = []
    for source in (
        env_map.get("GEMINI_API_KEYS"),
        os.environ.get("GEMINI_API_KEYS"),
        env_map.get("GEMINI_API_KEY"),
        os.environ.get("GEMINI_API_KEY"),
    ):
        candidates.extend(_split_keys(source))

    deduped: List[str] = []
    seen = set()
    for k in candidates:
        if k not in seen:
            seen.add(k)
            deduped.append(k)
    return deduped


class GeminiPoolExhaustedError(RuntimeError):
    """Ném ra khi toàn bộ các cặp (Key, Model) đều đang cooldown hoặc bị vô hiệu hóa."""


@dataclass
class _KeyState:
    key: str
    index: int
    label: str
    disabled: bool = False
    cooldowns: Dict[str, float] = field(default_factory=dict)
    ok_count: int = 0
    err_count: int = 0
    last_error: str = ""


class GeminiKeyPool:
    """Bộ điều phối xoay tua Gemini API Keys theo cơ chế Round-Robin + Cooldown + Fallback Model."""

    def __init__(
        self,
        keys: Optional[List[str]] = None,
        env_path: Optional[Path] = None,
        default_cooldown_s: float = 60.0,
        daily_cooldown_s: float = 600.0,
        max_short_wait_s: float = 65.0,
    ) -> None:
        self._lock = threading.Lock()
        self._env_path = env_path
        self.default_cooldown_s = float(default_cooldown_s)
        self.daily_cooldown_s = float(daily_cooldown_s)
        self.max_short_wait_s = float(max_short_wait_s)
        self._rr_cursor = 0
        self._states: List[_KeyState] = []

        initial_keys = list(keys) if keys is not None else load_gemini_keys(env_path)
        self._set_keys_locked(initial_keys)

    def _set_keys_locked(self, keys: List[str]) -> None:
        cleaned: List[str] = []
        seen = set()
        for raw in keys:
            k = (raw or "").strip()
            if k and k not in seen:
                seen.add(k)
                cleaned.append(k)
        self._states = [
            _KeyState(key=k, index=i + 1, label=mask_key(k))
            for i, k in enumerate(cleaned)
        ]
        if self._states:
            self._rr_cursor %= len(self._states)
        else:
            self._rr_cursor = 0

    def reload_keys(self, env_path: Optional[Path] = None) -> int:
        """Nạp lại danh sách key từ `.env` và biến môi trường, trả về số key hợp lệ."""
        target = env_path if env_path is not None else self._env_path
        new_keys = load_gemini_keys(target)
        with self._lock:
            old_by_key = {st.key: st for st in self._states}
            self._set_keys_locked(new_keys)
            for st in self._states:
                prev = old_by_key.get(st.key)
                if prev is not None:
                    st.disabled = prev.disabled
                    st.cooldowns = dict(prev.cooldowns)
                    st.ok_count = prev.ok_count
                    st.err_count = prev.err_count
                    st.last_error = prev.last_error
            return len(self._states)

    def _sanitize(self, text: str) -> str:
        """Đảm bảo không bao giờ để lọt raw API key trong thông báo lỗi hay log."""
        if not text:
            return ""
        out = text
        with self._lock:
            keys = [st.key for st in self._states]
        for k in keys:
            if k in out:
                out = out.replace(k, mask_key(k))
        out = _RAW_KEY_PATTERN.sub(lambda m: mask_key(m.group(0)), out)
        return out

    def _select_key_for_model(self, model: str, now: float) -> Optional[_KeyState]:
        with self._lock:
            n = len(self._states)
            if n == 0:
                return None
            for offset in range(n):
                idx = (self._rr_cursor + offset) % n
                st = self._states[idx]
                if st.disabled:
                    continue
                if st.cooldowns.get(model, 0.0) > now:
                    continue
                self._rr_cursor = (idx + 1) % n
                return st
            return None

    def _parse_cooldown_seconds(self, resp: Optional[requests.Response]) -> float:
        if resp is None:
            return self.default_cooldown_s

        retry_after = resp.headers.get("Retry-After")
        if retry_after:
            try:
                parsed = float(retry_after.strip())
                if parsed > 0:
                    return max(1.0, parsed)
            except ValueError:
                pass

        body_lower = (resp.text or "").lower()
        is_per_minute = any(tok in body_lower for tok in ("per minute", "per_minute", "rpm"))
        is_daily = any(tok in body_lower for tok in ("perday", "per_day", "per day", "daily", "rpd", "requests_per_day"))
        if is_daily and not is_per_minute:
            return self.daily_cooldown_s
        return self.default_cooldown_s

    def _min_short_wait(self, models: Tuple[str, ...], now: float) -> Optional[float]:
        with self._lock:
            waits: List[float] = []
            for st in self._states:
                if st.disabled:
                    continue
                for m in models:
                    until = st.cooldowns.get(m, 0.0)
                    rem = until - now
                    if 0.0 < rem <= self.max_short_wait_s:
                        waits.append(rem)
            return min(waits) if waits else None

    def get_pool_status(self) -> List[Dict]:
        """Trả về bảng trạng thái hiện tại của toàn bộ key (đã che mã an toàn)."""
        now = time.time()
        with self._lock:
            rows: List[Dict] = []
            for st in self._states:
                active_cd = {
                    m: round(until - now, 1)
                    for m, until in st.cooldowns.items()
                    if until > now
                }
                rows.append(
                    {
                        "index": st.index,
                        "key_label": st.label,
                        "disabled": st.disabled,
                        "cooldowns": active_cd,
                        "ok_count": st.ok_count,
                        "err_count": st.err_count,
                        "last_error": st.last_error,
                    }
                )
            return rows

    def _format_exhausted_message(self, models: Tuple[str, ...]) -> str:
        status_rows = self.get_pool_status()
        summary = ", ".join(
            f"#{r['index']}({r['key_label']}:"
            f"{'DISABLED' if r['disabled'] else ('CD=' + str(r['cooldowns']) if r['cooldowns'] else 'READY')})"
            for r in status_rows
        )
        return (
            f"Tất cả Gemini API Keys đều tạm hết hạn mức hoặc bị vô hiệu hóa cho models={list(models)}. "
            f"Trạng thái pool: [{summary}]"
        )

    def _execute_interaction(
        self,
        payload_builder: Callable[[str], Dict],
        models: Tuple[str, ...],
        timeout: int = 45,
        response_validator: Optional[Callable[[Dict], None]] = None,
    ) -> Tuple[Dict, Dict]:
        with self._lock:
            has_keys = bool(self._states)
        if not has_keys:
            raise GeminiPoolExhaustedError(
                "Không tìm thấy Gemini API Key nào (kiểm tra GEMINI_API_KEYS hoặc GEMINI_API_KEY trong .env)."
            )

        t0 = time.time()
        attempts = 0
        waited_once = False

        while True:
            for model in models:
                while True:
                    st = self._select_key_for_model(model, time.time())
                    if st is None:
                        break

                    attempts += 1
                    payload = payload_builder(model)
                    headers = {
                        "Content-Type": "application/json",
                        "x-goog-api-key": st.key,
                        "Api-Revision": API_REVISION,
                    }

                    try:
                        resp = requests.post(
                            INTERACTIONS_URL,
                            headers=headers,
                            json=payload,
                            timeout=timeout,
                        )
                    except requests.RequestException as exc:
                        cd = self.default_cooldown_s
                        err_msg = self._sanitize(f"Network/Timeout: {type(exc).__name__}: {exc}")
                        with self._lock:
                            st.cooldowns[model] = time.time() + cd
                            st.err_count += 1
                            st.last_error = err_msg[:200]
                        continue

                    if resp.status_code == 200:
                        try:
                            data = resp.json()
                            if response_validator is not None:
                                response_validator(data)
                        except ValueError as exc:
                            err_msg = self._sanitize(f"Invalid response payload: {exc}")
                            with self._lock:
                                st.cooldowns[model] = time.time() + self.default_cooldown_s
                                st.err_count += 1
                                st.last_error = err_msg[:200]
                            continue

                        with self._lock:
                            st.ok_count += 1
                            st.last_error = ""
                        meta = {
                            "key_index": st.index,
                            "key_label": st.label,
                            "model": model,
                            "attempts": attempts,
                            "latency_s": round(time.time() - t0, 3),
                        }
                        return data, meta

                    if resp.status_code in (401, 403):
                        err_msg = self._sanitize(f"HTTP {resp.status_code}: {resp.text[:160]}")
                        with self._lock:
                            st.disabled = True
                            st.err_count += 1
                            st.last_error = err_msg
                        continue

                    if resp.status_code == 404:
                        err_msg = self._sanitize(f"HTTP 404 model={model}: {resp.text[:160]}")
                        with self._lock:
                            st.err_count += 1
                            st.last_error = err_msg
                        break

                    if resp.status_code in (429, 500, 502, 503, 504):
                        cd = self._parse_cooldown_seconds(resp)
                        err_msg = self._sanitize(f"HTTP {resp.status_code} (cd={int(cd)}s): {resp.text[:160]}")
                        with self._lock:
                            st.cooldowns[model] = time.time() + cd
                            st.err_count += 1
                            st.last_error = err_msg
                        continue

                    err_msg = self._sanitize(f"HTTP {resp.status_code} ({model}): {resp.text[:240]}")
                    with self._lock:
                        st.err_count += 1
                        st.last_error = err_msg
                    raise RuntimeError(err_msg)

            if not waited_once:
                short_wait = self._min_short_wait(models, time.time())
                if short_wait is not None:
                    time.sleep(short_wait)
                    waited_once = True
                    continue

            raise GeminiPoolExhaustedError(self._format_exhausted_message(models))

    @staticmethod
    def _extract_audio_bytes(data: Dict) -> bytes:
        steps = data.get("steps") or []
        audio_b64: Optional[str] = None
        for step in steps:
            if not isinstance(step, dict):
                continue
            step_type = step.get("type")
            if step_type and step_type != "model_output":
                continue
            for item in step.get("content") or []:
                if isinstance(item, dict) and item.get("type") == "audio" and item.get("data"):
                    audio_b64 = item["data"]
        if not audio_b64:
            raise ValueError("Phản hồi Gemini Interactions không chứa dữ liệu audio base64.")
        return base64.b64decode(audio_b64)

    @staticmethod
    def _extract_text_output(data: Dict) -> str:
        steps = data.get("steps") or []
        chunks: List[str] = []
        for step in steps:
            if not isinstance(step, dict):
                continue
            if step.get("type") != "model_output":
                continue
            for item in step.get("content") or []:
                if isinstance(item, dict) and item.get("type") == "text" and item.get("text"):
                    chunks.append(str(item["text"]))
        if not chunks:
            raise ValueError("Phản hồi Gemini Interactions không chứa nội dung text.")
        return "".join(chunks)

    def synthesize_tts(
        self,
        text: str,
        voice: str,
        style: str = "",
        models: Tuple[str, ...] = DEFAULT_TTS_MODELS,
        timeout: int = 45,
    ) -> Tuple[bytes, Dict]:
        """
        Tổng hợp giọng đọc WAV từ Gemini Interactions API (`gemini-3.8-flash-tts` / `lite`).
        Trả về `(wav_bytes, meta)`.
        """
        content_item: Dict = {"type": "text", "text": text}
        if style and style.strip():
            content_item["annotations"] = [
                {"type": "speech_metadata", "style": style.strip()}
            ]

        def build_payload(model: str) -> Dict:
            return {
                "model": model,
                "input": [
                    {
                        "type": "user_input",
                        "content": [content_item],
                    }
                ],
                "response_format": {"type": "audio"},
                "generation_config": {
                    "speech_config": [{"voice": voice}],
                },
            }

        extracted_audio: Dict[str, bytes] = {}

        def validate_audio(data: Dict) -> None:
            extracted_audio["wav"] = self._extract_audio_bytes(data)

        _, meta = self._execute_interaction(
            payload_builder=build_payload,
            models=models,
            timeout=timeout,
            response_validator=validate_audio,
        )
        return extracted_audio["wav"], meta

    def generate_text(
        self,
        prompt: str,
        models: Tuple[str, ...] = DEFAULT_TEXT_MODELS,
        temperature: float = 0.7,
        json_mode: bool = False,
        timeout: int = 45,
    ) -> Tuple[str, Dict]:
        """Sinh văn bản qua Gemini Interactions API dùng chung cho các công cụ kịch bản Python."""

        def build_payload(model: str) -> Dict:
            payload: Dict = {
                "model": model,
                "input": prompt,
            }
            if not model.startswith("gemini-4-") and temperature is not None:
                payload["generation_config"] = {"temperature": float(temperature)}
            if json_mode:
                payload["response_format"] = {"type": "json_object"}
            return payload

        extracted_text: Dict[str, str] = {}

        def validate_text(data: Dict) -> None:
            extracted_text["text"] = self._extract_text_output(data)

        _, meta = self._execute_interaction(
            payload_builder=build_payload,
            models=models,
            timeout=timeout,
            response_validator=validate_text,
        )
        return extracted_text["text"], meta

    def check_keys_health(self, timeout: int = 12) -> List[Dict]:
        """Kiểm tra nhanh tình trạng hoạt động của toàn bộ key qua endpoint `GET /v1beta/models`."""
        with self._lock:
            states = list(self._states)

        results: List[Dict] = []
        for st in states:
            t0 = time.time()
            try:
                resp = requests.get(
                    MODELS_LIST_URL,
                    params={"pageSize": 1},
                    headers={"x-goog-api-key": st.key},
                    timeout=timeout,
                )
                ok = resp.status_code == 200
                detail = "OK" if ok else self._sanitize(resp.text[:140])
                results.append(
                    {
                        "index": st.index,
                        "key_label": st.label,
                        "http_status": resp.status_code,
                        "ok": ok,
                        "latency_s": round(time.time() - t0, 3),
                        "detail": detail,
                    }
                )
            except requests.RequestException as exc:
                results.append(
                    {
                        "index": st.index,
                        "key_label": st.label,
                        "http_status": 0,
                        "ok": False,
                        "latency_s": round(time.time() - t0, 3),
                        "detail": self._sanitize(f"{type(exc).__name__}: {exc}"),
                    }
                )
        return results


def _main() -> int:
    parser = argparse.ArgumentParser(description="Kiểm tra Gemini API Key Pool")
    parser.add_argument(
        "--status",
        action="store_true",
        help="Ping nhẹ toàn bộ key trong .env để xác minh HTTP 200 (chỉ in mã che).",
    )
    args = parser.parse_args()

    pool = GeminiKeyPool()
    status_rows = pool.get_pool_status()
    if not status_rows:
        print("Chưa có Gemini API Key nào trong .env (GEMINI_API_KEYS / GEMINI_API_KEY).")
        return 1

    if args.status:
        print(f"Đang kiểm tra {len(status_rows)} Gemini API Keys (chỉ hiển thị 6 ký tự cuối):")
        results = pool.check_keys_health()
        ok_count = 0
        for row in results:
            flag = "OK" if row["ok"] else "ERR"
            if row["ok"]:
                ok_count += 1
            print(
                f"  Key #{row['index']} ({row['key_label']}): "
                f"{flag} (HTTP {row['http_status']}) — {row['latency_s']:.2f}s"
                + ("" if row["ok"] else f" | {row['detail']}")
            )
        print(f"Tổng kết: {ok_count}/{len(results)} key khả dụng.")
        return 0 if ok_count == len(results) else 2

    print(json.dumps(status_rows, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_main())
