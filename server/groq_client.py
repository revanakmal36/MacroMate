"""Groq requests. Never log prompts, images, API keys or provider response bodies."""
import json
import logging
import os
import httpx
from fastapi import HTTPException

log = logging.getLogger("uvicorn.error")
VISION_MODELS = ("qwen/qwen3.8-27b", "meta-llama/llama-4-scout-17b-16e-instruct")


def completion(payload, *, photo=False):
    key = os.getenv("GROQ_API_KEY", "").strip()
    headers = {"Authorization": "Bearer " + key}
    endpoint = "https://api.groq.com/openai/v1/chat/completions"
    candidates = [payload["model"]]
    if photo and not os.getenv("GROQ_VISION_MODEL"):
        candidates.extend(m for m in VISION_MODELS if m not in candidates)
    last = None
    try:
        for model in candidates:
            request = dict(payload, model=model)
            for attempt in range(2):
                res = httpx.post(endpoint, headers=headers, json=request, timeout=httpx.Timeout(55, connect=6))
                if res.is_success:
                    content = res.json()["choices"][0]["message"]["content"]
                    if not isinstance(content, str) or not content.strip():
                        raise ValueError("empty")
                    return content
                try:
                    info = res.json().get("error", {})
                    code = info.get("code")
                except (ValueError, AttributeError):
                    code = None
                status = res.status_code
                log.warning("Groq %s model=%s HTTP %s code=%s", "photo" if photo else "chat", model,
                            status, code if code in {"model_not_found","model_decommissioned","json_validate_failed","invalid_api_key"} else "other")
                if status == 401:
                    raise HTTPException(503,"Groq menolak API key (401). Periksa GROQ_API_KEY pada layanan Railway yang aktif.")
                if status == 429:
                    raise HTTPException(429,"Batas pemakaian Groq tercapai (429). Coba lagi setelah kuota tersedia.")
                if status in (403,404) or code in ("model_not_found","model_decommissioned"):
                    last = status
                    break
                if status in (400,422) and attempt == 0 and "response_format" in request:
                    request.pop("response_format")
                    continue
                raise HTTPException(503,f"Groq menolak permintaan atau sedang terganggu (HTTP {status}).")
        raise HTTPException(503,f"Model Groq tidak tersedia untuk konfigurasi ini (HTTP {last}).")
    except httpx.TimeoutException:
        raise HTTPException(504,"Groq belum menjawab dalam batas waktu. Coba kembali.")
    except httpx.RequestError:
        raise HTTPException(503,"Server tidak dapat terhubung ke Groq.")
    except (ValueError, KeyError, TypeError, IndexError):
        raise HTTPException(502,"Groq mengirim respons yang tidak dapat dibaca.")


def json_content(content):
    content = content.strip()
    if content.startswith("```") and content.endswith("```"):
        content = content.partition("\n")[2][:-3].strip()
    return json.loads(content)
