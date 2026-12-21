"""summary: 월별 요약 (총수입·총지출·잔액·카테고리별 지출 TOP N·예산 사용률)."""

from __future__ import annotations

import argparse
from datetime import date

from budget_app.commands import SubParsers, new_command, opt
from budget_app.context import AppContext
from budget_app.decorators import validate_options
from budget_app.formatting import summary_lines
from budget_app.validators import parse_month, positive

NAME = "summary"

EPILOG = """
예산(budget set)이 있으면 사용률(%)을 보여 주고, 넘으면 [경고], 80% 이상이면 [주의] 를 출력합니다.
거래가 없는 달은 '데이터 없음' 을 출력합니다.

예시:
  python -m budget_app summary                         이번 달
  python -m budget_app summary --month 2024-01 --top 5
"""


def register(sub: SubParsers) -> None:
    parser = new_command(sub, NAME, "월별 요약 + 예산 사용률", epilog=EPILOG)
    opt(parser, "month", metavar="YYYY-MM", help="요약할 월 (기본: 이번 달)")
    opt(parser, "top", metavar="N", default="3", help="카테고리별 지출 상위 N개 (기본 3)")
    parser.set_defaults(func=run)


@validate_options(month=parse_month, top=positive("--top"))
def run(args: argparse.Namespace) -> int:
    month = args.month or date.today().strftime("%Y-%m")
    ctx = AppContext.open(args.data_dir)
    for line in summary_lines(ctx.service.summarize(month, args.top)):
        print(line)
    return 0
