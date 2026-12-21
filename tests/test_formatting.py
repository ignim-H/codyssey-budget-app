import unittest
from datetime import date

from budget_app.formatting import display_width, pad, table, transaction_table, truncate
from budget_app.models import Transaction


class FormattingTest(unittest.TestCase):
    def test_korean_takes_two_columns(self):
        self.assertEqual(display_width("abc"), 3)
        self.assertEqual(display_width("점심"), 4)
        self.assertEqual(display_width("밥 2"), 4)
        self.assertEqual(pad("점심", 6), "점심  ")
        self.assertEqual(pad("12", 5, "right"), "   12")

    def test_truncate_keeps_width(self):
        cut = truncate("아주아주 긴 메모입니다", 10)
        self.assertTrue(cut.endswith("…"))
        self.assertLessEqual(display_width(cut), 10)
        self.assertEqual(truncate("짧음", 10), "짧음")

    def test_table_columns_line_up(self):
        lines = table(["이름", "금액"], [["food", "15,000"], ["교통", "1,500"]], ["left", "right"])
        positions = {display_width(line[: line.rindex("0") + 1]) for line in lines[2:]}
        self.assertEqual(len(positions), 1)   # 금액 끝자리가 같은 칸에서 끝난다

    def test_transaction_table(self):
        tx = Transaction(id="TX-000001", type="expense", date=date(2024, 1, 15), amount=15000, category="food", memo="점심")
        lines = transaction_table([tx])
        self.assertIn("금액(원)", lines[0])
        self.assertIn("15,000", lines[2])
        self.assertIn("지출", lines[2])


if __name__ == "__main__":
    unittest.main()
