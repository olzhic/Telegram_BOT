"""
Скрипт для загрузки актуального текста законов с официального ИПС «Әділет».
Скачивает HTML, извлекает нормативный текст, сохраняет как .md файлы.
"""
import re
import sys
import time
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

SOURCES = [
    {
        "source_id": "adilet-appeals",
        "url": "https://old.adilet.zan.kz/rus/docs/K2000000350",
        "title": "Административный процедурно-процессуальный кодекс Республики Казахстан (АППК РК)",
        "lang": "ru",
    },
    {
        "source_id": "adilet-anticorruption",
        "url": "https://adilet.zan.kz/rus/docs/Z1500000410",
        "title": "Закон Республики Казахстан «О противодействии коррупции»",
        "lang": "ru",
    },
    {
        "source_id": "adilet-concept-2026",
        "url": "https://adilet.zan.kz/rus/docs/U2200000802",
        "title": "Концепция антикоррупционной политики Республики Казахстан на 2022-2026 годы",
        "lang": "ru",
    },
    {
        "source_id": "adilet-appeals-kk",
        "url": "https://adilet.zan.kz/kaz/docs/K2000000350",
        "title": "Қазақстан Республикасының Әкімшілік рәсімдік-процестік кодексі (ӘРПК)",
        "lang": "kk",
    },
    {
        "source_id": "adilet-anticorruption-kk",
        "url": "https://adilet.zan.kz/kaz/docs/Z1500000410",
        "title": "«Сыбайлас жемқорлыққа қарсы іс-қимыл туралы» Қазақстан Республикасының Заңы",
        "lang": "kk",
    },
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

OUT_DIR = Path(__file__).parent / "data" / "sources"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clean_text(text: str) -> str:
    """Remove excessive whitespace and blank lines."""
    lines = [line.rstrip() for line in text.splitlines()]
    # Collapse 3+ consecutive blank lines to 2
    result = []
    blank_count = 0
    for line in lines:
        if line == "":
            blank_count += 1
            if blank_count <= 2:
                result.append(line)
        else:
            blank_count = 0
            result.append(line)
    return "\n".join(result).strip()


def extract_law_text(html: str, source_id: str) -> str:
    """Extract normalized legal text from adilet.zan.kz HTML."""
    soup = BeautifulSoup(html, "html.parser")

    # Remove navigation, scripts, styles, headers, footers
    for tag in soup.find_all(["script", "style", "nav", "header", "footer",
                               "noscript", "iframe", "form", "button", "input",
                               "meta", "link"]):
        tag.decompose()

    # adilet.zan.kz puts document content in specific containers
    # Try several known selectors in order of specificity
    content_selectors = [
        {"class": "document-text"},
        {"class": "doc-text"},
        {"class": "content"},
        {"id": "content"},
        {"class": "law-text"},
        {"class": "document"},
        {"id": "document"},
        {"class": "main-content"},
    ]

    container = None
    for sel in content_selectors:
        found = soup.find(attrs=sel)
        if found:
            container = found
            break

    # Fallback to <body> if no container found
    if not container:
        container = soup.find("body") or soup

    # Remove non-content noise elements from container
    for tag in container.find_all(["img", "svg", "figure", "aside",
                                    "advertisement", "iframe"]):
        tag.decompose()

    # Convert headings → markdown section headers
    for h in container.find_all(["h1", "h2", "h3", "h4"]):
        level = int(h.name[1])
        prefix = "#" * level
        h.replace_with(f"\n\n{prefix} {h.get_text(strip=True)}\n\n")

    # Convert <p>, <div> blocks → paragraphs
    for tag in container.find_all(["p", "div", "li", "tr"]):
        text = tag.get_text(separator=" ", strip=True)
        if text:
            tag.replace_with(f"\n{text}\n")

    raw_text = container.get_text(separator="\n")

    # Post-process: normalize section/article headers to ## format
    lines = []
    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped:
            lines.append("")
            continue

        # Detect article patterns like "Статья 1.", "Article 1", "Бап 1"
        art_ru = re.match(r"^(Статья|СТАТЬЯ)\s+(\d+[\.\-]?\d*)\s*\.(.*)", stripped)
        art_kk = re.match(r"^(Бап|БАП)\s+(\d+[\.\-]?\d*)\s*\.(.*)", stripped)
        section_ru = re.match(r"^(Раздел|Глава|ГЛАВА|РАЗДЕЛ)\s+(\d+[\.\-]?\d*)\s*\.(.*)", stripped)
        section_kk = re.match(r"^(Тарау|Бөлім)\s+(\d+[\.\-]?\d*)\s*\.(.*)", stripped)

        if art_ru:
            num, rest = art_ru.group(2), art_ru.group(3).strip()
            header = f"Статья {num}"
            if rest:
                header = f"{header}. {rest}"
            lines.append(f"\n## {header}\n")
        elif art_kk:
            num, rest = art_kk.group(2), art_kk.group(3).strip()
            header = f"Бап {num}"
            if rest:
                header = f"{header}. {rest}"
            lines.append(f"\n## {header}\n")
        elif section_ru:
            keyword, num, rest = section_ru.group(1), section_ru.group(2), section_ru.group(3).strip()
            header = f"{keyword} {num}"
            if rest:
                header = f"{header}. {rest}"
            lines.append(f"\n## {header}\n")
        elif section_kk:
            keyword, num, rest = section_kk.group(1), section_kk.group(2), section_kk.group(3).strip()
            header = f"{keyword} {num}"
            if rest:
                header = f"{header}. {rest}"
            lines.append(f"\n## {header}\n")
        else:
            lines.append(stripped)

    return clean_text("\n".join(lines))


def fetch_source(source: dict) -> str | None:
    url = source["url"]
    print(f"  Fetching: {url}")
    try:
        with httpx.Client(timeout=30.0, headers=HEADERS, follow_redirects=True) as client:
            resp = client.get(url)
            resp.raise_for_status()
            print(f"  Status: {resp.status_code}, Size: {len(resp.content)} bytes, "
                  f"Encoding: {resp.encoding}")
            return resp.text
    except Exception as exc:
        print(f"  ERROR fetching {url}: {exc}")
        return None


def main():
    results = {}
    for src in SOURCES:
        print(f"\n{'='*60}")
        print(f"Source: {src['source_id']}")
        html = fetch_source(src)
        if html is None:
            results[src["source_id"]] = "FAILED"
            continue

        text = extract_law_text(html, src["source_id"])
        char_count = len(text)
        print(f"  Extracted: {char_count} characters, "
              f"{text.count(chr(10))} lines")

        if char_count < 500:
            print(f"  WARNING: Very short content ({char_count} chars) — "
                  f"site may require JS or block bots")
            results[src["source_id"]] = f"SHORT ({char_count} chars)"
        else:
            out_file = OUT_DIR / f"{src['source_id']}.md"
            out_file.write_text(text, encoding="utf-8")
            print(f"  Saved → {out_file}")
            results[src["source_id"]] = f"OK ({char_count} chars)"

        # Be polite to the server
        time.sleep(2)

    print(f"\n{'='*60}")
    print("SUMMARY:")
    for sid, status in results.items():
        mark = "✓" if status.startswith("OK") else "✗"
        print(f"  {mark} {sid}: {status}")
    return results


if __name__ == "__main__":
    main()
