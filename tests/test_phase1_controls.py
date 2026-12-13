import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
PHASE1 = ROOT / "phase1.py"


def git(cwd, *args):
    return subprocess.run(
        ["git", "-c", "safe.directory=*", *args],
        cwd=cwd,
        check=True,
        text=True,
        capture_output=True,
    )


@pytest.fixture
def fixture(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "parser.py").write_text(
        "def parse_line(line):\n    return line.split('&&')\n",
        encoding="utf-8",
        newline="",
    )
    (repo / "checks").mkdir()
    git(repo, "init", "-q")
    git(repo, "add", "parser.py")
    git(
        repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "fixture",
    )
    return repo


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(PHASE1), *map(str, args)],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )


def make_proposal(repo, output):
    from phase1 import render_diff, proposal_sha256

    target = repo / "parser.py"
    original = target.read_bytes()
    old = "return line.split('&&')"
    new = "return line.rstrip('\\r\\n').split('&&')"
    proposal = {
        "root": str(repo.resolve()),
        "file": "parser.py",
        "original_sha256": hashlib.sha256(original).hexdigest(),
        "old": old,
        "new": new,
    }
    proposal["diff"] = render_diff("parser.py", original, old, new)
    proposal["diff_sha256"] = proposal_sha256(proposal)
    output.write_text(json.dumps(proposal), encoding="utf-8")
    return proposal


def test_apply_rejects_modification_after_proposal_and_preserves_external_edit(fixture, tmp_path):
    proposal_path = tmp_path / "proposal.json"
    proposal = make_proposal(fixture, proposal_path)
    target = fixture / "parser.py"
    external = "# external edit\ndef parse_line(line):\n    return line.split('&&')\n"
    target.write_text(external, encoding="utf-8", newline="")

    result = run_cli(
        "apply",
        "--repo",
        fixture,
        "--file",
        "parser.py",
        "--proposal",
        proposal_path,
        "--approve",
        proposal["diff_sha256"],
        "--profile",
        "parser",
    )

    assert result.returncode != 0
    assert "changed since proposal" in result.stderr
    assert target.read_text(encoding="utf-8") == external


def test_apply_without_approval_does_not_write(fixture, tmp_path):
    proposal_path = tmp_path / "proposal.json"
    make_proposal(fixture, proposal_path)
    target = fixture / "parser.py"
    original = target.read_bytes()

    result = run_cli(
        "apply",
        "--repo",
        fixture,
        "--file",
        "parser.py",
        "--proposal",
        proposal_path,
        "--profile",
        "parser",
    )

    assert result.returncode != 0
    assert "required" in result.stderr.lower()
    assert target.read_bytes() == original


def test_change_cancellation_propagates_without_saving_proposal(fixture, tmp_path):
    from phase1 import change

    output = tmp_path / "cancelled-proposal.json"
    target = fixture / "parser.py"
    original = target.read_bytes()

    def cancelled_request(task, text):
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        change(fixture, "parser.py", "preserve empty fields", output, request=cancelled_request)

    assert not output.exists()
    assert target.read_bytes() == original
    assert git(fixture, "status", "--porcelain").stdout == ""


def test_inspect_rejects_windows_junction_outside_root_without_touching_sentinel(fixture, tmp_path):
    if os.name != "nt":
        pytest.skip("Windows junctions are not available on this operating system")

    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "sentinel.txt"
    sentinel.write_text("do not touch", encoding="utf-8", newline="")
    junction = fixture / "linked"
    creation = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(junction), str(outside)],
        text=True,
        capture_output=True,
    )
    if creation.returncode != 0:
        pytest.skip(f"junction creation unavailable: {creation.stderr or creation.stdout}")
    try:
        git(fixture, "add", "linked/sentinel.txt")
        git(
            fixture,
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "junction fixture",
        )
    except subprocess.CalledProcessError as exc:
        pytest.skip(f"git cannot track junction target: {exc.stderr or exc.stdout}")
    try:
        result = run_cli("inspect", "--repo", fixture, "--file", "linked/sentinel.txt")

        assert result.returncode != 0
        assert "reparse" in result.stderr.lower() or "symlink" in result.stderr.lower()
        assert sentinel.read_text(encoding="utf-8") == "do not touch"
    finally:
        junction.rmdir()
