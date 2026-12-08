"""The web interface of Hidden API Finder.   python -m demo.ui     then open http://127.0.0.1:8900

Type a URL and a value (the needle), click Run, and watch the layers light up. Options cover everything the command
line does: browser step, read-only clicks, field-name search, terms-of-use reading. Example buttons: a local demo shop
(safe, nothing real is touched) and a few real sites that allow polite access.
Runs only on your computer (127.0.0.1). The robots.txt gate applies to every URL you type, exactly as in the CLI.
"""
import json
import os
import threading
import webbrowser
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from demo import shop
from finder import config, l3_network
from finder.triage import triage

LABELS = [("L0", "robots.txt gate"), ("L1", "Raw HTML"), ("L2", "Embedded JSON"),
          ("L3", "Hidden API (browser network log)"), ("L4", "A browser is needed")]

# For each verdict: the state of L0..L4. found = this is the answer, miss = looked, not there, ok = passed,
# stop = refused, skip = not reached or not needed.
STATES = {
    "refused":   ["stop", "skip", "skip", "skip", "skip"],
    "blocked":   ["stop", "skip", "skip", "skip", "skip"],
    "login_wall": ["stop", "skip", "skip", "skip", "skip"],
    "api_forbidden": ["ok", "miss", "miss", "stop", "skip"],
    "api_direct": ["ok", "skip", "skip", "found", "skip"],
    "error":     ["ok", "skip", "skip", "skip", "skip"],
    "L1":        ["ok", "found", "skip", "skip", "skip"],
    "L2":        ["ok", "miss", "found", "skip", "skip"],
    "L3":        ["ok", "miss", "miss", "found", "skip"],
    "L3_post":   ["ok", "miss", "miss", "found", "skip"],
    "L4":        ["ok", "miss", "miss", "miss", "found"],
    "not_found": ["ok", "miss", "miss", "miss", "miss"],
    "L3_L4":     ["ok", "miss", "miss", "skip", "skip"],       # the browser was not used
}
SHOP_URL = "http://127.0.0.1:8800"            # where the local demo shop really runs (set by main(), may differ)
GOOD = ["L1", "L2", "L3", "L3_post", "L4", "api_direct"]
MAX_CLICK_LINES = 6


def ladder(layer: str) -> list[dict]:
    states = STATES.get(layer, STATES["error"])
    return [{"id": i, "label": label, "state": state} for (i, label), state in zip(LABELS, states)]


def _clean_clicks(raw) -> list[str]:
    lines = raw if isinstance(raw, list) else str(raw or "").splitlines()
    return [str(line).strip()[:200] for line in lines if str(line).strip()][:MAX_CLICK_LINES]


def run_triage(payload: dict) -> tuple[int, dict]:
    url, needle = str(payload.get("url", "")).strip(), str(payload.get("needle", "")).strip()
    if not url.startswith(("http://", "https://")):
        return 400, {"error": "The URL must start with http:// or https://"}
    match = "key" if payload.get("match") == "key" else "value"
    clicks = _clean_clicks(payload.get("clicks"))
    show = bool(payload.get("show"))
    try:
        verdict = triage(url, needle, use_browser=bool(payload.get("browser")) or bool(clicks),
                         capture_fn=lambda u, n: l3_network.capture(u, n, headless=not show, mode=match, clicks=clicks),
                         match=match, clicks=clicks, check_terms=bool(payload.get("terms")))
    except ValueError as error:
        return 400, {"error": f"Bad needle: {error}"}
    except Exception as error:                                   # never leave the page waiting forever
        return 500, {"error": f"Unexpected error: {type(error).__name__}: {error}"}
    return 200, {**asdict(verdict), "ladder": ladder(verdict.layer)}


PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Hidden API Finder</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}body{font:16px/1.5 system-ui,Segoe UI,sans-serif;margin:0;background:#f5f6f8;color:#1c2330}
main{max-width:940px;margin:0 auto;padding:26px 18px 70px}h1{margin:0 0 4px;font-size:27px}
.sub{color:#5b6577;margin:0 0 20px}.card{background:#fff;border:1px solid #dde1e8;border-radius:12px;padding:18px;margin-bottom:16px}
label{display:block;font-weight:600;font-size:14px;margin:0 0 4px}
input[type=text],textarea{width:100%;padding:10px;border:1px solid #c5ccd8;border-radius:8px;font-size:15px;font-family:inherit}
textarea{height:64px;font-family:ui-monospace,Consolas,monospace;font-size:13px}
.row{display:grid;grid-template-columns:3fr 2fr;gap:14px;margin-bottom:12px}
.opts{display:grid;grid-template-columns:1fr 1fr;gap:6px 18px;margin:10px 0 12px;font-size:14px}
.opts label{font-weight:500;margin:0;display:flex;gap:7px;align-items:flex-start}.opts small{color:#5b6577;display:block}
button{background:#1f5fd6;color:#fff;border:0;border-radius:8px;padding:10px 22px;font-size:16px;font-weight:600;cursor:pointer}
button:disabled{opacity:.55;cursor:wait}
.ex{margin-top:14px}.ex h4{margin:12px 0 4px;font-size:13px;color:#5b6577;text-transform:uppercase;letter-spacing:.04em}
.ex button{background:#eef1f6;color:#1c2330;margin:3px 5px 0 0;font-weight:500;font-size:13px;padding:6px 10px}
.ex button:hover{background:#dfe6f3}
.step{display:flex;align-items:center;gap:10px;padding:7px 10px;border-radius:8px;margin-bottom:5px;background:#f3f5f8}
.step .dot{width:22px;height:22px;border-radius:50%;display:grid;place-items:center;color:#fff;font-size:13px;background:#9aa3b2}
.step.found{background:#e3f6e9}.step.found .dot{background:#1a9b4b}.step.miss .dot{background:#c98a00}
.step.stop{background:#fde8e8}.step.stop .dot{background:#d33}.step.ok .dot{background:#4b8bd6}
.step .tag{margin-left:auto;font-size:13px;color:#5b6577}
.good{border-color:#9fd8b3;background:#f3fbf6}.bad{border-color:#f0b4b4;background:#fff5f5}.neutral{background:#fffaf0;border-color:#ecd9a8}
.verdict{font-size:18px;font-weight:600;margin-bottom:8px}ul{padding-left:20px;margin:6px 0}
.warn{color:#8a5a00;font-size:14px}.note{color:#5b6577;font-size:14px}
pre.code{background:#101827;color:#e6edf7;padding:12px;border-radius:8px;overflow:auto;font-size:13px;white-space:pre;margin:6px 0}
.hidden{display:none}.bar{color:#fff;padding:3px 8px;border-radius:5px;margin:3px 0;font-size:13px}
.terms{border-left:4px solid #d33;padding:6px 12px;background:#fff;margin:8px 0}.terms.mentions,.terms.silent,.terms.no_link,.terms.unread{border-color:#c98a00}
.mini{background:#eef1f6;color:#1c2330;font-size:12px;padding:3px 8px;font-weight:500}
details{margin-top:12px;color:#34405a;font-size:14px}
@media(max-width:700px){.row,.opts{grid-template-columns:1fr}}
</style></head><body><main>
<h1>Hidden API Finder</h1>
<p class="sub">Which is the cheapest legal way to get a value from a web page? It checks robots.txt first, tries the layers from cheapest to most expensive, stops at the first that works, and hands you the code.</p>
<div class="card">
 <div class="row"><div><label for="url">Page URL</label><input type="text" id="url" value="__SHOP__/p/hidden"></div>
 <div><label for="needle">Needle (a value you can see on the page)</label><input type="text" id="needle" value="1499"></div></div>
 <div class="opts">
  <label><input type="checkbox" id="browser" checked><span>Use the browser if needed<small>looks for a hidden API (Chrome or Edge, a few seconds)</small></span></label>
  <label><input type="checkbox" id="show"><span>Show the browser window</span></label>
  <label><input type="checkbox" id="key"><span>The needle is a field name<small>find a JSON key such as tag_name, not a visible value</small></span></label>
  <label><input type="checkbox" id="terms"><span>Read the terms of use<small>one more request; quotes what they say about robots and scraping</small></span></label>
 </div>
 <label for="clicks">Read-only clicks first (optional, one CSS selector per line, max 3)</label>
 <textarea id="clicks" placeholder="#show"></textarea>
 <p class="note" style="margin:4px 0 12px">The tool clicks only what you name, and refuses anything that buys, signs in, deletes, submits a form or navigates to another page.</p>
 <button id="run">Run</button>
 <div class="ex" id="examples"></div>
</div>
<div id="out" class="hidden">
 <div class="card"><b>The ladder</b><div id="steps" style="margin-top:8px"></div></div>
 <div class="card" id="vbox"><div class="verdict" id="verdict"></div><div id="facts"></div><ul id="evidence"></ul><div id="speed"></div>
  <div id="terms"></div><div id="code"></div><div id="curl"></div><ul id="hints" class="note"></ul><ul id="warnings" class="warn"></ul></div>
</div>
<details><summary>What do the layers mean?</summary><ul>
<li><b>L0</b> robots.txt must allow the URL, otherwise nothing is downloaded. <b>refused</b>, <b>blocked</b> (a bot-protection page) and <b>login_wall</b> all mean: stop.</li>
<li><b>L1</b> the value is in the raw HTML: requests + BeautifulSoup. <b>L2</b> it is in JSON embedded in the page.</li>
<li><b>L3</b> a hidden API returns it: call that API directly, no browser. <b>api_direct</b>: the URL you typed already is an API.</li>
<li><b>L4</b> only a real browser can get it (last resort).</li></ul></details>
</main>
<script>
const $ = s => document.querySelector(s);
function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
const MARK = {found: "✓", miss: "–", stop: "✗", ok: "✓", skip: "·"};
const TAG = {found: "the answer", miss: "looked, not there", stop: "stopped", ok: "passed", skip: "not needed"};
const LOCAL = "__SHOP__";
const EXAMPLES = [
 ["Local demo shop (safe: nothing real is touched)", [
  ["L1: price in the HTML", LOCAL + "/p/static", "1499", {}],
  ["L2: price in embedded JSON", LOCAL + "/p/embedded", "1499", {}],
  ["L3: hidden API", LOCAL + "/p/hidden", "1499", {browser: 1}],
  ["L4: browser really needed", LOCAL + "/p/browseronly", "1499", {browser: 1}],
  ["Forbidden by robots.txt", LOCAL + "/private/page", "1499", {}],
  ["Behind a click (safe click)", LOCAL + "/p/click", "1499", {clicks: "#show"}],
  ["Buy button is refused", LOCAL + "/p/click", "1499", {clicks: "#buy\n#show"}],
  ["Price in cents (24.90 = 2490)", LOCAL + "/p/cents", "24.90", {}],
  ["Price split by tags", LOCAL + "/p/split", "24.90", {}],
  ["Field name, not a value", LOCAL + "/api/keys", "tag_name", {key: 1}],
  ["Bot-protection page", LOCAL + "/p/blocked", "1499", {}],
  ["Login wall", LOCAL + "/go-login", "1499", {}],
  ["Terms of use that forbid robots", LOCAL + "/p/withterms", "1499", {terms: 1}],
  ["Terms in French", LOCAL + "/p/withterms-fr", "1499", {terms: 1}],
 ]],
 ["Real sites that allow polite access", [
  ["Book price (static HTML)", "http://books.toscrape.com/", "£51.77", {}],
  ["Quotes in a script variable", "http://quotes.toscrape.com/js/", "process of our thinking", {}],
  ["Infinite scroll = hidden API", "http://quotes.toscrape.com/scroll", "process of our thinking", {browser: 1}],
  ["Needs a click on a year", "https://www.scrapethissite.com/pages/ajax-javascript/", "Spotlight", {clicks: ".year-link"}],
  ["A JSON API field name", "https://api.github.com/repos/psf/requests/releases/latest", "tag_name", {key: 1}],
  ["BBC + quotes from its terms", "https://www.bbc.com/news", "BBC News", {terms: 1}],
  ["Wikipedia (its terms page is off limits to robots)", "https://en.wikipedia.org/wiki/Python_(programming_language)", "Guido van Rossum", {terms: 1}],
  ["A JSON API value", "https://pokeapi.co/api/v2/pokemon/ditto", "limber", {}],
 ]],
 ["Real sites where the tool must STOP", [
  ["Google search (robots.txt)", "https://www.google.com/search?q=web+scraping", "web scraping", {}],
  ["lobste.rs (robots.txt)", "https://lobste.rs/", "Lobsters", {}],
  ["NYTimes (captcha wall)", "https://www.nytimes.com/", "New York Times", {}],
  ["Cloudflare test page", "https://www.scrapingcourse.com/cloudflare-challenge", "Cloudflare", {}],
 ]],
];
function fill(url, needle, o) {
  $("#url").value = url; $("#needle").value = needle; $("#browser").checked = !!o.browser;
  $("#key").checked = !!o.key; $("#terms").checked = !!o.terms; $("#clicks").value = o.clicks || ""; $("#show").checked = false;
}
(function () {
  const box = $("#examples"); box.append(el("p", "Examples (click one, then Run):", "note"));
  EXAMPLES.forEach(([title, items]) => {
    box.append(el("h4", title));
    items.forEach(([label, url, needle, o]) => {
      const b = el("button", label); b.type = "button"; b.onclick = () => { fill(url, needle, o); run(); }; box.append(b);
    });
  });
})();
$("#run").onclick = run;
async function run() {
  const btn = $("#run"); btn.disabled = true; btn.textContent = "Running... (a browser run takes 10-30 seconds)";
  $("#out").classList.add("hidden");
  try {
    const res = await fetch("/run", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({
      url: $("#url").value, needle: $("#needle").value, browser: $("#browser").checked, show: $("#show").checked,
      match: $("#key").checked ? "key" : "value", terms: $("#terms").checked, clicks: $("#clicks").value})});
    show(await res.json(), res.ok);
  } catch (e) { show({error: "Could not reach the tool: " + e}, false); }
  btn.disabled = false; btn.textContent = "Run";
}
function codeBlock(parent, title, text) {
  parent.append(el("p", title, "note"));
  const copy = el("button", "Copy", "mini"); copy.type = "button";
  copy.onclick = () => { navigator.clipboard.writeText(text); copy.textContent = "Copied"; };
  parent.append(copy, el("pre", text, "code"));
}
function show(d, ok) {
  $("#out").classList.remove("hidden");
  const steps = $("#steps"); steps.replaceChildren();
  (d.ladder || []).forEach(s => {
    const row = el("div", undefined, "step " + s.state);
    row.append(el("div", MARK[s.state], "dot"), el("b", s.id + "  " + s.label), el("span", TAG[s.state], "tag"));
    steps.append(row);
  });
  const good = ["L1", "L2", "L3", "L3_post", "L4", "api_direct"].includes(d.layer);
  const stop = ["refused", "blocked", "login_wall"].includes(d.layer);
  const forbidden = ok && d.terms_verdict === "prohibits";            // data found, but the terms say no: amber, not green
  $("#vbox").className = "card " + (!ok ? "bad" : (good && !forbidden) ? "good" : stop ? "bad" : "neutral");
  $("#verdict").textContent = ok ? d.recommendation : d.error;
  const facts = $("#facts"); facts.replaceChildren();
  if (ok && d.endpoint && (d.layer === "L3" || d.layer === "L3_post")) {
    const p = el("p"); p.append("Hidden API: ", el("code", d.method + " " + d.endpoint));
    p.append(el("br"), "Headers needed: ", el("code", Object.keys(d.headers || {}).join(", ") || "none")); facts.append(p);
  }
  if (ok && d.selector) { const p = el("p"); p.append("CSS selector: ", el("code", d.selector)); facts.append(p); }
  if (ok && d.json_path) { const p = el("p"); p.append("JSON path: ", el("code", d.json_path)); facts.append(p); }
  if (ok) facts.append(el("p", "Requests used: " + d.requests_used, "note"));
  const ev = $("#evidence"); ev.replaceChildren(); (d.evidence || []).forEach(t => ev.append(el("li", t)));
  const sp = $("#speed"); sp.replaceChildren();
  if (ok && d.speedup) {
    const b = d.browser_seconds, r = d.replay_seconds;
    const w = el("div", "Browser: " + b.toFixed(2) + " s", "bar"); w.style.width = "100%"; w.style.background = "#d33";
    const f = el("div", "Direct call: " + (r * 1000).toFixed(0) + " ms", "bar"); f.style.width = Math.max(14, 100 * r / b) + "%"; f.style.background = "#1a9b4b";
    sp.append(w, f);
  }
  const tb = $("#terms"); tb.replaceChildren();
  if (ok && d.terms_verdict) {
    const names = {prohibits: "The terms appear to FORBID automated collection", mentions: "The terms mention automated access",
                   silent: "Nothing about automated access found (that is not permission)", unread: "The terms were not read",
                   no_link: "No terms-of-use link found"};
    const box = el("div", undefined, "terms " + d.terms_verdict);
    box.append(el("b", "Terms of use: " + (names[d.terms_verdict] || d.terms_verdict)));
    if (d.terms_url) box.append(el("div", d.terms_url, "note"));
    (d.terms || []).forEach(t => box.append(el("div", "“" + t + "”")));
    box.append(el("div", "Not legal advice: a person must read the terms.", "note")); tb.append(box);
  }
  const code = $("#code"); code.replaceChildren();
  if (ok && d.python_code) codeBlock(code, "Ready-to-run Python:", d.python_code);
  const curl = $("#curl"); curl.replaceChildren();
  if (ok && d.curl) codeBlock(curl, "The same call with curl (bash):", d.curl);
  const hints = $("#hints"); hints.replaceChildren();
  if (ok && d.params && d.params.length) hints.append(el("li", "Paging parameters in the API address: " + d.params.join(", ")));
  (ok && d.alternatives || []).forEach(t => hints.append(el("li", t)));
  const wn = $("#warnings"); wn.replaceChildren(); (d.warnings || []).forEach(t => wn.append(el("li", t)));
  $("#vbox").scrollIntoView({behavior: "smooth", block: "nearest"});
}
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    lock = threading.Lock()                       # one browser at a time

    def log_message(self, *args):
        pass

    def _send(self, status, body, content_type):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE.replace("__SHOP__", SHOP_URL), "text/html; charset=utf-8")
        elif self.path == "/version":
            self._send(200, json.dumps({"version": config.VERSION}), "application/json")
        else:
            self._send(404, "not found", "text/plain")

    def do_POST(self):
        if self.path != "/run":
            return self._send(404, "not found", "text/plain")
        # Only our own page may use this: another website must not be able to make your computer fetch URLs.
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in hosts or (origin and origin not in {f"http://{h}" for h in hosts}):
            return self._send(403, json.dumps({"error": "forbidden origin"}), "application/json")
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._send(415, json.dumps({"error": "JSON only"}), "application/json")
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            return self._send(400, json.dumps({"error": "bad request"}), "application/json")
        with self.lock:
            status, body = run_triage(payload)
        self._send(status, json.dumps(body, ensure_ascii=False), "application/json")


def start(port: int = 8900):
    class QuietServer(ThreadingHTTPServer):
        # On Windows SO_REUSEADDR lets a SECOND server bind a port that is already in use (an old copy keeps answering
        # with old code). Without it the second start fails and we pick the next port.
        allow_reuse_address = os.name != "nt"

        def handle_error(self, request, client_address):
            pass

    server = QuietServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _first_free(starter, first_port: int):
    """Start a server on the first free port from first_port (an old copy may still hold the usual one)."""
    for port in range(first_port, first_port + 10):
        try:
            return starter(port)
        except OSError:
            continue
    raise OSError(f"no free port between {first_port} and {first_port + 9}")


if __name__ == "__main__":
    global_shop, SHOP_URL = _first_free(shop.start, 8800)
    print(f"Demo shop on {SHOP_URL}")
    server, url = _first_free(start, 8900)
    print(f"Hidden API Finder on {url}   (Ctrl+C to stop)", flush=True)
    webbrowser.open(url)
    threading.Event().wait()
