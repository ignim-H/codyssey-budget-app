"""category: 카테고리 추가/목록/삭제."""

from __future__ import annotations

import argparse

from budget_app.commands import SubParsers, new_command, new_group, opt
from budget_app.context import AppContext
from budget_app.decorators import validate_options
from budget_app.formatting import table
from budget_app.prompts import ask
from budget_app.validators import parse_category_name

NAME = "category"

EPILOG = """
카테고리 이름은 소문자로 저장합니다 (Food → food). 공백·쉼표 없이 20자 이내.
사용 중인 카테고리를 지우려면 --replace 로 대체 카테고리를 정해야 하고,
그 카테고리의 거래는 모두 대체 카테고리로 옮겨진 뒤 삭제됩니다.

예시:
  python -m budget_app category add                    이름을 대화형으로 입력
  python -m budget_app category add --name cafe
  python -m budget_app category list
  python -m budget_app category remove --name cafe
  python -m budget_app category remove --name cafe --replace food
"""


def register(sub: SubParsers) -> None:
    inner = new_group(sub, NAME, "카테고리 관리 (add / list / remove)", epilog=EPILOG)

    p = new_command(inner, "add", "카테고리 추가")
    opt(p, "name", metavar="NAME", help="카테고리 이름 (없으면 대화형으로 입력)")
    p.set_defaults(func=run_add)

    p = new_command(inner, "list", "카테고리 목록 (사용 중인 거래 수 포함)")
    p.set_defaults(func=run_list)

    p = new_command(inner, "remove", "카테고리 삭제")
    opt(p, "name", required=True, metavar="NAME", help="지울 카테고리")
    opt(p, "replace", metavar="NAME", help="사용 중일 때 거래를 옮길 대체 카테고리")
    p.set_defaults(func=run_remove)


@validate_options(name=parse_category_name)
def run_add(args: argparse.Namespace) -> int:
    ctx = AppContext.open(args.data_dir)
    name = args.name or ask("카테고리명: ", parse_category_name)
    ctx.service.add_category(name)
    print(f"[저장 완료] category={name}")
    return 0


def run_list(args: argparse.Namespace) -> int:
    ctx = AppContext.open(args.data_dir)
    usage = ctx.service.category_usage()
    print(f"카테고리 {len(usage)}개")
    for line in table(["카테고리", "사용 거래 수"], [[name, f"{count}건"] for name, count in usage], ["left", "right"]):
        print(line)
    return 0


@validate_options(name=parse_category_name, replace=parse_category_name)
def run_remove(args: argparse.Namespace) -> int:
    name, replace_with = args.name, args.replace
    ctx = AppContext.open(args.data_dir)
    moved = ctx.service.remove_category(name, replace_with)
    if moved:
        print(f"[이동 완료] '{name}' 거래 {moved}건 → '{replace_with}'")
    print(f"[삭제 완료] category={name}")
    return 0
