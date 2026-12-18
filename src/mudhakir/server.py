"""Single-user loopback UI. All uploads are temporary and local."""

import json
import os
import re
import select
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from io import BufferedIOBase, BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import parse_qs, urlsplit

from mudhakir.config import GROQ_MODEL, Settings, load
from mudhakir.errors import ProviderFailure, StudyError
from mudhakir.export.markdown import render
from mudhakir.llm.groq import check_connection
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


def web_settings(cfg: Settings, options: dict[str, str]) -> Settings:
    updates: dict[str, object] = {
        "cache": False,
        "allow_remote": False,
        "ocr": options.get("ocr") == "1",
    }
    if options.get("groq") == "1":
        if options.get("consent") != "1":
            raise StudyError("يلزم إذن صريح لمشاركة النص مع Groq / Consent required")
        model = options.get("groq_model") or (cfg.model if cfg.provider == "groq" else GROQ_MODEL)
        if model.startswith("gsk_") or not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,128}", model):
            raise StudyError("معرّف النموذج غير صالح / Invalid Groq model ID")
        updates.update(provider="groq", model=model, base_url="", allow_remote=True)
    elif options.get("model") == "1" and cfg.remote:
        raise StudyError("المزوّد الحالي خارجي، اختر نموذجًا محليًا / Local model required")
    return cfg.model_copy(update=updates)


def analyze(body: bytes, options: dict[str, str], cfg: Settings) -> bytes:
    return analyze_stream(BytesIO(body), len(body), options, cfg)


def analyze_stream(
    stream: BufferedIOBase, size: int, options: dict[str, str], cfg: Settings
) -> bytes:
    ext = options.get("ext", "")
    if ext not in EXTENSIONS or not 0 < size <= cfg.file_limit(ext) * 1024**2:
        raise StudyError("تحقق من الصيغة والحجم / Invalid file type or size")
    cfg = web_settings(cfg, options)
    warnings: list[str] = []
    with TemporaryDirectory(prefix="mudhakir-") as folder:
        path = Path(folder) / ("input." + ext)
        with path.open("wb") as target:
            while size:
                block = stream.read(min(size, 1024**2))
                if not block:
                    raise StudyError("انقطع رفع الملف / Incomplete file")
                target.write(block)
                size -= len(block)

        def progress(done: int, total: int) -> None:
            if check := check_connection.get():
                check()

        parts = read_parts(path, cfg, options.get("pages", ""), progress)
        result: dict[str, object] = {}
        if options.get("read") != "1":
            result["total"] = len(parts)
            doc = study(
                path,
                cfg,
                "summary" if options.get("summary") == "1" else "all",
                count=int(options.get("count", "5")),
                parts=parts,
                style=options.get("style", "medium"),
                difficulty=options.get("difficulty", "medium"),
                focus=options.get("focus", ""),
                max_points=int(options["points"]) if options.get("points") else None,
                warn=warnings.append,
                offline=options.get("model") != "1" and options.get("groq") != "1",
            )
            cited = {
                entry.source.chunk
                for group in (doc.summary, doc.flashcards, doc.quiz, doc.glossary)
                for entry in group
            }
            parts = [p for p in parts if p.id in cited]
            result.update(study=doc.model_dump(), md=render(doc), warnings=warnings)
        result["passages"] = [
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
    return json.dumps(result, ensure_ascii=False).encode()


def answer(raw: bytes, cfg: Settings, options: dict[str, str] | None = None) -> bytes:
    request = Query.model_validate_json(raw)
    embedder = OllamaEmbeddings(cfg, cfg.embed_model) if cfg.embed_model else None
    cfg = web_settings(cfg, options or {})
    return ask(request, cfg, embedder=embedder, warn=lambda _: None).model_dump_json().encode()


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def handle(self) -> None:
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            pass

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
                if os.environ.get("GROQ_API_KEY", "").strip():
                    data = data.replace(b'data-groq="off"', b'data-groq="ready"')
            self.send(200, data, mime)
        else:
            self.send(404, "غير موجود / Not found".encode())

    def check_client(self) -> None:
        # HTTP/1.0, one operation per connection. Check for EOF without consuming bytes.
        sock = self.connection
        try:
            if select.select([sock], [], [], 0)[0] and not sock.recv(1, socket.MSG_PEEK):
                raise ProviderFailure("أُلغي الطلب / Client disconnected")
        except OSError:
            raise ProviderFailure("انقطع الاتصال / Client disconnected") from None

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
            if url.path == "/ask" and not 0 < n <= cfg.max_mb * 1024**2:
                raise StudyError("حجم الملف غير مسموح / Invalid upload size")
            options = {k: v[0] for k, v in parse_qs(url.query).items()}
            if not STUDY_LOCK.acquire(blocking=False):
                self.send(409, "انتظر اكتمال المعالجة / Busy".encode())
                return
            token = check_connection.set(self.check_client)
            try:
                result = (
                    answer(self.rfile.read(n), cfg, options)
                    if url.path == "/ask"
                    else analyze_stream(self.rfile, n, options, cfg)
                )
            finally:
                check_connection.reset(token)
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
