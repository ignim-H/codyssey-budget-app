import inspect
import json
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path

from budget_app.errors import NotFoundError, StorageError
from budget_app.models import Transaction
from budget_app.storage import (DEFAULT_CATEGORIES, BudgetStore, CategoryStore, JsonlFile, TransactionRepository,
                                initialize)


def tx(n: int, day: int = 1, category: str = "food") -> Transaction:
    return Transaction(id=f"TX-{n:06d}", type="expense", date=date(2024, 1, day), amount=1000 * n, category=category)


class StorageTestBase(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="budget_storage_"))
        self.repo = TransactionRepository(self.dir)

    def tearDown(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)


class StreamingTest(StorageTestBase):
    def test_stream_is_a_lazy_generator(self):
        self.repo.add_many(tx(n) for n in range(1, 4))
        stream = self.repo.stream()
        self.assertTrue(inspect.isgenerator(stream))
        self.assertEqual(next(stream).id, "TX-000001")   # 첫 줄만 읽은 상태

    def test_stops_reading_when_caller_stops(self):
        # 2번째 줄이 깨져 있어도, 첫 줄만 꺼내 쓰면 2번째 줄은 읽지 않으므로 오류가 나지 않는다 → 한 줄씩 읽는다는 증거
        self.repo.add(tx(1))
        with self.repo.file.path.open("a", encoding="utf-8") as f:
            f.write("{이건 JSON 이 아님\n")
        self.assertEqual(next(self.repo.stream()).id, "TX-000001")
        with self.assertRaises(StorageError) as ctx:
            list(self.repo.stream())
        self.assertIn("2번째 줄", ctx.exception.message)

    def test_missing_file_streams_nothing(self):
        self.assertEqual(list(self.repo.stream()), [])

    def test_utf8_korean_round_trip(self):
        item = tx(1).with_changes(memo="점심 김치찌개", tags=("친구",))
        self.repo.add(item)
        self.assertIn("김치찌개", self.repo.file.path.read_text(encoding="utf-8"))
        self.assertEqual(list(self.repo.stream()), [item])


class AtomicWriteTest(StorageTestBase):
    def test_update_and_delete(self):
        self.repo.add_many([tx(1), tx(2), tx(3)])
        self.repo.update(tx(2).with_changes(amount=999))
        self.assertEqual(self.repo.get("TX-000002").amount, 999)
        removed = self.repo.delete("TX-000001")
        self.assertEqual(removed.id, "TX-000001")
        self.assertEqual([t.id for t in self.repo.stream()], ["TX-000002", "TX-000003"])

    def test_not_found_leaves_file_untouched(self):
        self.repo.add_many([tx(1), tx(2)])
        before = self.repo.file.path.read_bytes()
        with self.assertRaises(NotFoundError):
            self.repo.delete("TX-000099")
        with self.assertRaises(NotFoundError):
            self.repo.update(tx(99))
        self.assertEqual(self.repo.file.path.read_bytes(), before)
        self.assertEqual(list(self.dir.glob("*.tmp")), [])   # 임시 파일도 남지 않음

    def test_crash_while_writing_keeps_original(self):
        self.repo.add_many([tx(1), tx(2)])
        before = self.repo.file.path.read_bytes()

        def broken():
            yield tx(1)
            raise RuntimeError("쓰는 도중 전원이 꺼졌다고 가정")

        with self.assertRaises(RuntimeError):
            self.repo.file.rewrite(broken())
        self.assertEqual(self.repo.file.path.read_bytes(), before)
        self.assertEqual(list(self.dir.glob("*.tmp")), [])

    def test_replace_category(self):
        self.repo.add_many([tx(1, category="cafe"), tx(2), tx(3, category="cafe")])
        self.assertEqual(self.repo.replace_category("cafe", "food"), 2)
        self.assertEqual({t.category for t in self.repo.stream()}, {"food"})


class IdTest(StorageTestBase):
    def test_ids_are_never_reused_after_delete(self):
        first = self.repo.next_ids(2)
        self.assertEqual(first, ["TX-000001", "TX-000002"])
        self.repo.add_many([tx(1), tx(2)])
        self.repo.delete("TX-000002")
        self.assertEqual(self.repo.next_ids(1), ["TX-000003"])

    def test_counter_rebuilt_from_data_when_meta_missing(self):
        self.repo.add_many([tx(5), tx(9)])
        self.assertEqual(self.repo.next_ids(1), ["TX-000010"])


class StoresTest(StorageTestBase):
    def test_initialize_creates_three_files_and_default_categories(self):
        data = self.dir / "new"
        notes = initialize(data)
        self.assertTrue(any("초기화" in n for n in notes))
        for name in ("transactions.jsonl", "categories.jsonl", "budgets.jsonl"):
            self.assertTrue((data / name).exists(), name)
        self.assertEqual(CategoryStore(data).names(), list(DEFAULT_CATEGORIES))
        self.assertEqual(initialize(data), [])   # 두 번째 실행은 조용히

    def test_budget_set_replaces_same_month(self):
        store = BudgetStore(self.dir)
        self.assertIsNone(store.set("2024-01", 500_000))
        self.assertEqual(store.set("2024-01", 300_000).amount, 500_000)
        store.set("2023-12", 100_000)
        self.assertEqual([(b.month, b.amount) for b in store.all()], [("2023-12", 100_000), ("2024-01", 300_000)])
        lines = store.file.path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[1])["amount"], 300_000)

    def test_generic_jsonl_file(self):
        f: JsonlFile[dict] = JsonlFile(self.dir / "x.jsonl", lambda d: d, lambda d: d)
        self.assertEqual(f.append_many([{"a": 1}, {"a": 2}]), 2)
        self.assertEqual(f.rewrite(d for d in f.stream() if d["a"] == 2), 1)
        self.assertEqual(list(f.stream()), [{"a": 2}])


if __name__ == "__main__":
    unittest.main()
