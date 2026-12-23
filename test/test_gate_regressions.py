import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from st_semantic_linter import _lint_case_else, lint_project_root


class StaticGateRegressions(unittest.TestCase):
    def test_case_ignores_else_belonging_to_nested_blocks(self):
        outer = """CASE iState OF
0: IF bReady THEN bRun := TRUE; ELSE bRun := FALSE; END_IF;
1: CASE iMode OF 0: bRun := TRUE; ELSE bRun := FALSE; END_CASE;
END_CASE;"""
        self.assertEqual(_lint_case_else("FB_Probe.st", outer), [
            "FB_Probe.st:1: CASE must include ELSE branch.",
        ])
        self.assertEqual(_lint_case_else("FB_Probe.st", outer.replace(
            "\nEND_CASE;", "\nELSE bRun := FALSE; END_CASE;")), [])

    def test_case_preserves_line_numbers_and_ignores_strings(self):
        source = "(" + "* ignore\nCASE ELSE *" + ")\nsMessage := 'CASE // ELSE';\nCASE iState OF\nEND_CASE;"
        self.assertEqual(_lint_case_else("FB_Probe.st", source), [
            "FB_Probe.st:4: CASE must include ELSE branch.",
        ])

    def test_finds_float_member_inequality_and_ignores_integer_or_tolerance(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "ST_Segment.st").write_text(
                "TYPE ST_Segment : STRUCT\nlrValue : LREAL;\niCount : INT;\nEND_STRUCT\nEND_TYPE",
                encoding="utf-8",
            )
            (root / "FB_Probe.st").write_text(
                "FUNCTION_BLOCK FB_Probe\nVAR\nstA, stB : ST_Segment;\nEND_VAR\n"
                "bChanged := (stA.lrValue <> stB.lrValue);\n"
                "bChanged := stA.lrValue = stB.lrValue;\n"
                "bChanged := stA.iCount <> stB.iCount;\n"
                "bChanged := ABS(stA.lrValue - stB.lrValue) <= lrTolerance;\n",
                encoding="utf-8",
            )
            matching = [issue for issue in lint_project_root(root).issues if "tolerance comparison" in issue]
            self.assertEqual(matching, [
                "FB_Probe.st:5: REAL/LREAL equality must use tolerance comparison.",
                "FB_Probe.st:6: REAL/LREAL equality must use tolerance comparison.",
            ])

    def test_strict_command_blocks_empty_and_missing_root_and_accepts_valid_source(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source"
            source.mkdir()
            report = root / "result.json"
            for candidate, exit_code, count in ((source, 1, 0), (root / "missing", 1, 0), (source, 0, 1)):
                if count:
                    shutil.copyfile(ROOT / "examples/E_SystemState.st", source / "E_SystemState.st")
                result = subprocess.run(
                    [sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts/st_semantic_linter.py"),
                     "--root", str(candidate), "--strict", "--output", str(report)],
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
                payload = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(payload["checked_files"], count)
                self.assertEqual(payload["passed"], not exit_code)
