import unittest
from datetime import date

from budget_app.errors import ValidationError
from budget_app.models import MonthlySummary, Transaction, format_tx_id, parse_tx_number
from budget_app.validators import (parse_amount, parse_category_name, parse_date, parse_month, parse_tags, parse_tx_id,
                                   parse_type)


class ValidatorTest(unittest.TestCase):
    def test_date(self):
        self.assertEqual(parse_date(" 2024-01-15 "), date(2024, 1, 15))
        self.assertEqual(parse_date("2024-02-29"), date(2024, 2, 29))       # 윤년
        for bad in ["2024-13-40", "2023-02-29", "2024-1-5", "20240115", "", "내일"]:
            with self.subTest(bad=bad), self.assertRaises(ValidationError) as ctx:
                parse_date(bad)
            self.assertTrue(ctx.exception.hint)

    def test_month(self):
        self.assertEqual(parse_month("2024-01"), "2024-01")
        for bad in ["2024-1", "2024-13", "2024-00", "24-01"]:
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                parse_month(bad)

    def test_amount(self):
        self.assertEqual(parse_amount("15000"), 15000)
        self.assertEqual(parse_amount("15,000"), 15000)
        self.assertEqual(parse_amount("15000원"), 15000)
        for bad in ["0", "-500", "12.5", "abc", "", "9999999999999"]:
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                parse_amount(bad)

    def test_type(self):
        self.assertEqual(parse_type("Expense"), "expense")
        self.assertEqual(parse_type("수입"), "income")
        with self.assertRaises(ValidationError):
            parse_type("spend")

    def test_category_and_tags(self):
        self.assertEqual(parse_category_name(" Food "), "food")
        for bad in ["", "two words", "a,b", "x" * 21]:
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                parse_category_name(bad)
        self.assertEqual(parse_tags("meal, 친구 ,MEAL,,"), ("meal", "친구"))
        self.assertEqual(parse_tags(""), ())

    def test_tx_id(self):
        self.assertEqual(parse_tx_id("tx-12"), "TX-000012")
        self.assertEqual(parse_tx_id("12"), "TX-000012")
        self.assertEqual(parse_tx_number(format_tx_id(7)), 7)
        with self.assertRaises(ValidationError):
            parse_tx_id("abc")


class TransactionTest(unittest.TestCase):
    def make(self, **kw):
        base = dict(id="TX-000001", type="expense", date=date(2024, 1, 15), amount=15000, category="food",
                    memo="점심", tags=("meal",))
        base.update(kw)
        return Transaction(**base)

    def test_round_trip(self):
        tx = self.make()
        data = tx.to_dict()
        self.assertEqual(data["date"], "2024-01-15")
        self.assertNotIn("source", data)
        self.assertEqual(Transaction.from_dict(data), tx)

    def test_invariants(self):
        with self.assertRaises(ValueError):
            self.make(amount=0)
        with self.assertRaises(ValueError):
            self.make(type="spend")
        with self.assertRaises(ValueError):
            self.make(category="")

    def test_immutable_and_with_changes(self):
        tx = self.make()
        with self.assertRaises(AttributeError):
            tx.amount = 1  # type: ignore[misc]
        changed = tx.with_changes(amount=18000)
        self.assertEqual((tx.amount, changed.amount), (15000, 18000))

    def test_month_signed_and_sort_key(self):
        self.assertEqual(self.make().month, "2024-01")
        self.assertEqual(self.make(type="income").signed_amount, 15000)
        self.assertEqual(self.make().signed_amount, -15000)
        older, newer = self.make(id="TX-000009", date=date(2024, 1, 1)), self.make(id="TX-000002", date=date(2024, 1, 2))
        self.assertGreater(newer.sort_key(), older.sort_key())

    def test_summary_budget_math(self):
        s = MonthlySummary(month="2024-01", income=3_000_000, expense=550_000, count=5, budget=500_000)
        self.assertEqual(s.balance, 2_450_000)
        self.assertAlmostEqual(s.budget_usage or 0, 110.0)
        self.assertEqual(s.over_budget, 50_000)
        self.assertIsNone(MonthlySummary(month="2024-01", income=0, expense=0, count=0).budget_usage)


if __name__ == "__main__":
    unittest.main()
