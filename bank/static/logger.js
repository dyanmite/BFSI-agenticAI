// AgentPassport telemetry logger. Records HOW the page is used, never WHAT is typed:
// no key identities and no field values leave the page, only timings, lengths and event types.
(() => {
  const q = [];
  const now = () => Date.now();
  const fieldOf = el => (el && (el.dataset.field || el.id)) || "other";
  const push = e => q.push(Object.assign({ ts: now() }, e));

  // client fingerprint (only coarse booleans/counts are used by the scorer)
  const client = {
    ua: navigator.userAgent, webdriver: !!navigator.webdriver,
    plugins: (navigator.plugins || []).length, langs: (navigator.languages || []).length,
    hw: navigator.hardwareConcurrency || 0, viewport: [innerWidth, innerHeight],
    tz: Intl.DateTimeFormat().resolvedOptions().timeZone
  };
  push({ type: "page_view", page: location.pathname });

  let lastMove = 0;
  addEventListener("pointermove", e => {
    const t = now();
    if (t - lastMove < 30) return;
    lastMove = t;
    push({ type: "pointer", kind: "move", x: e.clientX, y: e.clientY, is_trusted: e.isTrusted });
  }, { passive: true });
  addEventListener("pointerdown", e => push({ type: "pointer", kind: "down", x: e.clientX, y: e.clientY, is_trusted: e.isTrusted }));
  addEventListener("pointerup", e => push({ type: "pointer", kind: "up", x: e.clientX, y: e.clientY, is_trusted: e.isTrusted }));
  addEventListener("click", e => {
    const r = e.target.getBoundingClientRect ? e.target.getBoundingClientRect() : null;
    const d = r && r.width ? Math.hypot(e.clientX - (r.left + r.width / 2), e.clientY - (r.top + r.height / 2)) : -1;
    push({ type: "click", target: e.target.id || e.target.tagName, x: e.clientX, y: e.clientY,
           is_trusted: e.isTrusted, centroid_dist_px: Math.round(d * 10) / 10 });
  }, true);

  const down = {}; let lastUp = 0; const keysSeen = {};
  addEventListener("keydown", e => {
    if (down[e.code]) return;
    down[e.code] = now();
    const f = fieldOf(e.target); keysSeen[f] = (keysSeen[f] || 0) + 1;
  }, true);
  addEventListener("keyup", e => {
    const t = now(), d0 = down[e.code];
    if (!d0) return;
    delete down[e.code];
    push({ type: "keystroke", field: fieldOf(e.target), dwell_ms: t - d0,
           flight_ms: lastUp ? d0 - lastUp : -1, is_trusted: e.isTrusted });
    lastUp = t;
  }, true);
  addEventListener("input", e => {
    const el = e.target, f = fieldOf(el);
    push({ type: "input", field: f, input_type: e.inputType || "other",
           len: (el.value || "").length, keys_seen: keysSeen[f] || 0 });
  }, true);
  addEventListener("paste", e => push({ type: "paste", field: fieldOf(e.target) }), true);
  addEventListener("focusin", e => { keysSeen[fieldOf(e.target)] = 0; push({ type: "focus", field: fieldOf(e.target) }); }, true);
  addEventListener("scroll", () => push({ type: "scroll" }), { passive: true });
  document.addEventListener("visibilitychange", () => push({ type: "visibility" }));

  // An agent that sets values programmatically fires no input event at all. Detect non-empty
  // fields at submit that never produced one.
  const touched = new Set();
  addEventListener("input", e => touched.add(fieldOf(e.target)), true);
  document.addEventListener("submit", e => {
    for (const el of e.target.querySelectorAll("input,select,textarea")) {
      const f = fieldOf(el);
      if (el.type !== "hidden" && el.tagName !== "SELECT" && el.value && !touched.has(f))
        push({ type: "input", field: f, input_type: "other", len: el.value.length, keys_seen: keysSeen[f] || 0 });
    }
    push({ type: "form_submit", form: e.target.id || "form" });
    // Deliver telemetry BEFORE the form posts, so the payment is scored on complete evidence.
    e.preventDefault();
    const form = e.target;
    flush(false).finally(() => HTMLFormElement.prototype.submit.call(form));
  }, true);

  let sentClient = false;
  function flush(beacon) {
    if (!q.length && sentClient) return Promise.resolve();
    const body = JSON.stringify({ events: q.splice(0), client: sentClient ? null : client });
    sentClient = true;
    if (beacon && navigator.sendBeacon) {
      navigator.sendBeacon("/api/events", new Blob([body], { type: "application/json" }));
      return Promise.resolve();
    }
    return fetch("/api/events", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true }).catch(() => {});
  }
  setInterval(() => flush(false), 1000);
  addEventListener("pagehide", () => flush(true));
})();
