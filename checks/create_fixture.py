"""Create the initial parser benchmark fixture in a new directory."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


PARSER_SOURCE = '''"""Synthetic parser fixture for the Phase 1 benchmark."""


def parse_line(line):
    """Split a delimited line (intentionally retaining the initial bug)."""
    return [field for field in line.rstrip("\\r\\n").split("&&") if field]
'''


def run_git(target: Path, *args: str) -> None:
    """Run Git with an identity scoped to this repository only."""
    command = [
        "git",
        "-c",
        "user.name=PandaSamurai Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        *args,
    ]
    try:
        subprocess.run(command, cwd=target, check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise RuntimeError("Git is required but was not found on PATH") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(f"Git {' '.join(args)} failed{': ' + detail if detail else ''}") from exc


def create_fixture(target: Path) -> None:
    """Create and initialize a new fixture directory."""
    if target.exists():
        raise ValueError(f"target already exists: {target}")

    target.mkdir(parents=True)
    try:
        (target / "parser.py").write_text(PARSER_SOURCE, encoding="utf-8", newline="\n")
        run_git(target, "init")
        run_git(target, "add", "--", "parser.py")
        run_git(target, "commit", "-m", "Initial parser fixture")
    except Exception:
        # Do not attempt cleanup: preserving the failed target makes diagnosis safe.
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create the initial parser fixture.")
    parser.add_argument("target", metavar="NEW_TARGET_DIRECTORY")
    arguments = parser.parse_args(sys.argv[1:] if argv is None else argv)

    try:
        target = Path(arguments.target).expanduser().resolve()
        create_fixture(target)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"PASS: created fixture at {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
