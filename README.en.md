# Mudhakir | مُذاكِر

Build study notes, flashcards and multiple-choice quizzes from Arabic documents. Each item links to its page or chunk. [العربية](README.md)

![Offline Arabic summary of the water cycle](docs/cli.png)

From the project root, use Python 3.11+.

```sh
pip install -e .
```

```sh
mudhakir summarize examples/sample_ar.pdf --offline
mudhakir flashcards examples/water.md --offline --count 3 --format anki --out out
mudhakir quiz examples/sample_ar.pdf --count 3 --difficulty medium
mudhakir export examples/water.md --format json --out out
mudhakir config set provider ollama
mudhakir doctor
```

The default engine uses local Ollama with `qwen2.5:3b`. Run `ollama pull qwen2.5:3b` if desired. When the local server is unreachable, Mudhakir extracts sentences and cloze exercises. Use `--offline` to skip inference entirely. Extraction preserves the source language. Models can answer in Arabic, English or French via `--lang ar|en|fr`.

Inputs include text PDFs, TXT, Markdown and DOCX. Choose `--style short|medium|detailed` and `--format md|json|anki`. Anki CSV contains a front and back, including the citation. Review generated answers before relying on them.

Remote requests require explicit consent. Model results are cached locally in plaintext unless you use `--no-cache`. See [security](SECURITY.md), [contributing](CONTRIBUTING.md) and [license](LICENSE).
