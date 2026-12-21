"""update: 거래 수정 - 옵션 방식으로 고정 (바꿀 필드만 옵션으로 준다)."""

from __future__ import annotations

import argparse

from budget_app.commands import SubParsers, new_command, opt
from budget_app.context import AppContext
from budget_app.decorators import validate_options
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


# 입력값은 @validate_options 가 파일을 열기 전에 모두 검사·변환해 둔다 (주지 않은 옵션은 None 그대로)
@validate_options(tx_id=parse_tx_id, date=parse_date, tx_type=parse_type, category=parse_category_name,
                  amount=parse_amount, memo=parse_memo, tags=parse_tags)
def run(args: argparse.Namespace) -> int:
    tx_id = args.tx_id
    changes = {"date": args.date, "type": args.tx_type, "category": args.category,
               "amount": args.amount, "memo": args.memo, "tags": args.tags}
    ctx = AppContext.open(args.data_dir)
    before, after = ctx.service.update_transaction(tx_id, **changes)
    print(f"[수정 완료] id={tx_id}")
    for field, label in FIELD_LABELS.items():
        old, new = getattr(before, field), getattr(after, field)
        if old != new:
            print(f"  {label}: {_show(old)} → {_show(new)}")
    print(f"  {transaction_detail(after)}")
    return 0
