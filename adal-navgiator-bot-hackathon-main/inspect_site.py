"""Inspect raw response from adilet.zan.kz to understand site structure."""
import sys
import httpx

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9",
}

url = "https://adilet.zan.kz/rus/docs/Z1500000410"
with httpx.Client(timeout=15.0, headers=HEADERS, follow_redirects=True) as c:
    r = c.get(url)
    print(f"Status: {r.status_code}")
    print(f"Final URL: {r.url}")
    print(f"Content-Type: {r.headers.get('content-type')}")
    print(f"Size: {len(r.content)} bytes")
    print("--- RAW RESPONSE (first 2000 chars) ---")
    sys.stdout.buffer.write(r.content[:2000])
    print("\n--- RESPONSE HEADERS ---")
    for k, v in r.headers.items():
        print(f"  {k}: {v}")
