#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bộ kiểm thử đơn vị (mocked, không tốn quota) cho `gemini_key_pool.py`."""

from __future__ import annotations

import base64
import json
import unittest
from unittest.mock import MagicMock, patch

from gemini_key_pool import (
    DEFAULT_TTS_MODELS,
    GeminiKeyPool,
    GeminiPoolExhaustedError,
    mask_key,
)

FAKE_KEYS = [
    "AQ.TestKeyOne0000000001_aaaa11",
    "AQ.TestKeyTwo0000000002_bbbb22",
    "AQ.TestKeyThree00000003_cccc33",
    "AQ.TestKeyFour000000004_dddd44",
    "AQ.TestKeyFive000000005_eeee55",
]


def _make_audio_response(raw_bytes: bytes = b"RIFF_MOCK_WAV") -> MagicMock:
    resp = MagicMock()
    resp.status_code = 200
    resp.headers = {}
    resp.text = ""
    b64 = base64.b64encode(raw_bytes).decode("ascii")
    resp.json.return_value = {
        "steps": [
            {
                "type": "model_output",
                "content": [
                    {
                        "type": "audio",
                        "mime_type": "audio/wav",
                        "data": b64,
                    }
                ],
            }
        ]
    }
    return resp


def _make_error_response(
    status_code: int,
    body: str = "rate limit",
    headers: dict | None = None,
) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = headers or {}
    resp.text = body
    return resp


class TestGeminiKeyPool(unittest.TestCase):
    def test_1_round_robin_six_requests(self) -> None:
        pool = GeminiKeyPool(keys=FAKE_KEYS)
        used_keys: list[str] = []

        def fake_post(url, headers=None, json=None, timeout=45):
            used_keys.append(headers["x-goog-api-key"])
            return _make_audio_response()

        with patch("gemini_key_pool.requests.post", side_effect=fake_post):
            metas = []
            for i in range(6):
                wav, meta = pool.synthesize_tts(f"Câu số {i}", voice="vi-vn-assistant-3")
                self.assertEqual(wav, b"RIFF_MOCK_WAV")
                metas.append(meta)

        self.assertEqual(
            used_keys,
            [FAKE_KEYS[0], FAKE_KEYS[1], FAKE_KEYS[2], FAKE_KEYS[3], FAKE_KEYS[4], FAKE_KEYS[0]],
        )
        self.assertEqual([m["key_index"] for m in metas], [1, 2, 3, 4, 5, 1])

    def test_2_rotate_immediately_on_429_and_set_cooldown(self) -> None:
        pool = GeminiKeyPool(keys=FAKE_KEYS, default_cooldown_s=60.0)
        called: list[str] = []

        def fake_post(url, headers=None, json=None, timeout=45):
            key = headers["x-goog-api-key"]
            called.append(key)
            if key == FAKE_KEYS[0]:
                return _make_error_response(429, "Quota exceeded per minute (RPM)")
            return _make_audio_response(b"RIFF_KEY2")

        with patch("gemini_key_pool.requests.post", side_effect=fake_post):
            wav, meta = pool.synthesize_tts("Xin chào", voice="vi-vn-assistant-3")

        self.assertEqual(wav, b"RIFF_KEY2")
        self.assertEqual(called, [FAKE_KEYS[0], FAKE_KEYS[1]])
        self.assertEqual(meta["key_index"], 2)
        self.assertEqual(meta["model"], DEFAULT_TTS_MODELS[0])

        status = pool.get_pool_status()
        self.assertIn(DEFAULT_TTS_MODELS[0], status[0]["cooldowns"])
        self.assertGreater(status[0]["cooldowns"][DEFAULT_TTS_MODELS[0]], 40.0)
        self.assertEqual(status[0]["err_count"], 1)
        self.assertEqual(status[1]["ok_count"], 1)

    def test_3_fallback_model_when_all_keys_429_on_primary(self) -> None:
        pool = GeminiKeyPool(keys=FAKE_KEYS, default_cooldown_s=60.0)
        trace: list[tuple[str, str]] = []

        def fake_post(url, headers=None, json=None, timeout=45):
            key = headers["x-goog-api-key"]
            model = json["model"]
            trace.append((key, model))
            if model == "gemini-3.8-flash-tts":
                return _make_error_response(429, "Too many requests")
            return _make_audio_response(b"RIFF_LITE_OK")

        with patch("gemini_key_pool.requests.post", side_effect=fake_post):
            wav, meta = pool.synthesize_tts("Thầy tên Em.", voice="vi-vn-assistant-3")

        self.assertEqual(wav, b"RIFF_LITE_OK")
        self.assertEqual(meta["model"], "gemini-3.8-flash-lite-tts")
        self.assertEqual(meta["key_index"], 1)
        self.assertEqual(len(trace), 6)
        for idx in range(5):
            self.assertEqual(trace[idx], (FAKE_KEYS[idx], "gemini-3.8-flash-tts"))
        self.assertEqual(trace[5], (FAKE_KEYS[0], "gemini-3.8-flash-lite-tts"))

    def test_4_disable_invalid_key_on_401_403_and_skip_thereafter(self) -> None:
        pool = GeminiKeyPool(keys=FAKE_KEYS)
        seen_keys: list[str] = []

        def fake_post(url, headers=None, json=None, timeout=45):
            key = headers["x-goog-api-key"]
            seen_keys.append(key)
            if key == FAKE_KEYS[0]:
                return _make_error_response(403, "API key expired or permission denied")
            return _make_audio_response()

        with patch("gemini_key_pool.requests.post", side_effect=fake_post):
            for _ in range(5):
                pool.synthesize_tts("Test", voice="vi-vn-assistant-3")

        status = pool.get_pool_status()
        self.assertTrue(status[0]["disabled"])
        self.assertEqual(seen_keys.count(FAKE_KEYS[0]), 1)
        self.assertEqual(len(seen_keys), 6)

    def test_5_masking_in_status_and_exhausted_exception(self) -> None:
        pool = GeminiKeyPool(keys=FAKE_KEYS, max_short_wait_s=0.0)

        def fake_post(url, headers=None, json=None, timeout=45):
            key = headers["x-goog-api-key"]
            return _make_error_response(429, f"Exhausted for key={key} daily RPD limit")

        with patch("gemini_key_pool.requests.post", side_effect=fake_post):
            with self.assertRaises(GeminiPoolExhaustedError) as ctx:
                pool.synthesize_tts("Hết sạch quota", voice="vi-vn-assistant-3")

        err_text = str(ctx.exception)
        status_json = json.dumps(pool.get_pool_status(), ensure_ascii=False)

        for raw_key in FAKE_KEYS:
            self.assertNotIn(raw_key, err_text)
            self.assertNotIn(raw_key, status_json)
            self.assertIn(mask_key(raw_key), status_json)


if __name__ == "__main__":
    unittest.main()
