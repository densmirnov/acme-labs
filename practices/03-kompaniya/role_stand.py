"""Local access-control exercise with synthetic ACME sources."""

from hmac import compare_digest
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from secrets import token_urlsafe


def main():
    tokens = {role: token_urlsafe(24) for role in ("nadya", "sales")}
    authorization = {
        role: f"Bearer {token}".encode("ascii") for role, token in tokens.items()
    }
    inputs = Path(__file__).resolve().parent / "context-layer/02-Sources/inputs"
    sources = {
        "/summary": (inputs / "owner-unknown.md").read_text(encoding="utf-8"),
        "/engineering-note": (inputs / "owner-assigned.md").read_text(encoding="utf-8"),
    }

    class SourceHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            header = self.headers.get("Authorization", "").encode("latin-1")
            is_nadya = compare_digest(header, authorization["nadya"])
            is_sales = compare_digest(header, authorization["sales"])

            if not (is_nadya or is_sales):
                self.reply(HTTPStatus.UNAUTHORIZED, "Нужен токен учебной роли.")
            elif self.path not in sources:
                self.reply(HTTPStatus.NOT_FOUND, "Источник не найден.")
            elif self.path == "/engineering-note" and is_sales:
                self.reply(HTTPStatus.FORBIDDEN, "Источник недоступен для этой роли.")
            else:
                self.reply(HTTPStatus.OK, sources[self.path])

        def reply(self, status, message):
            body = (message if message.endswith("\n") else message + "\n").encode("utf-8")
            self.send_response(status)
            if status == HTTPStatus.UNAUTHORIZED:
                self.send_header("WWW-Authenticate", "Bearer")
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", 0), SourceHandler) as server:
        print(f"ACME_URL=http://127.0.0.1:{server.server_port}", flush=True)
        for role, token in tokens.items():
            print(f"{role}: {token}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
