"""list: 최신순 거래 목록."""

from __future__ import annotations

import argparse

from budget_app.commands import SubParsers, new_command, opt
from budget_app.context import AppContext
from budget_app.decorators import validate_options
from budget_app.formatting import transaction_table
from budget_app.validators import positive

NAME = "list"
DEFAULT_LIMIT = 20

EPILOG = f"""
저장 파일을 한 번에 읽지 않고 한 줄씩 흘려보내며(제너레이터) 최신 N건만 남깁니다.

예시:
  python -m budget_app list               최신순 {DEFAULT_LIMIT}건
  python -m budget_app list --limit 5     최신순 5건
"""


def register(sub: SubParsers) -> None:
    parser = new_command(sub, NAME, "거래 목록 (최신순)", epilog=EPILOG)
    opt(parser, "limit", metavar="N", default=str(DEFAULT_LIMIT), help=f"보여 줄 건수 (기본 {DEFAULT_LIMIT})")
    parser.set_defaults(func=run)


@validate_options(limit=positive("--limit"))
def run(args: argparse.Namespace) -> int:
    ctx = AppContext.open(args.data_dir)
    rows, total = ctx.service.list_recent(args.limit)
    if not rows:
        print("기록된 거래가 없습니다. add 로 첫 거래를 추가해 보세요.")
        return 0
    print(f"최신순 {len(rows)}건 (전체 {total}건)")
    for line in transaction_table(rows):
        print(line)
    return 0
