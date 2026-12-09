from __future__ import annotations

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
