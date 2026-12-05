"""Connection test for the school AI gateway (Anthropic Messages format).

POST {FACTCHAT_BASE_URL}/v1/messages with Bearer auth, then prints content[0].text.
The API key is never printed.
"""
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv()

base_url = os.getenv("FACTCHAT_BASE_URL", "").strip().rstrip("/")
api_key = os.getenv("FACTCHAT_API_KEY", "").strip()
model = os.getenv("MODEL", "").strip()

missing = [name for name, value in [
    ("FACTCHAT_BASE_URL", base_url),
    ("FACTCHAT_API_KEY", api_key),
    ("MODEL", model),
] if not value]
if missing:
    print(f"[FAIL] .env is missing values: {', '.join(missing)}")
    sys.exit(1)

url = f"{base_url}/v1/messages"
headers = {
    "authorization": f"Bearer {api_key}",
    "content-type": "application/json",
    "anthropic-version": "2023-06-01",
}
payload = {
    "model": model,
    "max_tokens": 1024,
    "messages": [{"role": "user", "content": "안녕이라고만 답해 줘"}],
}

print(f"POST {url}")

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
    data = res.json()
    text = data["content"][0]["text"]
except (ValueError, KeyError, IndexError, TypeError):
    print(f"[FAIL] Unexpected response shape (first 500 chars): {res.text[:500]}")
    sys.exit(1)

if not text or not text.strip():
    print(f"[FAIL] Empty reply. stop_reason = {data.get('stop_reason')}")
    sys.exit(1)

print(f"[OK] content[0].text = {text.strip()[:200]}")
