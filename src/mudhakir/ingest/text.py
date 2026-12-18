from pathlib import Path


def read(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8-sig").split("\f")
