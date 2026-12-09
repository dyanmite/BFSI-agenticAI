"""Finals deck -> one PDF (16:9, one slide per page) plus a speaker-notes Markdown file.

Reads finals/slides/deck.json (slide order), deck.css and slides/<id>.html; renders with Playwright's Chromium.
Run: python -m tools.deck_to_pdf [finals/slides] [finals/AgentPassport_Slides.pdf]
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STILL = """
section { width: 1920px; height: 1080px; box-sizing: border-box; position: relative; overflow: hidden;
          break-after: page; page-break-after: always; }
section aside { display: none !important; }
*, *::before, *::after { animation: none !important; transition: none !important; }
@page { size: 1920px 1080px; margin: 0; }
html, body { margin: 0; padding: 0; }
"""


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "finals" / "slides"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "finals" / "AgentPassport_Slides.pdf"
    deck = json.loads((src / "deck.json").read_text(encoding="utf-8"))
    css = (src / "deck.css").read_text(encoding="utf-8")
    fonts = "".join(f'<link rel="stylesheet" href="{f["href"]}">' for f in deck.get("faces", {}).values())
    slides, notes = [], [f"# {deck.get('title', 'Deck')}: speaker notes\n"]
    for n, sid in enumerate(deck["order"], 1):
        h = (src / "slides" / f"{sid}.html").read_text(encoding="utf-8")
        slides.append(h)
        m = re.search(r"<aside>(.*?)</aside>", h, re.S)
        title = re.search(r"<h[12][^>]*>(.*?)</h[12]>", h, re.S)
        clean = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()
        notes.append(f"## {n}. {clean(title.group(1)) if title else sid}\n\n{clean(m.group(1)) if m else '(no notes)'}\n")
    page = f"<!DOCTYPE html><html><head><meta charset='utf-8'>{fonts}<style>{css}{STILL}</style></head><body>{''.join(slides)}</body></html>"

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.set_content(page, wait_until="load", timeout=120000)
        pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(1500)
        pg.pdf(path=str(out), width="1920px", height="1080px", print_background=True, prefer_css_page_size=True)
        b.close()
    notes_path = out.with_name("SPEAKER_NOTES.md")
    notes_path.write_text("\n".join(notes).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"), encoding="utf-8")
    print(f"wrote {out} ({len(slides)} slides) and {notes_path}")


if __name__ == "__main__":
    main()
