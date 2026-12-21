"""add: 거래 추가 (대화형 입력)."""

from __future__ import annotations

import argparse
from datetime import date

from budget_app.commands import SubParsers, new_command
from budget_app.context import AppContext
from budget_app.errors import InputAborted
from budget_app.formatting import transaction_detail
from budget_app.prompts import MAX_ATTEMPTS, ask, confirm
from budget_app.services import LedgerService
from budget_app.validators import parse_amount, parse_category_name, parse_date, parse_memo, parse_tags, parse_type

NAME = "add"

EPILOG = """
입력 순서: 날짜 → 타입 → 카테고리 → 금액 → 메모(선택) → 태그(선택)
  - 날짜를 비워 두고 엔터를 치면 오늘 날짜
  - 타입은 income(수입) / expense(지출)
  - 등록되지 않은 카테고리를 입력하면 새로 등록할지 묻습니다
  - 잘못 입력하면 이유와 예시를 보여 주고 다시 묻습니다 (최대 5번)

예시:
  python -m budget_app add
"""


def register(sub: SubParsers) -> None:
    parser = new_command(sub, NAME, "거래 추가 (대화형 입력)", epilog=EPILOG)
    parser.set_defaults(func=run)


def ask_category(service: LedgerService, prompt: str = "카테고리") -> str:
    """등록된 카테고리만 받는다. 없는 이름이면 새로 등록할지 물어본다."""
    names = service.categories.names()
    for attempt in range(1, MAX_ATTEMPTS + 1):
        name = ask(f"{prompt} [{', '.join(names)}]: ", parse_category_name)
        if name in names:
            return name
        print(f"[오류] 등록되지 않은 카테고리입니다: {name}")
        print("[힌트] 위 목록에서 고르거나, 이 이름을 새 카테고리로 등록할 수 있습니다.")
        if confirm(f"       '{name}' 을(를) 새 카테고리로 등록할까요?"):
            service.add_category(name)
            print(f"[저장 완료] category={name}")
            return name
        if attempt < MAX_ATTEMPTS:
            print(f"       다시 입력해 주세요. ({attempt}/{MAX_ATTEMPTS})")
    raise InputAborted("카테고리를 정하지 못해 취소했습니다.", "category list 로 목록을 확인한 뒤 다시 실행하세요.")


def run(args: argparse.Namespace) -> int:
    ctx = AppContext.open(args.data_dir)
    service = ctx.service
    print("거래를 추가합니다. (취소: Ctrl+C)")
    tx_date = ask("날짜(YYYY-MM-DD, 엔터=오늘): ", parse_date, default=date.today().isoformat())
    tx_type = ask("타입(income/expense): ", parse_type)
    category = ask_category(service)
    amount = ask("금액(양수): ", parse_amount)
    memo = ask("메모(선택): ", parse_memo)
    tags = ask("태그(쉼표로 구분, 없으면 엔터): ", parse_tags)
    tx = service.add_transaction(type=tx_type, date=tx_date, amount=amount, category=category, memo=memo, tags=tags)
    print(f"[저장 완료] id={tx.id}")
    print(f"  {transaction_detail(tx)}")
    return 0


