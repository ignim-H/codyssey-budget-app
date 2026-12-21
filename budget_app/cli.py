"""CLI 진입점: 명령줄을 해석하고, 공통 데코레이터를 거쳐 명령 함수를 실행한다."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from budget_app import __version__
from budget_app.commands import Parser, discover
from budget_app.decorators import handle_errors, log_execution
from budget_app.errors import ExitCode

PROG = "python -m budget_app"
DEFAULT_DATA_DIR = Path("data")

ORDER = ["add", "list", "search", "summary", "budget", "category", "update", "delete", "import", "export", "backup", "recurring"]

EPILOG = """
예시:
  python -m budget_app add                                   거래 추가 (대화형)
  python -m budget_app list --limit 10                       최신순 10건
  python -m budget_app search --from 2024-01-01 --to 2024-01-31 --category food
  python -m budget_app summary --month 2024-01 --top 3       월별 요약 + 예산 사용률
  python -m budget_app budget set --month 2024-01 --amount 500000
  python -m budget_app <명령> --help                         명령별 자세한 사용법

옵션은 --limit 과 -limit 두 표기를 모두 받습니다.
종료 코드: 0 성공 / 1 입력·규칙 오류 / 2 사용법 오류 / 3 없는 데이터 / 4 저장 파일 오류 / 130 중단
"""


def build_parser() -> argparse.ArgumentParser:
    parser = Parser(prog=PROG, description=f"나만의 용돈 기입장 v{__version__} - 파일(JSONL)에 저장하는 콘솔 가계부",
                    epilog=EPILOG.strip("\n"))
    parser.add_argument("-V", "--version", "-version", action="version", version=f"budget_app {__version__}",
                        help="버전을 보여 줍니다")
    sub = parser.add_subparsers(dest="command", metavar="<명령>", parser_class=Parser)
    modules = discover()
    modules.sort(key=lambda m: ORDER.index(m.NAME) if m.NAME in ORDER else len(ORDER))
    for module in modules:
        module.register(sub)
    return parser


def resolve_data_dir(option: str | None) -> Path:
    """저장 폴더 우선순위: --data-dir 옵션 > 환경변수 BUDGET_DATA_DIR > ./data"""
    return Path(option or os.environ.get("BUDGET_DATA_DIR") or DEFAULT_DATA_DIR)


@handle_errors
@log_execution
def dispatch(args: argparse.Namespace) -> int:
    code: int = args.func(args)
    return code


def _setup_console() -> None:
    """출력 인코딩 문제로 프로그램이 죽지 않게 한다.

    - Git Bash(mintty)는 UTF-8 터미널이라, 파이썬이 cp949 로 쓰면 한글이 깨진다 → UTF-8 로 맞춘다
    - 그 밖의 환경에서도 표현할 수 없는 글자는 ? 로 바꿔 출력한다(UnicodeEncodeError 방지)
    """
    utf8 = bool(os.environ.get("MSYSTEM")) and sys.platform == "win32"
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace") if utf8 else reconfigure(errors="replace")
    if utf8 and hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")


def main(argv: Sequence[str] | None = None) -> int:
    _setup_console()
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:          # --help(0) 또는 사용법 오류(2)
        return e.code if isinstance(e.code, int) else int(ExitCode.USAGE)
    if not getattr(args, "func", None):
        parser.print_help()
        return int(ExitCode.OK) if args.command is None else int(ExitCode.USAGE)
    args.data_dir = resolve_data_dir(getattr(args, "data_dir", None))
    return dispatch(args)
