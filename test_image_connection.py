"""Checks whether the gateway accepts image input (Anthropic image content block).

Sends samples/image_1.png (fictional data). Never prints the API key.
"""
import base64
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

base_url = os.getenv("FACTCHAT_BASE_URL", "").strip().rstrip("/")
api_key = os.getenv("FACTCHAT_API_KEY", "").strip()
model = os.getenv("MODEL", "").strip()
if not (base_url and api_key and model):
    print("[FAIL] .env is missing values")
    sys.exit(1)

image_path = Path(__file__).resolve().parent / "samples" / "image_1.png"
image_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")

url = f"{base_url}/v1/messages"
payload = {
    "model": model,
    "max_tokens": 1024,
    "messages": [{
        "role": "user",
        "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": image_b64}},
            {"type": "text", "text": "이 이미지에 적힌 글자를 그대로 옮겨 적어 줘."},
        ],
    }],
}
headers = {
    "authorization": f"Bearer {api_key}",
    "content-type": "application/json",
    "anthropic-version": "2023-06-01",
}

print(f"POST {url} (image: {image_path.name})")
try:
    res = requests.post(url, json=payload, headers=headers, timeout=60)
except requests.RequestException as exc:
    print(f"[FAIL] Request error: {type(exc).__name__}: {exc}")
    sys.exit(1)

print(f"HTTP status = {res.status_code}")
if res.status_code != 200:
    print(f"[FAIL] Error body (first 500 chars): {res.text[:500]}")
    sys.exit(1)
try:
    text = res.json()["content"][0]["text"]
except (ValueError, KeyError, IndexError, TypeError):
    print(f"[FAIL] Unexpected response shape (first 500 chars): {res.text[:500]}")
    sys.exit(1)
print(f"[OK] content[0].text = {text.strip()[:300]}")
