"""Unit tests keeping the fan deployment safety gate closed."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from awcc_linux import fan_integrity


class FanDeploymentTests(unittest.TestCase):
    def test_installation_alone_never_opens_deployment_gate(self):
        with patch.object(fan_integrity, "fan_candidate_reason", return_value=None), \
                patch.object(fan_integrity, "protected", side_effect=FileNotFoundError):
            self.assertIn("end-to-end", fan_integrity.fan_deployment_reason())

    def test_verified_record_is_bound_to_exact_payload_hardware_and_protocol(self):
        with tempfile.TemporaryDirectory() as directory:
            record = Path(directory) / "verified.json"
            data = {
                "protocol": 1,
                "model": fan_integrity.MODEL,
                "bios": fan_integrity.BIOS,
                "payload_sha256": "test-digest",
                "status": "e2e-verified",
            }
            with patch.object(fan_integrity, "DEPLOYMENT", record), \
                    patch.object(fan_integrity, "fan_candidate_reason", return_value=None), \
                    patch.object(fan_integrity, "protected", return_value=True), \
                    patch.object(fan_integrity, "payload_digest", return_value="test-digest"):
                record.write_text(json.dumps(data))
                self.assertIsNone(fan_integrity.fan_deployment_reason())
                for key in data:
                    record.write_text(json.dumps({**data, key: "changed"}))
                    self.assertIsNotNone(fan_integrity.fan_deployment_reason(), key)

    def test_writable_record_cannot_enable_ui(self):
        with patch.object(fan_integrity, "fan_candidate_reason", return_value=None), \
                patch.object(fan_integrity, "protected", return_value=False):
            self.assertIn("root", fan_integrity.fan_deployment_reason())

    def test_candidate_rejects_symlinked_or_user_owned_helper(self):
        with patch.object(fan_integrity, "helper_payload_reason", return_value=None), \
                patch.object(fan_integrity, "protected", return_value=False):
            self.assertIn("root", fan_integrity.fan_candidate_reason())


if __name__ == "__main__":
    unittest.main()
