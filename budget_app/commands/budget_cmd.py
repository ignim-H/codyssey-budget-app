"""budget: 월 예산 설정/조회/삭제."""

from __future__ import annotations

import argparse

from budget_app.commands import SubParsers, new_command, new_group, opt
from budget_app.context import AppContext
from budget_app.decorators import validate_options
from budget_app.formatting import budget_lines, money
from budget_app.validators import parse_amount, parse_month

NAME = "budget"

EPILOG = """
예시:
  python -m budget_app budget set --month 2024-01 --amount 500000
  python -m budget_app budget show                      설정된 예산 전체
  python -m budget_app budget show --month 2024-01
  python -m budget_app budget remove --month 2024-01
"""


def register(sub: SubParsers) -> None:
    inner = new_group(sub, NAME, "월 예산 설정/조회 (summary 에 사용률 표시)", epilog=EPILOG)

    p = new_command(inner, "set", "월 예산 저장 (있으면 바꿈)")
    opt(p, "month", required=True, metavar="YYYY-MM", help="월")
    opt(p, "amount", required=True, metavar="AMOUNT", help="예산 금액 (양의 정수)")
    p.set_defaults(func=run_set)

    p = new_command(inner, "show", "예산 조회")
    opt(p, "month", metavar="YYYY-MM", help="특정 월만 (없으면 전체)")
    p.set_defaults(func=run_show)

    p = new_command(inner, "remove", "예산 삭제")
    opt(p, "month", required=True, metavar="YYYY-MM", help="월")
    p.set_defaults(func=run_remove)


@validate_options(month=parse_month, amount=parse_amount)
def run_set(args: argparse.Namespace) -> int:
    month, amount = args.month, args.amount
    ctx = AppContext.open(args.data_dir)
    previous = ctx.service.set_budget(month, amount)
    changed = f" (이전 {money(previous.amount)}에서 변경)" if previous else ""
    print(f"[저장 완료] {month} 예산 {money(amount)}{changed}")
    return 0


@validate_options(month=parse_month)
def run_show(args: argparse.Namespace) -> int:
    ctx = AppContext.open(args.data_dir)
    if args.month:
        month = args.month
        budget = ctx.service.get_budget(month)
        print(f"{month} 예산: {money(budget.amount)}" if budget else f"{month} 예산이 설정되어 있지 않습니다.")
        return 0
    budgets = ctx.service.list_budgets()
    if not budgets:
        print("설정된 예산이 없습니다. 예: budget set --month 2024-01 --amount 500000")
        return 0
    for line in budget_lines(budgets):
        print(line)
    return 0


@validate_options(month=parse_month)
def run_remove(args: argparse.Namespace) -> int:
    month = args.month
    ctx = AppContext.open(args.data_dir)
    removed = ctx.service.remove_budget(month)
    print(f"[삭제 완료] {month} 예산 {money(removed.amount)}")
    return 0
