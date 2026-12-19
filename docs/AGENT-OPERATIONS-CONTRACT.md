# Agent Operations Contract — PLAN_ONLY Task Envelope

**Repository:** TRTT-VOYAGE/TRTT-Spider-Agent-Engine  
**Hub role:** Agent Operations Lead (GUP-01)  
**Contract version:** 1.0.0  
**Status:** Implemented as a local validator; runtime integration is not implemented.

## Purpose

Define a small, deterministic intake boundary for caller-supplied agent work envelopes. The module validates that a proposed work item is bounded and remains in PLAN_ONLY mode before any future planner adapter is considered.

This is an initial contract slice for the Agent Operations hub. It does not replace the GUP Core Contract in Discovery Hub and does not create a second public-repository registry.

## Input contract

The envelope contains only:
- A stable task ID and the exact human Owner identity.
- A TRTT-VOYAGE repository-name string.
- mode=PLAN_ONLY and execution_authorized=false.
- A bounded list of repository-relative paths and acceptance-check IDs.
- Caller-asserted evidence IDs and SHA-256 digest strings.
- An empty requested_actions array.

Unknown fields are rejected. Scope paths must be relative, normalized, unique and free of traversal segments. Lists are bounded to 25 entries.

## Output contract

The validator returns a deterministic object:
- decision: PASS or BLOCK.
- contract_version: 1.0.0.
- accepted_task_id: populated only on PASS.
- reasons: stable reason codes; no caller-provided private text is echoed.
- evidence_digests: sorted, unique digests on PASS; empty on BLOCK.

Any validation failure blocks the whole envelope and suppresses the task ID and evidence digests.

## Trust and safety boundaries

- asserted_verified=true is a caller assertion. This module does not fetch or independently verify evidence or prove that a digest matches a source.
- The repository-name pattern checks only the TRTT-VOYAGE/<slug> format. It does not prove that a repository exists, is public, is allowlisted, or is accessible.
- The module performs no network or GitHub API calls, reads no credentials, starts no subprocess, writes no files and executes no task.
- Side-effect requests are always rejected. No merge, branch write, workflow dispatch, release, deployment or publishing operation is available.
- A PASS is structural validation only. It is not Owner approval, GitHub permission, a runtime readiness signal or authorization to execute.

## Validation

Run from the repository root:

\`\`\`bash
python -m compileall -q agent_ops tests
python -m unittest discover -s tests -v
python -m json.tool schemas/agent-task-envelope.schema.json
\`\`\`

The test suite covers valid input, determinism, unknown fields, invalid repository namespace, execution lock, forbidden actions, path traversal, duplicate scope/evidence IDs, unverified evidence, malformed digests and failure-output redaction.

## Relationship to GUP / Spider Web

The Agent Operations hub owns this intake contract. Discovery Hub remains the owner of the GUP Core Contract, planner, public repository registry and Spider Web graph. No API, runtime, shared database, workflow dispatch or automated integration is claimed by this PR.
