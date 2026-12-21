"""공통 관심사(예외 처리 · 실행 로그 · 시간 측정 · 재시도)를 데코레이터로 분리한다.

명령 함수에는 '기능' 코드만 남기고, 모든 명령에 똑같이 필요한 일은 여기서 감싸서 처리한다.

    @handle_errors      ← 바깥: 예외 → "[오류] 원인 / [힌트] 해결" + 종료 코드
    @log_execution      ← 가운데: 명령·옵션·결과·걸린 시간을 data/app.log 에 한 줄 기록
    def dispatch(args)  ← 안쪽: 명령 함수 호출

    @validate_options(month=parse_month, amount=parse_amount)   ← 명령 함수마다: 옵션 문자열을 검사·변환
    def run_set(args): ...                                       ← 이미 검사된 값만 받는다

이 파일은 다른 budget_app 모듈을 import 하지 않는다(errors 제외). 그래서 어느 계층에서든 가져다 쓸 수 있다.
"""

from __future__ import annotations

import functools
import os
import sys
import time
import traceback
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any, ParamSpec, Protocol, TypeVar

from budget_app.errors import AppError, ExitCode

P = ParamSpec("P")
R = TypeVar("R")

LOG_FILE_NAME = "app.log"


class CommandArgs(Protocol):
    """명령 함수가 받는 인자(argparse.Namespace)에서 데코레이터가 쓰는 부분."""

    command: str | None
    data_dir: Path


Command = Callable[[Any], int]


def _write_log(data_dir: Path | None, line: str) -> None:
    """로그는 '있으면 좋은 것' 이라 실패해도 프로그램을 멈추지 않는다."""
    if data_dir is None or not Path(data_dir).is_dir():
        return
    try:
        with (Path(data_dir) / LOG_FILE_NAME).open("a", encoding="utf-8") as f:
            f.write(line.rstrip("\n") + "\n")
    except OSError:
        pass


def _describe(args: Any) -> str:
    """로그용: 명령과 사용자가 준 옵션만 'key=value' 로 나열."""
    skip = {"func", "data_dir", "command"}
    parts = [str(getattr(args, "command", "?"))]
    for key, value in sorted(vars(args).items()):
        if key in skip or key.startswith("_") or value in (None, False, [], ""):
            continue
        parts.append(f"{key}={value}")
    return " ".join(parts)


def handle_errors(func: Command) -> Command:
    """예외를 사용자용 메시지로 바꾸고 종료 코드를 돌려준다. 스택트레이스는 화면에 내보내지 않는다."""

    @functools.wraps(func)
    def wrapper(args: Any) -> int:
        try:
            return func(args)
        except AppError as e:
            print(f"[오류] {e.message}", file=sys.stderr)
            if e.hint:
                print(f"[힌트] {e.hint}", file=sys.stderr)
            return int(e.exit_code)
        except KeyboardInterrupt:
            print("\n[중단] 사용자가 실행을 중단했습니다. 저장 중이던 내용은 원래 상태로 유지됩니다.", file=sys.stderr)
            return int(ExitCode.INTERRUPTED)
        except Exception as e:   # 예상하지 못한 버그도 사용자에게는 원인 + 힌트로만 보여 준다
            print(f"[오류] 예상하지 못한 문제가 발생했습니다: {type(e).__name__}: {e}", file=sys.stderr)
            print(f"[힌트] 자세한 기록은 {Path(getattr(args, 'data_dir', 'data')) / LOG_FILE_NAME} 에 남겼습니다. "
                  "같은 명령을 다시 실행해 보고, 계속되면 이 파일을 함께 알려 주세요.", file=sys.stderr)
            return int(ExitCode.ERROR)

    return wrapper


def log_execution(func: Command) -> Command:
    """명령 실행 기록: 시각 | 결과(OK/FAIL) | 종료 코드 | 걸린 시간 | 명령과 옵션."""

    @functools.wraps(func)
    def wrapper(args: Any) -> int:
        start = time.perf_counter()
        data_dir = getattr(args, "data_dir", None)
        stamp = datetime.now().isoformat(timespec="seconds")
        try:
            code = func(args)
        except AppError as e:
            _write_log(data_dir, f"{stamp} | FAIL | {int(e.exit_code)} | {time.perf_counter() - start:.3f}s | {_describe(args)} | {e.message}")
            raise
        except BaseException as e:
            detail = "".join(traceback.format_exception(type(e), e, e.__traceback__)).strip().replace("\n", "\n    ")
            _write_log(data_dir, f"{stamp} | FAIL | - | {time.perf_counter() - start:.3f}s | {_describe(args)}\n    {detail}")
            raise
        _write_log(data_dir, f"{stamp} | {'OK  ' if code == 0 else 'FAIL'} | {code} | {time.perf_counter() - start:.3f}s | {_describe(args)}")
        return code

    return wrapper


Rule = Callable[[Any], Any]


def validate_options(**rules: Rule) -> Callable[[Command], Command]:
    """명령 옵션 검증을 한 곳에서 처리한다.

    rules 는 '옵션 이름(args 의 속성) → 검사 함수'. 명령 함수가 실행되기 '전에'
    값이 있는(None 이 아닌) 옵션만 검사 함수에 넣어 바꿔 끼운다. 틀리면 검사 함수가 던진
    ValidationError(원인 + 힌트)가 그대로 올라가 handle_errors 가 출력한다.

        @validate_options(month=parse_month, top=positive("--top"))
        def run(args):            # args.month 는 이미 '검사된 문자열', args.top 은 int
            ...

    효과
      - 검증 규칙은 validators.py 에, '언제 검증하나' 는 이 데코레이터에만 있다
      - 저장 파일을 열기 전에 검증이 끝나므로, 잘못된 입력으로 파일이 바뀌는 일이 없다
      - 명령 함수 본문에는 parse_xxx 호출이 섞이지 않는다
    """

    def decorator(func: Command) -> Command:
        @functools.wraps(func)
        def wrapper(args: Any) -> int:
            for name, check in rules.items():
                value = getattr(args, name, None)
                if value is not None:
                    setattr(args, name, check(value))
            return func(args)

        wrapper.validation_rules = dict(rules)  # type: ignore[attr-defined]  # 테스트·도움말에서 규칙 목록 확인용
        return wrapper

    return decorator


def timed(label: str) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """걸린 시간을 잰다. 환경변수 BUDGET_TIMING=1 일 때만 화면(stderr)에 보여 준다.

        @timed("월별 요약")
        def summarize(...): ...
    """

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                if os.environ.get("BUDGET_TIMING") == "1":
                    print(f"[시간] {label}: {(time.perf_counter() - start) * 1000:.1f}ms", file=sys.stderr)

        return wrapper

    return decorator


def retry(times: int = 3, delay: float = 0.1, exceptions: tuple[type[BaseException], ...] = (OSError,)) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """일시적인 실패(예: Windows 에서 파일이 잠깐 잠김)를 times 번까지 다시 시도한다."""

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            for attempt in range(1, times + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions:
                    if attempt == times:
                        raise
                    time.sleep(delay * attempt)
            raise AssertionError("unreachable")

        return wrapper

    return decorator
