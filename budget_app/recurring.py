"""반복 내역 (보너스). 월급·월세처럼 매달 같은 날 생기는 거래를 규칙으로 저장해 두고, 원하는 달에 한 번에 만든다.

- 규칙: recurring.jsonl 에 한 줄씩 (id RC-0001, 매월 day 일, 타입, 카테고리, 금액, 메모, 태그)
- 생성된 거래에는 source="RC-0001@2026-12" 를 남겨, 같은 달에 두 번 apply 해도 중복으로 만들지 않는다
- 31일 규칙을 2월에 적용하면 그 달의 마지막 날(28/29일)로 맞춘다
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from budget_app.errors import NotFoundError, ValidationError
from budget_app.models import Transaction, TxType
from budget_app.services import LedgerService, month_range
from budget_app.storage import JsonlFile

RULE_PREFIX = "RC-"


@dataclass(frozen=True, slots=True)
class RecurringRule:
    id: str
    day: int
    type: TxType
    category: str
    amount: int
    memo: str = ""
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not 1 <= self.day <= 31:
            raise ValueError(f"day 는 1~31 이어야 합니다: {self.day}")

    def date_in(self, month: str) -> date:
        first, last = month_range(month)
        return first.replace(day=min(self.day, last.day))

    def key(self, month: str) -> str:
        return f"{self.id}@{month}"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["tags"] = list(self.tags)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RecurringRule:
        return cls(id=str(data["id"]), day=int(data["day"]), type=data["type"], category=str(data["category"]),
                   amount=int(data["amount"]), memo=str(data.get("memo") or ""), tags=tuple(data.get("tags") or ()))


def parse_day(text: str) -> int:
    value = text.strip()
    if not value.isdigit() or not 1 <= int(value) <= 31:
        raise ValidationError(f"날짜(일)는 1~31 사이의 숫자여야 합니다: {value!r}", "예: 25 (매월 25일). 31 이면 짧은 달은 말일에 생성됩니다.")
    return int(value)


@dataclass(slots=True)
class ApplyReport:
    month: str
    created: list[Transaction] = field(default_factory=list)
    skipped: list[tuple[RecurringRule, str]] = field(default_factory=list)


class RecurringStore:
    def __init__(self, data_dir: Path) -> None:
        self.file: JsonlFile[RecurringRule] = JsonlFile(data_dir / "recurring.jsonl", RecurringRule.from_dict, RecurringRule.to_dict)
        self.data_dir = data_dir

    def stream(self) -> Iterator[RecurringRule]:
        yield from self.file.stream()

    def add(self, service: LedgerService, *, day: int, type: TxType, category: str, amount: int,
            memo: str = "", tags: tuple[str, ...] = ()) -> RecurringRule:
        service.require_category(category)
        meta = service.transactions.meta.read()
        number = meta.get("last_rule", 0) + 1
        meta["last_rule"] = number
        service.transactions.meta.write(meta)
        rule = RecurringRule(id=f"{RULE_PREFIX}{number:04d}", day=day, type=type, category=category,
                             amount=amount, memo=memo, tags=tags)
        self.file.append(rule)
        return rule

    def remove(self, rule_id: str) -> RecurringRule:
        rules = list(self.stream())
        target = next((r for r in rules if r.id == rule_id), None)
        if target is None:
            raise NotFoundError(f"없는 반복 규칙입니다: {rule_id}", "recurring list 로 id 를 확인하세요.")
        self.file.rewrite(r for r in rules if r.id != rule_id)
        return target

    def apply(self, service: LedgerService, month: str, *, dry_run: bool = False) -> ApplyReport:
        report = ApplyReport(month=month)
        first, last = month_range(month)
        already = {tx.source for tx in service.transactions.stream() if tx.source and first <= tx.date <= last}
        categories = set(service.categories.names())
        drafts: list[Transaction] = []
        for rule in self.stream():
            if rule.key(month) in already:
                report.skipped.append((rule, "이미 이 달에 생성됨"))
                continue
            if rule.category not in categories:
                report.skipped.append((rule, f"카테고리 '{rule.category}' 가 삭제됨 → recurring remove 후 다시 등록하세요"))
                continue
            drafts.append(Transaction(id="TX-000000", type=rule.type, date=rule.date_in(month), amount=rule.amount,
                                      category=rule.category, memo=rule.memo, tags=rule.tags, source=rule.key(month)))
        if drafts and not dry_run:
            ids = service.transactions.next_ids(len(drafts))
            drafts = [tx.with_changes(id=tx_id) for tx, tx_id in zip(drafts, ids)]
            service.transactions.add_many(drafts)
        report.created = drafts
        return report
