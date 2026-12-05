"""Google Gemini Developer API for text and image understanding."""
import base64
import logging
import os
import re

import httpx
from fastapi import HTTPException

DEFAULT_MODEL = "gemini-3.1-flash-lite"
logger = logging.getLogger("uvicorn.error")


def model_name():
    return os.getenv("GEMINI_MODEL") or DEFAULT_MODEL


def generate(prompt, *, messages=(), image=None):
    model = model_name()
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", model):
        raise HTTPException(503, "Nama model GEMINI_MODEL tidak valid.")
    contents = [
        {"role": "model" if item["role"] == "assistant" else "user",
         "parts": [{"text": item["content"]}]}
        for item in messages
    ]
    if not contents:
        contents = [{"role": "user", "parts": [{"text": "Analisis foto sesuai instruksi."}]}]
    if image is not None:
        contents[-1]["parts"].append({"inlineData": {
            "mimeType": "image/jpeg", "data": base64.b64encode(image).decode("ascii")
        }})
    payload = {
        "systemInstruction": {"parts": [{"text": prompt}]},
        "contents": contents,
        "generationConfig": {
            "responseMimeType": "application/json",
            "maxOutputTokens": 8192 if image is not None else 3500,
        },
    }
    try:
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()},
            json=payload, timeout=httpx.Timeout(90 if image is not None else 55, connect=6),
        )
        if not response.is_success:
            status = response.status_code
            body = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
            error = body.get("error", {}) if isinstance(body, dict) else {}
            reasons = {detail.get("reason") for detail in error.get("details", []) if isinstance(detail, dict)}
            logger.warning("Gemini model=%s HTTP %s", model, status)
            if status == 429:
                raise HTTPException(429, "Batas pemakaian Gemini tercapai (429). Coba lagi nanti.")
            if status in (401, 403) or "API_KEY_INVALID" in reasons:
                raise HTTPException(503, f"Gemini menolak API key atau izin proyek (HTTP {status}). Periksa GEMINI_API_KEY.")
            if status == 404:
                raise HTTPException(503, "Model Gemini tidak tersedia (404). Periksa GEMINI_MODEL.")
            raise HTTPException(503, f"Gemini belum dapat memproses permintaan (HTTP {status}).")
        candidate = response.json()["candidates"][0]
        if candidate.get("finishReason") not in (None, "STOP"):
            raise ValueError("unfinished response")
        text = "".join(part.get("text", "") for part in candidate["content"]["parts"] if not part.get("thought"))
        if not text.strip():
            raise ValueError("empty response")
        return text
    except httpx.TimeoutException:
        raise HTTPException(504, "Gemini belum menjawab dalam batas waktu.")
    except httpx.RequestError:
        raise HTTPException(503, "Server tidak dapat terhubung ke Gemini.")
    except (KeyError, IndexError, TypeError, ValueError):
        raise HTTPException(502, "Gemini tidak mengirim jawaban yang bisa dibaca. Coba lagi.")
