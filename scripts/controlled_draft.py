"""Invoke a configured ST generator only after the ST Expert drafting preflight."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from draft_preflight import draft_preflight
from st_semantic_linter import infer_family, lint_file_content


_NATIVE_HEADERS = {
    "FUNCTION_BLOCK": "FUNCTION_BLOCK",
    "FUNCTION": "FUNCTION",
    "PROGRAM": "PROGRAM",
    "ENUM": "TYPE",
    "STRUCT": "TYPE",
}


def check_first_draft(source: str, target: dict) -> list[str]:
    kind = target["kind"]
    family = infer_family("draft.st", source)
    if kind not in _NATIVE_HEADERS and kind != "GVL":
        return [f"Controlled delivery requires a complete supported top-level object; received {kind}."]
    if family != kind.lower():
        return [f"Draft must declare the confirmed object kind {kind}."]
    name = re.split(r"[/\\.]", target["identity"].strip())[-1]
    header = _NATIVE_HEADERS.get(kind)
    if header and not re.search(rf"^[ \t]*{header}[ \t]+{re.escape(name)}\b", source, re.M):
        return [f"Draft must declare the confirmed object {name}."]
    return lint_file_content(f"{name}.st", family, source + "\n")


def controlled_draft(root: Path, contract: object, command: list[str], *, timeout: float = 120) -> dict:
    preflight = draft_preflight(root, contract)
    if preflight["status"] != "ready":
        return preflight
    target = preflight["generation_contract"]["object"]
    if target["kind"] not in _NATIVE_HEADERS and target["kind"] != "GVL":
        return {"status": "blocked", "issues": ["Select a complete supported top-level object for controlled delivery."]}
    request = {
        "instruction": "This request was prepared by the ST Expert controlled entry after a successful "
        "draft_preflight. Apply the complete supplied rules and confirmed contract. "
        "Return exactly one JSON object with status generated and source containing only ST. "
        "If a key fact is still missing, return an object with status blocked and no source.",
        "preflight_status": preflight["status"],
        "generation_contract": preflight["generation_contract"],
        "delivery_conditions": [
            "The first draft must pass the ST Expert static checks before any source is released.",
            "A FUNCTION_BLOCK requires a BOOL error output and an error ID output as defined by ST Expert.",
            "If a delivery condition conflicts with the confirmed interface, return status blocked.",
        ],
        "rules": preflight["rules"],
    }
    try:
        generated = subprocess.run(
            command,
            input=json.dumps(request, ensure_ascii=False) + "\n",
            capture_output=True,
            encoding="utf-8",
            check=False,
            timeout=timeout,
        )
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        return {"status": "failed", "issues": [f"Generator execution failed: {type(exc).__name__}"]}
    if generated.returncode != 0:
        return {"status": "failed", "issues": [f"Generator exited with code {generated.returncode}."]}
    try:
        reply = json.loads(generated.stdout)
    except ValueError:
        return {"status": "failed", "issues": ["Generator did not return a valid JSON result."]}
    if isinstance(reply, dict) and reply.get("status") == "blocked":
        return {"status": "blocked", "issues": ["Generator reported missing information."]}
    if (not isinstance(reply, dict) or reply.get("status") != "generated"
            or not isinstance(reply.get("source"), str) or not reply["source"].strip()):
        return {"status": "failed", "issues": ["Generator did not return a generated ST result."]}
    source = reply["source"].strip()
    issues = check_first_draft(source, target)
    if issues:
        return {"status": "blocked", "issues": issues, "static_checked": True}
    return {
        "status": "generated", "source": source, "static_checked": True,
        "checked_rules": [rule["path"] for rule in preflight["rules"]],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", help="Generation contract JSON file, or - for stdin")
    parser.add_argument("--timeout", type=float, default=120, help="Generator timeout in seconds")
    generator = parser.add_mutually_exclusive_group(required=True)
    generator.add_argument("--generator", nargs=argparse.REMAINDER, help="Executable and its arguments")
    generator.add_argument("--codex", action="store_true", help="Use the locally installed Codex CLI")
    args = parser.parse_args()
    if (not args.codex and not args.generator) or not 0 < args.timeout < float("inf"):
        parser.error("a generator command and a positive finite timeout are required")
    root = Path(__file__).resolve().parents[1]
    command = args.generator
    if args.codex:
        runtime = os.environ.get("CODEX_APP_RUNTIME_CLI_PATH")
        executable = runtime if runtime and Path(runtime).is_file() else shutil.which("codex")
        if not executable:
            print(json.dumps({"status": "blocked", "issues": ["Codex CLI was not found."]}))
            return 1
        command = [executable, "exec", "--ephemeral", "--ignore-user-config",
                   "--no-read-memories", "--no-subagents", "--skip-git-repo-check",
                   "--sandbox", "read-only", "--color", "never", "-C", str(root), "-"]
    try:
        contract = json.load(sys.stdin) if args.contract == "-" else json.loads(
            Path(args.contract).read_text(encoding="utf-8")
        )
        result = controlled_draft(root, contract, command, timeout=args.timeout)
    except (OSError, ValueError) as exc:
        result = {"status": "blocked", "issues": [str(exc)]}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "generated" else 1


if __name__ == "__main__":
    raise SystemExit(main())
