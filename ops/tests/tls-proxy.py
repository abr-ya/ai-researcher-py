"""A disposable TLS and redirect proxy for ops/tests/deploy-check.sh.

It imitates the production shape in front of the API inside the disposable harness:
plain HTTP answers 301 to HTTPS, HTTPS terminates TLS with the harness certificate and
forwards requests to the API on 127.0.0.1:8000. The certificate issuer is
deliberately named after the production one so the release smoke's certificate check
exercises its real parsing; the harness CA is trusted through CURL_CA_BUNDLE.
Never run outside the disposable harness.
"""

import http.server
import ssl
import threading
import urllib.error
import urllib.request

UPSTREAM = "http://127.0.0.1:8000"


class RedirectHandler(http.server.BaseHTTPRequestHandler):
    """Port 80: every request answers 301 to the HTTPS location."""

    def _redirect(self) -> None:
        self.send_response(301)
        location = "https://" + (self.headers.get("Host") or "127.0.0.1") + self.path
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_POST = do_DELETE = _redirect

    def log_message(self, *args) -> None:  # keep the release log clean
        pass


class ProxyHandler(http.server.BaseHTTPRequestHandler):
    """Port 443: forward method, path and the headers the API cares about."""

    protocol_version = "HTTP/1.1"

    def _forward(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        request = urllib.request.Request(UPSTREAM + self.path, data=body, method=self.command)
        for header in ("Content-Type", "X-API-Key"):
            if self.headers.get(header):
                request.add_header(header, self.headers[header])
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                status, payload = response.status, response.read()
        except urllib.error.HTTPError as error:  # a 401/404 is a result, not an error
            status, payload = error.code, error.read()
        except Exception:
            status, payload = 502, b'{"error":{"code":"proxy","message":"upstream unreachable"}}'
        self.send_response(status)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_DELETE = _forward

    def log_message(self, *args) -> None:
        pass


def main() -> None:
    redirect = http.server.ThreadingHTTPServer(("127.0.0.1", 80), RedirectHandler)
    threading.Thread(target=redirect.serve_forever, daemon=True).start()

    secure = http.server.ThreadingHTTPServer(("127.0.0.1", 443), ProxyHandler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain("/certs/cert.pem", "/certs/key.pem")
    secure.socket = context.wrap_socket(secure.socket, server_side=True)
    secure.serve_forever()


if __name__ == "__main__":
    main()
