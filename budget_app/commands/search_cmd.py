"""search: 조건 검색 (기간·카테고리·타입·메모 키워드·태그)."""

from __future__ import annotations

import argparse

from budget_app.commands import SubParsers, new_command, opt
from budget_app.context import AppContext
from budget_app.decorators import Rule, validate_options
from budget_app.errors import UsageError
from budget_app.formatting import money, transaction_table
from budget_app.models import TYPE_LABELS
from budget_app.services import LedgerService, TransactionFilter, month_range
from budget_app.validators import parse_category_name, parse_date, parse_month, parse_tag_list, parse_type, positive

NAME = "search"

EPILOG = """
조건은 여러 개를 함께 쓸 수 있고, 모두 만족하는 거래만 최신순으로 보여 줍니다.
--month 는 --from/--to 를 대신하는 줄임 표기입니다 (함께 쓸 수 없음).

예시:
  python -m budget_app search --from 2024-01-01 --to 2024-01-31
  python -m budget_app search --month 2024-01 --category food --type expense
  python -m budget_app search -q 점심 --tag meal
"""


def register(sub: SubParsers) -> None:
    parser = new_command(sub, NAME, "거래 검색 (조건에 맞는 거래, 최신순)", epilog=EPILOG)
    add_filter_options(parser)
    opt(parser, "q", "keyword", dest="keyword", metavar="TEXT", help="메모에 포함된 글자 (대소문자 무시)")
    opt(parser, "tag", dest="tags", action="append", metavar="TAG", help="태그 (여러 번 쓰면 모두 가진 거래)")
    opt(parser, "limit", metavar="N", help="최대 건수 (기본: 전부)")
    parser.set_defaults(func=run)


def add_filter_options(parser: argparse.ArgumentParser) -> None:
    """search 와 export 가 함께 쓰는 기간·카테고리·타입 옵션."""
    opt(parser, "from", dest="date_from", metavar="YYYY-MM-DD", help="시작일 (포함)")
    opt(parser, "to", dest="date_to", metavar="YYYY-MM-DD", help="종료일 (포함)")
    opt(parser, "month", metavar="YYYY-MM", help="해당 월 전체")
    opt(parser, "category", metavar="NAME", help="카테고리")
    opt(parser, "type", dest="tx_type", metavar="income|expense", help="타입")


# search 와 export 가 함께 쓰는 옵션 검증 규칙 (@validate_options(**FILTER_RULES))
FILTER_RULES: dict[str, Rule] = dict(date_from=parse_date, date_to=parse_date, month=parse_month, category=parse_category_name,
                    tx_type=parse_type, tags=parse_tag_list)


def build_filter(args: argparse.Namespace, service: LedgerService) -> TransactionFilter:
    """@validate_options 로 이미 검사된 옵션 값 → TransactionFilter (옵션끼리의 조합 규칙만 여기서 본다)."""
    date_from, date_to = args.date_from, args.date_to
    if args.month:
        if date_from or date_to:
            raise UsageError("--month 와 --from/--to 는 함께 쓸 수 없습니다.", "한 달 전체면 --month, 원하는 기간이면 --from/--to 를 쓰세요.")
        date_from, date_to = month_range(args.month)
    return TransactionFilter(
        date_from=date_from,
        date_to=date_to,
        category=service.require_category(args.category) if args.category else None,
        type=args.tx_type,
        keyword=(getattr(args, "keyword", None) or "").strip() or None,
        tags=getattr(args, "tags", None) or (),
    )


def describe(flt: TransactionFilter) -> str:
    parts = []
    if flt.date_from or flt.date_to:
        parts.append(f"기간 {flt.date_from or '처음'} ~ {flt.date_to or '끝'}")
    if flt.category:
        parts.append(f"카테고리 {flt.category}")
    if flt.type:
        parts.append(f"타입 {flt.type}({TYPE_LABELS[flt.type]})")
    if flt.keyword:
        parts.append(f"메모 '{flt.keyword}' 포함")
    if flt.tags:
        parts.append("태그 " + ", ".join(f"#{t}" for t in flt.tags))
    return " / ".join(parts)


@validate_options(limit=positive("--limit"), **FILTER_RULES)
def run(args: argparse.Namespace) -> int:
    ctx = AppContext.open(args.data_dir)
    flt = build_filter(args, ctx.service)
    if flt.is_empty():
        raise UsageError("검색 조건이 없습니다.", "조건 없이 전체를 보려면 list 를, 검색하려면 --from/--to/--month/--category/--type/-q/--tag 중 하나를 쓰세요.")
    rows = ctx.service.search(flt, args.limit)
    print(f"검색 조건: {describe(flt)}")
    if not rows:
        print("조건에 맞는 거래가 없습니다.")
        return 0
    print(f"결과 {len(rows)}건 (최신순)")
    for line in transaction_table(rows):
        print(line)
    income = sum(tx.amount for tx in rows if tx.type == "income")
    expense = sum(tx.amount for tx in rows if tx.type == "expense")
    print(f"합계: 수입 {money(income)} / 지출 {money(expense)}")
    return 0
