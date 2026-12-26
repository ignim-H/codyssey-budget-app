import unittest
from datetime import date

from support import TempDataDirTest

from budget_app.errors import ConflictError, NotFoundError, UsageError, ValidationError
from budget_app.services import TransactionFilter, month_range


class ServiceTest(TempDataDirTest):
    def setUp(self) -> None:
        super().setUp()
        self.svc = self.context().service

    def add(self, d: str, t: str, cat: str, amount: int, memo: str = "", tags: tuple[str, ...] = ()):
        return self.svc.add_transaction(type=t, date=date.fromisoformat(d), amount=amount, category=cat, memo=memo, tags=tags)

    def seed(self) -> None:
        self.add("2024-01-01", "income", "salary", 3_000_000, "월급")
        self.add("2024-01-15", "expense", "food", 15_000, "점심", ("meal",))
        self.add("2024-01-05", "expense", "rent", 150_000, "월세")      # 과거 날짜를 나중에 입력
        self.add("2024-01-20", "expense", "food", 30_000, "저녁 회식", ("meal", "team"))
        self.add("2024-01-20", "expense", "transport", 20_000)
        self.add("2024-02-02", "expense", "food", 9_000, "카페")

    def test_add_requires_registered_category(self):
        with self.assertRaises(NotFoundError) as ctx:
            self.add("2024-01-01", "expense", "cafe", 1000)
        self.assertIn("category add", ctx.exception.hint or "")

    def test_list_recent_is_newest_first_with_limit_and_total(self):
        self.seed()
        rows, total = self.svc.list_recent(3)
        self.assertEqual(total, 6)
        self.assertEqual([r.date.isoformat() for r in rows], ["2024-02-02", "2024-01-20", "2024-01-20"])
        self.assertEqual(rows[1].id, "TX-000005")   # 같은 날짜면 나중에 등록한 것이 먼저

    def test_search_filters(self):
        self.seed()
        jan = month_range("2024-01")
        self.assertEqual(len(self.svc.search(TransactionFilter(date_from=jan[0], date_to=jan[1]))), 5)
        self.assertEqual(len(self.svc.search(TransactionFilter(category="food"))), 3)
        self.assertEqual(len(self.svc.search(TransactionFilter(type="income"))), 1)
        self.assertEqual([t.memo for t in self.svc.search(TransactionFilter(keyword="저녁"))], ["저녁 회식"])
        self.assertEqual(len(self.svc.search(TransactionFilter(tags=("meal",)))), 2)
        self.assertEqual(len(self.svc.search(TransactionFilter(tags=("meal", "team")))), 1)
        result = self.svc.search(TransactionFilter(category="food"), limit=1)
        self.assertEqual(result[0].date, date(2024, 2, 2))

    def test_filter_rejects_reversed_range(self):
        with self.assertRaises(ValidationError):
            TransactionFilter(date_from=date(2024, 2, 1), date_to=date(2024, 1, 1))

    def test_summary_with_budget(self):
        self.seed()
        self.svc.set_budget("2024-01", 200_000)
        s = self.svc.summarize("2024-01", top=2)
        self.assertEqual((s.income, s.expense, s.balance, s.count), (3_000_000, 215_000, 2_785_000, 5))
        self.assertEqual([(t.category, t.amount) for t in s.top_expenses], [("rent", 150_000), ("food", 45_000)])
        self.assertAlmostEqual(s.budget_usage or 0, 107.5)
        self.assertEqual(s.over_budget, 15_000)

    def test_summary_compares_with_previous_month(self):
        self.seed()                                   # 2024-01 지출 215,000원, 2024-02 지출 9,000원
        feb = self.svc.summarize("2024-02")
        self.assertEqual((feb.prev_month, feb.prev_expense, feb.expense_change), ("2024-01", 215_000, -206_000))
        self.assertAlmostEqual(feb.expense_change_pct or 0, -95.81, places=2)
        jan = self.svc.summarize("2024-01")          # 2023-12 에는 거래가 없음 → 비교하지 않음
        self.assertEqual((jan.prev_month, jan.prev_expense, jan.expense_change), ("2023-12", None, None))

    def test_previous_month_wraps_year(self):
        from budget_app.services import previous_month
        self.assertEqual(previous_month("2024-01"), "2023-12")
        self.assertEqual(previous_month("2024-10"), "2024-09")

    def test_summary_empty_month(self):
        s = self.svc.summarize("2030-01")
        self.assertFalse(s.has_data)
        self.assertEqual((s.income, s.expense, s.top_expenses), (0, 0, []))

    def test_update_and_delete(self):
        self.seed()
        before, after = self.svc.update_transaction("TX-000002", amount=18_000, memo=None)
        self.assertEqual((before.amount, after.amount, after.memo), (15_000, 18_000, "점심"))
        with self.assertRaises(UsageError):
            self.svc.update_transaction("TX-000002")
        with self.assertRaises(NotFoundError):
            self.svc.update_transaction("TX-000099", amount=1)
        with self.assertRaises(NotFoundError):
            self.svc.update_transaction("TX-000002", category="nope")
        self.assertEqual(self.svc.delete_transaction("TX-000002").id, "TX-000002")
        with self.assertRaises(NotFoundError):
            self.svc.delete_transaction("TX-000002")

    def test_category_add_remove_rules(self):
        self.svc.add_category("cafe")
        with self.assertRaises(ConflictError):
            self.svc.add_category("cafe")
        self.add("2024-01-03", "expense", "cafe", 4_500)
        with self.assertRaises(ConflictError):          # 사용 중이면 그냥은 못 지움
            self.svc.remove_category("cafe")
        with self.assertRaises(UsageError):
            self.svc.remove_category("cafe", replace_with="cafe")
        self.assertEqual(self.svc.remove_category("cafe", replace_with="food"), 1)
        self.assertNotIn("cafe", self.svc.categories.names())
        self.assertEqual(self.svc.search(TransactionFilter(category="food"))[0].amount, 4_500)
        self.svc.add_category("unused")
        self.assertEqual(self.svc.remove_category("unused"), 0)
        with self.assertRaises(NotFoundError):
            self.svc.remove_category("unused")

    def test_month_range(self):
        self.assertEqual(month_range("2024-02"), (date(2024, 2, 1), date(2024, 2, 29)))
        self.assertEqual(month_range("2024-12"), (date(2024, 12, 1), date(2024, 12, 31)))


if __name__ == "__main__":
    unittest.main()
