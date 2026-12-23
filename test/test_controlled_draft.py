import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from test_draft_preflight import _contract


ROOT = Path(__file__).resolve().parents[1]


class ControlledDraftTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.marker = Path(temp.name) / "started"

    def execute(self, contract, program):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts/controlled_draft.py"), "-",
             "--generator", sys.executable, "-B", "-X", "utf8", "-c", program, str(self.marker)],
            capture_output=True, input=json.dumps(contract), text=True, encoding="utf-8",
        )
        return result.returncode, json.loads(result.stdout)

    def test_blocked_never_starts_generator(self):
        contract = _contract()
        contract["critical_behaviors"]["boundary_behavior"]["confirmed"] = False
        code, reply = self.execute(contract, "from pathlib import Path; import sys; Path(sys.argv[1]).touch()")
        self.assertEqual(code, 1)
        self.assertEqual(reply["status"], "blocked")
        self.assertFalse(self.marker.exists())
        self.assertNotIn("source", reply)

    def test_ready_starts_generator_with_full_rules(self):
        contract = _contract()
        contract["object"].update(kind="ENUM", identity="E_SystemState", interface="System state enumeration")
        source = (ROOT / "examples/E_SystemState.st").read_text(encoding="utf-8").strip()
        code, reply = self.execute(contract,
            "import sys,json; from pathlib import Path; "
            "p=json.load(sys.stdin); Path(sys.argv[1]).write_text(json.dumps(p),encoding='utf-8'); "
            f"print(json.dumps(dict(status='generated',source={source!r})))",
        )
        self.assertEqual(code, 0)
        self.assertEqual(reply["source"], source)
        self.assertTrue(reply["static_checked"])
        request = json.loads(self.marker.read_text(encoding="utf-8"))
        self.assertEqual(request["preflight_status"], "ready")
        self.assertEqual(request["generation_contract"], contract)
        order = json.loads((ROOT / "references/mandatory-read-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(reply["checked_rules"], [item["path"] for item in order["mandatory_read_order"]])
        for rule in request["rules"]:
            self.assertEqual(rule["content"], (ROOT / rule["path"]).read_text(encoding="utf-8"))

    def test_failing_generator_source_is_not_returned(self):
        contract = _contract()
        contract["object"].update(kind="FUNCTION_BLOCK", identity="FB_Permit")
        code, reply = self.execute(contract, "import sys; print('FUNCTION_BLOCK FB_Permit'); sys.exit(7)")
        self.assertEqual(code, 1)
        self.assertEqual(reply["status"], "failed")
        self.assertNotIn("source", reply)

    def test_plain_text_refusal_with_zero_exit_is_not_source(self):
        contract = _contract()
        contract["object"].update(kind="FUNCTION_BLOCK", identity="FB_Permit")
        code, reply = self.execute(contract, "print('Missing confirmed interface. No source generated.')")
        self.assertEqual(code, 1)
        self.assertEqual(reply["status"], "failed")
        self.assertNotIn("source", reply)

    def test_first_draft_with_static_issues_is_not_delivered(self):
        contract = _contract()
        contract["object"].update(kind="FUNCTION_BLOCK", identity="FB_Permit")
        code, reply = self.execute(contract,
            "import json; print(json.dumps(dict(status='generated',source='FUNCTION_BLOCK FB_Permit')))",
        )
        self.assertEqual(code, 1)
        self.assertEqual(reply["status"], "blocked")
        self.assertTrue(reply["static_checked"])
        self.assertTrue(any("库依赖" in issue for issue in reply["issues"]))
        self.assertNotIn("source", reply)
