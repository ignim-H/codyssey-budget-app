"""사용자가 입력한 문자열을 검사해 올바른 값으로 바꾼다.

규칙: 모든 함수는 (str) -> 값 형태이고, 틀리면 ValidationError(원인, 힌트)를 던진다.
그래서 대화형 입력(재입력 요구)과 옵션 입력(오류 메시지 후 종료)이 같은 함수를 그대로 쓴다.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, datetime

from budget_app.errors import ValidationError
from budget_app.models import MAX_AMOUNT, MAX_MEMO_LENGTH, TX_TYPES, TxType, format_tx_id

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
_CATEGORY_RE = re.compile(r"^[^\s,|]{1,20}$")
_TYPE_ALIASES: dict[str, TxType] = {"income": "income", "수입": "income", "expense": "expense", "지출": "expense"}


def parse_date(text: str) -> date:
    """'2024-01-15' → date(2024, 1, 15). 형식은 맞아도 없는 날짜(2024-02-30)면 오류."""
    value = text.strip()
    # strptime 은 '2024-1-5' 도 받아 주므로, 자릿수는 정규식으로 먼저 고정한다
    if not _DATE_RE.match(value):
        raise ValidationError("날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).", "예: 2024-01-15")
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError(f"존재하지 않는 날짜입니다: {value}", "월은 01~12, 일은 그 달의 마지막 날까지 입력하세요. 예: 2024-02-29") from None


def parse_month(text: str) -> str:
    """'2024-01' 검사 후 그대로 반환."""
    value = text.strip()
    if not _MONTH_RE.match(value):
        raise ValidationError("월 형식이 올바르지 않습니다 (YYYY-MM).", "예: 2024-01")
    if not 1 <= int(value[5:]) <= 12:
        raise ValidationError(f"존재하지 않는 월입니다: {value}", "월은 01~12 사이여야 합니다.")
    return value


def parse_amount(text: str) -> int:
    """'15000' 또는 '15,000' → 15000. 0·음수·소수·문자는 오류."""
    value = text.strip().replace(",", "").replace("원", "")
    if not value:
        raise ValidationError("금액을 입력하지 않았습니다.", "양의 정수로 입력하세요. 예: 15000")
    if value.lstrip("+-").isdigit():
        number = int(value)
        if number <= 0:
            raise ValidationError(f"금액은 0보다 커야 합니다: {text.strip()}", "지출도 양수로 입력하고, 구분은 타입(expense)으로 합니다.")
        if number > MAX_AMOUNT:
            raise ValidationError(f"금액이 너무 큽니다: {text.strip()}", f"{MAX_AMOUNT:,}원 이하로 입력하세요. 0 을 더 누르지 않았는지 확인하세요.")
        return number
    raise ValidationError(f"금액은 양의 정수여야 합니다: {text.strip()}", "숫자만 입력하세요(쉼표는 허용). 예: 15000 또는 15,000")


def parse_type(text: str) -> TxType:
    """'income'/'expense' (또는 '수입'/'지출') → 'income'/'expense'."""
    value = text.strip().lower()
    if value in _TYPE_ALIASES:
        return _TYPE_ALIASES[value]
    raise ValidationError(f"허용되지 않은 타입입니다: {text.strip()!r}", f"{' 또는 '.join(TX_TYPES)} 중 하나를 입력하세요.")


def parse_category_name(text: str) -> str:
    """카테고리 이름 규칙: 1~20자, 공백·쉼표·| 없음, 소문자로 통일."""
    value = text.strip().lower()
    if not value:
        raise ValidationError("카테고리 이름이 비어 있습니다.", "예: food, transport, 용돈")
    if not _CATEGORY_RE.match(value):
        raise ValidationError(f"카테고리 이름이 올바르지 않습니다: {text.strip()!r}", "공백·쉼표(,)·| 없이 20자 이내로 입력하세요. 예: food")
    return value


def parse_memo(text: str) -> str:
    value = " ".join(text.split())   # 줄바꿈·연속 공백 정리
    if len(value) > MAX_MEMO_LENGTH:
        raise ValidationError(f"메모가 너무 깁니다 ({len(value)}자).", f"{MAX_MEMO_LENGTH}자 이내로 줄여 주세요.")
    return value


def parse_tags(text: str) -> tuple[str, ...]:
    """'meal, 친구 ,meal' → ('meal', '친구'). 빈 값은 (), 중복은 한 번만."""
    tags: list[str] = []
    for raw in text.split(","):
        tag = raw.strip().lower()
        if not tag:
            continue
        if len(tag) > 20 or "|" in tag:
            raise ValidationError(f"태그가 올바르지 않습니다: {raw.strip()!r}", "태그는 20자 이내로, 쉼표(,)로 구분해 입력하세요. 예: meal,친구")
        if tag not in tags:
            tags.append(tag)
    return tuple(tags)


def parse_positive_int(text: str, name: str = "값") -> int:
    value = text.strip()
    if not value.isdigit() or int(value) <= 0:
        raise ValidationError(f"{name}은(는) 1 이상의 정수여야 합니다: {value!r}", "예: 10")
    return int(value)


def positive(option: str) -> Callable[[str], int]:
    """parse_positive_int 에 옵션 이름을 붙여 둔 검사 함수 (@validate_options 용)."""
    return lambda text: parse_positive_int(text, option)


def parse_tag_list(values: list[str]) -> tuple[str, ...]:
    """--tag 를 여러 번 쓴 경우 ['meal', 'friend'] → ('meal', 'friend')"""
    return parse_tags(",".join(values))


def parse_tx_id(text: str) -> str:
    """'TX-000012', 'tx-12', '12' 를 모두 'TX-000012' 로 맞춘다."""
    value = text.strip().upper()
    digits = value[3:] if value.startswith("TX-") else value
    if not digits.isdigit():
        raise ValidationError(f"거래 id 형식이 올바르지 않습니다: {text.strip()!r}", "list 로 id 를 확인하세요. 예: TX-000012")
    return format_tx_id(int(digits))
