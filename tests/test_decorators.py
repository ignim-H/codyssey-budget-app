import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from budget_app.decorators import handle_errors, log_execution, retry, timed, validate_options
from budget_app.errors import ExitCode, NotFoundError, ValidationError


class HandleErrorsTest(unittest.TestCase):
    def run_wrapped(self, func):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = handle_errors(func)(SimpleNamespace(data_dir=Path("data")))
        return code, err.getvalue()

    def test_app_error_becomes_message_hint_and_exit_code(self):
        def boom(args):
            raise NotFoundError("없는 데이터입니다: id=TX-000009", "list 로 확인하세요.")

        code, err = self.run_wrapped(boom)
        self.assertEqual(code, ExitCode.NOT_FOUND)
        self.assertIn("[오류] 없는 데이터입니다", err)
        self.assertIn("[힌트] list 로 확인하세요.", err)
        self.assertNotIn("Traceback", err)

    def test_unexpected_exception_has_no_stacktrace(self):
        def bug(args):
            return 1 / 0

        code, err = self.run_wrapped(bug)
        self.assertEqual(code, 1)
        self.assertIn("ZeroDivisionError", err)
        self.assertIn("[힌트]", err)
        self.assertNotIn("Traceback", err)

    def test_keyboard_interrupt(self):
        def stop(args):
            raise KeyboardInterrupt

        code, err = self.run_wrapped(stop)
        self.assertEqual(code, 130)
        self.assertIn("[중단]", err)


class LogExecutionTest(unittest.TestCase):
    def test_writes_one_line_per_command_with_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = SimpleNamespace(command="list", limit="5", data_dir=Path(tmp))
            self.assertEqual(log_execution(lambda a: 0)(args), 0)
            with self.assertRaises(ValidationError):
                log_execution(lambda a: (_ for _ in ()).throw(ValidationError("나쁜 값")))(args)
            lines = (Path(tmp) / "app.log").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("| OK   | 0 |", lines[0])
        self.assertIn("list limit=5", lines[0])
        self.assertIn("| FAIL | 1 |", lines[1])
        self.assertIn("나쁜 값", lines[1])


class ValidateOptionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.seen = None

        def parse_int(text: str) -> int:
            if not text.isdigit():
                raise ValidationError(f"숫자가 아닙니다: {text}", "예: 10")
            return int(text)

        @validate_options(limit=parse_int, month=str.strip)
        def command(args) -> int:
            self.seen = (args.limit, args.month)
            return 0

        self.command = command

    def test_converts_only_given_options_before_running(self):
        self.assertEqual(self.command(SimpleNamespace(limit="5", month=None)), 0)
        self.assertEqual(self.seen, (5, None))           # 값이 없는(None) 옵션은 건드리지 않음

    def test_invalid_value_stops_before_command_body(self):
        with self.assertRaises(ValidationError) as ctx:
            self.command(SimpleNamespace(limit="many", month=" 2024-01 "))
        self.assertIsNone(self.seen)                     # 명령 본문(파일 열기 등)은 실행되지 않음
        self.assertEqual(ctx.exception.hint, "예: 10")

    def test_rules_are_inspectable(self):
        self.assertEqual(sorted(self.command.validation_rules), ["limit", "month"])


class TimedRetryTest(unittest.TestCase):
    def test_timed_prints_only_when_enabled(self):
        @timed("테스트 작업")
        def work() -> int:
            return 42

        err = io.StringIO()
        with contextlib.redirect_stderr(err), mock.patch.dict(os.environ, {"BUDGET_TIMING": "1"}):
            self.assertEqual(work(), 42)
        self.assertIn("[시간] 테스트 작업:", err.getvalue())
        err = io.StringIO()
        with contextlib.redirect_stderr(err), mock.patch.dict(os.environ, {"BUDGET_TIMING": "0"}):
            work()
        self.assertEqual(err.getvalue(), "")

    def test_retry_until_success(self):
        calls = []

        @retry(times=3, delay=0, exceptions=(PermissionError,))
        def flaky() -> str:
            calls.append(1)
            if len(calls) < 3:
                raise PermissionError("locked")
            return "ok"

        self.assertEqual(flaky(), "ok")
        self.assertEqual(len(calls), 3)

    def test_retry_gives_up(self):
        @retry(times=2, delay=0, exceptions=(PermissionError,))
        def always() -> None:
            raise PermissionError("locked")

        with self.assertRaises(PermissionError):
            always()


if __name__ == "__main__":
    unittest.main()
