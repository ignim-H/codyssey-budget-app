"""대화형 입력. 틀리면 이유와 힌트를 보여 주고 다시 묻는다."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from typing import TypeVar

from budget_app.errors import InputAborted, ValidationError

T = TypeVar("T")
MAX_ATTEMPTS = 5


def read_line(prompt: str) -> str:
    """input() 과 같지만, 입력이 끝나면(EOF) 친절한 오류로 바꾼다.

    파이프로 입력을 넣어 실행 기록을 남길 때(BUDGET_ECHO_INPUT=1) 입력값을 화면에도 찍어 준다.
    """
    try:
        value = input(prompt)
    except EOFError:
        print()
        raise InputAborted("입력이 끝나 작업을 취소했습니다. 저장된 내용은 없습니다.", "다시 실행해서 끝까지 입력해 주세요.") from None
    if os.environ.get("BUDGET_ECHO_INPUT") == "1" and not sys.stdin.isatty():
        print(value)
    return value


def ask(prompt: str, parse: Callable[[str], T], *, default: str | None = None) -> T:
    """값을 받아 parse 로 검사한다. 틀리면 [오류]/[힌트] 를 보여 주고 MAX_ATTEMPTS 번까지 다시 묻는다.

    default: 아무것도 입력하지 않고 엔터를 쳤을 때 쓸 값 (None 이면 빈 값도 parse 에 그대로 넘김)
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        raw = read_line(prompt)
        if not raw.strip() and default is not None:
            raw = default
        try:
            return parse(raw)
        except ValidationError as e:
            print(f"[오류] {e.message}")
            if e.hint:
                print(f"[힌트] {e.hint}")
            if attempt < MAX_ATTEMPTS:
                print(f"       다시 입력해 주세요. ({attempt}/{MAX_ATTEMPTS})")
    raise InputAborted(f"{MAX_ATTEMPTS}번 연속으로 올바르지 않은 값이 입력되어 취소했습니다.", "저장된 내용은 없습니다. 형식을 확인하고 다시 실행하세요.")


def confirm(prompt: str) -> bool:
    """y/yes/예/ㅇ → True, 그 외 → False"""
    return read_line(f"{prompt} (y/N): ").strip().lower() in {"y", "yes", "예", "ㅇ"}
