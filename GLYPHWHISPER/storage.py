"""Local-only bounded text history; never save API keys, audio or permission tokens."""
import json
import os
from pathlib import Path
import tempfile
import time
import sys

ROOT = Path(__file__).resolve().parent
STATE = ROOT / ".state"
SAFE_KEYS = {"board", "model_dir", "polisher", "llm_model", "auto_insert", "shortcut"}


def read_json(path, default):
    try:
        return json.loads(path.read_text())
    except (ValueError, OSError):
        return default


def write_json(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream, ensure_ascii=True, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def discover_model():
    for base in (ROOT / "models", ROOT.parent / ".tools/local-models", ROOT.parent / "models"):
        if not base.is_dir():
            continue
        for path in (base, *sorted(base.iterdir())):
            if path.is_dir() and (path / "encoder.int8.onnx").is_file():
                return str(path.resolve())
    return ""


def load_settings():
    saved = read_json(STATE / "settings.json", {})
    if not isinstance(saved, dict):
        saved = {}
    return {"board": "", "model_dir": discover_model(), "polisher": "cleanup",
            "llm_model": "", "auto_insert": True, "shortcut": "cmd-v" if sys.platform == "darwin" else "ctrl-v",
            **{k: v for k, v in saved.items() if k in SAFE_KEYS}}


def save_settings(config):
    write_json(STATE / "settings.json", {key: config[key] for key in SAFE_KEYS if key in config})


def history():
    items = read_json(STATE / "history.json", [])
    return items[-50:] if isinstance(items, list) else []


def save_result(raw, prompt, state="complete"):
    items = history()
    items.append({"time": time.strftime("%Y-%m-%d %H:%M"), "raw": raw[:48000],
                  "prompt": prompt[:48000], "state": state})
    write_json(STATE / "history.json", items[-50:])
