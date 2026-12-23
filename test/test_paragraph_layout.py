from __future__ import annotations
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, os.environ.get("CR_ST_TEST_SCRIPT_DIR", str(Path(__file__).resolve().parents[1] / "scripts")))
from st_semantic_linter import lint_file_content


def findings(body):
    source = "FUNCTION_BLOCK FB_Test\nVAR\n    bFlag : BOOL;\nEND_VAR\n// === IMPLEMENTATION ===\n" + body
    return [item for item in lint_file_content("FB_Test.st", "function_block", source) if "PARAGRAPH_" in item]


class ParagraphLayoutTests(unittest.TestCase):
    def test_adjacent_sibling_if_needs_blank(self):
        self.assertTrue(findings("IF bA THEN\n    bX := TRUE;\nEND_IF;\nIF bB THEN\n    bY := TRUE;\nEND_IF;"))

    def test_comment_is_not_blank_separator(self):
        self.assertTrue(findings("bX := TRUE;\n// 下段职责\nbY := TRUE;"))

    def test_small_comment_must_touch_code(self):
        self.assertTrue(findings("// 处理当前请求\n\nbX := TRUE;"))

    def test_nested_sibling_if_needs_blank(self):
        self.assertTrue(findings("IF bA THEN\n    IF bB THEN\n        bX := TRUE;\n    END_IF;\n    IF bC THEN\n        bY := TRUE;\n    END_IF;\nEND_IF;"))

    def test_call_then_if_needs_blank(self):
        self.assertTrue(findings("fbEdge(\n    CLK := bA\n    );\nIF fbEdge.Q THEN\n    bX := TRUE;\nEND_IF;"))

    def test_valid_nested_sections(self):
        self.assertEqual([], findings("IF bA THEN\n    // 第一组状态更新\n    bX := TRUE;\n    bY := FALSE;\n\n    // 独立请求处理\n    IF bB THEN\n        bZ := TRUE;\n    ELSE\n        bZ := FALSE;\n    END_IF;\nEND_IF;"))

    def test_related_assignments_stay_compact(self):
        self.assertEqual([], findings("bX := TRUE;\nbY := FALSE;\ndiErrorID := 0;"))

    def test_same_group_calls_stay_compact_and_pins_unchanged(self):
        self.assertEqual([], findings("// 周期采样两个操作边沿\nfbStart(\n    CLK := bStart, // 启动采样\n    Q => bStartEdge\n    );\nfbStop(\n    CLK := bStop,\n    Q => bStopEdge\n    );"))

    def test_else_elsif_and_outward_closures_are_not_sections(self):
        self.assertEqual([], findings("IF bA THEN\n    IF bB THEN\n        bX := TRUE;\n    ELSIF bC THEN\n        bX := FALSE;\n    ELSE\n        bX := bA;\n    END_IF;\nEND_IF;"))

    def test_strings_and_comment_code_do_not_create_boundaries(self):
        self.assertEqual([], findings("sText := 'END_IF; // note';\nsOther := 'IF x THEN';\n// IF fake THEN\n// END_IF;\nbX := TRUE;".replace("\n// IF fake", "\n\n// IF fake")))

    def test_declarations_are_not_implementation(self):
        source = "FUNCTION_BLOCK FB_Test\nVAR\n    // 变量说明\n\n    bFlag : BOOL;\nEND_VAR\n// === IMPLEMENTATION ===\nbX := TRUE;"
        self.assertFalse([x for x in lint_file_content("FB_Test.st", "function_block", source) if "PARAGRAPH_" in x])

    def test_major_headers_can_have_blank_after(self):
        self.assertEqual([], findings("/// 名称 : FB_Test\n/// 功能 : 形成控制输出\n\n/// ========\n/// 运行许可\n/// ========\n\n// 形成输出边界\nbX := TRUE;"))

    def test_multiline_expression_comment_is_not_section(self):
        self.assertEqual([], findings("bX := bA AND\n    // 下一项仍是同一条件\n    bB;"))

    def test_block_comment_and_wide_string_are_not_code(self):
        self.assertEqual([], findings("(* END_IF;\nIF fake THEN *)\nsText := \"END_IF; //\";\nsOther := 'a$'b';"))

    def test_small_comment_group_cannot_skip_blank_line(self):
        self.assertTrue(findings("// First note\n\n// Second note\nbReady := TRUE;"))

    def test_two_blank_lines_at_boundary_are_rejected(self):
        self.assertTrue(findings("IF bA THEN\n    bX := TRUE;\nEND_IF;\n\n\nIF bB THEN\n    bY := TRUE;\nEND_IF;"))

    def test_aggregated_method_declarations_are_not_executable(self):
        self.assertEqual([], findings("bX := TRUE;\n\n// === METHOD M_Test ===\nMETHOD M_Test\nVAR\n    // 内部参数\n\n    bLocal : BOOL;\nEND_VAR\n// === IMPLEMENTATION ===\nbLocal := FALSE;"))


class ClosureLayoutTests(unittest.TestCase):
    def test_outward_closures_stay_together(self):
        self.assertTrue(findings("IF bA THEN\n    IF bB THEN\n        bX := TRUE;\n    END_IF;\n\nEND_IF;"))

    def test_spaced_branches_are_valid(self):
        self.assertEqual([], findings("IF bA THEN\n    bX := TRUE;\n\nELSIF bB THEN\n    bX := FALSE;\n\nELSE\n    bX := bC;\nEND_IF;"))

    def test_independent_return_after_control_is_valid(self):
        self.assertEqual([], findings("IF bA THEN\n    bX := TRUE;\nEND_IF;\nM_Check := bX;"))

if __name__ == "__main__":
    unittest.main()
