"""Deterministic, offline, PLAN_ONLY validation for agent task envelopes.

This module validates caller-supplied task metadata. It does not execute tasks,
access GitHub, fetch evidence, read credentials, or perform filesystem/network I/O.
A PASS confirms schema-level assertions only; it is not authorization to execute.
"""
from __future__ import annotations

from collections.abc import Mapping
import re
from pathlib import PurePosixPath
from typing import Any

CONTRACT_VERSION = "1.0.0"
_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9._:-]{0,63}$")
_REPOSITORY_RE = re.compile(r"^TRTT-VOYAGE/[A-Za-z0-9_.-]+$")
_REPO_PATH_RE = re.compile(r"^[A-Za-z0-9_./-]+$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

_TOP_LEVEL_KEYS = {
    "schema_version", "task_id", "owner", "target_repository", "mode",
    "execution_authorized", "scope", "evidence", "requested_actions",
}
_SCOPE_KEYS = {"paths", "acceptance_checks"}
_EVIDENCE_KEYS = {"evidence_id", "sha256", "asserted_verified"}


def _is_unique_string_list(value: Any, *, max_items: int, pattern: re.Pattern[str] | None = None) -> bool:
    if not isinstance(value, list) or not value or len(value) > max_items:
        return False
    if any(not isinstance(item, str) or not item.strip() for item in value):
        return False
    if pattern and any(pattern.fullmatch(item) is None for item in value):
        return False
    return len(set(value)) == len(value)


def _safe_repo_path(value: Any) -> bool:
    """Match the JSON Schema path character set and reject ambiguous paths."""
    if not isinstance(value, str) or not value.strip() or value.strip() != value:
        return False
    if _REPO_PATH_RE.fullmatch(value) is None:
        return False
    if value.startswith(("~", "/", "\\")):
        return False
    path = PurePosixPath(value)
    parts = value.split("/")
    return (
        path.as_posix() == value
        and all(part not in ("", ".", "..") for part in parts)
    )


def validate_task_envelope(payload: Any) -> dict[str, Any]:
    """Return a stable PASS/BLOCK result without executing or echoing input.

    Evidence asserted_verified is a caller assertion and is not independently
    checked here. Any failure suppresses the task ID and all evidence digests.
    """
    reasons: list[str] = []
    digests: list[str] = []
    task_id: str | None = None

    if not isinstance(payload, Mapping):
        reasons.append("ENVELOPE_NOT_OBJECT")
        payload = {}
    else:
        unknown = set(payload.keys()) - _TOP_LEVEL_KEYS
        missing = _TOP_LEVEL_KEYS - set(payload.keys())
        if unknown:
            reasons.append("UNKNOWN_TOP_LEVEL_FIELDS")
        if missing:
            reasons.append("MISSING_TOP_LEVEL_FIELDS")

    candidate_id = payload.get("task_id")
    if isinstance(candidate_id, str) and _ID_RE.fullmatch(candidate_id):
        task_id = candidate_id
    else:
        reasons.append("INVALID_TASK_ID")

    if payload.get("schema_version") != CONTRACT_VERSION:
        reasons.append("UNSUPPORTED_SCHEMA_VERSION")
    if payload.get("owner") != "ABU TAHER":
        reasons.append("OWNER_MISMATCH")
    repository = payload.get("target_repository")
    if not isinstance(repository, str) or _REPOSITORY_RE.fullmatch(repository) is None:
        reasons.append("TARGET_REPOSITORY_FORMAT_INVALID")
    if payload.get("mode") != "PLAN_ONLY":
        reasons.append("MODE_MUST_BE_PLAN_ONLY")
    if payload.get("execution_authorized") is not False:
        reasons.append("EXECUTION_MUST_REMAIN_DISABLED")

    scope = payload.get("scope")
    if not isinstance(scope, Mapping):
        reasons.append("SCOPE_NOT_OBJECT")
    else:
        if set(scope.keys()) != _SCOPE_KEYS:
            reasons.append("SCOPE_FIELDS_INVALID")
        paths = scope.get("paths")
        if not _is_unique_string_list(paths, max_items=25) or any(
            not _safe_repo_path(path) for path in (paths if isinstance(paths, list) else [])
        ):
            reasons.append("SCOPE_PATHS_INVALID")
        checks = scope.get("acceptance_checks")
        if not _is_unique_string_list(checks, max_items=25, pattern=_ID_RE):
            reasons.append("ACCEPTANCE_CHECKS_INVALID")

    evidence = payload.get("evidence")
    if not isinstance(evidence, list) or not evidence or len(evidence) > 25:
        reasons.append("EVIDENCE_LIST_INVALID")
    else:
        seen_ids: set[str] = set()
        for item in evidence:
            if not isinstance(item, Mapping) or set(item.keys()) != _EVIDENCE_KEYS:
                reasons.append("EVIDENCE_ITEM_INVALID")
                continue
            evidence_id = item.get("evidence_id")
            digest = item.get("sha256")
            verified = item.get("asserted_verified")
            if not isinstance(evidence_id, str) or _ID_RE.fullmatch(evidence_id) is None:
                reasons.append("EVIDENCE_ID_INVALID")
                continue
            if evidence_id in seen_ids:
                reasons.append("EVIDENCE_ID_DUPLICATE")
            seen_ids.add(evidence_id)
            if not isinstance(digest, str) or _SHA256_RE.fullmatch(digest) is None:
                reasons.append("EVIDENCE_DIGEST_INVALID")
            elif verified is True:
                digests.append(digest)
            if verified is not True:
                reasons.append("EVIDENCE_NOT_ASSERTED_VERIFIED")

    actions = payload.get("requested_actions")
    if not isinstance(actions, list) or actions:
        reasons.append("SIDE_EFFECT_ACTIONS_FORBIDDEN")

    reasons = list(dict.fromkeys(reasons))
    passed = not reasons and task_id is not None
    return {
        "decision": "PASS" if passed else "BLOCK",
        "contract_version": CONTRACT_VERSION,
        "accepted_task_id": task_id if passed else None,
        "reasons": [] if passed else reasons,
        "evidence_digests": sorted(set(digests)) if passed else [],
    }
