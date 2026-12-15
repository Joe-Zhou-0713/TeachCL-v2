import base64
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "visualization_feedback_scripts_py"))
from sosci_bridge import bridge_html
from sosci_context import read_sosci_context, sign_sosci_fields


class BridgeTests(unittest.TestCase):
    def test_snapshot_matches_survey_and_encodes_untrusted_text(self):
        secret = "test-only-signing-secret-0123456789abcdef"
        fields = {"participant_code": "P_test", "arm_code": "2",
                  "study_phase": "SESSION1", "session_run_id": "VF_P_test_SESSION1_RUN1",
                  "scenario_id": "SCN03_SESSION1_v1"}
        context = read_sosci_context({**fields, "signature": sign_sosci_fields(fields, secret)}, secret)
        html = bridge_html(context, [{"role": "user", "content": "</script>你好"}], False)
        self.assertNotIn("</script>你好", html)
        encoded = re.search(r"atob\('([^']+)'\)", html).group(1)
        data = json.loads(base64.b64decode(encoded))
        self.assertEqual(data["snapshot"]["messages"][0]["content"], "</script>你好")
        self.assertFalse(data["snapshot"]["final"])
        self.assertIn("event.source !== survey", html)
        with patch.dict("os.environ", {"TEACHCL_SOSCI_ORIGIN": "https://example.org/path"}):
            with self.assertRaises(ValueError):
                bridge_html(context, [], False)
