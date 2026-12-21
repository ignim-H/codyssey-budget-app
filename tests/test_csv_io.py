import csv
import unittest

from support import PROJECT_ROOT, TempDataDirTest

SAMPLE = PROJECT_ROOT / "samples" / "import_sample.csv"
WITH_ERRORS = PROJECT_ROOT / "samples" / "import_with_errors.csv"


class CsvTest(TempDataDirTest):
    def test_import_sample(self):
        code, out, _ = self.cli("import", "--from", str(SAMPLE))
        self.assertEqual(code, 0, out)
        self.assertIn("imported=18, skipped=0", out)
        code, out, _ = self.cli("list", "--limit", "1")
        self.assertIn("전체 18건", out)

    def test_import_reports_bad_rows_and_keeps_good_ones(self):
        code, out, _ = self.cli("import", "--from", str(WITH_ERRORS))
        self.assertEqual(code, 0)
        self.assertIn("imported=2, skipped=5", out)
        for line_no in (3, 4, 5, 6, 7):
            self.assertIn(f"{line_no}번째 줄", out)

    def test_strict_saves_nothing_when_any_row_is_bad(self):
        code, out, err = self.cli("import", "--from", str(WITH_ERRORS), "--strict")
        self.assertEqual(code, 1)
        self.assertIn("[틀림] 3번째 줄", out)
        self.assertIn("아무것도 저장하지 않았습니다", err)
        self.assertEqual((self.data_dir / "transactions.jsonl").read_text(encoding="utf-8"), "")
        code, out, _ = self.cli("import", "--from", str(SAMPLE), "--strict")   # 틀린 줄이 없으면 그대로 저장
        self.assertEqual(code, 0)
        self.assertIn("imported=18", out)

    def test_dry_run_and_skip_duplicates(self):
        code, out, _ = self.cli("import", "--from", str(SAMPLE), "--dry-run")
        self.assertIn("검사 완료(저장 안 함)", out)
        self.assertEqual((self.data_dir / "transactions.jsonl").read_text(encoding="utf-8"), "")
        self.cli("import", "--from", str(SAMPLE))
        code, out, _ = self.cli("import", "--from", str(SAMPLE), "--skip-duplicates")
        self.assertIn("imported=0, skipped=18", out)

    def test_import_rejects_wrong_header_and_missing_file(self):
        bad = self.tmp / "bad.csv"
        bad.write_text("날짜,금액\n2024-01-01,1000\n", encoding="utf-8")
        code, _, err = self.cli("import", "--from", str(bad))
        self.assertEqual(code, 1)
        self.assertIn("필수 열이 없습니다", err)
        code, _, err = self.cli("import", "--from", str(self.tmp / "none.csv"))
        self.assertEqual(code, 3)

    def test_import_accepts_excel_bom_and_cp949_is_explained(self):
        bom = self.tmp / "bom.csv"
        bom.write_text("date,type,category,amount\n2024-01-01,expense,food,1000\n", encoding="utf-8-sig")
        self.assertIn("imported=1", self.cli("import", "--from", str(bom))[1])
        cp949 = self.tmp / "cp949.csv"
        cp949.write_bytes("date,type,category,amount,memo\n2024-01-01,expense,food,1000,점심\n".encode("cp949"))
        code, _, err = self.cli("import", "--from", str(cp949))
        self.assertEqual(code, 1)
        self.assertIn("UTF-8", err)

    def test_export_round_trip(self):
        self.cli("import", "--from", str(SAMPLE))
        out_file = self.tmp / "dec.csv"
        code, out, _ = self.cli("export", "--out", str(out_file), "--month", "2026-12")
        self.assertEqual(code, 0, out)
        self.assertIn("(9 records)", out)
        with out_file.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(list(rows[0].keys()), ["date", "type", "category", "amount", "memo", "tags"])
        self.assertEqual([r["date"] for r in rows], sorted(r["date"] for r in rows))
        self.assertEqual(rows[4]["tags"], "meal,friend")
        # 내보낸 파일을 새 저장소로 다시 가져오면 같은 내용
        other = self.tmp / "other"
        from support import run_cli
        code, out, _ = run_cli(other, "import", "--from", str(out_file))
        self.assertIn("imported=9", out)

    def test_export_requires_period_and_protects_existing_file(self):
        target = self.tmp / "x.csv"
        code, _, err = self.cli("export", "--out", str(target))
        self.assertEqual(code, 2)
        self.assertIn("기간 조건", err)
        target.write_text("keep", encoding="utf-8")
        code, _, err = self.cli("export", "--out", str(target), "--from", "2026-12-01", "--to", "2026-12-31")
        self.assertEqual(code, 1)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")
        code, _, _ = self.cli("export", "--out", str(target), "--month", "2026-12", "--force")
        self.assertEqual(code, 0)
        code, _, err = self.cli("export", "--out", str(target), "--month", "2026-12", "--from", "2026-12-01", "--force")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
