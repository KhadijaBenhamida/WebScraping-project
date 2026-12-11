"""The web interface of Hidden API Finder.   python -m demo.ui     then open http://127.0.0.1:8900

Two modes (the page itself is demo/page.html): a GUIDED TOUR of ten scenes for a presentation (arrow keys, one button
per scene, a compliance receipt after every run) and a LAB where you type a URL and a value (the needle) and watch
the layers light up. Options cover everything the command
line does: browser step, read-only clicks, field-name search, terms-of-use reading. Example buttons: a local demo shop
(safe, nothing real is touched) and a few real sites that allow polite access.
Runs only on your computer (127.0.0.1). The robots.txt gate applies to every URL you type, exactly as in the CLI.
"""
import json
import os
import sys
import threading
import webbrowser
from dataclasses import asdict
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from demo import shop
from finder import config, l3_network
from finder.triage import triage

LABELS = [("L0", "robots.txt gate"), ("L1", "Raw HTML"), ("L2", "Embedded JSON"),
          ("L3", "Hidden API (browser network log)"), ("L4", "A browser is needed")]
DOOR_LABEL = ("Door", "Official door: the site's own feed or API")

# For each verdict: the state of L0..L4. found = this is the answer, miss = looked, not there, ok = passed,
# stop = refused, skip = not reached or not needed.
STATES = {
    "refused":   ["stop", "skip", "skip", "skip", "skip"],
    "blocked":   ["stop", "skip", "skip", "skip", "skip"],
    "official_feed": ["stop", "skip", "skip", "skip", "skip"],       # the page said no; the door (6th step) is the answer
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
GOOD = ["L1", "L2", "L3", "L3_post", "L4", "api_direct", "official_feed"]
MAX_CLICK_LINES = 6


def ladder(layer: str, door: str | None = None) -> list[dict]:
    """The steps L0..L4, plus a sixth 'official door' step when the tool looked for one after a stop."""
    states = STATES.get(layer, STATES["error"])
    rows = [{"id": i, "label": label, "state": state} for (i, label), state in zip(LABELS, states)]
    if door:
        rows.append({"id": DOOR_LABEL[0], "label": DOOR_LABEL[1], "state": door})
    return rows


def _clean_clicks(raw) -> list[str]:
    lines = raw if isinstance(raw, list) else str(raw or "").splitlines()
    return [str(line).strip()[:200] for line in lines if str(line).strip()][:MAX_CLICK_LINES]


def window_possible() -> bool:
    """Can a browser window open here? Not in Docker or on a Linux server: there is no screen."""
    if os.name == "nt" or sys.platform == "darwin":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def run_triage(payload: dict) -> tuple[int, dict]:
    url, needle = str(payload.get("url", "")).strip(), str(payload.get("needle", "")).strip()
    if not url.startswith(("http://", "https://")):
        return 400, {"error": "The URL must start with http:// or https://"}
    match = "key" if payload.get("match") == "key" else "value"
    clicks = _clean_clicks(payload.get("clicks"))
    wanted = bool(payload.get("show"))
    show = wanted and window_possible()              # no screen (Docker): run invisibly instead of failing
    try:
        verdict = triage(url, needle, use_browser=bool(payload.get("browser")) or bool(clicks),
                         capture_fn=lambda u, n: l3_network.capture(u, n, headless=not show, mode=match, clicks=clicks),
                         match=match, clicks=clicks, check_terms=bool(payload.get("terms")),
                         find_doors=bool(payload.get("doors")))
    except ValueError as error:
        return 400, {"error": f"Bad needle: {error}"}
    except Exception as error:                                   # never leave the page waiting forever
        return 500, {"error": f"Unexpected error: {type(error).__name__}: {error}"}
    door = "found" if verdict.layer == "official_feed" else (
        ("miss" if verdict.doors else None) if payload.get("doors") and verdict.layer in ("blocked", "refused") else None)
    answer = {**asdict(verdict), "ladder": ladder(verdict.layer, door)}
    if wanted and not show:
        answer["warnings"] = [*answer.get("warnings", []), "No screen here (Docker?): the browser ran invisibly. "
                              "To watch the window, run python -m demo.ui on your own computer."]
    return 200, answer


PAGE = (Path(__file__).with_name("page.html")).read_text(encoding="utf-8")       # the whole interface lives in page.html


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
            self._send(200, json.dumps({"version": config.VERSION, "window": window_possible()}), "application/json")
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

    server = QuietServer((os.environ.get("UI_BIND", "127.0.0.1"), port), Handler)   # UI_BIND=0.0.0.0 only inside Docker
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
    if not os.environ.get("UI_NO_BROWSER"):
        webbrowser.open(url)
    threading.Event().wait()
