"""Verify exact pinned runtime dependencies."""

import re
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

pins = {}
for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    match = re.fullmatch(r"([A-Za-z0-9_.-]+)==([^\s;#*]+)", line)
    if not match:
        raise SystemExit(f"Unsupported requirement (expected exact pin): {line}")
    name, expected = match.groups()
    normalized = re.sub(r"[-_.]+", "-", name).lower()
    if normalized in pins:
        raise SystemExit(f"Duplicate requirement: {name}")
    try:
        actual = version(name)
    except PackageNotFoundError:
        raise SystemExit(f"Required package missing: {name}=={expected}")
    if actual != expected:
        raise SystemExit(f"Runtime dependency mismatch: {name}: expected {expected}, installed {actual}")
    pins[normalized] = expected
if not pins:
    raise SystemExit("No pinned runtime dependencies found.")
for name, expected in sorted(pins.items()):
    print(f"{name}=={expected}")
