# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Local log collector for debug probes that cannot write files (browsers, sandboxes, containers).

Run in the background:  uv run --script collector.py --out .debug/<id>.ndjson [--port 7777]

Probes POST to http://127.0.0.1:<port>/log. The body is a JSON object (or any text,
stored under "data"). Each request is appended to --out as one NDJSON line with a
server-side "ts". Binds to loopback only.
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MAX_BODY = 64 * 1024


def make_handler(out: Path) -> type[BaseHTTPRequestHandler]:
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def _cors(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "*")
            self.send_header("Access-Control-Allow-Private-Network", "true")

        def _reply(self, status: int, body: bytes = b"") -> None:
            self.send_response(status)
            self._cors()
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self._reply(204)

        def do_GET(self) -> None:
            self._reply(200, b"ok") if self.path == "/health" else self._reply(404)

        def do_POST(self) -> None:
            if self.path.split("?")[0] != "/log":
                self._reply(404)
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                self._reply(413)
                return
            raw = self.rfile.read(length).decode("utf-8", "replace")
            record: dict[str, object]
            try:
                parsed = json.loads(raw)
            except ValueError:
                parsed = raw
            record = parsed if isinstance(parsed, dict) else {"data": parsed}
            record["ts"] = time.time()
            line = json.dumps(record, default=str) + "\n"
            with lock, out.open("a") as f:
                f.write(line)
            self._reply(204)

        def log_message(self, format: str, *args: object) -> None:
            pass

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", required=True, type=Path, help="NDJSON file to append to"
    )
    parser.add_argument("--port", type=int, default=7777)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(args.out))
    print(
        f"collector listening on http://127.0.0.1:{server.server_port}/log -> {args.out}",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
