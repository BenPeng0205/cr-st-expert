from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from library_dependency_contract import parse_dependency_token, parse_library_dependencies


class LibraryIdentityContractTests(unittest.TestCase):
    def test_full_identity_preserves_real_version_and_namespace(self):
        item, issue = parse_dependency_token(
            "Example.Motion@1.2.3.4|company=Example Controls|namespace=EM|repository=Engineering"
        )
        self.assertIsNone(issue)
        self.assertEqual(item["name"], "Example.Motion")
        self.assertEqual(item["company"], "Example Controls")
        self.assertEqual(item["version"], "1.2.3.4")
        self.assertEqual(item["namespace"], "EM")

    def test_json_accepts_delimiters_in_real_identity(self):
        value = {"name": "Example (Motion), A", "company": "Example Controls",
                 "version": "1.2.3.4", "namespace": "EM", "optional": False}
        parsed = parse_library_dependencies("/// \u5e93\u4f9d\u8d56 : " + json.dumps(value))
        self.assertEqual(parsed.issues, [])
        self.assertEqual(parsed.dependencies[0]["name"], value["name"])
        self.assertIs(parsed.dependencies[0]["optional"], False)

    def test_json_array_and_company_scoped_versions(self):
        values = [{"name": "Probe", "company": "A", "version": "1.0.0.0"},
                  {"name": "Probe", "company": "B", "version": "2.0.0.0"}]
        parsed = parse_library_dependencies("/// \u5e93\u4f9d\u8d56 : " + json.dumps(values))
        self.assertEqual(parsed.issues, [])
        self.assertEqual(len(parsed.dependencies), 2)

    def test_rejects_invalid_identity_before_any_external_action(self):
        cases = [
            '{"name":"A","name":"B","company":"C","version":"1.0.0.0"}',
            '{"name":"A","company":"C","version":"1.0.0.0","optional":"false"}',
            '{"name":"A","company":"C","version":"1.0.0.0","version_policy":"installed"}',
            '{"name":"A","company":"C","version_policy":"latest"}',
            '{"name":"A","company":"C","version":"1.0.0.0","sha256":"bad"}',
            'A@1.0.0.0|company=C|company=D',
        ]
        for token in cases:
            with self.subTest(token=token):
                item, issue = parse_dependency_token(token)
                self.assertIsNone(item)
                self.assertIsNotNone(issue)

    def test_same_identity_conflicting_header_versions_still_fails(self):
        parsed = parse_library_dependencies(
            "/// \u5e93\u4f9d\u8d56 : Probe@1.0.0.0|company=A\n"
            "/// \u5e93\u4f9d\u8d56 : Probe@2.0.0.0|company=A\n"
        )
        self.assertTrue(any("conflicting exact versions" in issue for issue in parsed.issues))

    def test_generation_and_implementation_cannot_change_policy_or_namespace(self):
        for second in ("Probe@installed|company=A|namespace=PA",
                       "Probe@1.0.0.0|company=A|namespace=PB"):
            with self.subTest(second=second):
                parsed = parse_library_dependencies(
                    "/// \u5e93\u4f9d\u8d56 : Probe@1.0.0.0|company=A|namespace=PA\n"
                    "/// \u5e93\u4f9d\u8d56 : " + second + "\n"
                )
                self.assertTrue(parsed.issues)

    def test_actual_protocol_entry_accepts_full_identity_and_rejects_conflicts(self):
        from protocol_validator import validate_file_content

        header = "/// \u529f\u80fd : Protocol probe\n/// \u5e93\u4f9d\u8d56 : "
        dependency = "Probe@1.0.0.0|company=A|namespace=PA"
        body = "\n{attribute 'qualified_only'}\nVAR_GLOBAL\nEND_VAR\n"
        valid = header + dependency + body
        self.assertEqual(validate_file_content({"path": "GVL_Probe.st", "family": "gvl"}, valid), [])
        invalid = valid + "/// \u5e93\u4f9d\u8d56 : Probe@2.0.0.0|company=A|namespace=PA\n"
        self.assertTrue(any("conflicting" in issue for issue in validate_file_content(
            {"path": "GVL_Probe.st", "family": "gvl"}, invalid)))

    def test_actual_semantic_entry_checks_full_identity_without_rejecting_company(self):
        from st_semantic_linter import lint_file_content

        dependency = json.dumps({"name": "Probe", "company": "CODESYS GmbH", "version": "1.0.0.0"})
        text = "/// \u529f\u80fd : Probe\n/// \u5e93\u4f9d\u8d56 : " + dependency
        text += "\n{attribute 'qualified_only'}\nVAR_GLOBAL\nEND_VAR\n"
        self.assertFalse(any("library dependency" in issue for issue in lint_file_content("GVL_Probe.st", "gvl", text)))
        changed = dict(name="Probe", company="CODESYS GmbH", version="2.0.0.0")
        text += "/// \u5e93\u4f9d\u8d56 : " + json.dumps(changed) + "\n"
        self.assertTrue(any("conflicting" in issue for issue in lint_file_content("GVL_Probe.st", "gvl", text)))

    def test_dependency_identity_exemption_does_not_hide_real_unit_comments(self):
        from protocol_validator import validate_file_content

        text = "/// \u529f\u80fd : Probe\n/// \u5e93\u4f9d\u8d56 : Probe@1.0.0.0|company=A\n"
        text += "{attribute 'qualified_only'}\nVAR_GLOBAL\nEND_VAR\n// current: 10 A\n"
        issues = validate_file_content({"path": "GVL_Probe.st", "family": "gvl"}, text)
        self.assertTrue(any("physical units" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()
