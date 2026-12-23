"""Ask Lean whether it accepts some code. Works once Lean and its math library are on this Mac; until then every answer is "off"."""
import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

PROJECT = Path(os.environ.get("MATHREPS_LEAN") or Path(__file__).resolve().parent.parent / "data" / "lean")   # a Lean project that has Mathlib

CACHE = Path(os.environ.get("MATHREPS_DATA") or Path(__file__).resolve().parent.parent / "data") / "cache" / "lean"


def check(code):
    """("ok" | "error" | "off", what Lean said). "ok" means Lean ran and proved every line, with nothing left as sorry."""
    lake = shutil.which("lake") or shutil.which("lake", path=f"{Path.home()}/.elan/bin:/opt/homebrew/bin:/usr/local/bin")
    if not lake or not PROJECT.is_dir():
        return "off", "Lean isn't on this Mac yet"
    versions = b"".join((PROJECT / n).read_bytes() for n in ("lean-toolchain", "lake-manifest.json") if (PROJECT / n).is_file())
    known = CACHE / f"{hashlib.sha256(versions + code.encode()).hexdigest()}.ok"   # only code that this same Lean accepted
    if known.is_file():
        return "ok", known.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "Page.lean"
        file.write_text(code + "\n", encoding="utf-8")
        try:
            r = subprocess.run([lake, "env", "lean", str(file)], cwd=PROJECT, capture_output=True, text=True, timeout=180)
        except subprocess.TimeoutExpired:
            return "off", "Lean took too long"
    said = (r.stdout + r.stderr).replace(str(file), "line").strip()
    if r.returncode or "declaration uses 'sorry'" in said or "declaration uses `sorry`" in said:
        return "error", said
    CACHE.mkdir(parents=True, exist_ok=True)
    known.write_text(said, encoding="utf-8")
    return "ok", said
