# Mudhakir · مُذاكِر

Study Arabic documents with summaries, flashcards, quizzes and answers linked to the original passages.

**[Download the static web app](https://raw.githubusercontent.com/kkkik/Mudhakir/main/downloads/mudhakir-web.zip)** · [العربية](README.md) · [License](LICENSE)

![Multi-document search with a cited Arabic answer](docs/ask.png)

## Run locally

From the project root with Python 3.11+ run the following commands, then open [the local workspace](http://127.0.0.1:8765).

```sh
pip install -e .
mudhakir web
```

```sh
mudhakir ask "ما هو التبخر؟" examples/geometry.md examples/sample_ar.pdf
mudhakir summarize examples/sample_ar.pdf --offline
mudhakir flashcards examples/water.md --offline --count 4 --format anki --out out
mudhakir quiz examples/water.md --offline --count 3
mudhakir glossary examples/water.md
mudhakir doctor
```

## Host the TypeScript app

Unzip the web download into the web root or a subdirectory on a static HTTPS host. Serve `.mjs` as JavaScript. Opening via `file://` does not work. Browser processing supports text PDFs, DOCX, TXT and Markdown without uploading files. The web archive includes all scripts and fonts. To rebuild, use Node.js 24 and run `npm ci --ignore-scripts` followed by `npm run build`. Deploy the contents of `dist/site/`.

## Local inference

The default study provider uses local Ollama. Without a running server, offline extraction preserves the source language. The `ask` command retrieves passages without inference unless you add `--generate`. An optional locally installed Ollama embedding model can be selected via `--embed-model`. The web UI and question answering reject remote inference.

Install `pip install -e '.[full]'` for OCR, local Whisper audio and PDF export. OCR requires Tesseract, Arabic language data and Poppler. PDF export needs Pango and an Arabic font. Provide a complete CTranslate2 Whisper model directory locally.

```sh
mudhakir summarize examples/scan_ar.pdf --ocr --offline
mudhakir summarize lecture.mp3 --whisper-model ./models/whisper --offline
mudhakir export examples/water.md --offline --format docx --out out
```

<details>
<summary>Exemple de configuration en français</summary>

Placez ces valeurs dans `~/.config/mudhakir/config.toml`. Un modèle local est nécessaire pour traduire un document arabe en français.

```toml
lang = "fr"
chunk_size = 320
overlap = 25
```

```sh
mudhakir summarize examples/water.md --style short
```

</details>

[Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [CI](https://github.com/kkkik/Mudhakir/actions)
