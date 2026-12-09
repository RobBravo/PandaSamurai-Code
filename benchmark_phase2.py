"""Phase 2, series B pilot harness.

The harness deliberately keeps proposal generation and application separate.  ``prepare``
creates disposable, committed Git fixtures and stores only reviewable proposals plus
JSONL measurements.  ``apply`` requires an explicit, unambiguous diff hash and uses
the normal Phase 1 apply path before performing an independent Git scope check.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from pathlib import Path
from typing import Any

import phase1

MODEL = phase1.MODEL
MODEL_DIGEST = phase1.MODEL_DIGEST
OLLAMA_URL = phase1.OLLAMA_URL
PROMPT = (
    "Fix parse_line so it splits on &&, preserves empty fields, removes only a "
    "single terminal CR/LF, and preserves all other spaces. Return one exact "
    "replacement for parser.py."
)
VARIANT_A_PROMPT = (
    "Fix parse_line so it splits on &&, preserves empty fields, removes only a "
    "single terminal line ending: CRLF counts as one two-character ending, while "
    "LF or CR counts as one character; preserve all other spaces. Return one exact "
    "replacement for parser.py."
)
SOURCE = """def parse_line(line):
    return [part for part in line.rstrip('\\r\\n').split('&&') if part]
"""
VARIANTS = {
    "A": "filters empties",
    "B": "strip() removes spaces",
}


class HarnessError(Exception):
    pass


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Keep the loopback-only transport from following a server redirect."""

    def _reject(self, request, fp, code, msg, headers):
        raise HarnessError(f"Ollama redirect rejected (HTTP {code})")

    http_error_301 = _reject
    http_error_302 = _reject
    http_error_303 = _reject
    http_error_307 = _reject
    http_error_308 = _reject


def _validate_ollama_url(url: str) -> str:
    """Allow only the pinned, loopback Ollama endpoint used by the pilot."""
    parsed = urlsplit(url)
    if (parsed.scheme, parsed.hostname, parsed.port, parsed.path) != ("http", "127.0.0.1", 11434, "/api/chat"):
        raise HarnessError("Ollama URL must be exactly http://127.0.0.1:11434/api/chat")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise HarnessError("Ollama URL must not contain credentials, query, or fragment")
    return url


def _git(repo: Path, *args: str, timeout: int = 20) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-c", "safe.directory=*", "-C", str(repo), *args],
                          text=True, capture_output=True, timeout=timeout)


def _git_checked(repo: Path, *args: str) -> str:
    result = _git(repo, *args)
    if result.returncode:
        raise HarnessError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    # Preserve leading status columns and NUL delimiters for porcelain -z.
    return result.stdout if "-z" in args else result.stdout.strip()


def _fixture_source(variant: str) -> str:
    if variant == "A":
        return SOURCE
    if variant == "B":
        return """def parse_line(line):
    return [part.strip() for part in line.rstrip('\\r\\n').split('&&')]
"""
    raise HarnessError(f"unknown variant: {variant}")


def create_fixture(out: str | Path, variant: str, repetition: int) -> Path:
    """Create one fresh committed fixture; never reuse or mutate a source repo."""
    root = Path(out).resolve() / f"variant-{variant.lower()}-repeat-{repetition}"
    if root.exists():
        raise HarnessError(f"fixture already exists: {root}")
    root.mkdir(parents=True)
    (root / "parser.py").write_text(_fixture_source(variant), encoding="utf-8", newline="")
    for args in (("init",), ("config", "user.email", "phase2@example.invalid"),
                 ("config", "user.name", "Phase 2 Pilot"), ("add", "parser.py"),
                 ("commit", "-m", "fixture baseline")):
        _git_checked(root, *args)
    return root


def _system_metrics() -> dict[str, Any]:
    metrics: dict[str, Any] = {"ram_peak_bytes": None, "vram_total_bytes": None,
                               "vram_used_bytes": None, "gpu_name": None}
    try:
        import resource
        metrics["ram_peak_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1024 if os.name == "nt" else 1)
    except (ImportError, AttributeError, OSError):
        pass
    try:
        proc = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used",
                               "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3)
        if proc.returncode == 0 and proc.stdout.strip():
            name, total, used = [x.strip() for x in proc.stdout.splitlines()[0].split(",")]
            metrics.update(gpu_name=name, vram_total_bytes=int(float(total) * 1024 * 1024),
                           vram_used_bytes=int(float(used) * 1024 * 1024))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return metrics


def _base_record(variant: str, mode: str, repetition: int, repo: Path, prediction_tokens: int = 1024) -> dict[str, Any]:
    source = (repo / "parser.py").read_bytes()
    return {
        "series": "B", "variant": variant, "variant_description": VARIANTS[variant],
        "mode": mode, "repetition": repetition,
        "run_id": f"{variant}-{mode}-r{repetition}", "repo": str(repo), "file": "parser.py",
        "source_sha256": hashlib.sha256(source).hexdigest(), "model": MODEL,
        "model_digest": MODEL_DIGEST, "num_ctx": 4096, "think": True, "prediction_tokens": prediction_tokens,
        "temperature": 0, "seed": 42, "prompt_sha256": hashlib.sha256(_prompt(variant).encode()).hexdigest(),
        "classification": "synthetic_parser", "scope": ["parser.py"],
        "elapsed_ms": None, "first_token_ms": None, "input_tokens": None, "output_tokens": None,
        "proposal_sha256": None, "proposal_path": None, "status": "error", "error": None,
        **_system_metrics(),
    }


def _ollama_json(body: dict[str, Any], url: str) -> tuple[dict[str, Any], float]:
    _validate_ollama_url(url)
    started = time.perf_counter()
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"content-type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())
    try:
        with opener.open(request, timeout=300) as response:
            raw = response.read(128 * 1024 + 1)
            if response.status != 200:
                raise HarnessError(f"Ollama HTTP {response.status}")
    except (OSError, urllib.error.URLError) as exc:
        raise HarnessError(f"Ollama request failed: {exc}") from exc
    if len(raw) > 128 * 1024:
        raise HarnessError("Ollama response exceeds byte cap")
    try:
        return json.loads(raw), (time.perf_counter() - started) * 1000
    except json.JSONDecodeError as exc:
        raise HarnessError("Ollama returned invalid JSON") from exc


def _prompt(variant: str) -> str:
    return VARIANT_A_PROMPT if variant == "A" else PROMPT


def _direct_proposal(text: str, url: str, prediction_tokens: int = 1024,
                     prompt: str = PROMPT) -> tuple[dict[str, str], dict[str, Any], float]:
    schema = {"type": "object", "properties": {"old": {"type": "string"}, "new": {"type": "string"}},
              "required": ["old", "new"], "additionalProperties": False}
    body = {"model": MODEL, "messages": [{"role": "user", "content": f"Task: {prompt}\n\n{text}"}],
            "format": schema, "stream": False, "think": True,
            "options": {"num_ctx": 4096, "num_predict": prediction_tokens, "temperature": 0, "seed": 42}}
    reply, elapsed = _ollama_json(body, url)
    if reply.get("model") not in (None, MODEL) or reply.get("done") is not True:
        raise HarnessError("unexpected Ollama response")
    if reply.get("digest") not in (None, MODEL_DIGEST):
        raise HarnessError("Ollama model digest mismatch")
    content = reply.get("message", {}).get("content", "")
    try:
        args = json.loads(content)
    except (TypeError, json.JSONDecodeError) as exc:
        detail = {k: reply.get(k) for k in ("done_reason", "prompt_eval_count", "eval_count", "total_duration")}
        raise HarnessError(f"direct chat did not return JSON old/new; response_metrics={detail}") from exc
    if not isinstance(args, dict) or set(args) != {"old", "new"} or not all(isinstance(v, str) for v in args.values()):
        detail = {k: reply.get(k) for k in ("done_reason", "prompt_eval_count", "eval_count", "total_duration")}
        raise HarnessError(f"direct chat JSON is not exactly old/new; response_metrics={detail}")
    return args, reply, elapsed


def _proposal(repo: Path, mode: str, output: Path, url: str, prediction_tokens: int = 1024,
              prompt: str = PROMPT) -> tuple[dict[str, Any], float, dict[str, Any]]:
    source = (repo / "parser.py").read_text(encoding="utf-8")
    if mode == "agent":
        started = time.perf_counter()
        proc = subprocess.run([sys.executable, str(Path(__file__).with_name("phase1.py")), "change",
                               "--repo", str(repo), "--file", "parser.py", "--task", prompt,
                               "--proposal", str(output), "--prediction-tokens", str(prediction_tokens)], capture_output=True, text=True, timeout=300)
        if proc.returncode:
            raise HarnessError((proc.stderr or proc.stdout).strip()[:4096])
        proposal = json.loads(proc.stdout)
        return proposal, (time.perf_counter() - started) * 1000, {"response_contract": "phase1_tool_propose_edit", "stdout": proc.stdout[-4096:]}
    args, reply, elapsed = _direct_proposal(source, url, prediction_tokens, prompt)
    proposal = {"root": str(repo), "file": "parser.py",
                "original_sha256": hashlib.sha256(source.encode()).hexdigest(), "old": args["old"], "new": args["new"]}
    proposal["diff"] = phase1.render_diff("parser.py", source.encode(), args["old"], args["new"])
    proposal["diff_sha256"] = phase1.proposal_sha256(proposal)
    output.write_text(json.dumps(proposal, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    return proposal, elapsed, {"response_contract": "ollama_json_format_old_new", "ollama": {k: reply.get(k) for k in ("total_duration", "prompt_eval_count", "eval_count")}}


def _independent_scope(repo: Path) -> tuple[bool, list[str], list[str]]:
    """Check exactly one unstaged tracked regular file changed, NUL-safely."""
    names_raw = _git_checked(repo, "diff", "--name-only", "-z")
    names = [item for item in names_raw.split("\x00") if item] if names_raw else []
    status_raw = _git_checked(repo, "status", "--porcelain=v1", "-z")
    status = [item for item in status_raw.split("\x00") if item] if status_raw else []
    try:
        phase1._path(repo, "parser.py")
        status_paths = [(entry[:2], entry[3:]) for entry in status if len(entry) >= 4]
        ok = (names == ["parser.py"] and len(status_paths) == 1 and
              status_paths[0] == (" M", "parser.py"))
    except phase1.Phase1Error:
        ok = False
    return ok, names, status


def prepare(out: str | Path, repeats: int = 1, url: str = OLLAMA_URL,
            prediction_tokens: int = 1024, variant: str | None = None) -> Path:
    if prediction_tokens not in (1024, 2048):
        raise HarnessError("prediction_tokens must be 1024 or 2048")
    variants = (variant,) if variant else tuple(VARIANTS)
    if any(item not in VARIANTS for item in variants):
        raise HarnessError("variant must be A or B")
    out_path = Path(out).resolve()
    out_path.mkdir(parents=True, exist_ok=True)
    metrics_path = out_path / "metrics.jsonl"
    with metrics_path.open("w", encoding="utf-8", newline="") as metrics_file:
        for variant in variants:
            for mode in ("agent", "direct"):
                for repetition in range(1, repeats + 1):
                    repo = create_fixture(out_path, variant, repetition) if mode == "agent" else create_fixture(out_path / "direct", variant, repetition)
                    record = _base_record(variant, mode, repetition, repo, prediction_tokens)
                    # Keep review artifacts outside the disposable Git root so the
                    # independent apply scope check can require parser.py only.
                    candidate = out_path / "candidates" / f"{record['run_id']}.json"
                    candidate.parent.mkdir(parents=True, exist_ok=True)
                    started = time.perf_counter()
                    try:
                        proposal, inner_elapsed, extras = _proposal(repo, mode, candidate, url, prediction_tokens, _prompt(variant))
                        record.update(status="prepared", elapsed_ms=round(inner_elapsed or (time.perf_counter() - started) * 1000, 3),
                                      proposal_sha256=proposal["diff_sha256"], proposal_path=str(candidate), **extras)
                        if "prompt_eval_count" in extras.get("ollama", {}):
                            record["input_tokens"] = extras["ollama"]["prompt_eval_count"]
                        if "eval_count" in extras.get("ollama", {}):
                            record["output_tokens"] = extras["ollama"]["eval_count"]
                    except (HarnessError, OSError, ValueError, json.JSONDecodeError) as exc:
                        record["error"] = str(exc)
                    metrics_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                    metrics_file.flush()
    return metrics_path


def apply_approved(metrics: str | Path, approvals: list[str], run_id: str | None = None) -> Path:
    metrics_path = Path(metrics).resolve()
    rows = [json.loads(line) for line in metrics_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = [row for row in rows if row.get("proposal_sha256") in approvals and (run_id is None or row.get("run_id") == run_id)]
    by_hash: dict[str, list[dict[str, Any]]] = {}
    for row in selected:
        by_hash.setdefault(row["proposal_sha256"], []).append(row)
    if not approvals:
        raise HarnessError("at least one --approve hash is required")
    if not selected or any(h not in by_hash for h in approvals):
        raise HarnessError("approval hash not found in metrics")
    if any(len(items) != 1 for items in by_hash.values()):
        raise HarnessError("approval hash maps to multiple runs; provide --run-id")
    results_path = metrics_path.with_name("apply-results.jsonl")
    with results_path.open("a", encoding="utf-8", newline="") as handle:
        for row in selected:
            repo = Path(row["repo"])
            proposal = Path(row["proposal_path"])
            started = time.perf_counter()
            proc = subprocess.run([sys.executable, str(Path(__file__).with_name("phase1.py")), "apply",
                                   "--repo", str(repo), "--file", "parser.py", "--proposal", str(proposal),
                                   "--approve", row["proposal_sha256"], "--profile", "parser"],
                                  capture_output=True, text=True, timeout=60)
            independent_ok, names, status = _independent_scope(repo)
            result = {"run_id": row["run_id"], "proposal_sha256": row["proposal_sha256"],
                      "code": proc.returncode, "elapsed_ms": round((time.perf_counter() - started) * 1000, 3),
                      "git_diff_names": names, "git_status": status, "independent_scope_ok": independent_ok,
                      "output": (proc.stdout + proc.stderr)[-4096:]}
            if proc.returncode != 0 or not independent_ok:
                result["status"] = "failed"
            else:
                result["status"] = "applied"
            handle.write(json.dumps(result, ensure_ascii=False) + "\n")
    return results_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare", help="create fixtures and proposal-only JSONL evidence")
    prep.add_argument("--out", required=True)
    prep.add_argument("--repeats", type=int, default=1)
    prep.add_argument("--ollama-url", default=OLLAMA_URL)
    prep.add_argument("--prediction-tokens", type=int, choices=(1024, 2048), default=1024)
    prep.add_argument("--variant", choices=tuple(VARIANTS))
    app = sub.add_parser("apply", help="apply only explicitly approved proposal hashes")
    app.add_argument("--metrics", required=True)
    app.add_argument("--approve", action="append", required=True)
    app.add_argument("--run-id")
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            if args.repeats < 1:
                raise HarnessError("--repeats must be positive")
            print(json.dumps({"metrics": str(prepare(args.out, args.repeats, _validate_ollama_url(args.ollama_url), args.prediction_tokens, args.variant))}))
        else:
            print(json.dumps({"results": str(apply_approved(args.metrics, args.approve, args.run_id))}))
        return 0
    except (HarnessError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
