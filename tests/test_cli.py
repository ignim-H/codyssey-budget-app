"""CLI 를 실제 사용자처럼 실행해 보는 테스트 (명령 → 화면 출력 · 종료 코드 · 저장 파일)."""

import json
import os
import subprocess
import sys
import unittest

from support import PROJECT_ROOT, TempDataDirTest


class CliBasicsTest(TempDataDirTest):
    def test_help_in_every_notation(self):
        for flag in ("--help", "-help", "-h"):
            with self.subTest(flag=flag):
                code, out, _ = self.cli(flag)
                self.assertEqual(code, 0)
                self.assertIn("사용법:", out)
        for command in ("add", "list", "search", "summary", "budget", "category"):
            with self.subTest(command=command):
                code, out, _ = self.cli(command, "-help")
                self.assertEqual(code, 0)
                self.assertIn("예시", out)

    def test_first_run_initializes_files(self):
        code, out, _ = self.cli("list")
        self.assertEqual(code, 0)
        self.assertIn("[초기화]", out)
        self.assertIn("기록된 거래가 없습니다", out)
        for name in ("transactions.jsonl", "categories.jsonl", "budgets.jsonl"):
            self.assertTrue((self.data_dir / name).exists())

    def test_usage_error_is_exit_2_without_traceback(self):
        code, _, err = self.cli("list", "--limt", "3")
        self.assertEqual(code, 2)
        self.assertIn("[오류]", err)
        self.assertIn("[힌트]", err)
        self.assertNotIn("Traceback", err)


class AddCommandTest(TempDataDirTest):
    def test_add_with_reprompt_on_every_kind_of_mistake(self):
        code, out, _ = self.cli("add", inputs=[
            "2024-13-40", "2024-01-15",          # 없는 날짜 → 재입력
            "spend", "expense",                  # 허용되지 않은 타입 → 재입력
            "cafe", "n", "food",                 # 없는 카테고리 → 등록 안 함 → 다시 입력
            "-500", "0", "15,000",               # 음수·0 → 재입력
            "점심", "meal",
        ])
        self.assertEqual(code, 0, out)
        self.assertIn("[저장 완료] id=TX-000001", out)
        self.assertEqual(out.count("[오류]"), 5)
        saved = json.loads((self.data_dir / "transactions.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(saved, {"id": "TX-000001", "type": "expense", "date": "2024-01-15", "amount": 15000,
                                 "category": "food", "memo": "점심", "tags": ["meal"]})

    def test_add_can_register_new_category_on_the_spot(self):
        code, out, _ = self.cli("add", inputs=["2024-01-16", "expense", "cafe", "y", "4500", "", ""])
        self.assertEqual(code, 0, out)
        self.assertIn("[저장 완료] category=cafe", out)
        code, out, _ = self.cli("category", "list")
        self.assertIn("cafe", out)

    def test_add_aborted_when_input_ends_saves_nothing(self):
        code, _, err = self.cli("add", inputs=["2024-01-16", "expense"])
        self.assertEqual(code, 1)
        self.assertIn("저장된 내용은 없습니다", err)
        self.assertEqual((self.data_dir / "transactions.jsonl").read_text(encoding="utf-8"), "")


class QueryCommandsTest(TempDataDirTest):
    def setUp(self) -> None:
        super().setUp()
        for inputs in (["2024-01-01", "income", "salary", "3000000", "월급", ""],
                       ["2024-01-15", "expense", "food", "15000", "점심", "meal"],
                       ["2024-01-10", "expense", "rent", "150000", "월세", ""],
                       ["2024-01-20", "expense", "transport", "20000", "", ""]):
            self.assertEqual(self.cli("add", inputs=inputs)[0], 0)

    def test_list_limit_both_notations(self):
        for flag in ("--limit", "-limit"):
            code, out, _ = self.cli("list", flag, "2")
            self.assertEqual(code, 0)
            self.assertIn("최신순 2건 (전체 4건)", out)
            self.assertLess(out.index("TX-000004"), out.index("TX-000002"))   # 01-20 이 01-15 보다 위
        code, _, err = self.cli("list", "--limit", "0")
        self.assertEqual(code, 1)
        self.assertIn("1 이상의 정수", err)

    def test_search(self):
        code, out, _ = self.cli("search", "-from", "2024-01-10", "-to", "2024-01-31", "-type", "expense")
        self.assertEqual(code, 0)
        self.assertIn("결과 3건", out)
        code, out, _ = self.cli("search", "-q", "점심", "-tag", "meal")
        self.assertIn("결과 1건", out)
        code, _, err = self.cli("search", "--category", "nope")
        self.assertEqual(code, 3)
        self.assertIn("등록된 카테고리", err)
        code, _, _ = self.cli("search")
        self.assertEqual(code, 2)

    def test_budget_and_summary(self):
        code, out, _ = self.cli("budget", "set", "-month", "2024-01", "-amount", "500000")
        self.assertEqual(code, 0)
        self.assertIn("[저장 완료] 2024-01 예산 500,000원", out)
        code, out, _ = self.cli("summary", "--month", "2024-01", "--top", "3")
        self.assertEqual(code, 0)
        for expected in ("3,000,000원", "185,000원", "2,815,000원", "사용률 37.0%", "지출 TOP 3", "rent"):
            self.assertIn(expected, out)
        self.cli("budget", "set", "--month", "2024-01", "--amount", "100000")
        code, out, _ = self.cli("summary", "--month", "2024-01")
        self.assertIn("[경고] 예산을 85,000원 초과", out)
        code, out, _ = self.cli("summary", "--month", "2023-12")
        self.assertIn("데이터 없음", out)
        code, out, _ = self.cli("summary", "--month", "2024-02")
        self.assertIn("전월(2024-01) 대비 지출 -185,000원 (-100.0%) - 지난달보다 줄었습니다.", out)
        code, out, _ = self.cli("budget", "show")
        self.assertIn("2024-01", out)

    def test_category_remove_blocked_then_replaced(self):
        code, _, err = self.cli("category", "remove", "--name", "rent")
        self.assertEqual(code, 1)
        self.assertIn("--replace", err)
        code, out, _ = self.cli("category", "remove", "--name", "rent", "--replace", "etc")
        self.assertEqual(code, 0)
        self.assertIn("1건", out)


class ValidationDecoratorAppliedTest(TempDataDirTest):
    def test_every_command_with_options_validates_through_the_decorator(self):
        from budget_app.commands import (budget_cmd, category_cmd, delete_cmd, io_cmd, list_cmd, recurring_cmd, search_cmd,
                                         summary_cmd, update_cmd)
        for func in (list_cmd.run, search_cmd.run, summary_cmd.run, budget_cmd.run_set, budget_cmd.run_show,
                     budget_cmd.run_remove, category_cmd.run_add, category_cmd.run_remove, update_cmd.run,
                     delete_cmd.run, io_cmd.run_export, recurring_cmd.run_apply):
            with self.subTest(func=f"{func.__module__}.{func.__name__}"):
                self.assertTrue(getattr(func, "validation_rules", None))

    def test_bad_option_leaves_files_untouched(self):
        self.cli("budget", "set", "--month", "2024-01", "--amount", "500000")
        before = (self.data_dir / "budgets.jsonl").read_bytes()
        code, _, err = self.cli("budget", "set", "--month", "2024-01", "--amount", "-1")
        self.assertEqual(code, 1)
        self.assertIn("0보다 커야", err)
        self.assertEqual((self.data_dir / "budgets.jsonl").read_bytes(), before)


class ProcessTest(TempDataDirTest):
    """진짜 `python -m budget_app` 프로세스로 실행했을 때의 종료 코드."""

    def run_process(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "PYTHONUTF8": "1", "BUDGET_DATA_DIR": str(self.data_dir)}
        return subprocess.run([sys.executable, "-m", "budget_app", *args], cwd=PROJECT_ROOT, env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=60)

    def test_exit_codes(self):
        self.assertEqual(self.run_process("list").returncode, 0)
        bad = self.run_process("summary", "--month", "2024-13")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("[오류]", bad.stderr)
        self.assertNotIn("Traceback", bad.stderr)
        self.assertEqual(self.run_process("nope").returncode, 2)


if __name__ == "__main__":
    unittest.main()
