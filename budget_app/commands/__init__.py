"""명령어 모음. 이 폴더의 모듈마다 register(subparsers, common) 함수가 있고, cli 가 자동으로 찾아 등록한다.

새 명령을 추가할 때 cli.py 를 고칠 필요 없이 이 폴더에 파일 하나만 더하면 된다.
"""

from __future__ import annotations

import argparse
import importlib
import pkgutil
import re
import sys
from types import ModuleType
from typing import Any

SubParsers = Any   # argparse._SubParsersAction (비공개 타입이라 Any 로 둔다)

_ARGPARSE_KO = [
    (r"the following arguments are required: (.+)", r"필수 옵션이 빠졌습니다: \1"),
    (r"argument (\S+): expected one argument", r"\1 뒤에 값이 필요합니다"),
    (r"unrecognized arguments: (.+)", r"알 수 없는 옵션/값입니다: \1"),
    (r"argument (\S+): invalid choice: (\S+) \(choose from (.+)\)", r"\1 에 쓸 수 없는 값입니다: \2 (가능한 값: \3)"),
    (r"argument (\S+): not allowed with argument (\S+)", r"\1 와(과) \2 는 함께 쓸 수 없습니다"),
    (r"one of the arguments (.+) is required", r"다음 중 하나는 꼭 필요합니다: \1"),
]


def _ko(message: str) -> str:
    for pattern, repl in _ARGPARSE_KO:
        new = re.sub(pattern, repl, message)
        if new != message:
            return new
    return message


class HelpFormatter(argparse.RawDescriptionHelpFormatter):
    def __init__(self, prog: str) -> None:
        super().__init__(prog, max_help_position=34, width=100)

    def add_usage(self, usage: Any, actions: Any, groups: Any, prefix: str | None = None) -> None:
        super().add_usage(usage, actions, groups, "사용법: " if prefix is None else prefix)


class Parser(argparse.ArgumentParser):
    """한국어 도움말 + -help/--help/-h 지원 + 사용법 오류도 '[오류]/[힌트]' 형식으로."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("formatter_class", HelpFormatter)
        kwargs.setdefault("allow_abbrev", False)   # -lim 처럼 줄여 쓴 옵션을 추측하지 않는다
        kwargs["add_help"] = False
        super().__init__(*args, **kwargs)
        self._positionals.title = "명령"
        self._optionals.title = "옵션"
        self.add_argument("-h", "-help", "--help", action="help", help="사용 방법을 보여 주고 끝냅니다")

    def error(self, message: str) -> Any:
        self.print_usage(sys.stderr)
        print(f"[오류] 명령/옵션 사용법이 올바르지 않습니다: {_ko(message)}", file=sys.stderr)
        print(f"[힌트] '{self.prog} --help' 로 사용 방법과 예시를 확인하세요.", file=sys.stderr)
        raise SystemExit(2)


def option_strings(*names: str) -> list[str]:
    """'limit' → ['--limit', '-limit'],  'q' → ['-q', '--q']

    리눅스 표준 표기(--limit)와 과제 문서 표기(-limit)를 모두 같은 옵션으로 받는다.
    """
    out: list[str] = []
    for name in names:
        out += [f"-{name}", f"--{name}"] if len(name) == 1 else [f"--{name}", f"-{name}"]
    return out


def opt(parser: argparse.ArgumentParser, *names: str, **kwargs: Any) -> argparse.Action:
    return parser.add_argument(*option_strings(*names), **kwargs)


def add_common(parser: argparse.ArgumentParser) -> None:
    """모든 명령에 공통으로 붙는 옵션."""
    opt(parser, "data-dir", dest="data_dir", metavar="DIR",
        help="저장 폴더 (기본: ./data, 환경변수 BUDGET_DATA_DIR 로도 지정 가능)")


def new_command(sub: SubParsers, name: str, help_text: str, *, epilog: str = "", description: str = "",
                common: bool = True) -> argparse.ArgumentParser:
    """명령 하나를 만든다. common=False 는 하위 명령을 가진 묶음 명령(category, budget 등)용."""
    parser: argparse.ArgumentParser = sub.add_parser(name, help=help_text, description=description or help_text,
                                                     epilog=epilog.strip("\n") or None)
    if common:
        add_common(parser)
    return parser


def new_group(sub: SubParsers, name: str, help_text: str, *, epilog: str = "") -> SubParsers:
    """하위 명령 묶음(예: category add/list/remove). 하위 명령 없이 부르면 사용법 오류."""
    group = new_command(sub, name, help_text, epilog=epilog, common=False)
    inner = group.add_subparsers(dest="action", metavar="<하위 명령>", parser_class=Parser)
    inner.required = True
    return inner


def discover() -> list[ModuleType]:
    """commands 폴더의 모듈을 이름순으로 불러온다 (_로 시작하는 파일은 제외)."""
    modules = []
    for info in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        if not info.name.startswith("_"):
            modules.append(importlib.import_module(f"{__name__}.{info.name}"))
    return modules
