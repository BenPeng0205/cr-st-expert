from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any


DEPENDENCY_LABEL = "\u5e93\u4f9d\u8d56"
NO_LIBRARY_VALUE = "\u6682\u65e0"
DEPENDENCY_LINE_PATTERN = re.compile(
    r"^\s*///\s*" + re.escape(DEPENDENCY_LABEL) + r"\s*[:\uff1a]\s*(?P<value>.+?)\s*$",
    flags=re.MULTILINE,
)
VERSION_PATTERN = re.compile(r"^\d+(?:\.\d+){1,5}$")
NO_LIBRARY_VALUES = {NO_LIBRARY_VALUE, "\u65e0", "none", "None", "N/A", "NA", "-"}
VERSION_POLICY_VALUES = {"installed", "project", "default"}

LIBRARY_ID_PATTERN = re.compile(r"^[A-Za-z0-9_]+(?:[ .-][A-Za-z0-9_]+)*$")

ALIASES = {
    "Element Collections": "ElementCollections",
    "CAA Types Extern": "CAA Types",
}

SYMBOL_DEPENDENCY_RULES = (
    ("RecipeManagement", re.compile(r"\b(?:RecipeManagement|RecipeManCommands|RCP\.)\b")),
    ("SysTypes", re.compile(r"\bRTS_IEC_[A-Za-z0-9_]+\b")),
    ("SysMem", re.compile(r"\b(?:SysMem\.|SysMemCpy|SysMemMove)\b")),
    ("NBS", re.compile(r"\b(?:NBS\.|TCP_Client|TCP_Server|UDP_Peer)\b")),
    ("3SLicense", re.compile(r"\b__(?:CHECKLICENSE|CHECKLICENSEBIT)\b")),
    ("SM3_Basic", re.compile(r"\b(?:SM3_Basic|AXIS_REF_SM3|MC_POWER|MC_MOVEABSOLUTE|SMC_AXIS_STATE)\b", flags=re.IGNORECASE)),
    ("ElementCollections", re.compile(r"\b(?:ElementCollections|COL\.)\b")),
)


@dataclass
class DependencyParseResult:
    dependencies: list[dict[str, Any]] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    header_count: int = 0
    no_library_header_count: int = 0


def canonical_dependency_name(name: str) -> str:
    stripped = name.strip()
    return ALIASES.get(stripped, stripped)


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate library identity field")
        result[key] = value
    return result


def split_dependency_value(value: str) -> tuple[list[str], list[str]]:
    stripped = value.strip()
    if not stripped:
        return [], ["library dependency must not be empty; use \u6682\u65e0 when unknown."]
    if stripped.startswith(("{", "[")):
        try:
            data = json.loads(stripped, object_pairs_hook=_unique_fields)
            items = data if isinstance(data, list) else [data]
            if not items or not all(isinstance(item, dict) for item in items):
                raise ValueError("Expected identity object or nonempty object array")
            return [json.dumps(item, ensure_ascii=False) for item in items], []
        except ValueError:
            return [], ["invalid library dependency JSON identity."]
    if stripped in NO_LIBRARY_VALUES:
        return [], []
    if "," in stripped or "\uff0c" in stripped:
        return [], ["library dependency entries must use ';' and Library@Version, not CODESYS display text."]
    return [item.strip() for item in re.split(r"[;\uff1b]", stripped) if item.strip()], []


def parse_dependency_token(token: str) -> tuple[dict[str, Any] | None, str | None]:
    raw = token.strip().strip("`")
    if not raw or raw in NO_LIBRARY_VALUES:
        return None, None
    if raw.startswith("{"):
        try:
            item = json.loads(raw, object_pairs_hook=_unique_fields)
        except ValueError:
            return None, "invalid library dependency JSON identity."
        fields = {"name", "company", "version", "version_policy", "namespace", "repository",
                  "placeholder", "source", "sha256", "optional"}
        if (not isinstance(item, dict) or set(item) - fields
                or not item.get("name") or not item.get("company")
                or any(not isinstance(value, str) or not value.strip()
                       or any(ord(char) < 32 for char in value)
                       for key, value in item.items() if key != "optional")
                or ("optional" in item and type(item["optional"]) is not bool)):
            return None, "invalid library dependency identity field."
        version, policy = item.get("version", ""), item.get("version_policy", "")
        if (bool(version) == bool(policy) or (version and not VERSION_PATTERN.fullmatch(version))
                or (policy and policy not in VERSION_POLICY_VALUES)):
            return None, "library dependency requires one exact version or explicit version policy."
        if "sha256" in item and not re.fullmatch(r"[a-fA-F0-9]{64}", item["sha256"]):
            return None, "invalid library dependency SHA256."
        return {**item, "version": version, "version_policy": policy, "raw": raw}, None
    parts = raw.split("|")
    base = parts[0].strip()
    options = {}
    for part in parts[1:]:
        key, separator, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if (not separator or key not in {"company", "namespace", "repository", "placeholder"}
                or not value or key in options or any(ord(char) < 32 for char in value)):
            return None, "invalid library dependency identity field."
        options[key] = value
    if options and not options.get("company"):
        return None, "full library identity requires company."
    raw_name = base
    if "(" in base or ")" in base:
        return None, "library dependency must use LibraryId or LibraryId@Version, not display resolution text."
    if base.count("@") > 1:
        return None, "library dependency token can contain only one @ version separator."
    name = raw_name
    version = ""
    version_policy = ""
    if "@" in base:
        name, version_text = base.split("@", 1)
        name = name.strip()
        version_text = version_text.strip()
        if VERSION_PATTERN.fullmatch(version_text):
            version = version_text
        elif version_text.lower() in VERSION_POLICY_VALUES:
            version_policy = version_text.lower()
        else:
            return None, "library dependency version must be exact numeric, installed, project, or default."
    if options and not version and not version_policy:
        return None, "full library identity requires an explicit version or version policy."
    canonical = name.strip() if options else canonical_dependency_name(name)
    if not LIBRARY_ID_PATTERN.fullmatch(canonical):
        return None, "library dependency must use an explicit LibraryId, not a platform label or display text."
    return {"name": canonical, "version": version, "version_policy": version_policy, "raw": raw, **options}, None


def parse_library_dependencies(content: str) -> DependencyParseResult:
    result = DependencyParseResult()
    versions_by_name: dict[tuple[str, str, str], set[str]] = {}
    options_by_name: dict[tuple[str, str, str], set[tuple[Any, ...]]] = {}
    for match in DEPENDENCY_LINE_PATTERN.finditer(content):
        result.header_count += 1
        value = match.group("value").strip()
        tokens, split_issues = split_dependency_value(value)
        result.issues.extend(split_issues)
        if not tokens:
            result.no_library_header_count += 1
            continue
        for token in tokens:
            item, issue = parse_dependency_token(token)
            if issue:
                result.issues.append(issue)
                continue
            if item is None:
                continue
            result.dependencies.append(item)
            identity = (item["name"], item.get("company", ""), item.get("repository", ""))
            version_choice = item["version"] or item["version_policy"] or "unspecified"
            versions_by_name.setdefault(identity, set()).add(version_choice)
            options_by_name.setdefault(identity, set()).add((item.get("namespace"), item.get("placeholder"),
                item.get("sha256", "").lower(), item.get("optional", False)))
    for (name, company, repository), versions in sorted(versions_by_name.items()):
        if len(versions) > 1:
            result.issues.append(
                f"library dependency {name} declares conflicting exact versions or version policies: {', '.join(sorted(versions))}."
            )
    for (name, company, repository), options in sorted(options_by_name.items()):
        if len(options) > 1:
            result.issues.append(f"library dependency {name} declares conflicting identity options.")
    return result


def dependency_names(content: str) -> set[str]:
    return {item["name"] for item in parse_library_dependencies(content).dependencies}


def required_symbol_dependencies(content: str) -> set[str]:
    body = re.sub(r"//.*", "", content)
    required: set[str] = set()
    for name, pattern in SYMBOL_DEPENDENCY_RULES:
        if pattern.search(body):
            required.add(name)
    return required
