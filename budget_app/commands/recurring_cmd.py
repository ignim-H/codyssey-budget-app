"""recurring: 반복 내역 등록/목록/삭제/적용 (보너스)."""

from __future__ import annotations

import argparse
from datetime import date

from budget_app.commands import SubParsers, new_command, new_group, opt
from budget_app.commands.add import ask_category
from budget_app.context import AppContext
from budget_app.decorators import validate_options
from budget_app.formatting import table, transaction_detail
from budget_app.models import TYPE_LABELS
from budget_app.prompts import ask
from budget_app.recurring import RecurringStore, parse_day
from budget_app.validators import parse_amount, parse_memo, parse_month, parse_tags, parse_type

NAME = "recurring"

EPILOG = """
월급·월세처럼 매달 반복되는 거래를 규칙으로 등록해 두고, apply 로 원하는 달에 한 번에 만듭니다.
같은 달에 apply 를 여러 번 해도 이미 만든 규칙은 건너뜁니다(중복 생성 안 함).

예시:
  python -m budget_app recurring add                       대화형으로 규칙 등록
  python -m budget_app recurring list
  python -m budget_app recurring apply --month 2024-02     2024-02 거래 자동 생성
  python -m budget_app recurring apply --month 2024-02 --dry-run
  python -m budget_app recurring remove --id RC-0001
"""


def register(sub: SubParsers) -> None:
    inner = new_group(sub, NAME, "반복 내역 (add / list / remove / apply)", epilog=EPILOG)
    new_command(inner, "add", "반복 규칙 등록 (대화형)").set_defaults(func=run_add)
    new_command(inner, "list", "반복 규칙 목록").set_defaults(func=run_list)
    p = new_command(inner, "remove", "반복 규칙 삭제")
    opt(p, "id", dest="rule_id", required=True, metavar="ID", help="규칙 id (예: RC-0001)")
    p.set_defaults(func=run_remove)
    p = new_command(inner, "apply", "규칙대로 해당 월 거래 생성")
    opt(p, "month", metavar="YYYY-MM", help="생성할 월 (기본: 이번 달)")
    opt(p, "dry-run", dest="dry_run", action="store_true", help="만들지 않고 무엇이 생길지 보기")
    p.set_defaults(func=run_apply)


def run_add(args: argparse.Namespace) -> int:
    ctx = AppContext.open(args.data_dir)
    print("반복 규칙을 등록합니다. (취소: Ctrl+C)")
    day = ask("매월 며칠(1~31): ", parse_day)
    tx_type = ask("타입(income/expense): ", parse_type)
    category = ask_category(ctx.service)
    amount = ask("금액(양수): ", parse_amount)
    memo = ask("메모(선택): ", parse_memo)
    tags = ask("태그(쉼표로 구분, 없으면 엔터): ", parse_tags)
    rule = RecurringStore(ctx.data_dir).add(ctx.service, day=day, type=tx_type, category=category, amount=amount, memo=memo, tags=tags)
    print(f"[저장 완료] id={rule.id} (매월 {rule.day}일 {TYPE_LABELS[rule.type]} {rule.category} {rule.amount:,}원)")
    return 0


def run_list(args: argparse.Namespace) -> int:
    ctx = AppContext.open(args.data_dir)
    rules = list(RecurringStore(ctx.data_dir).stream())
    if not rules:
        print("등록된 반복 규칙이 없습니다. recurring add 로 등록하세요.")
        return 0
    rows = [[r.id, f"매월 {r.day}일", TYPE_LABELS[r.type], r.category, f"{r.amount:,}", r.memo] for r in rules]
    for line in table(["ID", "주기", "구분", "카테고리", "금액(원)", "메모"], rows,
                      ["left", "left", "left", "left", "right", "left"]):
        print(line)
    return 0


def run_remove(args: argparse.Namespace) -> int:
    ctx = AppContext.open(args.data_dir)
    rule = RecurringStore(ctx.data_dir).remove(args.rule_id.strip().upper())
    print(f"[삭제 완료] {rule.id} (이미 만들어진 거래는 그대로 남습니다)")
    return 0


@validate_options(month=parse_month)
def run_apply(args: argparse.Namespace) -> int:
    month = args.month or date.today().strftime("%Y-%m")
    ctx = AppContext.open(args.data_dir)
    report = RecurringStore(ctx.data_dir).apply(ctx.service, month, dry_run=args.dry_run)
    for tx in report.created:
        shown = tx.with_changes(id="(새 id)") if args.dry_run else tx
        print(f"  [{'생성 예정' if args.dry_run else '생성'}] {transaction_detail(shown)}")
    for rule, reason in report.skipped:
        print(f"  [건너뜀] {rule.id} {rule.category} {rule.amount:,}원 - {reason}")
    label = "검사 완료(저장 안 함)" if args.dry_run else "완료"
    print(f"[{label}] {month} 반복 내역 created={len(report.created)}, skipped={len(report.skipped)}")
    return 0
