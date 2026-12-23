"""Prepare complete ST rules and confirmed decisions before requesting a draft."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


OBJECT_KINDS = {
    "FUNCTION_BLOCK", "FUNCTION", "PROGRAM", "GVL", "ENUM", "STRUCT",
    "INTERFACE", "METHOD", "ACTION", "PROPERTY", "ST_FRAGMENT",
}


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def load_required_rules(root: Path) -> list[dict[str, str]]:
    root = root.resolve()
    manifest_path = root / "references" / "mandatory-read-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("skill_name") != "cr-st-expert":
        raise ValueError("invalid ST Expert mandatory-read manifest")
    order = manifest.get("mandatory_read_order")
    if manifest.get("fail_closed") is not True or not isinstance(order, list) or not order:
        raise ValueError("mandatory-read manifest must contain an ordered rule list")

    rules = []
    seen = set()
    for entry in order:
        name = entry.get("path") if isinstance(entry, dict) else None
        if not _text(name):
            raise ValueError("missing rule path in mandatory-read manifest")
        relative = Path(name)
        target = (root / relative).resolve()
        if (relative.anchor or ".." in relative.parts or target.suffix != ".md"
                or not target.is_relative_to(root) or target in seen):
            raise ValueError(f"invalid or duplicate rule path: {name}")
        content = target.read_text(encoding="utf-8")
        if not content.strip() or "\ufffd" in content:
            raise ValueError(f"empty or invalid rule file: {name}")
        seen.add(target)
        rules.append({"path": name, "content": content})
    if rules[0]["path"] != "SKILL.md":
        raise ValueError("mandatory-read order must start with SKILL.md")
    return rules


def draft_preflight(root: Path, contract: object) -> dict:
    try:
        rules = load_required_rules(root)
    except (OSError, ValueError, RuntimeError) as exc:
        return {"status": "blocked", "issues": [str(exc)]}

    if not isinstance(contract, dict):
        return {"status": "blocked", "issues": ["generation contract must be a JSON object"]}
    issues = []
    target = contract.get("object")
    if not isinstance(target, dict):
        issues.append("object must be confirmed")
    else:
        kind = target.get("kind")
        if not isinstance(kind, str) or kind not in OBJECT_KINDS:
            issues.append("object.kind is missing or unsupported")
        for field in ("identity", "interface", "library_dependencies", "confirmed_by"):
            if not _text(target.get(field)):
                issues.append(f"object.{field} must be provided")
        if target.get("confirmed") is not True:
            issues.append("object.confirmed must be true")

    decisions = contract.get("critical_behaviors")
    if not isinstance(decisions, dict) or not decisions:
        issues.append("critical_behaviors must contain confirmed decisions")
    else:
        for topic in ("expected_behavior", "boundary_behavior"):
            if topic not in decisions:
                issues.append(f"critical_behaviors.{topic} must be confirmed")
        for topic, decision in decisions.items():
            if (not _text(topic) or not isinstance(decision, dict) or decision.get("confirmed") is not True
                    or not all(_text(decision.get(key)) for key in ("decision", "confirmed_by"))):
                issues.append(f"critical_behaviors.{topic} needs a decision and confirmation source")
    if issues:
        return {"status": "blocked", "issues": issues}
    return {"status": "ready", "generation_contract": contract, "rules": rules}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", help="Generation contract JSON file, or - for stdin")
    args = parser.parse_args()
    try:
        contract = json.load(sys.stdin) if args.contract == "-" else json.loads(
            Path(args.contract).read_text(encoding="utf-8")
        )
        result = draft_preflight(Path(__file__).resolve().parents[1], contract)
    except (OSError, ValueError) as exc:
        result = {"status": "blocked", "issues": [str(exc)]}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
