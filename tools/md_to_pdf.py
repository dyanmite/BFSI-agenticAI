"""Markdown -> PDF with no extra installs: a small Markdown converter + Playwright's Chromium print.

Handles what our docs use: headings, paragraphs, nested bullet / numbered lists, tables, fenced code,
blockquotes, horizontal rules, bold / italic / inline code / links.
Run: python -m tools.md_to_pdf finals/STUDY_GUIDE.md [out.pdf]
"""
from __future__ import annotations
import html, re, sys
from pathlib import Path

CSS = """
@page { size: A4; margin: 16mm 15mm 18mm; }
body { font: 10.5pt/1.5 "Segoe UI", Arial, sans-serif; color: #1d232b; }
h1 { font-size: 20pt; margin: 0 0 6pt; color: #10304f; }
h2 { font-size: 14pt; margin: 18pt 0 6pt; padding-bottom: 3pt; border-bottom: 1.5pt solid #257de0; color: #10304f; break-after: avoid; }
h3 { font-size: 11.5pt; margin: 12pt 0 4pt; color: #10304f; break-after: avoid; }
p { margin: 4pt 0 6pt; }
ul, ol { margin: 3pt 0 6pt; padding-left: 18pt; }
li { margin: 1.5pt 0; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 9.5pt; break-inside: auto; }
tr { break-inside: avoid; }
th { background: #eaf2fc; text-align: left; }
th, td { border: 0.75pt solid #c9d3de; padding: 3pt 5pt; vertical-align: top; }
code { font: 9pt Consolas, monospace; background: #f1f3f6; padding: 0 2pt; border-radius: 2pt; }
pre { background: #f1f3f6; padding: 6pt 8pt; border-radius: 3pt; font-size: 8.5pt; white-space: pre-wrap; break-inside: avoid; }
pre code { background: none; padding: 0; }
blockquote { margin: 6pt 0; padding: 4pt 10pt; border-left: 3pt solid #257de0; background: #f5f9fe; }
hr { border: 0; border-top: 0.75pt solid #c9d3de; margin: 12pt 0; }
a { color: #1a5fb4; text-decoration: none; }
"""


def inline(t: str) -> str:
    codes = []
    t = re.sub(r"`([^`]+)`", lambda m: codes.append(m.group(1)) or f"\x00{len(codes) - 1}\x00", t)
    t = html.escape(t, quote=False)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    return re.sub("\x00(\\d+)\x00", lambda m: f"<code>{html.escape(codes[int(m.group(1))])}</code>", t)


def convert(md: str) -> str:
    lines, out, i = md.splitlines(), [], 0
    stack: list[tuple[int, str]] = []          # open lists: (indent, tag)

    def close_lists(to_indent=-1):
        while stack and stack[-1][0] > to_indent:
            out.append(f"</li></{stack.pop()[1]}>")

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```"):
            close_lists(); i += 1; buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i]); i += 1
            out.append("<pre><code>" + html.escape("\n".join(buf)) + "</code></pre>"); i += 1; continue
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            if not stack:
                close_lists()
            cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]
            rows = ["<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in cells(ln)) + "</tr>"]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cells(lines[i])) + "</tr>"); i += 1
            out.append("".join(rows) + "</table>"); continue
        m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", ln)
        if m:
            ind, tag = len(m.group(1)), ("ol" if m.group(2)[0].isdigit() else "ul")
            if stack and ind == stack[-1][0] and stack[-1][1] == tag:
                out.append("</li><li>")
            elif stack and ind <= stack[-1][0]:
                close_lists(ind)
                if stack and stack[-1][0] == ind:
                    out.append("</li><li>")
                else:
                    out.append(f"<{tag}><li>"); stack.append((ind, tag))
            else:
                out.append(f"<{tag}><li>"); stack.append((ind, tag))
            out.append(inline(m.group(3))); i += 1; continue
        if not s:
            i += 1
            nxt = next((l for l in lines[i:] if l.strip()), "")
            if stack and (nxt.startswith(" ") and not nxt.lstrip().startswith(">")):
                continue                           # blank line inside a list item
            close_lists(); continue
        if stack and ln.startswith(" "):
            out.append(" " + inline(s)); i += 1; continue     # continuation of a list item
        close_lists()
        if h := re.match(r"^(#{1,4})\s+(.*)$", s):
            n = len(h.group(1)); out.append(f"<h{n}>{inline(h.group(2))}</h{n}>")
        elif s in ("---", "***"):
            out.append("<hr>")
        elif s.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip()[1:].strip()); i += 1
            out.append("<blockquote>" + convert("\n".join(buf)) + "</blockquote>")
            continue
        else:
            buf = [s]; i += 1
            while i < len(lines) and lines[i].strip() and not re.match(r"^\s*([-*]|\d+\.|#|\||>|```)", lines[i]):
                buf.append(lines[i].strip()); i += 1
            out.append(f"<p>{inline(' '.join(buf))}</p>"); continue
        i += 1
    close_lists()
    return "\n".join(out)


def to_pdf(src: Path, dst: Path):
    from playwright.sync_api import sync_playwright
    body = convert(src.read_text(encoding="utf-8"))
    doc = f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.set_content(doc, wait_until="load")
        pg.pdf(path=str(dst), format="A4", print_background=True, display_header_footer=True,
               header_template="<span></span>",
               footer_template="<div style='font:8pt Segoe UI,Arial;color:#888;width:100%;text-align:center'>"
                               "AgentPassport · Team Kadhai Paneer · page <span class='pageNumber'></span> of <span class='totalPages'></span></div>",
               margin={"top": "16mm", "bottom": "18mm", "left": "15mm", "right": "15mm"})
        b.close()


if __name__ == "__main__":
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".pdf")
    to_pdf(src, dst)
    print("wrote", dst)
