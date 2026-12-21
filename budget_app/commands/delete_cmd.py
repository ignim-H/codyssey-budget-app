"""delete: 거래 삭제."""

from __future__ import annotations

import argparse

from budget_app.commands import SubParsers, new_command, opt
from budget_app.context import AppContext
from budget_app.decorators import validate_options
from budget_app.formatting import transaction_detail
from budget_app.validators import parse_tx_id

NAME = "delete"

EPILOG = """
없는 id 를 주면 '없는 데이터' 로 알려 주고 종료 코드 3 으로 끝납니다 (파일은 바뀌지 않음).
삭제도 수정과 같이 임시 파일 + 원자적 교체로 저장합니다. 지우기 전에 backup 을 해 두면 되돌릴 수 있습니다.

예시:
  python -m budget_app delete --id TX-000012
"""


def register(sub: SubParsers) -> None:
    parser = new_command(sub, NAME, "거래 삭제 (--id)", epilog=EPILOG)
    opt(parser, "id", dest="tx_id", required=True, metavar="ID", help="삭제할 거래 id (예: TX-000012)")
    parser.set_defaults(func=run)


@validate_options(tx_id=parse_tx_id)
def run(args: argparse.Namespace) -> int:
    tx_id = args.tx_id
    ctx = AppContext.open(args.data_dir)
    removed = ctx.service.delete_transaction(tx_id)
    print(f"[삭제 완료] id={tx_id}")
    print(f"  {transaction_detail(removed)}")
    return 0
