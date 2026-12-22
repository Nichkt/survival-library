"""Serve the private survival library on localhost and open it in a browser."""

import argparse
import functools
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parent


class LibraryHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if self.path.split("?", 1)[0] in {"/", "/index.html"}:
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                "connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'",
            )
        super().end_headers()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")

    handler = functools.partial(LibraryHandler, directory=str(ROOT))
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    except OSError as error:
        if args.port == 0 or getattr(error, "winerror", None) not in {10048, 10013} and error.errno not in {98, 10048}:
            raise
        print(f"Port {args.port} is unavailable; selecting a free local port.")
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)

    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Fieldnotes is available at {url}")
    print("Press Ctrl+C to stop the local server.")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
