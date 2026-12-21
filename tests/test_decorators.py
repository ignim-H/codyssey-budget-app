import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from budget_app.decorators import handle_errors, log_execution, retry, timed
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
