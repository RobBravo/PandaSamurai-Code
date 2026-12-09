from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

import benchmark_phase2 as harness


def test_ollama_url_is_pinned_to_loopback_endpoint():
    assert harness._validate_ollama_url("http://127.0.0.1:11434/api/chat")
    for url in (
        "http://localhost:11434/api/chat",
        "http://127.0.0.1:11435/api/chat",
        "https://127.0.0.1:11434/api/chat",
        "http://127.0.0.1:11434/api/chat?proxy=1",
    ):
        with pytest.raises(harness.HarnessError):
            harness._validate_ollama_url(url)


def test_redirect_handler_rejects_mocked_redirect():
    with pytest.raises(harness.HarnessError, match="redirect rejected"):
        harness._NoRedirectHandler().http_error_302(None, None, 302, "Found", {})


def test_scope_check_is_nul_safe_and_rejects_extra_untracked_file(tmp_path):
    repo = harness.create_fixture(tmp_path, "A", 1)
    parser = repo / "parser.py"
    parser.write_text(parser.read_text(encoding="utf-8").replace("if part", "if part "), encoding="utf-8")
    ok, names, status = harness._independent_scope(repo)
    assert ok is True
    assert names == ["parser.py"]
    assert status == [" M parser.py"]

    (repo / "extra.txt").write_text("untracked", encoding="utf-8")
    ok, names, status = harness._independent_scope(repo)
    assert ok is False
    assert "parser.py" in names
    assert any(entry.startswith("?? extra") for entry in status)


def test_apply_results_append_across_invocations(tmp_path, monkeypatch):
    first_repo = harness.create_fixture(tmp_path, "A", 1)
    second_repo = harness.create_fixture(tmp_path, "B", 1)
    rows = []
    for run_id, repo in (("A-direct-r1", first_repo), ("B-direct-r1", second_repo)):
        parser = repo / "parser.py"
        parser.write_text(parser.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        proposal = tmp_path / f"{run_id}.json"
        proposal.write_text("{}\n", encoding="utf-8")
        rows.append({"run_id": run_id, "repo": str(repo), "proposal_path": str(proposal),
                     "proposal_sha256": run_id})
    metrics = tmp_path / "metrics.jsonl"
    metrics.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    real_run = harness.subprocess.run

    def mock_run(args, **kwargs):
        if str(Path(args[1])).endswith("phase1.py"):
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        return real_run(args, **kwargs)

    monkeypatch.setattr(harness.subprocess, "run", mock_run)
    harness.apply_approved(metrics, [rows[0]["proposal_sha256"]])
    harness.apply_approved(metrics, [rows[1]["proposal_sha256"]])

    results = (tmp_path / "apply-results.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["run_id"] for line in results] == ["A-direct-r1", "B-direct-r1"]


def test_direct_payload_uses_requested_prediction_limit(monkeypatch):
    seen = {}

    def fake_json(body, url):
        seen.update(body=body, url=url)
        return ({"model": harness.MODEL, "done": True,
                 "message": {"content": json.dumps({"old": "x", "new": "y"})}}, 1.0)

    monkeypatch.setattr(harness, "_ollama_json", fake_json)
    harness._direct_proposal("x", harness.OLLAMA_URL, prediction_tokens=2048)
    assert seen["body"]["options"]["num_predict"] == 2048


def test_prepare_variant_and_prediction_limit_are_recorded(tmp_path, monkeypatch):
    calls = []

    def fake_proposal(repo, mode, output, url, prediction_tokens=1024, prompt=None):
        calls.append((repo, mode, prediction_tokens))
        return {"diff_sha256": f"{mode}-hash"}, 1.0, {}

    monkeypatch.setattr(harness, "_proposal", fake_proposal)
    metrics = harness.prepare(tmp_path, repeats=1, url=harness.OLLAMA_URL,
                              prediction_tokens=2048, variant="A")
    rows = [json.loads(line) for line in metrics.read_text(encoding="utf-8").splitlines()]
    assert {row["variant"] for row in rows} == {"A"}
    assert {row["prediction_tokens"] for row in rows} == {2048}
    assert [(mode, limit) for _, mode, limit in calls] == [("agent", 2048), ("direct", 2048)]
