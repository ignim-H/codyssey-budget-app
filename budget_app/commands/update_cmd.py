"""update: 거래 수정 - 옵션 방식으로 고정 (바꿀 필드만 옵션으로 준다)."""

from __future__ import annotations

import argparse

from budget_app.commands import SubParsers, new_command, opt
from budget_app.context import AppContext
from budget_app.formatting import transaction_detail
from budget_app.validators import (parse_amount, parse_category_name, parse_date, parse_memo, parse_tags, parse_tx_id,
                                   parse_type)

NAME = "update"

EPILOG = """
수정 방식: 옵션 방식(안 A)으로 고정. --id 와 바꿀 항목만 적습니다. 적지 않은 항목은 그대로 둡니다.
메모·태그를 비우려면 빈 문자열을 주세요: --memo "" / --tags ""

저장은 '임시 파일에 전체를 다시 쓴 뒤 원본과 한 번에 교체' 방식이라, 도중에 꺼져도 원본이 깨지지 않습니다.

예시:
  python -m budget_app update --id TX-000012 --amount 18000
  python -m budget_app update --id TX-000012 --category food --memo "점심 (동기와)" --tags meal,friend
"""


def register(sub: SubParsers) -> None:
    parser = new_command(sub, NAME, "거래 수정 (옵션 방식: --id + 바꿀 항목)", epilog=EPILOG)
    opt(parser, "id", dest="tx_id", required=True, metavar="ID", help="수정할 거래 id (예: TX-000012)")
    opt(parser, "date", metavar="YYYY-MM-DD", help="날짜")
    opt(parser, "type", dest="tx_type", metavar="income|expense", help="타입")
    opt(parser, "category", metavar="NAME", help="카테고리 (등록된 것만)")
    opt(parser, "amount", metavar="AMOUNT", help="금액 (양의 정수)")
    opt(parser, "memo", metavar="TEXT", help="메모")
    opt(parser, "tags", metavar="A,B", help="태그 (쉼표 구분, 전체를 이 값으로 바꿈)")
    parser.set_defaults(func=run)


FIELD_LABELS = {"date": "날짜", "type": "타입", "category": "카테고리", "amount": "금액", "memo": "메모", "tags": "태그"}


def _show(value: object) -> str:
    if isinstance(value, tuple):
        return ",".join(value) or "(없음)"
    return str(value) if value != "" else "(없음)"


def run(args: argparse.Namespace) -> int:
    tx_id = parse_tx_id(args.tx_id)
    # 1) 입력값부터 모두 검사 (파일을 건드리기 전에)
    changes = {
        "date": parse_date(args.date) if args.date is not None else None,
        "type": parse_type(args.tx_type) if args.tx_type is not None else None,
        "category": parse_category_name(args.category) if args.category is not None else None,
        "amount": parse_amount(args.amount) if args.amount is not None else None,
        "memo": parse_memo(args.memo) if args.memo is not None else None,
        "tags": parse_tags(args.tags) if args.tags is not None else None,
    }
    # 2) 저장
    ctx = AppContext.open(args.data_dir)
    before, after = ctx.service.update_transaction(tx_id, **changes)
    print(f"[수정 완료] id={tx_id}")
    for field, label in FIELD_LABELS.items():
        old, new = getattr(before, field), getattr(after, field)
        if old != new:
            print(f"  {label}: {_show(old)} → {_show(new)}")
    print(f"  {transaction_detail(after)}")
    return 0
