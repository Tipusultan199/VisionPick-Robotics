"""Loopback-only interactive simulation server."""

import json, sys, webbrowser, os
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from visionpick.cell import run

ROOT = Path(__file__).parent.resolve()
PORT = int(os.getenv("VP_PORT", "8842"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if self.headers.get("Host") != f"127.0.0.1:{PORT}":
            return self.send_error(403)
        if url.path == "/simulate":
            try:
                p = parse_qs(url.query)
                data = json.dumps(
                    run(int(p["seed"][0]), p["scenario"][0], p["method"][0]),
                    allow_nan=False,
                ).encode()
                mime = "application/json"
            except (KeyError, ValueError, IndexError) as err:
                return self.send_error(400, str(err))
        elif url.path in ["/", "/style.css", "/ui.js", "/three.js", "/scene.js"]:
            name = url.path[1:] or "index.html"
            data = (ROOT / "web" / name).read_bytes()
            mime = {
                "html": "text/html; charset=utf-8",
                "js": "text/javascript",
                "css": "text/css",
            }[name.split(".")[-1]]
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}/"
    print("VisionPick Robotics |", url, "| Ctrl+C to exit", flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
