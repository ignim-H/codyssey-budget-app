"""update / delete: 옵션 방식 수정, 없는 id 처리, 파일 원자적 재작성."""

import json
import unittest

from support import TempDataDirTest


class EditCommandsTest(TempDataDirTest):
    def setUp(self) -> None:
        super().setUp()
        self.cli("add", inputs=["2024-01-15", "expense", "food", "15000", "점심", "meal"])
        self.cli("add", inputs=["2024-01-16", "expense", "transport", "1500", "버스", ""])

    def rows(self) -> list[dict]:
        text = (self.data_dir / "transactions.jsonl").read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines() if line]

    def test_update_only_given_fields(self):
        code, out, _ = self.cli("update", "--id", "TX-000001", "--amount", "18000", "--tags", "meal,friend")
        self.assertEqual(code, 0, out)
        self.assertIn("금액: 15000 → 18000", out)
        self.assertIn("태그: meal → meal,friend", out)
        row = self.rows()[0]
        self.assertEqual((row["amount"], row["tags"], row["memo"], row["date"]), (18000, ["meal", "friend"], "점심", "2024-01-15"))
        self.assertEqual(self.rows()[1]["memo"], "버스")   # 다른 거래는 그대로

    def test_update_single_dash_options_and_short_id(self):
        code, out, _ = self.cli("update", "-id", "1", "-category", "transport", "-memo", "")
        self.assertEqual(code, 0, out)
        self.assertEqual((self.rows()[0]["category"], self.rows()[0]["memo"]), ("transport", ""))

    def test_update_validation_and_missing_id(self):
        before = (self.data_dir / "transactions.jsonl").read_bytes()
        cases = [
            (["--id", "TX-000001", "--amount", "-1"], 1, "0보다 커야"),
            (["--id", "TX-000001", "--date", "2024-02-30"], 1, "존재하지 않는 날짜"),
            (["--id", "TX-000001", "--category", "nope"], 3, "등록되지 않은 카테고리"),
            (["--id", "TX-000999", "--amount", "100"], 3, "없는 데이터"),
            (["--id", "TX-000001"], 2, "수정할 항목이 없습니다"),
            (["--amount", "100"], 2, "--id"),
        ]
        for args, exit_code, message in cases:
            with self.subTest(args=args):
                code, _, err = self.cli("update", *args)
                self.assertEqual(code, exit_code, err)
                self.assertIn(message, err)
                self.assertNotIn("Traceback", err)
        self.assertEqual((self.data_dir / "transactions.jsonl").read_bytes(), before)

    def test_delete(self):
        code, out, _ = self.cli("delete", "--id", "TX-000001")
        self.assertEqual(code, 0)
        self.assertIn("[삭제 완료] id=TX-000001", out)
        self.assertEqual([r["id"] for r in self.rows()], ["TX-000002"])
        code, _, err = self.cli("delete", "--id", "TX-000001")
        self.assertEqual(code, 3)
        self.assertIn("없는 데이터입니다: id=TX-000001", err)
        self.assertEqual(list(self.data_dir.glob("*.tmp")), [])

    def test_new_id_after_delete_is_not_reused(self):
        self.cli("delete", "--id", "TX-000002")
        code, out, _ = self.cli("add", inputs=["2024-01-17", "income", "allowance", "50000", "", ""])
        self.assertIn("id=TX-000003", out)


if __name__ == "__main__":
    unittest.main()
