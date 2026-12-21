import json
from pathlib import Path
import unittest

from agent_ops.task_contract import CONTRACT_VERSION, validate_task_envelope

DIGEST = "a" * 64


def valid_payload():
    return {
        "schema_version": CONTRACT_VERSION,
        "task_id": "TASK-AGENT-OPS-001",
        "owner": "ABU TAHER",
        "target_repository": "TRTT-VOYAGE/TRTT-Spider-Agent-Engine",
        "mode": "PLAN_ONLY",
        "execution_authorized": False,
        "scope": {
            "paths": ["agent_ops/task_contract.py", "tests/test_task_contract.py"],
            "acceptance_checks": ["PYTHON_TESTS_PASS", "SCHEMA_VALID"],
        },
        "evidence": [{
            "evidence_id": "SOURCE-README-001",
            "sha256": DIGEST,
            "asserted_verified": True,
        }],
        "requested_actions": [],
    }


class TaskContractTests(unittest.TestCase):
    def test_schema_is_closed_and_matches_python_contract(self):
        schema_path = Path(__file__).resolve().parents[1] / "schemas" / "agent-task-envelope.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["required"]), set(schema["properties"]))
        self.assertEqual(schema["properties"]["mode"]["const"], "PLAN_ONLY")
        self.assertIs(schema["properties"]["execution_authorized"]["const"], False)
        self.assertEqual(schema["properties"]["requested_actions"]["maxItems"], 0)

    def test_valid_envelope_passes_without_execution(self):
        result = validate_task_envelope(valid_payload())
        self.assertEqual(result["decision"], "PASS")
        self.assertEqual(result["accepted_task_id"], "TASK-AGENT-OPS-001")
        self.assertEqual(result["evidence_digests"], [DIGEST])
        self.assertEqual(result["reasons"], [])

    def test_validation_is_deterministic(self):
        payload = valid_payload()
        self.assertEqual(validate_task_envelope(payload), validate_task_envelope(payload))

    def test_unknown_fields_fail_closed(self):
        payload = valid_payload()
        payload["secret"] = "must-not-be-echoed"
        result = validate_task_envelope(payload)
        self.assertEqual(result["decision"], "BLOCK")
        self.assertIn("UNKNOWN_TOP_LEVEL_FIELDS", result["reasons"])
        self.assertNotIn("must-not-be-echoed", str(result))

    def test_non_trtt_repository_namespace_rejected(self):
        payload = valid_payload()
        payload["target_repository"] = "someone/private-repo"
        self.assertIn("TARGET_REPOSITORY_FORMAT_INVALID",
                      validate_task_envelope(payload)["reasons"])

    def test_execution_must_remain_disabled(self):
        payload = valid_payload()
        payload["execution_authorized"] = True
        self.assertIn("EXECUTION_MUST_REMAIN_DISABLED",
                      validate_task_envelope(payload)["reasons"])

    def test_only_plan_only_mode_is_accepted(self):
        payload = valid_payload()
        payload["mode"] = "EXECUTE"
        self.assertIn("MODE_MUST_BE_PLAN_ONLY",
                      validate_task_envelope(payload)["reasons"])

    def test_requested_actions_are_forbidden(self):
        payload = valid_payload()
        payload["requested_actions"] = ["merge"]
        self.assertIn("SIDE_EFFECT_ACTIONS_FORBIDDEN",
                      validate_task_envelope(payload)["reasons"])

    def test_path_traversal_is_rejected(self):
        payload = valid_payload()
        payload["scope"]["paths"] = ["agent_ops/../../secrets.txt"]
        self.assertIn("SCOPE_PATHS_INVALID",
                      validate_task_envelope(payload)["reasons"])

    def test_paths_must_match_schema_character_set(self):
        invalid_paths = [
            "folder name/file.py",
            "folder/naïve.py",
            "C:/Windows/system.ini",
            "folder/file:name.py",
            "folder/file\tname.py",
            "folder//file.py",
            "folder/./file.py",
            "folder/../file.py",
            "~/.ssh/config",
            "/etc/passwd",
            r"folder\\file.py",
        ]
        for path in invalid_paths:
            with self.subTest(path=path):
                payload = valid_payload()
                payload["scope"]["paths"] = [path]
                result = validate_task_envelope(payload)
                self.assertEqual(result["decision"], "BLOCK")
                self.assertIn("SCOPE_PATHS_INVALID", result["reasons"])

    def test_normalized_repository_relative_paths_are_accepted(self):
        payload = valid_payload()
        payload["scope"]["paths"] = [
            "agent_ops/task_contract.py",
            "docs/AGENT-OPERATIONS-CONTRACT.md",
            "tests/test_task_contract.py",
        ]
        self.assertEqual(validate_task_envelope(payload)["decision"], "PASS")

    def test_duplicate_paths_and_acceptance_checks_are_rejected(self):
        payload = valid_payload()
        payload["scope"]["paths"].append(payload["scope"]["paths"][0])
        payload["scope"]["acceptance_checks"].append("PYTHON_TESTS_PASS")
        result = validate_task_envelope(payload)
        self.assertIn("SCOPE_PATHS_INVALID", result["reasons"])
        self.assertIn("ACCEPTANCE_CHECKS_INVALID", result["reasons"])

    def test_unverified_evidence_blocks_and_suppresses_digests(self):
        payload = valid_payload()
        payload["evidence"][0]["asserted_verified"] = False
        result = validate_task_envelope(payload)
        self.assertEqual(result["decision"], "BLOCK")
        self.assertIsNone(result["accepted_task_id"])
        self.assertEqual(result["evidence_digests"], [])
        self.assertIn("EVIDENCE_NOT_ASSERTED_VERIFIED", result["reasons"])

    def test_malformed_digest_blocks(self):
        payload = valid_payload()
        payload["evidence"][0]["sha256"] = "not-a-digest"
        self.assertIn("EVIDENCE_DIGEST_INVALID",
                      validate_task_envelope(payload)["reasons"])

    def test_duplicate_evidence_ids_block(self):
        payload = valid_payload()
        payload["evidence"].append(dict(payload["evidence"][0]))
        self.assertIn("EVIDENCE_ID_DUPLICATE",
                      validate_task_envelope(payload)["reasons"])

    def test_non_object_payload_blocks_without_echo(self):
        result = validate_task_envelope("PRIVATE-IDENTIFIER")
        self.assertEqual(result["decision"], "BLOCK")
        self.assertNotIn("PRIVATE-IDENTIFIER", str(result))
        self.assertEqual(result["evidence_digests"], [])


if __name__ == "__main__":
    unittest.main()
