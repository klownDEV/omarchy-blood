"""Verify the Qt translations and their placeholder counts without a display."""
from collections import Counter
import json
from pathlib import Path
import re


def catalog(pairs):
    if len(dict(pairs)) != len(pairs):
        raise SystemExit("Duplicate translation")
    return dict(pairs)


root = Path("studio")
sources = set()
for file in root.glob("*.qml"):
    text = file.read_text(encoding="utf-8")
    found = re.findall(r'qsTr\(("(?:[^"\\]|\\.)*")\)', text)
    if len(found) != text.count("qsTr("):
        raise SystemExit("Review a new translation expression")
    sources.update(map(json.loads, found))
for file in (root / "i18n").glob("*.json"):
    translations = json.loads(file.read_text(encoding="utf-8"), object_pairs_hook=catalog)
    if not sources or sources != translations.keys():
        raise SystemExit("Translation keys differ from QML")
    for key, value in translations.items():
        if not isinstance(value, str) or not value.strip():
            raise SystemExit("Empty or invalid translation")
        if Counter(re.findall(r"%\d+", key)) != Counter(re.findall(r"%\d+", value)):
            raise SystemExit("Translation placeholders changed")
    print(f"Studio translation checks passed ({file.stem}, {len(sources)} messages)")
