"""Several Markdown files -> one phone-sized PDF (narrow pages, large text) for reading on a phone.

Run: python -m tools.md_to_phone_pdf out.pdf a.md b.md ...
"""
from __future__ import annotations
import sys
from pathlib import Path
from tools.md_to_pdf import CSS, convert

PHONE = """
@page { size: 100mm 178mm; margin: 6mm 5mm 9mm; }
body { font-size: 12.5pt; line-height: 1.45; }
h1 { font-size: 18pt; } h2 { font-size: 15pt; margin-top: 14pt; } h3 { font-size: 13pt; }
table { font-size: 10.5pt; } th, td { padding: 3pt 4pt; }
pre { font-size: 9pt; } code { font-size: 10pt; word-break: break-all; }
.part { break-before: page; }
"""


def main():
    out = Path(sys.argv[1])
    parts = []
    for i, f in enumerate(sys.argv[2:]):
        body = convert(Path(f).read_text(encoding="utf-8"))
        parts.append(f"<div class='{'part' if i else ''}'>{body}</div>")
    doc = f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}{PHONE}</style></head><body>{''.join(parts)}</body></html>"
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        pg.set_content(doc, wait_until="load")
        pg.pdf(path=str(out), prefer_css_page_size=True, print_background=True, display_header_footer=True,
               header_template="<div></div>",
               footer_template="<div style='font:8pt Segoe UI,Arial;color:#888;width:100%;text-align:center'>"
                               "<span class='pageNumber'></span> / <span class='totalPages'></span></div>")
        b.close()
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
