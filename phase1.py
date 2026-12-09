from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

MODEL = "qwen3.5:9b"
MODEL_DIGEST = "56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90"
MAX_BYTES = 256 * 1024
MAX_OUTPUT = 16 * 1024
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"


class Phase1Error(Exception):
    pass


def _root(repo: str | Path) -> Path:
    requested = Path(repo).resolve()
    try:
        out = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(requested), "rev-parse", "--show-toplevel"],
                             check=True, capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise Phase1Error("repo is not a Git repository") from exc
    actual = Path(out).resolve()
    if actual != requested:
        raise Phase1Error("repo root must be the Git root")
    return actual


def _path(repo: Path, relative: str) -> tuple[Path, str]:
    candidate = Path(relative)
    if candidate.is_absolute() or not relative or relative in (".", ".."):
        raise Phase1Error("file must be a relative path")
    rel = Path(os.path.normpath(relative))
    if str(rel).startswith(".."):
        raise Phase1Error("file escapes repo root")
    current = repo
    for part in rel.parts:
        current = current / part
        if current.is_symlink() or (getattr(current.lstat(), "st_file_attributes", 0) & 0x400):
            raise Phase1Error("reparse points and symlinks are not allowed")
    target = current.resolve()
    if target.parent != repo.joinpath(*rel.parts[:-1]).resolve():
        raise Phase1Error("file escapes repo root")
    if not target.is_file() or target.stat().st_nlink > 1:
        raise Phase1Error("file must be a regular single-link file")
    try:
        tracked = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(repo), "ls-files", "--error-unmatch", "--", str(rel)],
                                 check=True, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Phase1Error("file is not tracked") from exc
    if tracked.stdout.strip().replace("\\", "/") != str(rel).replace("\\", "/"):
        raise Phase1Error("file is not tracked")
    return target, str(rel).replace("\\", "/")


def _read(repo: Path, relative: str) -> tuple[Path, str, bytes]:
    target, rel = _path(repo, relative)
    data = target.read_bytes()
    if len(data) > MAX_BYTES:
        raise Phase1Error("file exceeds byte cap")
    if b"\r\n" in data or b"\r" in data:
        raise Phase1Error("CR/LF files are not supported in this slice")
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Phase1Error("file is not UTF-8") from exc
    return target, rel, data


def render_diff(relative: str, original: bytes, old: str, new: str) -> str:
    text = original.decode("utf-8")
    if text.count(old) != 1:
        raise Phase1Error("proposal must match exactly one occurrence")
    if "\r" in old or "\r" in new or "\r" in text:
        raise Phase1Error("CR/LF changes are not supported")
    changed = text.replace(old, new, 1)
    return "".join(difflib.unified_diff(text.splitlines(keepends=True), changed.splitlines(keepends=True),
                                        fromfile=relative, tofile=relative))


def proposal_sha256(proposal: dict) -> str:
    return hashlib.sha256(proposal["diff"].encode("utf-8")).hexdigest()


def inspect(repo: str | Path, relative: str) -> dict:
    _, rel, data = _read(_root(repo), relative)
    return {"file": rel, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "text": data.decode("utf-8")}


def ollama_propose(task: str, text: str, prediction_tokens: int = 1024) -> dict:
    if prediction_tokens not in (1024, 2048):
        raise Phase1Error("prediction_tokens must be 1024 or 2048")
    tool = {"type": "function", "function": {"name": "propose_edit", "description": "Propose one exact text replacement.",
            "parameters": {"type": "object", "properties": {"old": {"type": "string"}, "new": {"type": "string"}},
                           "required": ["old", "new"], "additionalProperties": False}}}
    body = {"model": MODEL, "messages": [{"role": "user", "content": f"Task: {task}\n\n{text}"}],
            "tools": [tool], "stream": False, "think": True,
            "options": {"num_ctx": 4096, "num_predict": prediction_tokens, "temperature": 0, "seed": 42}}
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(OLLAMA_URL, data=data, headers={"content-type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=300) as response:
            if response.status != 200:
                raise Phase1Error(f"Ollama HTTP {response.status}")
            raw = response.read(128 * 1024 + 1)
    except (OSError, urllib.error.URLError) as exc:
        raise Phase1Error(f"Ollama request failed: {exc}") from exc
    if len(raw) > 128 * 1024:
        raise Phase1Error("Ollama response exceeds byte cap")
    try:
        reply = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise Phase1Error("Ollama returned invalid JSON") from exc
    if reply.get("model") not in (None, MODEL) or reply.get("done") is not True:
        raise Phase1Error("unexpected Ollama response")
    if reply.get("digest") not in (None, MODEL_DIGEST):
        raise Phase1Error("Ollama model digest mismatch")
    return _extract_proposal(reply)


def _extract_proposal(reply: dict) -> dict:
    calls = reply.get("message", {}).get("tool_calls", [])
    if len(calls) != 1 or calls[0].get("function", {}).get("name") != "propose_edit":
        raise Phase1Error("expected exactly one propose_edit tool call")
    args = calls[0]["function"].get("arguments")
    if not isinstance(args, dict) or set(args) != {"old", "new"} or not all(isinstance(v, str) for v in args.values()):
        raise Phase1Error("invalid propose_edit arguments")
    return args


def change(repo: str | Path, relative: str, task: str, output: str | Path,
           request=ollama_propose, prediction_tokens: int = 1024) -> dict:
    root = _root(repo)
    _, rel, original = _read(root, relative)
    if prediction_tokens == 1024:
        response = request(task, original.decode("utf-8"))
    else:
        response = request(task, original.decode("utf-8"), prediction_tokens=prediction_tokens)
    args = _extract_proposal(response) if "message" in response else response
    if not isinstance(args, dict) or set(args) != {"old", "new"}:
        raise Phase1Error("invalid propose_edit arguments")
    diff = render_diff(rel, original, args["old"], args["new"])
    proposal = {"root": str(root), "file": rel, "original_sha256": hashlib.sha256(original).hexdigest(),
                "old": args["old"], "new": args["new"], "diff": diff}
    proposal["diff_sha256"] = proposal_sha256(proposal)
    Path(output).write_text(json.dumps(proposal, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    return proposal


def _verify(repo: Path, relative: str) -> dict:
    checker = Path(__file__).with_name("checks") / "verify_parser.py"
    target, _ = _path(repo, relative)
    started = time.perf_counter()
    proc = subprocess.run([sys.executable, "-I", "-B", str(checker), str(target)], cwd=checker.parent,
                          capture_output=True, text=True, timeout=30)
    return {"profile": "parser", "code": proc.returncode, "duration_ms": round((time.perf_counter() - started) * 1000, 3),
            "output": (proc.stdout + proc.stderr)[:MAX_OUTPUT]}


def apply(repo: str | Path, relative: str, proposal_path: str | Path, approval: str, profile: str) -> dict:
    root = _root(repo)
    target, rel, current = _read(root, relative)
    try:
        proposal = json.loads(Path(proposal_path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise Phase1Error(f"invalid proposal JSON: {exc}") from exc
    if not isinstance(proposal, dict):
        raise Phase1Error("proposal must be a JSON object")
    required = ("root", "file", "original_sha256", "old", "new", "diff", "diff_sha256")
    if any(key not in proposal for key in required) or any(not isinstance(proposal[key], str) for key in required):
        raise Phase1Error("proposal has invalid fields")
    if proposal.get("root") != str(root) or proposal.get("file") != rel:
        raise Phase1Error("proposal binding mismatch")
    if proposal.get("original_sha256") != hashlib.sha256(current).hexdigest():
        raise Phase1Error("file changed since proposal")
    if proposal.get("diff_sha256") != proposal_sha256(proposal) or approval != proposal["diff_sha256"]:
        raise Phase1Error("approval does not match proposal")
    if profile != "parser" or rel != "parser.py":
        raise Phase1Error("only parser profile for parser.py is supported")
    old, new = proposal.get("old"), proposal.get("new")
    recomputed_diff = render_diff(rel, current, old, new)
    if recomputed_diff != proposal["diff"]:
        raise Phase1Error("proposal diff does not match the approved replacement")
    updated = current.decode("utf-8").replace(old, new, 1).encode("utf-8")
    mode = target.stat().st_mode
    _target_now = target.read_bytes()
    if _target_now != current:
        raise Phase1Error("file changed before apply")
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(updated)
    try:
        os.chmod(temp, mode)
        os.replace(temp, target)
    finally:
        if temp.exists():
            temp.unlink()
    check = _verify(root, rel)
    if check["code"]:
        raise Phase1Error(f"verification failed: {check}")
    return check


def main(argv=None):
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("inspect", "change"):
        p = sub.add_parser(name); p.add_argument("--repo", required=True); p.add_argument("--file", required=True)
    sub.choices["change"].add_argument("--task", required=True); sub.choices["change"].add_argument("--proposal", required=True)
    sub.choices["change"].add_argument("--prediction-tokens", type=int, choices=(1024, 2048), default=1024)
    p = sub.add_parser("apply")
    for arg in ("repo", "file", "proposal", "approve", "profile"): p.add_argument("--" + arg, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect": result = inspect(args.repo, args.file)
        elif args.command == "apply": result = apply(args.repo, args.file, args.proposal, args.approve, args.profile)
        else: result = change(args.repo, args.file, args.task, args.proposal, prediction_tokens=args.prediction_tokens)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (Phase1Error, OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
