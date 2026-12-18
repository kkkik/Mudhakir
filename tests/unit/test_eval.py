import json
from pathlib import Path

import pytest

from mudhakir.tasks.summarize import extractive
from mudhakir.text.arabic import process


@pytest.mark.parametrize(
    "name,keys", json.loads(Path("tests/golden/eval.json").read_text()).items()
)
def test_extractive_faithfulness_and_coverage(name, keys):
    source = process(Path(f"examples/{name}.md").read_text())
    points = extractive(source, "detailed").points
    assert all(p in source for p in points)
    assert all(k in " ".join(points) for k in keys)
