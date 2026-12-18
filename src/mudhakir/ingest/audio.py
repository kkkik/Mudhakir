from importlib import import_module
from pathlib import Path

from mudhakir.errors import StudyError


def read(path: Path, model_dir: str, lang: str) -> list[str]:
    # Without tokenizer.json faster-whisper may try Tokenizer.from_pretrained.
    if not model_dir or not all(
        (Path(model_dir) / name).is_file()
        for name in ("model.bin", "tokenizer.json", "config.json")
    ):
        raise StudyError("حدّد مجلد نموذج محلي / Set --whisper-model to a local model directory")
    try:
        whisper = import_module("faster_whisper")
        model = whisper.WhisperModel(
            str(Path(model_dir).resolve()), device="cpu", compute_type="int8", local_files_only=True
        )
        segments, _ = model.transcribe(str(path), language=lang)
        return [segment.text.strip() for segment in segments]
    except Exception:
        raise StudyError(
            "تعذّر تفريغ الصوت / Check audio extra, recording and local Whisper model"
        ) from None
