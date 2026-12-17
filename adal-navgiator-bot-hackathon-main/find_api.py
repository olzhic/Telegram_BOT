"""Find the REST API that adilet.zan.kz SPA calls to load document content."""
import sys
import httpx

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "ru-RU,ru;q=0.9",
    "Referer": "https://adilet.zan.kz/",
    "Origin": "https://adilet.zan.kz",
}

# Document IDs from URLs
# Z1500000410 -> anticorruption law
# K2000000350 -> APPK
# U2200000802 -> concept 2026

DOC_IDS = {
    "Z1500000410": "Закон о противодействии коррупции",
    "K2000000350": "АППК РК",
    "U2200000802": "Концепция 2022-2026",
}

# Common API patterns for legal document portals
API_CANDIDATES = [
    "https://adilet.zan.kz/api/docs/{id}",
    "https://adilet.zan.kz/api/document/{id}",
    "https://adilet.zan.kz/api/v1/docs/{id}",
    "https://adilet.zan.kz/api/v1/document/{id}",
    "https://adilet.zan.kz/api/acts/{id}",
    "https://adilet.zan.kz/api/act/{id}",
    "https://adilet.zan.kz/rus/api/docs/{id}",
    "https://adilet.zan.kz/api/docs/{id}/text",
    "https://adilet.zan.kz/api/docs/{id}/content",
    "https://adilet.zan.kz/api/npa/{id}",
    "https://adilet.zan.kz/api/legal/{id}",
]

test_id = "Z1500000410"

with httpx.Client(timeout=10.0, headers=HEADERS, follow_redirects=True) as c:
    for pattern in API_CANDIDATES:
        url = pattern.format(id=test_id)
        try:
            r = c.get(url)
            status = r.status_code
            ct = r.headers.get("content-type", "")
            size = len(r.content)
            if status == 200 and size > 200:
                print(f"[HIT] {url}")
                print(f"      Status={status} CT={ct} Size={size}")
                if "json" in ct:
                    try:
                        data = r.json()
                        keys = list(data.keys())[:10] if isinstance(data, dict) else "list"
                        print(f"      JSON keys: {keys}")
                    except Exception:
                        pass
                else:
                    sys.stdout.buffer.write(r.content[:300])
                    print()
            else:
                print(f"[ -- ] {url} -> {status} ({size}b)")
        except Exception as e:
            print(f"[ERR] {url} -> {e}")
