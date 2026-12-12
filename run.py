import errno
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn


HOST = "127.0.0.1"


def available_port(start=8000, attempts=20):
    for port in range(start, start + attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.bind((HOST, port))
            return port
        except OSError as exc:
            if exc.errno not in (errno.EADDRINUSE, 10048):
                raise
    raise RuntimeError(f"No available port between {start} and {start + attempts - 1}.")


def open_browser(port):
    url = f"http://{HOST}:{port}"
    for _ in range(60):
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=1):
                webbrowser.open(url)
                return
        except Exception:
            time.sleep(0.25)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "--cli":
        from cli import cli
        cli(args=argv[1:], prog_name="mediadock --cli")
        return
    if argv and argv[0] in ("-h", "--help"):
        print("Usage: mediadock [--cli COMMAND [ARGS]]\n\nLaunch the WebUI, or use --cli for terminal commands.")
        return
    if argv:
        raise SystemExit(f"Unknown option: {argv[0]}. Use mediadock --help.")
    port = available_port(int(os.environ.get("PORT", "8000")))
    print(f"MediaDock: http://{HOST}:{port}", flush=True)
    threading.Thread(target=open_browser, args=(port,), daemon=True).start()
    uvicorn.run("app:app", host=HOST, port=port, log_level="info")


if __name__ == "__main__":
    main()
