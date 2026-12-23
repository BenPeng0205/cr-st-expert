import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]


def _contract():
    return {
        "object": {
            "kind": "METHOD", "identity": "FB_Permit.M_Reset",
            "interface": "BOOL", "library_dependencies": "暂无", "confirmed_by": "对象读回", "confirmed": True,
        },
        "critical_behaviors": {
            "expected_behavior": {
                "decision": "故障消除后清除锁存并返回 TRUE", "confirmed_by": "需求", "confirmed": True,
            },
            "boundary_behavior": {
                "decision": "故障仍存在时保持锁存并返回 FALSE", "confirmed_by": "需求", "confirmed": True,
            },
        },
    }


class DraftPreflightTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        manifest = json.loads((ROOT / "references/mandatory-read-manifest.json").read_text(encoding="utf-8"))
        for path in ["scripts/draft_preflight.py", "references/mandatory-read-manifest.json",
                     *(entry["path"] for entry in manifest["mandatory_read_order"])]:
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, target)

    def run_preflight(self, contract):
        request = self.root / "contract.json"
        request.write_text(json.dumps(contract), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(self.root / "scripts/draft_preflight.py"), str(request)],
            capture_output=True, text=True, encoding="utf-8",
        )
        return result.returncode, json.loads(result.stdout)

    def test_returns_full_rules_and_confirmed_contract(self):
        contract = _contract()
        code, payload = self.run_preflight(contract)
        self.assertEqual(code, 0)
        self.assertEqual(payload["status"], "ready")
        self.assertEqual(payload["generation_contract"], contract)
        manifest = json.loads((self.root / "references/mandatory-read-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual([rule["path"] for rule in payload["rules"]],
                         [entry["path"] for entry in manifest["mandatory_read_order"]])
        for rule in payload["rules"]:
            self.assertEqual(rule["content"], (self.root / rule["path"]).read_text(encoding="utf-8"))

    def test_accepts_contract_on_stdin_without_creating_a_file(self):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(self.root / "scripts/draft_preflight.py"), "-"],
            input=json.dumps(_contract()), capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "ready")
        self.assertFalse((self.root / "contract.json").exists())

    def test_blocks_missing_and_empty_rules(self):
        target = self.root / "references/naming.md"
        target.unlink()
        for exists in (False, True):
            with self.subTest(exists=exists):
                if exists:
                    target.touch()
                code, payload = self.run_preflight(_contract())
                self.assertEqual(code, 1)
                self.assertEqual(payload["status"], "blocked")
                self.assertIn("naming.md", payload["issues"][0])
                self.assertNotIn("rules", payload)

    def test_blocks_unconfirmed_object_or_behavior(self):
        for key, field in (("object", "confirmed_by"), ("critical_behaviors", "boundary_behavior")):
            with self.subTest(field=field):
                contract = _contract()
                del contract[key][field]
                code, payload = self.run_preflight(contract)
                self.assertEqual(code, 1)
                self.assertEqual(payload["status"], "blocked")
                self.assertIn(field, payload["issues"][0])

    def test_blocks_behavior_without_confirmation_source(self):
        contract = _contract()
        contract["critical_behaviors"]["expected_behavior"]["confirmed_by"] = " "
        code, payload = self.run_preflight(contract)
        self.assertEqual(code, 1)
        self.assertIn("expected_behavior", payload["issues"][0])

    def test_rejects_non_boolean_or_false_confirmation_even_with_source(self):
        contract = _contract()
        contract["object"]["confirmed"] = 1
        contract["critical_behaviors"]["expected_behavior"]["confirmed"] = False
        code, payload = self.run_preflight(contract)
        self.assertEqual(code, 1)
        self.assertTrue(any("object.confirmed" in issue for issue in payload["issues"]))
        self.assertTrue(any("expected_behavior" in issue for issue in payload["issues"]))
