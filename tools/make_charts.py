"""Slide charts from results/*.json -> finals/charts/*.svg (plain SVG, no extra dependencies).

    python -m tools.make_charts

Every number comes from the result files written by eval.evaluate and eval.ablate; nothing is typed in by hand.
"""
from __future__ import annotations

import json
import math
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "finals" / "charts"

INK, INK2, GRID, SURF = "#191919", "#666666", "#e6e6e6", "#ffffff"
OURS, RULES, NEUTRAL = "#257de0", "#f47230", "#b5b5b5"
FONT = "font-family='Segoe UI, Helvetica, Arial, sans-serif'"


def _svg(w: int, h: int, title: str, subtitle: str, body: str, legend: str = "") -> str:
    return (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}' width='{w}' height='{h}' {FONT}>"
            f"<rect width='{w}' height='{h}' fill='{SURF}'/>"
            f"<text x='32' y='44' font-size='24' font-weight='600' fill='{INK}'>{escape(title)}</text>"
            f"<text x='32' y='72' font-size='15' fill='{INK2}'>{escape(subtitle)}</text>{legend}{body}</svg>")


def _legend(items: list[tuple[str, str]], x: int, y: int) -> str:
    out = ""
    for label, color in items:
        out += (f"<rect x='{x}' y='{y - 11}' width='14' height='14' rx='3' fill='{color}'/>"
                f"<text x='{x + 20}' y='{y + 1}' font-size='14' fill='{INK2}'>{escape(label)}</text>")
        x += 34 + 8 * len(label)
    return out


def _bar(x: float, y: float, w: float, h: float, color: str) -> str:
    """Horizontal bar, square at the baseline, 4px rounded at the data end."""
    w = max(w, 2.0)
    r = min(4.0, w / 2, h / 2)
    return (f"<path d='M{x},{y} H{x + w - r} Q{x + w},{y} {x + w},{y + r} V{y + h - r} "
            f"Q{x + w},{y + h} {x + w - r},{y + h} H{x} Z' fill='{color}'/>")


def hbar(rows: list[tuple[str, float, str, str]], title: str, subtitle: str, *, log: bool = False,
         vmax: float | None = None, ticks: list[tuple[float, str]] | None = None, legend: str = "",
         label_w: int = 250) -> str:
    """rows: (label, value, color, value_text)."""
    W, top, rh, gap = 960, 110 if legend else 96, 34, 14
    x0, x1 = 32 + label_w, W - 130
    H = top + len(rows) * (rh + gap) + 40
    vmax = vmax or max(v for _, v, _, _ in rows)
    lo = 1.0

    def sx(v: float) -> float:
        if log:
            return x0 + (math.log10(max(v, lo)) - math.log10(lo)) / (math.log10(vmax) - math.log10(lo)) * (x1 - x0)
        return x0 + v / vmax * (x1 - x0)

    body = ""
    for tv, tl in ticks or []:
        tx = sx(tv)
        body += (f"<line x1='{tx:.1f}' x2='{tx:.1f}' y1='{top - 8}' y2='{H - 34}' stroke='{GRID}'/>"
                 f"<text x='{tx:.1f}' y='{H - 14}' font-size='13' fill='{INK2}' text-anchor='middle'>{escape(tl)}</text>")
    for i, (lab, v, col, vt) in enumerate(rows):
        y = top + i * (rh + gap)
        body += (f"<text x='{x0 - 12}' y='{y + rh / 2 + 5}' font-size='16' fill='{INK}' text-anchor='end'>{escape(lab)}</text>"
                 + _bar(x0, y, sx(v) - x0, rh, col)
                 + f"<text x='{sx(v) + 10:.1f}' y='{y + rh / 2 + 5}' font-size='16' font-weight='600' fill='{INK}'>{escape(vt)}</text>")
    body += f"<line x1='{x0}' x2='{x0}' y1='{top - 8}' y2='{H - 34}' stroke='{INK2}'/>"
    return _svg(W, H, title, subtitle, body, legend)


def grouped(groups: list[str], series: list[tuple[str, str, list[float]]], title: str, subtitle: str) -> str:
    """Vertical grouped bars on a 0-1 scale."""
    W, H, top, bot = 960, 500, 140, 70
    x0, x1 = 80, W - 40
    ph = H - top - bot
    gw = (x1 - x0) / len(groups)
    bw = min(64, (gw - 40) / len(series))
    body = ""
    for t in (0, .25, .5, .75, 1):
        y = top + ph * (1 - t)
        body += (f"<line x1='{x0}' x2='{x1}' y1='{y:.1f}' y2='{y:.1f}' stroke='{GRID}'/>"
                 f"<text x='{x0 - 10}' y='{y + 5:.1f}' font-size='13' fill='{INK2}' text-anchor='end'>{t:.2f}</text>")
    for gi, g in enumerate(groups):
        cx = x0 + gw * gi + gw / 2
        start = cx - (bw * len(series) + 2 * (len(series) - 1)) / 2
        for si, (_, col, vals) in enumerate(series):
            v = vals[gi]
            h = max(ph * v, 2)
            x, y = start + si * (bw + 2), top + ph - h
            r = min(4, h / 2)
            body += (f"<path d='M{x},{top + ph} V{y + r} Q{x},{y} {x + r},{y} H{x + bw - r} Q{x + bw},{y} {x + bw},{y + r} "
                     f"V{top + ph} Z' fill='{col}'/>"
                     f"<text x='{x + bw / 2:.1f}' y='{y - 8:.1f}' font-size='15' font-weight='600' fill='{INK}' text-anchor='middle'>{v:.2f}</text>")
        body += f"<text x='{cx:.1f}' y='{H - bot + 26}' font-size='15' fill='{INK}' text-anchor='middle'>{escape(g)}</text>"
    body += f"<line x1='{x0}' x2='{x1}' y1='{top + ph}' y2='{top + ph}' stroke='{INK2}'/>"
    leg = _legend([(n, c) for n, c, _ in series], 32, 100)
    return _svg(W, H, title, subtitle, body, leg)


def inr(v: float) -> str:
    if v >= 1e7:
        return f"₹{v / 1e7:.2f} crore"
    if v >= 1e5:
        return f"₹{v / 1e5:.2f} lakh"
    return f"₹{v:,.0f}"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cv = json.loads((RES / "results_cv.json").read_text(encoding="utf-8"))
    ab = json.loads((RES / "ablation.json").read_text(encoding="utf-8"))
    m, r = cv["model"], cv["rule_baseline"]
    n = m.get("n", "?")
    charts = {}

    charts["cost_per_1000"] = hbar(
        [("AgentPassport", m["cost_per_1000"], OURS, inr(m["cost_per_1000"])),
         ("Rules baseline", r["cost_per_1000"], RULES, inr(r["cost_per_1000"])),
         ("Allow everything", m["cost_allow_all"], NEUTRAL, inr(m["cost_allow_all"]))],
        "Expected fraud + friction cost per 1,000 sessions",
        f"Brief's cost matrix, 5-fold CV on {n} sessions · log scale (each gridline is 10×)",
        log=True, vmax=m["cost_allow_all"] * 1.6,
        ticks=list(zip([10 ** k for k in range(1, 8)], ["₹10", "₹100", "₹1k", "₹10k", "₹1 lakh", "₹10 lakh", "₹1 crore"])), label_w=190)

    groups = ["Macro-F1", "Hard-mode F1", "LLM-agent recall", "Bot recall"]
    charts["f1_vs_rules"] = grouped(
        groups,
        [("AgentPassport", OURS, [m["macro_f1"], m["hard_mode_macro_f1"], m["recall"]["llm_agent"], m["recall"]["scripted_bot"]]),
         ("Rules baseline", RULES, [r["macro_f1"], r["hard_mode_macro_f1"], r["recall"]["llm_agent"], r["recall"]["scripted_bot"]])],
        "Who is acting: human, scripted bot or LLM agent",
        f"5-fold CV on {n} sessions; hard mode = {m['n_hard']} sessions built to mimic humans")

    abl = ab["ablation"]
    order = sorted(abl.items(), key=lambda kv: kv[1]["cost_per_1000"])
    charts["ablation_cost"] = hbar(
        [({"full": "Full system"}.get(k, k.replace(" (model + cost only)", "")), v["cost_per_1000"], OURS if k == "full" else NEUTRAL, inr(v["cost_per_1000"]))
         for k, v in order],
        "What each trust pillar is worth",
        "Cost per 1,000 sessions when one pillar is removed (blue = full system)",
        ticks=[(x, inr(x)) for x in (0, 1000, 2000, 3000, 4000)], vmax=4400)

    names = {"account_takeover": "Account takeover", "account_takeover_agent": "Takeover via agent",
             "giftcard_cashout": "Gift-card cash-out", "mule_payee": "Mule payee",
             "out_of_scope": "Agent broke its mandate", "prompt_injected_payee": "Prompt-injected payee"}
    typ = cv["by_typology"]
    rows = [(f"{names[k]} (n={typ[k]['n']})", typ[k]["flagged_rate"] * 100, OURS, f"{typ[k]['flagged_rate'] * 100:.0f}%")
            for k in names if k in typ]
    if "none" in typ:
        rows.append((f"Legit sessions flagged (n={typ['none']['n']})", typ["none"]["flagged_rate"] * 100, NEUTRAL,
                     f"{typ['none']['flagged_rate'] * 100:.1f}%"))
    charts["typology_catch"] = hbar(rows, "Fraud caught, by typology",
                                    "Share of sessions sent to step-up, hold or block · 5-fold CV",
                                    vmax=100, ticks=[(x, f"{x}%") for x in (0, 25, 50, 75, 100)], label_w=300)

    for name, svg in charts.items():
        (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")
        print("wrote", (OUT / f"{name}.svg").relative_to(ROOT))


if __name__ == "__main__":
    main()
