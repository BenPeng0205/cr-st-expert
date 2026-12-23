from __future__ import annotations
import os
from pathlib import Path
import sys
import unittest

SCRIPT_DIR=Path(os.environ.get("CR_ST_TEST_SCRIPT_DIR", str(Path(__file__).resolve().parents[1]/"scripts")))
sys.path.insert(0,str(SCRIPT_DIR))
from st_semantic_linter import lint_file_content


def findings(body, base="INT"):
    content="/// 功能    : 定义设备操作状态及进入退出边界\n/// 库依赖  : 暂无\n{attribute 'qualified_only'}\n{attribute 'strict'}\nTYPE E_State :\n(\n"+body+"\n) "+base+";\nEND_TYPE\n"
    return [issue for issue in lint_file_content("E_State.st","enum",content) if "ENUM_ELEMENT_CHINESE_COMMENT" in issue]


class EnumElementCommentsTests(unittest.TestCase):
    def test_explicit_values_without_comments_are_all_reported(self):
        result=findings("    iIdle := 0,\n    iRun := 1")
        self.assertEqual(2,len(result))
        self.assertIn("E_State.st:7:",result[0]); self.assertIn("'iIdle'",result[0])
        self.assertIn("E_State.st:8:",result[1]); self.assertIn("'iRun'",result[1])

    def test_implicit_values_are_not_skipped(self):
        self.assertEqual(2,len(findings("    iIdle,\n    iRun")))

    def test_english_empty_and_identifier_only_comments_fail(self):
        for comment in ("", "Idle", "iIdle", " : ; "):
            with self.subTest(comment=comment): self.assertEqual(1,len(findings("    iIdle // "+comment)))

    def test_chinese_meaning_comments_pass_for_explicit_and_implicit_values(self):
        self.assertEqual([],findings("    iIdle := 0, // 空闲：等待新的启动命令\n    iRun // 运行：持续执行当前动作"))

    def test_same_line_last_comment_does_not_cover_previous_member(self):
        result=findings("    iIdle, iRun // 运行：执行已接收的动作")
        self.assertEqual(1,len(result)); self.assertIn("'iIdle'",result[0])

    def test_same_line_uncommented_members_are_each_reported(self):
        self.assertEqual(3,len(findings("iIdle := 0, iRun := 1, iFault := 2")))

    def test_comment_text_cannot_create_extra_members(self):
        self.assertEqual([],findings("iIdle, // 空闲：iFake := 10, TYPE E_Fake : (iX,iY)\niRun // 运行：等待终止条件"))

    def test_string_comma_parenthesis_and_comment_markers_do_not_split_members(self):
        # Lexer robustness only; this fixture does not claim string enum initializers compile.
        self.assertEqual([],findings("iIdle := F_Value('a,//)中文'), // 空闲：等待命令\niRun := F_Value(1, 2) // 运行：直到完成"))

    def test_dollar_and_doubled_quote_escapes_do_not_start_comments(self):
        self.assertEqual([],findings("iIdle := F_Value('a$'b,//)'), // 空闲：等待命令\niRun := F_Value('a''b,//)') // 运行：执行当前动作"))

    def test_double_quoted_string_is_not_a_chinese_comment(self):
        self.assertEqual(1,len(findings('iIdle := F_Value("中文,//)")')))

    def test_standalone_or_enum_type_comment_does_not_satisfy_element(self):
        self.assertEqual(1,len(findings("// 空闲：等待命令\niIdle")))
        self.assertEqual(1,len(findings("iIdle\n// 空闲：等待命令")))
        content="TYPE E_State : (iIdle) INT; // 空闲：等待命令\nEND_TYPE"
        self.assertEqual(1,len([x for x in lint_file_content("E_State.st","enum",content) if "ENUM_ELEMENT_CHINESE_COMMENT" in x]))

    def test_multiline_value_allows_comment_at_its_completion(self):
        self.assertEqual([],findings("iIdle :=\n  0, // 空闲：等待命令\niRun := 1 // 运行：动作尚未结束"))

    def test_block_comment_does_not_replace_line_comment(self):
        self.assertEqual(1,len(findings("iIdle (* 空闲：等待命令 *)")))

    def test_multiple_type_declarations_are_all_checked(self):
        text="TYPE E_First : (iIdle); END_TYPE\nTYPE E_Second : (iRun); END_TYPE"
        self.assertEqual(2,len([x for x in lint_file_content("E_First.st","enum",text) if "ENUM_ELEMENT_CHINESE_COMMENT" in x]))

    def test_commented_or_string_type_declaration_is_ignored(self):
        text="// TYPE E_Fake : (iIdle,iRun); END_TYPE\nPROGRAM PRG_Test\nVAR\nsText : STRING := 'TYPE E_Fake : (iIdle,iRun);';\nEND_VAR"
        self.assertEqual([], [x for x in lint_file_content("PRG_Test.st","program",text) if "ENUM_ELEMENT_CHINESE_COMMENT" in x])

    def test_comment_before_initializer_completion_is_not_sufficient(self):
        self.assertEqual(1,len(findings("iIdle := // 空闲：等待命令\n  0")))


if __name__=="__main__": unittest.main(verbosity=2)
