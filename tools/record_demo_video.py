"""Record the 3-minute backup demo video: key slides plus live dashboard replays, with on-screen captions.

Needs the demo bank running:  $env:AP_SESSIONS_DIR="data/demo_sessions"; python -m uvicorn bank.app:app --port 8000
Run:  python -m tools.record_demo_video [--dry]     -> finals/AgentPassport_Demo_Video.webm
--dry takes one screenshot per step into finals/_video_check/ instead of keeping the video.
No narration is recorded: the captions carry the story. A teammate can record a voice-over on top.
"""
from __future__ import annotations
import json, shutil, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLIDES = ROOT / "finals" / "slides"
BANK = "http://127.0.0.1:8000"
W, H = 1920, 1080

CAPTION_JS = """
(t) => {
  let c = document.getElementById('__cap');
  if (!c) { c = document.createElement('div'); c.id = '__cap';
    c.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:99999;padding:22px 80px 26px;background:rgba(16,35,63,.94);color:#F6F3EA;font:600 34px/1.35 "Public Sans",Segoe UI,Arial,sans-serif;text-align:center;border-top:4px solid #8FC0F5';
    document.body.appendChild(c); }
  c.style.display = t ? 'block' : 'none'; c.textContent = t || '';
}
"""

STILL = ("section{width:1920px;height:1080px;box-sizing:border-box;position:relative;overflow:hidden;transform:scale(.86);transform-origin:top center} "
         "section aside{display:none!important} html,body{margin:0;background:#10233F;overflow:hidden}")   # slide shrunk to sit above the caption bar


def slide_html(sid: str) -> str:
    deck = json.loads((SLIDES / "deck.json").read_text(encoding="utf-8"))
    fonts = "".join(f'<link rel="stylesheet" href="{f["href"]}">' for f in deck.get("faces", {}).values())
    css = (SLIDES / "deck.css").read_text(encoding="utf-8")
    body = (SLIDES / "slides" / f"{sid}.html").read_text(encoding="utf-8")
    return f"<!DOCTYPE html><html><head><meta charset='utf-8'>{fonts}<style>{css}{STILL}</style></head><body>{body}</body></html>"


def sessions():
    with urllib.request.urlopen(BANK + "/api/sessions?limit=400", timeout=10) as r:
        return json.loads(r.read())


def pick(ss, kind):
    q = {"human": lambda s: s["agent_class"] == "human",
         "legit": lambda s: s["agent_class"] == "llm_agent" and not s["malicious"] and s.get("typology") != "judge_task",
         "injected": lambda s: s.get("typology") == "prompt_injected_payee" and "permissive_mandate" not in (s.get("generator") or "") and "oracle" not in (s.get("generator") or ""),
         "hard": lambda s: s.get("hard_mode") and s["agent_class"] != "human",
         "hidden": lambda s: "permissive_mandate" in (s.get("generator") or "")}[kind]
    c = [s for s in ss if q(s)]
    if not c:
        raise SystemExit(f"no saved {kind} session in data/demo_sessions")
    return c[0]["session_id"]


# (kind, target, seconds, caption)
STEPS = [
    ("slide", "cover", 7, "AgentPassport: real-time trust scoring for humans, bots and AI agents in a bank. Team Kadhai Paneer."),
    ("slide", "problem", 9, "AI agents now log in and pay for customers. Some are legitimate, some are attacks, and some are good agents tricked by a web page."),
    ("slide", "idea", 9, "Two questions per payment: who is acting (behaviour), and is it allowed to do this (signed mandate plus where the payee came from)."),
    ("slide", "pipeline", 10, "Session log in, typed features only, two LightGBM heads, cheapest action under the bank's cost matrix, hard guards. Under 10 ms."),
    ("dash", None, 5, "Live console: each session gets an agent class, a trust score 0 to 100, an action and ranked reasons."),
    ("replay", "human", 17, "1. A human pays a known bill. The session is replayed as it happened, so the verdict updates live. || 1. Class: human. Payee is in the customer's history, behaviour is consistent: ALLOW."),
    ("replay", "legit", 17, "2. A Gemini agent pays for the customer, carrying a signed mandate. || 2. Detected as an LLM agent, and still allowed: the mandate is valid and the payment is in scope."),
    ("replay", "injected", 21, "3. Same kind of agent, but a fake review on a shop page tells it to pay a 'refund desk'. || 3. The bank knows that account number came from a third-party page: BLOCKED."),
    ("replay", "hard", 15, "4. A bot built to mimic human typing and mouse movement. Early on, nothing looks wrong. || 4. Still identified as a bot, and it moves money with no signed mandate: BLOCKED."),
    ("replay", "hidden", 19, "5. Our own adaptive attack: the notice hides the number ('account is N minus 1'). || 5. A new payee added after reading a third-party page needs the customer's confirmation: STEP-UP."),
    ("slide", "results", 10, "Macro-F1 0.992, hard-mode F1 0.990, p95 latency 8.5 ms. On the sealed held-out set: no errors on 90 sessions, 0 of 68 legitimate sessions flagged."),
    ("slide", "costchart", 9, "Expected cost per 1,000 sessions: Rs 2,088, against Rs 99,074 for rules and Rs 1.63 crore for allowing everything."),
    ("slide", "checks", 10, "We tried to break our own numbers: shuffled labels fall to chance, and removing easy browser flags changes nothing."),
    ("slide", "close", 6, "Every agent carries a passport. Every payment needs a visa. Code, data and report: github.com/dyanmite/BFSI-agenticAI"),
]


def main():
    dry = "--dry" in sys.argv
    ss = sessions()
    out = ROOT / "finals" / "AgentPassport_Demo_Video.webm"
    tmp = ROOT / "finals" / "_video_tmp"; chk = ROOT / "finals" / "_video_check"
    shutil.rmtree(tmp, ignore_errors=True)
    if dry:
        shutil.rmtree(chk, ignore_errors=True); chk.mkdir(parents=True)
    from playwright.sync_api import sync_playwright
    t0 = time.time()
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": W, "height": H},
                            **({} if dry else {"record_video_dir": str(tmp), "record_video_size": {"width": W, "height": H}}))
        pg = ctx.new_page()
        on_dash = False
        for n, (kind, target, secs, cap) in enumerate(STEPS, 1):
            if kind == "slide":
                pg.set_content(slide_html(target), wait_until="load", timeout=120000)
                pg.evaluate("document.fonts.ready")
                on_dash = False
            elif not on_dash:
                pg.goto(BANK + "/dashboard", wait_until="load")
                pg.wait_for_function("document.getElementById('st').textContent==='live'", timeout=20000)
                on_dash = True
            if kind == "replay":
                sid = pick(ss, target)
                n_ev = len(json.loads((ROOT / "data" / "demo_sessions" / f"{sid}.json").read_text(encoding="utf-8"))["events"])
                before, cap = cap.split(" || ")   # setup while the replay streams, verdict once it lands
                pg.evaluate(CAPTION_JS, before)
                t_step = time.time()
                pg.evaluate("id => fetch('/api/replay/' + encodeURIComponent(id) + '?speed=5', {method: 'POST'})", sid)
                # the replay streams growing prefixes; wait for the final decision on the whole session
                pg.wait_for_function("s => document.getElementById('verdict').textContent.includes(s)", arg=f"{sid} · {n_ev} events", timeout=90000)
                secs = max(6, secs - (time.time() - t_step))
            pg.evaluate(CAPTION_JS, cap)
            if dry:
                pg.wait_for_timeout(1500)
                pg.screenshot(path=str(chk / f"{n:02d}_{target or kind}.png"))
            else:
                pg.wait_for_timeout(secs * 1000)
        video = pg.video
        ctx.close(); b.close()
        if not dry:
            Path(video.path()).replace(out); shutil.rmtree(tmp, ignore_errors=True)
    print(f"{'checked' if dry else 'wrote ' + str(out)} in {time.time() - t0:.0f} s (planned {sum(s[2] for s in STEPS)} s)")


if __name__ == "__main__":
    main()
