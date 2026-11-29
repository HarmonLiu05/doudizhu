import argparse
import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from game import Game

rooms = {}
lock = threading.Lock()


class API(BaseHTTPRequestHandler):
    def reply(self, status, data):
        raw = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def dispatch(self, body):
        if self.command == "GET" and self.path == "/health":
            return 200, {"ok": True}
        if self.command == "POST" and self.path == "/rooms":
            key = secrets.token_urlsafe(9)
            rooms[key] = Game()
            seat, token = rooms[key].join()
            return 201, dict(room=key, seat=seat, token=token)
        parts = self.path.strip("/").split("/")
        if len(parts) != 3 or parts[0] != "rooms" or parts[1] not in rooms:
            return 404, {"error": "unknown route or room"}
        room = rooms[parts[1]]
        route = self.command, parts[2]
        if route == ("POST", "join"):
            seat, token = room.join()
            return 201, dict(room=parts[1], seat=seat, token=token)
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer ") or auth[7:] not in room.tokens:
            return 401, {"error": "seat token required"}
        seat = room.tokens.index(auth[7:])
        if route == ("POST", "act"):
            room.act(seat, body)
        elif route != ("GET", "state"):
            return 404, {"error": "unknown route"}
        return 200, room.view(seat)

    def handle_request(self):
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 <= size <= 8192:
                raise ValueError("invalid body length")
            body = json.loads(self.rfile.read(size)) if size else {}
            if not isinstance(body, dict):
                raise ValueError("expected JSON object")
            with lock:
                status, data = self.dispatch(body)
                # Snapshot mutable game state before releasing the lock.
                data = json.loads(json.dumps(data))
        except (ValueError, RecursionError) as error:
            status, data = 400, {"error": str(error)}
        self.reply(status, data)

    do_GET = do_POST = handle_request


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), API) as server:
        print(f"Listening on http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
