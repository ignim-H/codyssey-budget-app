"""보너스: 백업/복원, 반복 내역."""

import unittest

from support import TempDataDirTest


class BackupTest(TempDataDirTest):
    def test_backup_list_restore(self):
        self.cli("add", inputs=["2024-01-15", "expense", "food", "15000", "점심", ""])
        code, out, _ = self.cli("backup")
        self.assertEqual(code, 0)
        self.assertIn("[백업 완료]", out)
        name = out.split("backups")[1].strip("/\\").split()[0].strip("/\\")
        self.cli("delete", "--id", "TX-000001")
        self.assertIn("기록된 거래가 없습니다", self.cli("list")[1])
        code, out, _ = self.cli("backup", "--restore", name)
        self.assertEqual(code, 0, out)
        self.assertIn("before-restore-", out)
        self.assertIn("TX-000001", self.cli("list")[1])
        code, out, _ = self.cli("backup", "--list")
        self.assertIn(name, out)
        code, _, err = self.cli("backup", "--restore", "nope")
        self.assertEqual(code, 3)


class RecurringTest(TempDataDirTest):
    def test_rule_apply_is_idempotent_and_clamps_day(self):
        code, out, _ = self.cli("recurring", "add", inputs=["31", "expense", "rent", "500000", "월세", ""])
        self.assertEqual(code, 0, out)
        self.assertIn("RC-0001", out)
        self.cli("recurring", "add", inputs=["32", "25", "income", "salary", "3000000", "월급", "salary"])
        code, out, _ = self.cli("recurring", "apply", "--month", "2024-02", "--dry-run")
        self.assertIn("created=2", out)
        self.assertIn("기록된 거래가 없습니다", self.cli("list")[1])
        code, out, _ = self.cli("recurring", "apply", "--month", "2024-02")
        self.assertIn("2024-02-29", out)              # 31일 규칙 → 2월 말일
        self.assertIn("created=2, skipped=0", out)
        code, out, _ = self.cli("recurring", "apply", "--month", "2024-02")
        self.assertIn("created=0, skipped=2", out)    # 두 번 적용해도 중복 없음
        code, out, _ = self.cli("summary", "--month", "2024-02")
        self.assertIn("3,000,000원", out)
        code, out, _ = self.cli("recurring", "remove", "--id", "RC-0001")
        self.assertEqual(code, 0)
        self.assertEqual(self.cli("recurring", "remove", "--id", "RC-0001")[0], 3)


if __name__ == "__main__":
    unittest.main()
