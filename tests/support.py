"""테스트 공용 도우미: 임시 저장 폴더 + CLI 를 같은 프로세스에서 실행해 출력/종료 코드를 받는다."""

from __future__ import annotations

import contextlib
import io
import shutil
import tempfile
import unittest
from collections.abc import Iterable
from pathlib import Path
from unittest import mock

from budget_app.cli import main
from budget_app.context import AppContext

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def run_cli(data_dir: Path, *args: str, inputs: Iterable[str] = ()) -> tuple[int, str, str]:
    """`python -m budget_app <args> --data-dir <data_dir>` 와 같다. inputs 는 대화형 입력으로 차례로 들어간다."""
    answers = list(inputs)
    out, err = io.StringIO(), io.StringIO()

    def fake_input(prompt: str = "") -> str:
        out.write(prompt)
        if not answers:
            raise EOFError
        value = answers.pop(0)
        out.write(value + "\n")
        return value

    with mock.patch("builtins.input", fake_input), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([*args, "--data-dir", str(data_dir)])
    return code, out.getvalue(), err.getvalue()


class TempDataDirTest(unittest.TestCase):
    """테스트마다 새 저장 폴더를 만들고 끝나면 지운다."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="budget_test_"))
        self.data_dir = self.tmp / "data"

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cli(self, *args: str, inputs: Iterable[str] = ()) -> tuple[int, str, str]:
        return run_cli(self.data_dir, *args, inputs=inputs)

    def context(self) -> AppContext:
        with contextlib.redirect_stdout(io.StringIO()):
            return AppContext.open(self.data_dir)
