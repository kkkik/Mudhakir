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
from mudhakir.tasks.ask import OllamaEmbeddings, Query, ask
from mudhakir.tasks.run import read_parts, study

STUDY_LOCK = Lock()
ASSETS = {
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    "/": ("index.html", "text/html"),
    "/study.js": ("study.js", "text/javascript"),
    "/landscape.svg": ("landscape.svg", "image/svg+xml"),
    "/regular.woff2": ("regular.woff2", "font/woff2"),
    "/bold.woff2": ("bold.woff2", "font/woff2"),
    "/OFL.txt": ("OFL.txt", "text/plain"),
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
        parts = read_parts(path, cfg)
        passages = [
            {
                "file": path.name,
                "text": part.original,
                "source": {
                    "heading": part.heading,
                    "chunk": part.id,
                    "page": part.page if ext == "pdf" else None,
                },
            }
            for part in parts
        ]
        if options.get("read") == "1":
            return json.dumps({"passages": passages}, ensure_ascii=False).encode()
        doc = study(
            path,
            cfg,
            "all",
            count=int(options.get("count", "5")),
            parts=parts,
            style=options.get("style", "medium"),
            warn=warnings.append,
            offline=options.get("model") != "1",
        )
    return json.dumps(
        {"passages": passages, "study": doc.model_dump(), "md": render(doc), "warnings": warnings},
        ensure_ascii=False,
    ).encode()


def answer(raw: bytes, cfg: Settings) -> bytes:
    request = Query.model_validate_json(raw)
    embedder = OllamaEmbeddings(cfg, cfg.embed_model) if cfg.embed_model else None
    return ask(request, cfg, embedder=embedder, warn=lambda _: None).model_dump_json().encode()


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
            data = files("mudhakir").joinpath("web", name).read_bytes()
            if name == "index.html":
                data = data.replace(b'data-mode="static"', b'data-mode="local"')
            self.send(200, data, mime)
        else:
            self.send(404, "غير موجود / Not found".encode())

    def do_POST(self) -> None:
        url = urlsplit(self.path)
        origin = f"127.0.0.1:{self.connection.getsockname()[1]}"
        if (
            url.path not in ("/study", "/ask")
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
                raw = self.rfile.read(n)
                result = answer(raw, cfg) if url.path == "/ask" else analyze(raw, options, cfg)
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
