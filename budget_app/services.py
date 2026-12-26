"""서비스 계층: 기능 규칙을 담당한다.

- 저장소(storage)에는 '어떻게 읽고 쓰는지' 만 있고, 여기에는 '무엇을 허용하는지' 가 있다.
  예) 등록된 카테고리만 거래에 쓸 수 있다 / 사용 중인 카테고리는 대체 카테고리 없이 지울 수 없다
- 화면 출력은 하지 않는다. 결과를 객체로 돌려주면 CLI 가 보여 준다 (그래서 테스트하기 쉽다).
"""

from __future__ import annotations

import heapq
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date

from budget_app.decorators import timed
from budget_app.errors import ConflictError, NotFoundError, UsageError, ValidationError
from budget_app.models import Budget, CategoryTotal, MonthlySummary, Transaction, TxType
from budget_app.storage import BudgetStore, CategoryStore, TransactionRepository


@dataclass(frozen=True, slots=True)
class TransactionFilter:
    """search / export 조건. None 인 항목은 조건으로 쓰지 않는다."""

    date_from: date | None = None
    date_to: date | None = None
    category: str | None = None
    type: TxType | None = None
    keyword: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValidationError(
                f"시작일({self.date_from})이 종료일({self.date_to})보다 늦습니다.",
                "--from 은 --to 보다 같거나 이른 날짜여야 합니다.",
            )

    def is_empty(self) -> bool:
        return not any((self.date_from, self.date_to, self.category, self.type, self.keyword, self.tags))

    def matches(self, tx: Transaction) -> bool:
        if self.date_from and tx.date < self.date_from:
            return False
        if self.date_to and tx.date > self.date_to:
            return False
        if self.category and tx.category != self.category:
            return False
        if self.type and tx.type != self.type:
            return False
        if self.keyword and self.keyword.lower() not in tx.memo.lower():
            return False
        return all(tag in tx.tags for tag in self.tags)


def month_range(month: str) -> tuple[date, date]:
    """'2024-02' → (2024-02-01, 2024-02-29)"""
    year, mon = int(month[:4]), int(month[5:])
    first = date(year, mon, 1)
    next_first = date(year + (mon == 12), mon % 12 + 1, 1)
    return first, date.fromordinal(next_first.toordinal() - 1)


def previous_month(month: str) -> str:
    """'2024-01' → '2023-12'"""
    year, mon = int(month[:4]), int(month[5:])
    return f"{year - 1}-12" if mon == 1 else f"{year}-{mon - 1:02d}"


def newest_first(items: Iterable[Transaction], limit: int | None = None) -> list[Transaction]:
    """최신순 정렬. limit 이 있으면 heapq.nlargest 로 '상위 limit 개만' 들고 있으면서 흐름을 끝까지 본다.

    파일이 날짜순으로 저장돼 있다는 보장이 없으므로(과거 날짜도 나중에 입력 가능) 전부 훑어야 하지만,
    메모리에 남기는 것은 limit 개뿐이다 → 10만 건이어도 list --limit 5 는 5개만 들고 있다.
    """
    if limit is None:
        return sorted(items, key=Transaction.sort_key, reverse=True)
    return heapq.nlargest(limit, items, key=Transaction.sort_key)


class LedgerService:
    def __init__(self, transactions: TransactionRepository, categories: CategoryStore, budgets: BudgetStore) -> None:
        self.transactions = transactions
        self.categories = categories
        self.budgets = budgets

    # ------------------------------------------------------------------ 거래
    def require_category(self, name: str) -> str:
        if not self.categories.exists(name):
            available = ", ".join(self.categories.names()) or "(없음)"
            raise NotFoundError(
                f"등록되지 않은 카테고리입니다: {name}",
                f"등록된 카테고리: {available} / 새로 쓰려면 먼저 category add 로 등록하세요.",
            )
        return name

    def add_transaction(self, *, type: TxType, date: date, amount: int, category: str,
                        memo: str = "", tags: tuple[str, ...] = (), source: str | None = None) -> Transaction:
        self.require_category(category)
        tx_id = self.transactions.next_ids(1)[0]
        tx = Transaction(id=tx_id, type=type, date=date, amount=amount, category=category, memo=memo, tags=tags, source=source)
        self.transactions.add(tx)
        return tx

    def iter_matching(self, flt: TransactionFilter) -> Iterator[Transaction]:
        """조건에 맞는 거래만 흘려보내는 제너레이터 (파일 → 한 줄씩 → 조건 검사 → 통과한 것만)."""
        return (tx for tx in self.transactions.stream() if flt.matches(tx))

    @timed("목록 조회")
    def list_recent(self, limit: int) -> tuple[list[Transaction], int]:
        """최신순 limit 건과 전체 건수."""
        counter = Counter[str]()

        def counted() -> Iterator[Transaction]:
            for tx in self.transactions.stream():
                counter["total"] += 1
                yield tx

        rows = newest_first(counted(), limit)
        return rows, counter["total"]

    @timed("검색")
    def search(self, flt: TransactionFilter, limit: int | None = None) -> list[Transaction]:
        return newest_first(self.iter_matching(flt), limit)

    def get_transaction(self, tx_id: str) -> Transaction:
        return self.transactions.get(tx_id)

    def update_transaction(self, tx_id: str, **changes: object) -> tuple[Transaction, Transaction]:
        """바꿀 필드만 받아 수정. (수정 전, 수정 후) 를 돌려준다."""
        changes = {k: v for k, v in changes.items() if v is not None}
        if not changes:
            raise UsageError("수정할 항목이 없습니다.", "--date --type --category --amount --memo --tags 중 하나 이상을 함께 입력하세요.")
        if "category" in changes:
            self.require_category(str(changes["category"]))
        before = self.transactions.get(tx_id)
        after = before.with_changes(**changes)
        if after == before:
            raise UsageError("바뀌는 내용이 없습니다 (입력한 값이 지금 값과 같습니다).", f"현재 값은 search 로 확인하세요: id={tx_id}")
        self.transactions.update(after)
        return before, after

    def delete_transaction(self, tx_id: str) -> Transaction:
        return self.transactions.delete(tx_id)

    # ------------------------------------------------------------------ 요약
    @timed("월별 요약")
    def summarize(self, month: str, top: int = 3) -> MonthlySummary:
        """한 달 치를 '한 줄씩 더해 가며' 집계한다. 메모리에는 카테고리별 합계만 남는다.
        같은 흐름에서 바로 앞 달의 총지출도 함께 더해 전월 대비 증감을 계산한다 (파일은 여전히 한 번만 읽음)."""
        prev = previous_month(month)
        income = expense = count = 0
        prev_expense = prev_count = 0
        by_category: defaultdict[str, int] = defaultdict(int)
        for tx in self.transactions.stream():
            if tx.month == prev:
                prev_count += 1
                if tx.type == "expense":
                    prev_expense += tx.amount
                continue
            if tx.month != month:
                continue
            count += 1
            if tx.type == "income":
                income += tx.amount
            else:
                expense += tx.amount
                by_category[tx.category] += tx.amount
        ranked = sorted(by_category.items(), key=lambda kv: (-kv[1], kv[0]))[:top]
        tops = [CategoryTotal(name, amount, amount / expense if expense else 0.0) for name, amount in ranked]
        budget = self.budgets.get(month)
        return MonthlySummary(month=month, income=income, expense=expense, count=count, top_expenses=tops,
                              budget=budget.amount if budget else None,
                              prev_month=prev, prev_expense=prev_expense if prev_count else None)

    # ------------------------------------------------------------------ 예산
    def set_budget(self, month: str, amount: int) -> Budget | None:
        return self.budgets.set(month, amount)

    def get_budget(self, month: str) -> Budget | None:
        return self.budgets.get(month)

    def list_budgets(self) -> list[Budget]:
        return self.budgets.all()

    def remove_budget(self, month: str) -> Budget:
        return self.budgets.remove(month)

    # ------------------------------------------------------------------ 카테고리
    def category_usage(self) -> list[tuple[str, int]]:
        """(카테고리, 사용 중인 거래 수) 목록. 거래 파일은 한 번만 훑는다."""
        used = Counter(tx.category for tx in self.transactions.stream())
        return [(name, used.get(name, 0)) for name in self.categories.names()]

    def add_category(self, name: str) -> None:
        if self.categories.exists(name):
            raise ConflictError(f"이미 있는 카테고리입니다: {name}", "category list 로 등록된 카테고리를 확인하세요.")
        self.categories.add(name)

    def remove_category(self, name: str, replace_with: str | None = None) -> int:
        """카테고리 삭제. 사용 중이면 대체 카테고리가 있어야 하고, 그 거래들을 대체 카테고리로 옮긴 뒤 지운다.
        옮긴 거래 수를 돌려준다."""
        if not self.categories.exists(name):
            raise NotFoundError(f"없는 카테고리입니다: {name}", "category list 로 등록된 카테고리를 확인하세요.")
        in_use = sum(1 for tx in self.transactions.stream() if tx.category == name)
        moved = 0
        if in_use:
            if replace_with is None:
                raise ConflictError(
                    f"'{name}' 카테고리를 쓰는 거래가 {in_use}건 있어 삭제할 수 없습니다.",
                    f"다른 카테고리로 옮기면서 지우려면: category remove --name {name} --replace <대체 카테고리>",
                )
            if replace_with == name:
                raise UsageError("대체 카테고리가 삭제할 카테고리와 같습니다.", "다른 카테고리를 --replace 로 지정하세요.")
            self.require_category(replace_with)
            moved = self.transactions.replace_category(name, replace_with)   # 거래를 먼저 옮기고
        self.categories.remove(name)                                          # 그다음 카테고리를 지운다
        return moved
