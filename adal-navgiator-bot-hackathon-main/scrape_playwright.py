"""
Playwright-based scraper for adilet.zan.kz (JavaScript-rendered SPA).
Loads each document in a real Chromium browser, waits for content to render,
then extracts and saves full legal text as .md files.
"""
import re
import sys
import time
from pathlib import Path

SOURCES = [
    {
        "source_id": "adilet-appeals",
        "url": "https://old.adilet.zan.kz/rus/docs/K2000000350",
        "title": "Административный процедурно-процессуальный кодекс Республики Казахстан (АППК РК)",
        "lang": "ru",
        "fallback_url": "https://adilet.zan.kz/rus/docs/K2000000350",
    },
    {
        "source_id": "adilet-anticorruption",
        "url": "https://adilet.zan.kz/rus/docs/Z1500000410",
        "title": "Закон Республики Казахстан «О противодействии коррупции»",
        "lang": "ru",
        "fallback_url": None,
    },
    {
        "source_id": "adilet-concept-2026",
        "url": "https://adilet.zan.kz/rus/docs/U2200000802",
        "title": "Концепция антикоррупционной политики Республики Казахстан на 2022-2026 годы",
        "lang": "ru",
        "fallback_url": None,
    },
    {
        "source_id": "adilet-appeals-kk",
        "url": "https://adilet.zan.kz/kaz/docs/K2000000350",
        "title": "Казакстан Республикасынын Акімшілік рәсімдік-процестік кодексі (АРПК)",
        "lang": "kk",
        "fallback_url": None,
    },
    {
        "source_id": "adilet-anticorruption-kk",
        "url": "https://adilet.zan.kz/kaz/docs/Z1500000410",
        "title": "Сыбайлас жемкорлыкка карсы іс-кимыл туралы Казакстан Республикасынын Зані",
        "lang": "kk",
        "fallback_url": None,
    },
]

OUT_DIR = Path(__file__).parent / "data" / "sources"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def normalize_article_headers(text: str) -> str:
    """Convert plain article lines to markdown ## headers."""
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            lines.append("")
            continue

        # Russian: "Статья 1. Title" or "Статья 1"
        m = re.match(r"^(Статья|СТАТЬЯ)\s+(\d+[\.\-]?\d*\.?)\s*(.*)", stripped)
        if m:
            num = m.group(2).rstrip(".")
            rest = m.group(3).strip()
            lines.append(f"\n## Статья {num}{'. ' + rest if rest else ''}\n")
            continue

        # Kazakh: "Бап 1. Title"
        m = re.match(r"^(Бап|БАП)\s+(\d+[\.\-]?\d*\.?)\s*(.*)", stripped)
        if m:
            num = m.group(2).rstrip(".")
            rest = m.group(3).strip()
            lines.append(f"\n## Бап {num}{'. ' + rest if rest else ''}\n")
            continue

        # Section: "Глава 1.", "Раздел 1.", "Тарау 1.", "Бөлім 1."
        m = re.match(r"^(Глава|ГЛАВА|Раздел|РАЗДЕЛ|Тарау|Бөлім)\s+(\d+[\.\-]?\d*\.?)\s*(.*)", stripped)
        if m:
            kw, num, rest = m.group(1), m.group(2).rstrip("."), m.group(3).strip()
            lines.append(f"\n## {kw} {num}{'. ' + rest if rest else ''}\n")
            continue

        lines.append(stripped)

    # Collapse excessive blank lines
    result = []
    blank = 0
    for line in lines:
        if line == "":
            blank += 1
            if blank <= 2:
                result.append(line)
        else:
            blank = 0
            result.append(line)
    return "\n".join(result).strip()


def extract_text_from_page(page) -> str:
    """Extract legal text from a rendered adilet.zan.kz page."""
    # Wait for document content to load (SPA needs time)
    # Try multiple content selectors
    content_selectors = [
        ".document-text",
        ".doc-text",
        ".doc-content",
        ".document-content",
        ".law-text",
        "[class*='document']",
        "[class*='doc-']",
        "main",
        "article",
        "#root > div",
    ]

    content_el = None
    for sel in content_selectors:
        try:
            el = page.query_selector(sel)
            if el:
                text = el.inner_text()
                if len(text.strip()) > 500:
                    content_el = el
                    print(f"  Found content via selector: {sel} ({len(text)} chars)")
                    break
        except Exception:
            continue

    if content_el:
        raw = content_el.inner_text()
    else:
        # Fallback: full body text
        raw = page.inner_text("body")
        print(f"  Fallback to body text ({len(raw)} chars)")

    return normalize_article_headers(raw)


def scrape_with_playwright():
    from playwright.sync_api import sync_playwright

    results = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="ru-RU",
            viewport={"width": 1280, "height": 900},
        )

        for src in SOURCES:
            sid = src["source_id"]
            url = src["url"]
            print(f"\n{'='*60}")
            print(f"Source: {sid}")
            print(f"  URL: {url}")

            page = context.new_page()
            try:
                page.goto(url, wait_until="networkidle", timeout=60000)
                # Extra wait for React/Vue rendering
                page.wait_for_timeout(3000)

                text = extract_text_from_page(page)

                if len(text) < 500:
                    # Try fallback URL if available
                    fb = src.get("fallback_url")
                    if fb:
                        print(f"  Content too short, trying fallback: {fb}")
                        page.goto(fb, wait_until="networkidle", timeout=60000)
                        page.wait_for_timeout(3000)
                        text = extract_text_from_page(page)

                if len(text) >= 500:
                    out_file = OUT_DIR / f"{sid}.md"
                    out_file.write_text(text, encoding="utf-8")
                    print(f"  Saved {len(text)} chars -> {out_file.name}")
                    results[sid] = f"OK ({len(text)} chars)"
                else:
                    print(f"  WARN: Only {len(text)} chars extracted")
                    results[sid] = f"SHORT ({len(text)} chars)"

            except Exception as exc:
                print(f"  ERROR: {exc}")
                results[sid] = f"FAILED: {exc}"
            finally:
                page.close()

            time.sleep(1)

        browser.close()

    print(f"\n{'='*60}")
    print("SUMMARY:")
    for sid, status in results.items():
        mark = "OK" if status.startswith("OK") else "FAIL"
        print(f"  [{mark}] {sid}: {status}")

    return results


if __name__ == "__main__":
    scrape_with_playwright()
