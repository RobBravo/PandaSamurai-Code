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
        "def parse_line(line):\n    return line.split('&&')\n", encoding="utf-8", newline=""
    )
    (repo / "checks").mkdir()
    git(repo, "init", "-q")
    git(repo, "add", "parser.py")
    git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture")
    return repo


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(PHASE1), *map(str, args)],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )


def test_inspect_returns_only_bounded_tracked_utf8_file(fixture):
    result = run_cli("inspect", "--repo", fixture, "--file", "parser.py")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["file"] == "parser.py"
    assert "line.split" in payload["text"]
    assert payload["sha256"] == hashlib.sha256((fixture / "parser.py").read_bytes()).hexdigest()


def test_apply_rejects_wrong_approval_without_writing(fixture, tmp_path):
    target = fixture / "parser.py"
    original = target.read_bytes()
    proposal = tmp_path / "proposal.json"
    proposal.write_text(json.dumps({
        "root": str(fixture.resolve()),
        "file": "parser.py",
        "original_sha256": hashlib.sha256(original).hexdigest(),
        "old": "return line.split('&&')",
        "new": "return line.split('&&', -1)",
        "diff": "",
        "diff_sha256": "0" * 64,
    }), encoding="utf-8")
    result = run_cli("apply", "--repo", fixture, "--file", "parser.py", "--proposal", proposal,
                     "--approve", "0" * 64, "--profile", "parser")
    assert result.returncode != 0
    assert target.read_bytes() == original


def test_apply_parser_profile_changes_only_approved_snapshot(fixture, tmp_path):
    target = fixture / "parser.py"
    original = target.read_bytes()
    old = "return line.split('&&')"
    new = "return line.rstrip('\\r\\n').split('&&')"
    proposal = {
        "root": str(fixture.resolve()),
        "file": "parser.py",
        "original_sha256": hashlib.sha256(original).hexdigest(),
        "old": old,
        "new": new,
    }
    from phase1 import render_diff, proposal_sha256

    proposal["diff"] = render_diff("parser.py", original, old, new)
    proposal["diff_sha256"] = proposal_sha256(proposal)
    proposal_path = tmp_path / "proposal.json"
    proposal_path.write_text(json.dumps(proposal), encoding="utf-8")
    result = run_cli("apply", "--repo", fixture, "--file", "parser.py", "--proposal", proposal_path,
                     "--approve", proposal["diff_sha256"], "--profile", "parser")
    assert result.returncode == 0, result.stderr
    assert target.read_text(encoding="utf-8") == "def parse_line(line):\n    return line.rstrip('\\r\\n').split('&&')\n"


def test_change_accepts_exact_single_native_proposal(fixture, tmp_path):
    from phase1 import change, proposal_sha256

    def fake_model(task, text):
        assert task == "preserve empty fields"
        assert "line.split" in text
        return {"message": {"tool_calls": [{"function": {
            "name": "propose_edit",
            "arguments": {"old": "return line.split('&&')", "new": "return line.rstrip('\\r\\n').split('&&')"},
        }}]}}

    output = tmp_path / "proposal.json"
    proposal = change(fixture, "parser.py", "preserve empty fields", output, request=fake_model)
    assert proposal["diff_sha256"] == proposal_sha256(proposal)
    assert json.loads(output.read_text(encoding="utf-8"))["file"] == "parser.py"


def test_native_payload_uses_requested_prediction_limit(monkeypatch):
    import phase1

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, _limit):
            return json.dumps({"model": phase1.MODEL, "done": True,
                               "message": {"tool_calls": [{"function": {
                                   "name": "propose_edit",
                                   "arguments": {"old": "x", "new": "y"}}}]},
                               "digest": phase1.MODEL_DIGEST}).encode()

    seen = {}

    def fake_open(request, timeout):
        seen["body"] = json.loads(request.data)
        return Response()

    class Opener:
        open = staticmethod(fake_open)

    monkeypatch.setattr(phase1.urllib.request, "build_opener", lambda *args: Opener())
    phase1.ollama_propose("task", "x", prediction_tokens=2048)
    assert seen["body"]["options"]["num_predict"] == 2048


def test_apply_rejects_signed_but_mismatched_diff(fixture, tmp_path):
    from phase1 import render_diff, proposal_sha256
    target = fixture / "parser.py"
    original = target.read_bytes()
    proposal = {"root": str(fixture.resolve()), "file": "parser.py",
                "original_sha256": hashlib.sha256(original).hexdigest(),
                "old": "return line.split('&&')", "new": "return line.rstrip('\\r\\n').split('&&')"}
    proposal["diff"] = "tampered diff"
    proposal["diff_sha256"] = proposal_sha256(proposal)
    path = tmp_path / "proposal.json"
    path.write_text(json.dumps(proposal), encoding="utf-8")
    result = run_cli("apply", "--repo", fixture, "--file", "parser.py", "--proposal", path,
                     "--approve", proposal["diff_sha256"], "--profile", "parser")
    assert result.returncode != 0
    assert "diff" in result.stderr.lower()


def test_apply_rejects_malformed_proposal_json(fixture, tmp_path):
    path = tmp_path / "proposal.json"
    path.write_text("{not json", encoding="utf-8")
    result = run_cli("apply", "--repo", fixture, "--file", "parser.py", "--proposal", path,
                     "--approve", "0" * 64, "--profile", "parser")
    assert result.returncode != 0
    assert "json" in result.stderr.lower()
