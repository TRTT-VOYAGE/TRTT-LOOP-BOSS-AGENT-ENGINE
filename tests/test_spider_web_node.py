import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_spider_web_node import validate_text


VALID = """schema_version: "1.0.0"
node_id: "TRTT-VOYAGE/TRTT-LOOP-BOSS-AGENT-ENGINE"
visibility: "public"
spider_web:
  role: "repository-spoke"
  node_manifest_status: "PRESENT_ON_MAIN"
  technical_edge_status: "NOT_RUNTIME_TESTED"
operating_contract:
  append_only: true
  deletion_zero: true
  owner_review_required: true
  no_credential_exchange: true
  no_runtime_activation: true
  preserve_repository_ownership_and_release_process: true
validation:
  metadata_source: "repository README and existing main-branch node manifest read-back"
  workflow_status: "CONFIGURED_RESULTS_TRACKED_PER_COMMIT"
  integration_status: "PUBLIC_NAVIGATION_ONLY; RUNTIME_API_DATABASE_AND_DEPLOYMENT_LINKS_NOT_VERIFIED"
"""


class SpiderWebNodeManifestTests(unittest.TestCase):
    def test_valid_manifest_passes(self):
        self.assertEqual(validate_text(VALID), [])

    def test_stale_proposed_lifecycle_is_rejected(self):
        changed = VALID.replace("PRESENT_ON_MAIN", "PROPOSED_IN_THIS_PULL_REQUEST")
        self.assertTrue(any("node_manifest_status" in item for item in validate_text(changed)))

    def test_runtime_claim_is_rejected(self):
        changed = VALID.replace("NOT_RUNTIME_TESTED", "CONNECTED")
        self.assertTrue(any("technical_edge_status" in item for item in validate_text(changed)))

    def test_missing_workflow_evidence_is_rejected(self):
        changed = VALID.replace("CONFIGURED_RESULTS_TRACKED_PER_COMMIT", "PENDING")
        self.assertTrue(any("workflow_status" in item for item in validate_text(changed)))

    def test_integration_overclaim_is_rejected(self):
        changed = VALID.replace(
            "PUBLIC_NAVIGATION_ONLY; RUNTIME_API_DATABASE_AND_DEPLOYMENT_LINKS_NOT_VERIFIED",
            "FULLY_CONNECTED",
        )
        self.assertTrue(any("integration_status" in item for item in validate_text(changed)))

    def test_safety_flags_must_remain_true(self):
        changed = VALID.replace("no_runtime_activation: true", "no_runtime_activation: false")
        self.assertTrue(any("no_runtime_activation" in item for item in validate_text(changed)))


if __name__ == "__main__":
    unittest.main()
