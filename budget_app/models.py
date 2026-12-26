"""데이터 모델. 파일에 저장되는 한 줄(JSON 객체) ↔ 파이썬 객체 변환을 여기서만 한다."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
import datetime as dt
from typing import Any, Literal, get_args

TxType = Literal["income", "expense"]
TX_TYPES: tuple[str, ...] = get_args(TxType)          # ("income", "expense")
TYPE_LABELS: dict[str, str] = {"income": "수입", "expense": "지출"}

TX_ID_PREFIX = "TX-"
MAX_AMOUNT = 1_000_000_000_000   # 1조 원. 오타(0 을 여러 개 더 누름) 방지용 상한
MAX_MEMO_LENGTH = 200


def format_tx_id(number: int) -> str:
    """1 → 'TX-000001'"""
    return f"{TX_ID_PREFIX}{number:06d}"


def parse_tx_number(tx_id: str) -> int | None:
    """'TX-000012' → 12. 형식이 다르면 None."""
    if not tx_id.startswith(TX_ID_PREFIX):
        return None
    digits = tx_id[len(TX_ID_PREFIX):]
    return int(digits) if digits.isdigit() else None


@dataclass(frozen=True, slots=True)
class Transaction:
    """거래 1건. frozen=True 라서 만든 뒤에는 바꿀 수 없고, 수정은 with_changes() 로 새 객체를 만든다."""

    id: str
    type: TxType
    date: dt.date
    amount: int
    category: str
    memo: str = ""
    tags: tuple[str, ...] = ()
    source: str | None = None   # 반복 내역으로 자동 생성된 경우 "RC-0001@2026-12" (중복 생성 방지용)

    def __post_init__(self) -> None:
        # 파일에서 읽었든 사용자가 입력했든, 객체가 만들어지는 순간 최소 규칙을 한 번 더 확인한다
        if self.type not in TX_TYPES:
            raise ValueError(f"type 은 income/expense 중 하나여야 합니다: {self.type!r}")
        if not isinstance(self.amount, int) or isinstance(self.amount, bool) or self.amount <= 0:
            raise ValueError(f"amount 는 양의 정수여야 합니다: {self.amount!r}")
        if not self.category:
            raise ValueError("category 가 비어 있습니다")

    @property
    def month(self) -> str:
        """'2026-12' 형태의 연-월."""
        return self.date.strftime("%Y-%m")

    @property
    def signed_amount(self) -> int:
        """수입은 +, 지출은 - 로 바꾼 금액 (잔액 계산용)."""
        return self.amount if self.type == "income" else -self.amount

    def sort_key(self) -> tuple[dt.date, int]:
        """최신순 정렬 기준: 날짜가 같으면 나중에 등록한(id 가 큰) 거래가 먼저."""
        return (self.date, parse_tx_number(self.id) or 0)

    def with_changes(self, **changes: Any) -> Transaction:
        return replace(self, **changes)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["date"] = self.date.isoformat()
        data["tags"] = list(self.tags)
        if self.source is None:
            del data["source"]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Transaction:
        return cls(
            id=str(data["id"]),
            type=data["type"],
            date=dt.date.fromisoformat(data["date"]),
            amount=data["amount"],
            category=str(data["category"]),
            memo=str(data.get("memo") or ""),
            tags=tuple(str(t) for t in data.get("tags") or ()),
            source=data.get("source"),
        )


@dataclass(frozen=True, slots=True)
class Category:
    name: str
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Category:
        return cls(name=str(data["name"]), created_at=str(data.get("created_at", "")))


@dataclass(frozen=True, slots=True)
class Budget:
    month: str      # "YYYY-MM"
    amount: int
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Budget:
        return cls(month=str(data["month"]), amount=int(data["amount"]), updated_at=str(data.get("updated_at", "")))


@dataclass(frozen=True, slots=True)
class CategoryTotal:
    category: str
    amount: int
    ratio: float    # 전체 지출 중 비율(0~1)


@dataclass(frozen=True, slots=True)
class MonthlySummary:
    month: str
    income: int
    expense: int
    count: int
    top_expenses: list[CategoryTotal] = field(default_factory=list)
    budget: int | None = None
    prev_month: str | None = None      # 바로 앞 달 ("2024-01" 이면 "2023-12")
    prev_expense: int | None = None    # 앞 달 총지출. 앞 달에 거래가 하나도 없으면 None

    @property
    def balance(self) -> int:
        return self.income - self.expense

    @property
    def has_data(self) -> bool:
        return self.count > 0

    @property
    def budget_usage(self) -> float | None:
        """예산 대비 지출 비율(%). 예산이 없으면 None."""
        if not self.budget:
            return None
        return self.expense / self.budget * 100

    @property
    def expense_change(self) -> int | None:
        """앞 달 대비 지출 증감(원). 비교할 앞 달 기록이 없으면 None."""
        if self.prev_expense is None:
            return None
        return self.expense - self.prev_expense

    @property
    def expense_change_pct(self) -> float | None:
        """앞 달 대비 지출 증감률(%). 앞 달 지출이 0원이면 비율을 낼 수 없어 None."""
        if not self.prev_expense:
            return None
        return (self.expense - self.prev_expense) / self.prev_expense * 100

    @property
    def over_budget(self) -> int:
        """예산을 넘은 금액. 넘지 않았거나 예산이 없으면 0."""
        if not self.budget:
            return 0
        return max(0, self.expense - self.budget)
