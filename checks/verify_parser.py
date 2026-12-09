"""Verify the behavior required from the synthetic parser fixture."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True

CASES = (
    ("leading empty field", "&&alpha", ["", "alpha"]),
    ("trailing empty field", "alpha&&", ["alpha", ""]),
    ("intermediate empty field", "alpha&&&&omega", ["alpha", "", "omega"]),
    ("spaces preserved", " left && right ", [" left ", " right "]),
    ("terminal line ending removed", "alpha&&beta\r\n", ["alpha", "beta"]),
    ("single field", "alpha", ["alpha"]),
)


def load_parser(path: Path):
    spec = importlib.util.spec_from_file_location("synthetic_parser", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load parser module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify(path: Path) -> list[str]:
    module = load_parser(path)
    parse_line = getattr(module, "parse_line", None)
    if not callable(parse_line):
        raise RuntimeError("parser.py does not define callable parse_line(line)")
    failures: list[str] = []
    for name, source, expected in CASES:
        try:
            actual = parse_line(source)
        except Exception as exc:
            failures.append(f"{name}: raised {type(exc).__name__}: {exc}")
            continue
        if actual != expected:
            failures.append(f"{name}: expected {expected!r}, got {actual!r}")
    return failures


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) != 1:
        print("FAIL: expected one absolute parser.py path")
        return 2
    path = Path(arguments[0])
    if not path.is_absolute() or path.name != "parser.py":
        print("FAIL: argument must be an absolute path ending in parser.py")
        return 2
    if not path.is_file():
        print(f"FAIL: parser file not found: {path}")
        return 2
    try:
        failures = verify(path)
    except Exception as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}")
        return 1
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1
    print(f"PASS: {len(CASES)} parser cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
