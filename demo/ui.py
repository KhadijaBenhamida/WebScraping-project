"""A visual page for the tool.   python -m demo.ui     then open http://127.0.0.1:8900

Type a URL and a value (the needle), click Run, and watch the layers light up. Buttons try the local demo shop.
Runs only on your computer (127.0.0.1). The robots.txt gate applies to every URL you type, exactly as in the CLI.
"""
import json
import threading
import webbrowser
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from demo import shop
from finder import l3_network
from finder.triage import triage

LABELS = [("L0", "robots.txt gate"), ("L1", "Raw HTML"), ("L2", "Embedded JSON"),
          ("L3", "Hidden API (browser network log)"), ("L4", "A browser is needed")]

# For each verdict: the state of L0..L4. found = this is the answer, miss = looked, not there, ok = passed,
# stop = refused, skip = not reached or not needed.
STATES = {
    "refused":   ["stop", "skip", "skip", "skip", "skip"],
    "api_forbidden": ["ok", "miss", "miss", "stop", "skip"],
    "api_direct": ["ok", "skip", "skip", "found", "skip"],
    "L3_post":   ["ok", "miss", "miss", "found", "skip"],
    "blocked":   ["stop", "skip", "skip", "skip", "skip"],
    "error":     ["ok", "skip", "skip", "skip", "skip"],
    "L1":        ["ok", "found", "skip", "skip", "skip"],
    "L2":        ["ok", "miss", "found", "skip", "skip"],
    "L3":        ["ok", "miss", "miss", "found", "skip"],
    "L4":        ["ok", "miss", "miss", "miss", "found"],
    "not_found": ["ok", "miss", "miss", "miss", "miss"],
    "L3_L4":     ["ok", "miss", "miss", "skip", "skip"],       # the browser was not used
}


def ladder(layer: str) -> list[dict]:
    states = STATES.get(layer, STATES["error"])
    return [{"id": i, "label": label, "state": state} for (i, label), state in zip(LABELS, states)]


def run_triage(payload: dict) -> tuple[int, dict]:
    url, needle = str(payload.get("url", "")).strip(), str(payload.get("needle", "")).strip()
    if not url.startswith(("http://", "https://")):
        return 400, {"error": "The URL must start with http:// or https://"}
    try:
        verdict = triage(url, needle, use_browser=bool(payload.get("browser")),
                         capture_fn=lambda u, n: l3_network.capture(u, n, headless=not payload.get("show")))
    except ValueError as error:
        return 400, {"error": f"Bad needle: {error}"}
    except Exception as error:                                   # never leave the page waiting forever
        return 500, {"error": f"Unexpected error: {type(error).__name__}: {error}"}
    return 200, {**asdict(verdict), "ladder": ladder(verdict.layer)}


PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Hidden API Finder</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}body{font:16px/1.5 system-ui,Segoe UI,sans-serif;margin:0;background:#f5f6f8;color:#1c2330}
main{max-width:860px;margin:0 auto;padding:28px 18px 60px}h1{margin:0 0 4px;font-size:26px}
.sub{color:#5b6577;margin:0 0 22px}.card{background:#fff;border:1px solid #dde1e8;border-radius:12px;padding:18px;margin-bottom:16px}
label{display:block;font-weight:600;font-size:14px;margin:0 0 4px}input[type=text]{width:100%;padding:10px;border:1px solid #c5ccd8;border-radius:8px;font-size:15px}
.row{display:flex;gap:12px;flex-wrap:wrap}.row>div{flex:1;min-width:220px}.opts{margin:12px 0;display:flex;gap:20px;flex-wrap:wrap;font-size:14px}
button{cursor:pointer;border:0;border-radius:8px;padding:10px 18px;font-size:15px;font-weight:600}
#run{background:#1f5fd6;color:#fff}#run:disabled{background:#8aa7de;cursor:wait}
.presets button{background:#eef1f6;color:#1c2330;margin:4px 6px 0 0;font-weight:500;font-size:14px}
.step{display:flex;align-items:center;gap:12px;padding:12px;border-radius:10px;border:1px solid #dde1e8;margin-bottom:8px;background:#fafbfc}
.dot{width:30px;height:30px;border-radius:50%;display:grid;place-items:center;font-weight:700;font-size:14px;background:#e3e7ee;color:#6b7587;flex:none}
.step b{flex:1;font-weight:600}.tag{font-size:13px;color:#5b6577}
.found{background:#e6f6ec;border-color:#8fd1a6}.found .dot{background:#1a9b4b;color:#fff}
.ok .dot{background:#9ad5b0;color:#0d5a2a}.miss .dot{background:#f1c9c9;color:#8a2323}.stop{background:#fdeaea;border-color:#e59a9a}.stop .dot{background:#d33;color:#fff}
.skip{opacity:.55}.verdict{font-size:18px;font-weight:600}.good{border-left:6px solid #1a9b4b}.bad{border-left:6px solid #d33}.neutral{border-left:6px solid #1f5fd6}
ul{margin:8px 0 0;padding-left:20px}li{margin:4px 0;word-break:break-word}code{background:#eef1f6;padding:1px 6px;border-radius:5px;font-size:14px;word-break:break-all}
.bar{height:22px;border-radius:6px;margin:6px 0;color:#fff;font-size:13px;line-height:22px;padding:0 8px;white-space:nowrap}
pre.code{background:#101827;color:#e6edf7;padding:12px;border-radius:8px;overflow:auto;font-size:13px;white-space:pre}.hidden{display:none}.warn{color:#8a5a00;font-size:14px}.note{color:#5b6577;font-size:14px}
</style></head><body><main>
<h1>Hidden API Finder</h1>
<p class="sub">Which is the cheapest way to get a value from a web page? It tries the layers from cheapest to most expensive and stops at the first that works.</p>
<div class="card">
 <div class="row"><div><label for="url">Page URL</label><input id="url" type="text" value="http://127.0.0.1:8800/p/hidden"></div>
 <div><label for="needle">Needle: a value you can see on the page</label><input id="needle" type="text" value="1499"></div></div>
 <div class="opts"><label><input type="checkbox" id="browser" checked> Use the browser if needed (L3 / L4)</label>
 <label><input type="checkbox" id="show"> Show the browser window</label></div>
 <button id="run">Run</button>
 <div class="presets"><p class="note" style="margin:14px 0 0">Local demo shop (safe, nothing real is scraped):</p>
 <button data-p="/p/static">Price in the HTML</button><button data-p="/p/embedded">Price in embedded JSON</button>
 <button data-p="/p/hidden">Price from a hidden API</button><button data-p="/p/browseronly">Price made by JavaScript</button>
 <button data-p="/private/page">Page forbidden by robots.txt</button></div>
</div>
<div id="out" class="hidden">
 <div class="card"><div id="steps"></div></div>
 <div class="card" id="vbox"><div class="verdict" id="verdict"></div><div id="facts"></div><ul id="evidence"></ul><div id="speed"></div><div id="code"></div><ul id="warnings" class="warn"></ul></div>
</div>
</main>
<script>
const $ = s => document.querySelector(s);
const MARK = {found: "✓", ok: "✓", miss: "✗", stop: "!", skip: "–"};
const TAG = {found: "FOUND HERE", ok: "passed", miss: "not here", stop: "REFUSED", skip: "not reached"};
function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
document.querySelectorAll("[data-p]").forEach(b => b.onclick = () => {
  $("#url").value = "http://127.0.0.1:8800" + b.dataset.p; $("#needle").value = "1499"; run(); });
$("#run").onclick = run;
async function run() {
  const btn = $("#run"); btn.disabled = true; btn.textContent = "Running... (a browser run takes a few seconds)";
  $("#out").classList.add("hidden");
  try {
    const res = await fetch("/run", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({url: $("#url").value, needle: $("#needle").value,
                            browser: $("#browser").checked, show: $("#show").checked})});
    show(await res.json(), res.ok);
  } catch (e) { show({error: "Could not reach the tool: " + e}, false); }
  btn.disabled = false; btn.textContent = "Run";
}
function show(d, ok) {
  $("#out").classList.remove("hidden");
  const steps = $("#steps"); steps.replaceChildren();
  (d.ladder || []).forEach(s => {
    const row = el("div", undefined, "step " + s.state);
    row.append(el("div", MARK[s.state], "dot"), el("b", s.id + "  " + s.label), el("span", TAG[s.state], "tag"));
    steps.append(row);
  });
  const vbox = $("#vbox"); const good = ["L1", "L2", "L3", "L3_post", "L4", "api_direct"].includes(d.layer);
  vbox.className = "card " + (!ok ? "bad" : good ? "good" : d.layer === "refused" ? "bad" : "neutral");
  $("#verdict").textContent = ok ? d.recommendation : d.error;
  const facts = $("#facts"); facts.replaceChildren();
  if (ok && d.endpoint && (d.layer === "L3" || d.layer === "L3_post")) {
    const p = el("p"); p.append("Hidden API: ", el("code", d.method + " " + d.endpoint));
    p.append(el("br"), "Headers needed: ", el("code", Object.keys(d.headers).join(", ") || "none")); facts.append(p);
  }
  if (ok) facts.append(el("p", "Requests used: " + d.requests_used, "note"));
  const ev = $("#evidence"); ev.replaceChildren(); (d.evidence || []).forEach(t => ev.append(el("li", t)));
  const sp = $("#speed"); sp.replaceChildren();
  if (ok && d.speedup) {
    const b = d.browser_seconds, r = d.replay_seconds;
    const w = el("div", "Browser: " + b.toFixed(2) + " s", "bar"); w.style.width = "100%"; w.style.background = "#d33";
    const f = el("div", "Direct call: " + (r * 1000).toFixed(0) + " ms", "bar"); f.style.width = Math.max(14, 100 * r / b) + "%"; f.style.background = "#1a9b4b";
    sp.append(w, f, el("p", "Local demo server, so the network time is almost zero: on a real site the gap is smaller.", "note"));
  }
  const code = $("#code"); code.replaceChildren();
  if (ok && d.python_code) { code.append(el("p", "Ready-to-run Python (copy it):", "note")); const pre = el("pre", d.python_code, "code"); code.append(pre); }
  const wn = $("#warnings"); wn.replaceChildren(); (d.warnings || []).forEach(t => wn.append(el("li", t)));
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
            self._send(200, PAGE, "text/html; charset=utf-8")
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
        def handle_error(self, request, client_address):
            pass

    server = QuietServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


if __name__ == "__main__":
    try:
        shop.start(8800)                          # the local demo shop (skipped if you already run it)
        print("Demo shop on http://127.0.0.1:8800")
    except OSError:
        print("Demo shop already running on http://127.0.0.1:8800")
    server, url = start()
    print(f"Open {url}   (Ctrl+C to stop)")
    webbrowser.open(url)
    threading.Event().wait()
