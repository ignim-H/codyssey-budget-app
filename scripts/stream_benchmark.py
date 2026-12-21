"""제너레이터 스트리밍이 왜 필요한지 숫자로 확인한다.

같은 거래 파일(기본 100,000건)에 대해
  (A) 이 프로그램 방식: 한 줄씩 읽는 제너레이터 + heapq.nlargest / 한 줄씩 더하기
  (B) 단순한 방식:      파일 전체를 리스트로 읽어 정렬 / 합계
의 최대 메모리(tracemalloc)와 시간을 잰다.

    python scripts/stream_benchmark.py [건수]      → docs/stream_benchmark.md
"""

from __future__ import annotations

import json
import platform
import random
import shutil
import sys
import tempfile
import time
import tracemalloc
from collections import defaultdict
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from budget_app.models import Transaction, format_tx_id  # noqa: E402
from budget_app.services import TransactionFilter  # noqa: E402
from budget_app.storage import TransactionRepository  # noqa: E402

CATEGORIES = ["food", "transport", "rent", "shopping", "culture", "etc"]


def make_file(repo: TransactionRepository, n: int) -> None:
    rnd = random.Random(42)
    start = date(2020, 1, 1)
    batch: list[Transaction] = []
    for i in range(1, n + 1):
        batch.append(Transaction(id=format_tx_id(i), type="expense" if rnd.random() < 0.9 else "income",
                                 date=start + timedelta(days=rnd.randrange(365 * 6)), amount=rnd.randrange(1000, 100000, 100),
                                 category=rnd.choice(CATEGORIES), memo="벤치마크용 거래 메모", tags=("bench",)))
        if len(batch) == 10_000:
            repo.add_many(batch)
            batch.clear()
    repo.add_many(batch)


def load_all(repo: TransactionRepository) -> list[Transaction]:
    with repo.file.path.open(encoding="utf-8") as f:
        return [Transaction.from_dict(json.loads(line)) for line in f.readlines()]


def measure(fn: Callable[[], object]) -> tuple[float, float]:
    """(최대 메모리 MB, 시간 초)"""
    tracemalloc.start()
    t0 = time.perf_counter()
    fn()
    elapsed = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak / 1024 / 1024, elapsed


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    work = Path(tempfile.mkdtemp(prefix="budget_bench_"))
    try:
        from budget_app.services import LedgerService
        from budget_app.storage import BudgetStore, CategoryStore

        repo = TransactionRepository(work)
        make_file(repo, n)
        size_mb = repo.file.path.stat().st_size / 1024 / 1024
        svc = LedgerService(repo, CategoryStore(work), BudgetStore(work))

        def naive_list() -> object:
            return sorted(load_all(repo), key=Transaction.sort_key, reverse=True)[:5]

        def naive_summary() -> object:
            totals: defaultdict[str, int] = defaultdict(int)
            for tx in [t for t in load_all(repo) if t.month == "2023-06"]:
                totals[tx.category] += tx.amount
            return totals

        def naive_search() -> object:
            return [t for t in load_all(repo) if t.category == "culture" and t.amount >= 90000]

        cases = [
            ("list --limit 5", lambda: svc.list_recent(5), naive_list),
            ("summary --month 2023-06", lambda: svc.summarize("2023-06"), naive_summary),
            ("search --category culture (금액 9만 이상)",
             lambda: [t for t in svc.iter_matching(TransactionFilter(category="culture")) if t.amount >= 90000], naive_search),
        ]
        rows = []
        for name, streamed, naive in cases:
            m1, t1 = measure(streamed)
            m2, t2 = measure(naive)
            rows.append(f"| `{name}` | **{m1:.2f} MB** · {t1:.2f}s | {m2:.1f} MB · {t2:.2f}s | 약 {m2 / max(m1, 0.01):.0f}배 |")
        md = [
            f"측정: 거래 **{n:,}건** (파일 {size_mb:.1f} MB) · Python {platform.python_version()} · {platform.system()} · "
            "`python scripts/stream_benchmark.py` 로 직접 다시 잴 수 있음",
            "",
            "| 작업 | 제너레이터 스트리밍 (이 프로그램) | 전체를 리스트로 읽기 | 메모리 차이 |",
            "| --- | --- | --- | --- |",
            *rows,
        ]
        out = ROOT / "docs" / "stream_benchmark.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("# 스트리밍 처리 측정\n\n" + "\n".join(md) + "\n", encoding="utf-8")
        print("\n".join(md))
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
