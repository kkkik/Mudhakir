# Mudhakir · مُذاكِر

Study Arabic documents with summaries, flashcards, quizzes and answers linked to the original passages.

**[Download the static web app](https://raw.githubusercontent.com/kkkik/Mudhakir/main/downloads/mudhakir-web.zip)** · [العربية](README.md) · [License](LICENSE)

![Multi-document search with a cited Arabic answer](docs/ask.png)

## Mudhakir Beta for iPhone

The native SwiftUI app runs on iOS 17+. Import text PDFs, Markdown or plain text, study offline, save lessons on device and optionally use Groq. The [unsigned device IPA](https://raw.githubusercontent.com/kkkik/Mudhakir/main/downloads/Mudhakir-Beta-unsigned.ipa) requires compatible signing before installation. [iOS Beta on GitHub Actions](https://github.com/kkkik/Mudhakir/actions/workflows/ios.yml) can build and sign on a hosted Mac for registered devices. See the [iOS guide](docs/ios.md) for setup.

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

The default study provider uses local Ollama. Without a running server, offline extraction preserves the source language. The `ask` command retrieves passages without inference unless you add `--generate`. An optional locally installed Ollama embedding model can be selected via `--embed-model`. The static ZIP never calls a model. The Python UI requires fresh consent for every Groq operation.

### Groq AI

Set `GROQ_API_KEY` in your shell before starting `mudhakir web`. Choose Groq AI in the processing menu. The server holds the key. Only selected text, task instructions and, for questions, the query and retrieved evidence are sent. Charges may apply. See [setup and privacy](docs/groq.md) and [Groq model IDs](https://console.groq.com/docs/models). For an explicit CLI request use the following command.

```sh
mudhakir summarize examples/sample_ar.pdf --provider groq --allow-remote --max-points 1
```

### Books and revision

PDFs default to 200 MiB. The browser reads up to 3,000 selected pages per run. Try `--pages '1-30,45,80-'` on a book with at least 80 pages. Short, medium and detailed outlines have budgets of 4, 12 and 60 points. Long outlines sample chunks across the book. Use `--max-points 0` to process every selected chunk. This can be expensive with cloud models. Progress goes to stderr.

```sh
mudhakir summarize examples/sample_ar.pdf --offline --pages 1 --progress --max-points 0
```

Search within results, export bookmarks, track cards you know and retry mistakes. Practice state is held in memory until the current study is reset.

### Optional media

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
