"""A tiny LOCAL shop (127.0.0.1) to demo the tool safely: nobody is harmed, no real website is touched.

One product (Oversized Polo, price 1499) shown in five ways, one per layer:

  /p/static       price written in the HTML                                   -> L1
  /p/embedded     price only inside JSON-LD, the visible page has no price    -> L2
  /p/hidden       JavaScript calls /api/product/42 and draws the price        -> L3
  /p/browseronly  JavaScript computes the price, no API at all                -> L4
  /private/page   disallowed by robots.txt                                    -> refused

/api/product/42 answers 403 unless the request has the header  X-Requested-With: fetch  (the page sends it).
That gives the tool something to find: the MINIMAL headers the API needs.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PRODUCT = {"id": 42, "title": "Oversized Polo", "price": 1499, "currency": "INR", "stock": {"S": 3, "M": 0}}

STATIC = "<html><body><h1>Oversized Polo</h1><span class='price'>₹ 1,499</span></body></html>"
EMBEDDED = ("<html><body><h1>Oversized Polo</h1><p>Price on request.</p>"
            '<script type="application/ld+json">' + json.dumps(
                {"@type": "Product", "name": "Oversized Polo", "offers": {"price": "1499", "priceCurrency": "INR"}})
            + "</script></body></html>")
HIDDEN = """<html><body><h1 id="t">Loading...</h1><span id="p"></span>
<script>
setTimeout(() => fetch('/api/product/42', {headers: {'X-Requested-With': 'fetch'}})
  .then(r => r.json()).then(d => { document.getElementById('t').textContent = d.title;
                                   document.getElementById('p').textContent = '₹ ' + d.price; }), 400);
</script></body></html>"""
BROWSER_ONLY = """<html><body><h1>Oversized Polo</h1><span id="p"></span>
<script>setTimeout(() => { document.getElementById('p').textContent = '₹ ' + ['14', '99'].join(''); }, 300);</script>
</body></html>"""
MANY = ("<html><head><link rel='alternate' type='application/rss+xml' href='/feed.xml' title='New products'></head>"
        "<body><ul id='list'><li class='item'><span class='price'>1499</span></li>"
        "<li class='item'><span class='price'>999</span></li></ul></body></html>")
BLOCKED = ("<html><head><title>Just a moment...</title></head><body><div id='cf-browser-verification'>"
           "Checking your browser before accessing the site.</div></body></html>")
WALL_LIST = [{"id": n, "name": f"Item {n}", "price": 100 + n} for n in range(1, 31)]
PAGES = {"/p/many": MANY, "/p/static": STATIC, "/p/embedded": EMBEDDED, "/p/hidden": HIDDEN, "/p/browseronly": BROWSER_ONLY,
         "/private/page": STATIC}
ROBOTS = "User-agent: *\nDisallow: /private\n"


REDIRECTS = {"/go-ok": "/p/static", "/go-private": "/private/page", "/loop": "/loop"}    # real HTTP redirects, for tests


class Handler(BaseHTTPRequestHandler):
    seen: list = []                                      # every path requested (tests check what was NOT fetched)
    flaky_calls = 0                                      # /p/flaky answers 503 once, then works

    def log_message(self, *args):                       # keep the demo output clean
        pass

    def _send(self, status, body, content_type):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        Handler.seen.append(path)
        if path in REDIRECTS:
            self.send_response(302)
            self.send_header("Location", REDIRECTS[path])
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif path == "/robots.txt":
            self._send(200, ROBOTS, "text/plain")
        elif path == "/ajax/fragment":
            self._send(200, "<div class='product'><h2>Chaz Kangeroo Hoodie</h2><span>$52</span></div>", "text/html")
        elif path == "/file.pdf":
            self._send(200, "%PDF-1.4 1499", "application/pdf")
        elif path == "/p/blocked":
            self._send(403, BLOCKED, "text/html; charset=utf-8")
        elif path == "/p/flaky":
            Handler.flaky_calls += 1
            if Handler.flaky_calls == 1:
                self._send(503, "busy", "text/plain")
            else:
                self._send(200, STATIC, "text/html; charset=utf-8")
        elif path == "/api/list":
            query = dict(part.split("=", 1) for part in self.path.partition("?")[2].split("&") if "=" in part)
            page, size = int(query.get("page", 1)), int(query.get("limit", 10))
            chunk = WALL_LIST[(page - 1) * size: page * size]
            self._send(200, json.dumps({"page": page, "items": chunk}), "application/json")
        elif path in PAGES:
            self._send(200, PAGES[path], "text/html; charset=utf-8")
        elif path == "/api/product/42":
            if self.headers.get("X-Requested-With") == "fetch":
                self._send(200, json.dumps(PRODUCT), "application/json")
            else:
                self._send(403, json.dumps({"error": "missing X-Requested-With header"}), "application/json")
        else:
            self._send(404, "not found", "text/plain")


def start(port: int = 0):
    """Start the shop in a background thread. Returns (server, base_url). Stop it with server.shutdown()."""
    class QuietServer(ThreadingHTTPServer):
        def handle_error(self, request, client_address):     # browsers drop connections: not worth a traceback
            pass

    server = QuietServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


if __name__ == "__main__":
    server, url = start(8800)
    print(f"Demo shop on {url}  (Ctrl+C to stop)")
    threading.Event().wait()
