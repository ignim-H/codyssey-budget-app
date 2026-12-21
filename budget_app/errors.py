"""프로그램 전체에서 쓰는 예외와 종료 코드.

모든 '예상 가능한 실패'는 AppError 로 올려 보내고, 맨 바깥(handle_errors 데코레이터)에서
스택트레이스 대신 "[오류] 원인 / [힌트] 해결 방법" 형태로 바꿔 출력한다.
"""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    """프로세스 종료 코드. 0 은 성공, 나머지는 모두 실패."""

    OK = 0
    ERROR = 1          # 입력값 오류, 규칙 위반 등 일반 오류
    USAGE = 2          # 명령/옵션 사용법 오류 (argparse 와 같은 값)
    NOT_FOUND = 3      # 없는 id·카테고리·파일
    DATA = 4           # 저장 파일이 깨졌거나 읽기/쓰기 실패
    INTERRUPTED = 130  # Ctrl+C


class AppError(Exception):
    """사용자에게 보여 줄 메시지(원인)와 힌트를 함께 가진 예외."""

    exit_code: ExitCode = ExitCode.ERROR

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


class ValidationError(AppError):
    """입력값이 규칙에 맞지 않음 (날짜 형식, 음수 금액, 허용되지 않은 타입 등)."""


class UsageError(AppError):
    """옵션 조합이 잘못됨 (예: export 에 기간 조건이 없음)."""

    exit_code = ExitCode.USAGE


class NotFoundError(AppError):
    """없는 데이터 (없는 거래 id, 등록되지 않은 카테고리, 없는 파일)."""

    exit_code = ExitCode.NOT_FOUND


class ConflictError(AppError):
    """현재 데이터 상태 때문에 할 수 없는 작업 (중복 카테고리, 사용 중인 카테고리 삭제 등)."""


class StorageError(AppError):
    """저장 파일을 읽거나 쓸 수 없음 (깨진 줄, 권한 문제 등)."""

    exit_code = ExitCode.DATA


class InputAborted(AppError):
    """대화형 입력이 끝났거나(EOF) 재입력 횟수를 넘김."""
