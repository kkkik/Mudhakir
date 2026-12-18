"""Single-user loopback UI. All uploads are temporary and local."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import parse_qs, urlsplit

from mudhakir.config import Settings, load
from mudhakir.errors import StudyError
from mudhakir.export.markdown import render
from mudhakir.tasks.run import study

STUDY_LOCK = Lock()
ASSETS = {
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/example.md": ("example.md", "text/plain"),
}
EXTENSIONS = {"pdf", "txt", "md", "docx", "wav", "mp3", "flac", "m4a", "ogg", "webm"}


def analyze(body: bytes, options: dict[str, str], cfg: Settings) -> bytes:
    ext = options.get("ext", "")
    if ext not in EXTENSIONS or not body or len(body) > cfg.max_mb * 1024**2:
        raise StudyError("تحقق من الصيغة والحجم / Invalid file type or size")
    cfg = cfg.model_copy(
        update={"cache": False, "allow_remote": False, "ocr": options.get("ocr") == "1"}
    )
    warnings: list[str] = []
    with TemporaryDirectory(prefix="mudhakir-") as folder:
        path = Path(folder) / ("input." + ext)
        path.write_bytes(body)
        doc = study(
            path,
            cfg,
            "all",
            count=int(options.get("count", "5")),
            style=options.get("style", "medium"),
            warn=warnings.append,
            offline=options.get("model") != "1",
        )
    return json.dumps(
        {"study": doc.model_dump(), "md": render(doc), "warnings": warnings}, ensure_ascii=False
    ).encode()


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def log_message(self, format: str, *args: object) -> None:
        pass

    def send(self, status: int, body: bytes, kind: str = "text/plain") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        route = ASSETS.get(self.path)
        if route:
            name, mime = route
            self.send(200, files("mudhakir").joinpath("web", name).read_bytes(), mime)
        else:
            self.send(404, "غير موجود / Not found".encode())

    def do_POST(self) -> None:
        url = urlsplit(self.path)
        origin = f"127.0.0.1:{self.connection.getsockname()[1]}"
        if (
            url.path != "/study"
            or self.headers.get("Host") != origin
            or self.headers.get("Origin") != "http://" + origin
            or self.headers.get("X-Mudhakir") != "study"
        ):
            self.send(403, "طلب غير مسموح / Forbidden".encode())
            return
        try:
            cfg = load()
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= cfg.max_mb * 1024**2:
                raise StudyError("حجم الملف غير مسموح / Invalid upload size")
            options = {k: v[0] for k, v in parse_qs(url.query).items()}
            if not STUDY_LOCK.acquire(blocking=False):
                self.send(409, "انتظر اكتمال المعالجة / Busy".encode())
                return
            try:
                result = analyze(self.rfile.read(n), options, cfg)
            finally:
                STUDY_LOCK.release()
        except StudyError as exc:
            self.send(400, str(exc).encode())
        except Exception:
            self.send(400, "تعذرت الدراسة، راجع المدخلات / Check input and settings".encode())
        else:
            self.send(200, result, "application/json")


def serve(port: int) -> None:
    if not 1 <= port <= 65535:
        raise StudyError("منفذ غير صالح / Invalid port")
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"افتح / Open http://127.0.0.1:{port}", flush=True)
        server.serve_forever()
