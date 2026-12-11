"""Vitec label listener: turns a service order into the CSV that ZebraDesigner prints from.

Runs on the Windows PC with the Zebra printer and listens on http://127.0.0.1:5000
(this computer only). Flow, started by "Send Printer Data" on a service order page:

  1. The page (in the browser) POSTs {"so_number": ...} to /download-label.
  2. The listener GETs <server>/vitec/label-data/<so_number>/ from the Vitec app,
     authenticating with this computer's label token (no user password).
  3. It writes the instruments to the CSV file (ID, Make, Type), which the
     ZebraDesigner label template uses as its data source.

Settings come from config.ini (see config.example.ini), looked up in this order:
  %LABEL_LISTENER_CONFIG%  (a full path, mainly for testing)
  %APPDATA%\\LabelListener\\config.ini   (written by the installer)
  config.ini next to this program
"""
import configparser
import csv
import logging
import os
import re
import sys
import tempfile
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import urlsplit

import requests
from flask import Flask, jsonify, request
from flask_cors import CORS

VERSION = "2.0"
HOST = "127.0.0.1"  # loopback only: other computers can't reach the listener
# The service order page always calls port 5000; the override is only for testing on
# machines where 5000 is taken (e.g. macOS AirPlay Receiver).
PORT = int(os.environ.get("LABEL_LISTENER_PORT", "5000"))
DEFAULT_SERVER = "https://admin.viteccalibrations.com"
# Pages allowed to call the listener, besides the configured server itself.
DEFAULT_EXTRA_ORIGINS = [
    "https://vitec-app-366708568649.us-central1.run.app",  # the app's original address
    "http://127.0.0.1:8000",                                # local development
]
DEFAULT_CSV = Path.home() / "ZebraData" / "label_printing_data.csv"
SO_NUMBER = re.compile(r"^\d{1,9}$")


def app_data_dir():
    base = os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "LabelListener"


def program_dir():
    # Folder of the .exe when frozen by PyInstaller, else of this script.
    return Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent


def find_config():
    candidates = [os.environ.get("LABEL_LISTENER_CONFIG"),
                  app_data_dir() / "config.ini",
                  program_dir() / "config.ini"]
    for path in candidates:
        if path and Path(path).is_file():
            return Path(path)
    return None


def origin_of(url):
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def load_settings():
    parser = configparser.ConfigParser()
    path = find_config()
    if path:
        parser.read(path, encoding="utf-8")
    server = parser.get("server", "url", fallback=DEFAULT_SERVER).strip().rstrip("/")
    extra = parser.get("server", "allowed_origins", fallback="")
    extra_origins = [o.strip().rstrip("/") for o in extra.split(",") if o.strip()] or DEFAULT_EXTRA_ORIGINS
    csv_path = parser.get("output", "csv_path", fallback="").strip()
    return {
        "config_path": str(path) if path else None,
        "server": server,
        "token": parser.get("server", "token", fallback="").strip(),
        "origins": sorted({origin_of(server), *extra_origins}),
        "csv_path": Path(os.path.expandvars(os.path.expanduser(csv_path))) if csv_path else DEFAULT_CSV,
        # Blank = Windows' default encoding, which is what the original listener wrote
        # and the ZebraDesigner template expects.
        "csv_encoding": parser.get("output", "encoding", fallback="").strip() or None,
    }


def setup_logging():
    log_dir = app_data_dir()
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(log_dir / "listener.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    if sys.stderr:  # a console exists (running the .py, not the windowless .exe)
        root.addHandler(logging.StreamHandler())


settings = load_settings()
log = logging.getLogger("label_listener")
app = Flask(__name__)
# Only the Vitec app's pages may call the listener from a browser. allow_private_network
# answers Chrome/Edge's check before a public website may reach a program on this
# computer (Private Network Access), for those same pages only.
CORS(app, origins=settings["origins"], methods=["GET", "POST"], allow_headers=["Content-Type"],
     allow_private_network=True)


def error(message, status):
    log.warning("%s (HTTP %s)", message, status)
    return jsonify({"error": message}), status


@app.get("/health")
def health():
    """Open http://127.0.0.1:5000/health in a browser to check the listener and its settings."""
    return jsonify({
        "status": "ok",
        "version": VERSION,
        "server": settings["server"],
        "token_configured": bool(settings["token"]),
        "config_file": settings["config_path"],
        "csv_path": str(settings["csv_path"]),
        "csv_encoding": settings["csv_encoding"] or "system default",
        "allowed_origins": settings["origins"],
    })


@app.post("/download-label")
def download_label():
    data = request.get_json(silent=True) or {}
    so_number = str(data.get("so_number", "")).strip()
    if not SO_NUMBER.match(so_number):
        return error("Missing or invalid service order number.", 400)
    if not settings["token"]:
        return error("No label token configured on this computer. Reinstall the listener "
                     "with a token, or add it to config.ini.", 500)

    url = f"{settings['server']}/vitec/label-data/{so_number}/"
    try:
        response = requests.get(url, headers={"Authorization": f"Bearer {settings['token']}"},
                                timeout=20, allow_redirects=False)
    except requests.RequestException as exc:
        log.warning("Request to %s failed: %s", url, exc)
        return error(f"Couldn't reach {settings['server']}. Check the internet connection.", 502)

    if response.status_code == 401:
        return error("The Vitec app rejected this computer's label token. Create a new one "
                     "in the app's admin (Label tokens) and reinstall the listener.", 502)
    if response.status_code == 404:
        return error(f"Service order {so_number} wasn't found.", 404)
    if response.status_code != 200:
        return error(f"The Vitec app answered HTTP {response.status_code}.", 502)
    try:
        instruments = response.json()["instruments"]
    except (ValueError, KeyError, TypeError):
        return error("The Vitec app sent an unexpected response.", 502)

    try:
        write_csv(settings["csv_path"], instruments, settings["csv_encoding"])
    except PermissionError:
        return error(f"Couldn't write {settings['csv_path']}. Close it if it's open in "
                     "Excel or another program, then try again.", 500)
    except OSError as exc:
        return error(f"Couldn't write the label file: {exc}", 500)

    log.info("Service order %s: wrote %d instrument(s) to %s", so_number, len(instruments), settings["csv_path"])
    return jsonify({"status": "success", "count": len(instruments), "file": str(settings["csv_path"])})


def write_csv(path, instruments, encoding=None):
    """Write to a temporary file, then swap it in, so ZebraDesigner never reads a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".labels-", suffix=".csv")
    try:
        with os.fdopen(fd, "w", newline="", encoding=encoding, errors="replace") as fh:
            writer = csv.writer(fh)
            writer.writerow(["ID", "Make", "Type"])
            for instrument in instruments:
                writer.writerow([instrument["id"], instrument["make"], instrument["instrument_type"]])
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def main():
    setup_logging()
    log.info("Label listener %s starting on http://%s:%s (server %s, config %s, token %s)",
             VERSION, HOST, PORT, settings["server"], settings["config_path"] or "none",
             "set" if settings["token"] else "MISSING")
    from waitress import serve
    serve(app, host=HOST, port=PORT, threads=4)


if __name__ == "__main__":
    main()
