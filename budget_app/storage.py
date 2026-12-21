"""파일 저장소 계층 (JSONL).

JSONL = 한 줄에 JSON 객체 하나. 장점
  - 추가(add)는 파일 끝에 한 줄만 붙이면 된다 (전체를 다시 쓰지 않음)
  - 읽을 때 한 줄씩 꺼내 쓸 수 있어 제너레이터 스트리밍과 잘 맞는다
  - 중간 한 줄이 깨져도 몇 번째 줄인지 정확히 알려 줄 수 있다

수정/삭제는 '임시 파일에 전부 다시 쓴 뒤 os.replace 로 한 번에 교체' 한다(원자적 교체).
쓰는 도중 프로그램이 죽어도 원래 파일은 그대로 남아 데이터가 반쯤 지워지는 일이 없다.
"""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any, Generic, TypeVar

from budget_app.decorators import retry
from budget_app.errors import NotFoundError, StorageError
from budget_app.models import Budget, Category, Transaction, format_tx_id, parse_tx_number

T = TypeVar("T")

DEFAULT_CATEGORIES: tuple[str, ...] = ("food", "transport", "rent", "shopping", "culture", "salary", "allowance", "etc")

FILE_NAMES = {
    "transactions": "transactions.jsonl",
    "categories": "categories.jsonl",
    "budgets": "budgets.jsonl",
    "meta": "meta.json",
}


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


@retry(times=5, delay=0.2, exceptions=(PermissionError,))
def replace_file(src: str, dst: Path) -> None:
    # Windows 에서는 백신·탐색기 미리보기가 파일을 잠깐 잡고 있으면 PermissionError(WinError 5)가 난다 → 재시도
    os.replace(src, dst)


def atomic_write_lines(path: Path, lines: Iterable[str], before_replace: Callable[[], None] | None = None) -> int:
    """lines 를 같은 폴더의 임시 파일에 다 쓴 뒤 path 와 한 번에 바꿔치기한다. 쓴 줄 수를 반환.

    before_replace: 다 쓴 뒤 교체 직전에 부르는 확인 함수. 여기서 예외를 던지면 원본은 그대로 두고 임시 파일만 지운다.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    count = 0
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            for line in lines:
                f.write(line + "\n")
                count += 1
            f.flush()
            os.fsync(f.fileno())   # 디스크에 실제로 기록된 뒤에 교체
        if before_replace is not None:
            before_replace()
        replace_file(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return count


class JsonlFile(Generic[T]):
    """JSONL 파일 하나를 T 타입 객체의 흐름으로 다루는 클래스."""

    def __init__(self, path: Path, decode: Callable[[dict[str, Any]], T], encode: Callable[[T], dict[str, Any]]) -> None:
        self.path = path
        self._decode = decode
        self._encode = encode

    def exists(self) -> bool:
        return self.path.exists()

    def touch(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)

    def stream(self) -> Iterator[T]:
        """파일을 한 줄씩 읽어 객체를 하나씩 내보내는 제너레이터.

        파일 전체를 메모리에 올리지 않으므로, 줄이 100만 개여도 메모리에는 '지금 보는 한 줄' 만 있다.
        호출한 쪽이 필요한 만큼만 꺼내 쓰고 멈추면 나머지 줄은 읽지도 않는다.
        """
        if not self.path.exists():
            return
        try:
            with self.path.open("r", encoding="utf-8-sig") as f:
                for line_no, line in enumerate(f, start=1):
                    if not line.strip():
                        continue
                    try:
                        yield self._decode(json.loads(line))
                    except (ValueError, KeyError, TypeError) as e:
                        raise StorageError(
                            f"{self.path.name} {line_no}번째 줄을 읽을 수 없습니다 ({e}).",
                            f"파일을 직접 고쳤다면 그 줄을 되돌리거나, backup 폴더의 백업으로 복구하세요: {self.path}",
                        ) from None
        except OSError as e:
            raise StorageError(f"{self.path} 파일을 읽을 수 없습니다 ({e.strerror}).", "파일이 다른 프로그램에서 열려 있는지 확인하세요.") from None

    def append(self, item: T) -> None:
        """파일 끝에 한 줄 추가 (기존 내용은 건드리지 않음)."""
        self.append_many([item])

    def append_many(self, items: Iterable[T]) -> int:
        lines = [self._dumps(item) for item in items]   # 변환 실패가 있으면 파일을 건드리기 전에 알 수 있게 먼저 만든다
        if not lines:
            return 0
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self.path.open("a", encoding="utf-8", newline="\n") as f:
                f.write("".join(line + "\n" for line in lines))
                f.flush()
                os.fsync(f.fileno())
        except OSError as e:
            raise StorageError(f"{self.path} 에 쓸 수 없습니다 ({e.strerror}).", "폴더 권한과 남은 용량을 확인하세요.") from None
        return len(lines)

    def rewrite(self, items: Iterable[T], before_replace: Callable[[], None] | None = None) -> int:
        """전체를 items 로 다시 쓴다 (임시 파일 + 원자적 교체). items 는 제너레이터여도 된다."""
        try:
            return atomic_write_lines(self.path, (self._dumps(item) for item in items), before_replace)
        except OSError as e:
            raise StorageError(f"{self.path} 를 저장하지 못했습니다 ({e.strerror}).", "파일이 다른 프로그램에서 열려 있다면 닫고 다시 시도하세요.") from None

    def _dumps(self, item: T) -> str:
        return json.dumps(self._encode(item), ensure_ascii=False, separators=(",", ":"))


class MetaStore:
    """id 번호표(마지막으로 발급한 번호)를 저장한다. 삭제된 id 가 다시 쓰이지 않게 하기 위함."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def read(self) -> dict[str, int]:
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8") or "{}")
        except ValueError:
            raise StorageError(f"{self.path.name} 이(가) 깨졌습니다.", "파일을 지우면 다음 실행 때 거래 기록을 보고 다시 만듭니다.") from None
        return {k: int(v) for k, v in data.items()}

    def write(self, data: dict[str, int]) -> None:
        atomic_write_lines(self.path, [json.dumps(data, ensure_ascii=False, sort_keys=True)])


class TransactionRepository:
    """거래 저장소: transactions.jsonl 읽기/추가/수정/삭제."""

    def __init__(self, data_dir: Path) -> None:
        self.file: JsonlFile[Transaction] = JsonlFile(data_dir / FILE_NAMES["transactions"], Transaction.from_dict, Transaction.to_dict)
        self.meta = MetaStore(data_dir / FILE_NAMES["meta"])

    def stream(self) -> Iterator[Transaction]:
        """저장된 순서대로 한 건씩 (제너레이터)."""
        yield from self.file.stream()

    def next_ids(self, count: int = 1) -> list[str]:
        """새 id 를 count 개 발급한다. 번호표는 meta.json 에 저장되어 삭제 후에도 재사용되지 않는다."""
        meta = self.meta.read()
        last = meta.get("last_tx", -1)
        if last < 0:   # 번호표가 없으면(처음 실행/파일 삭제) 기록을 한 번 훑어 가장 큰 번호를 찾는다
            last = max((parse_tx_number(tx.id) or 0 for tx in self.stream()), default=0)
        ids = [format_tx_id(last + i) for i in range(1, count + 1)]
        meta["last_tx"] = last + count
        self.meta.write(meta)
        return ids

    def add(self, tx: Transaction) -> None:
        self.file.append(tx)

    def add_many(self, txs: Iterable[Transaction]) -> int:
        return self.file.append_many(txs)

    def get(self, tx_id: str) -> Transaction:
        for tx in self.stream():
            if tx.id == tx_id:
                return tx
        raise NotFoundError(f"없는 데이터입니다: id={tx_id}", "list 또는 search 로 id 를 확인하세요.")

    def update(self, updated: Transaction) -> None:
        found = False

        def rows() -> Iterator[Transaction]:
            nonlocal found
            for tx in self.stream():
                if tx.id == updated.id:
                    found = True
                    yield updated
                else:
                    yield tx

        self._rewrite_checked(rows(), lambda: found, updated.id)

    def delete(self, tx_id: str) -> Transaction:
        removed: list[Transaction] = []

        def rows() -> Iterator[Transaction]:
            for tx in self.stream():
                if tx.id == tx_id:
                    removed.append(tx)
                else:
                    yield tx

        self._rewrite_checked(rows(), lambda: bool(removed), tx_id)
        return removed[0]

    def replace_category(self, old: str, new: str) -> int:
        """old 카테고리를 쓰는 거래를 모두 new 로 바꾼다. 바꾼 건수를 반환."""
        changed = 0

        def rows() -> Iterator[Transaction]:
            nonlocal changed
            for tx in self.stream():
                if tx.category == old:
                    changed += 1
                    yield tx.with_changes(category=new)
                else:
                    yield tx

        self.file.rewrite(rows())
        return changed

    def _rewrite_checked(self, rows: Iterator[Transaction], found: Callable[[], bool], tx_id: str) -> None:
        """임시 파일에 다 쓴 '뒤' 대상이 있었는지 확인한다. 없었으면 원본을 바꾸지 않고 '없는 데이터' 오류."""

        def check() -> None:
            if not found():
                raise NotFoundError(f"없는 데이터입니다: id={tx_id}", "list 또는 search 로 id 를 확인하세요.")

        self.file.rewrite(rows, before_replace=check)


class CategoryStore:
    def __init__(self, data_dir: Path) -> None:
        self.file: JsonlFile[Category] = JsonlFile(data_dir / FILE_NAMES["categories"], Category.from_dict, Category.to_dict)

    def names(self) -> list[str]:
        return [c.name for c in self.file.stream()]

    def exists(self, name: str) -> bool:
        return any(c.name == name for c in self.file.stream())

    def add(self, name: str) -> None:
        self.file.append(Category(name=name, created_at=now_iso()))

    def remove(self, name: str) -> None:
        self.file.rewrite(c for c in self.file.stream() if c.name != name)

    def seed_defaults(self) -> list[str]:
        self.file.rewrite(Category(name=n, created_at=now_iso()) for n in DEFAULT_CATEGORIES)
        return list(DEFAULT_CATEGORIES)


class BudgetStore:
    def __init__(self, data_dir: Path) -> None:
        self.file: JsonlFile[Budget] = JsonlFile(data_dir / FILE_NAMES["budgets"], Budget.from_dict, Budget.to_dict)

    def all(self) -> list[Budget]:
        return sorted(self.file.stream(), key=lambda b: b.month)

    def get(self, month: str) -> Budget | None:
        return next((b for b in self.file.stream() if b.month == month), None)

    def set(self, month: str, amount: int) -> Budget | None:
        """월 예산 저장(있으면 교체). 이전 예산을 반환."""
        budgets = {b.month: b for b in self.file.stream()}   # 예산은 월마다 1줄이라 양이 작다
        previous = budgets.get(month)
        budgets[month] = Budget(month=month, amount=amount, updated_at=now_iso())
        self.file.rewrite(sorted(budgets.values(), key=lambda b: b.month))
        return previous

    def remove(self, month: str) -> Budget:
        budgets = {b.month: b for b in self.file.stream()}
        if month not in budgets:
            raise NotFoundError(f"{month} 예산이 없습니다.", "budget show 로 설정된 예산을 확인하세요.")
        removed = budgets.pop(month)
        self.file.rewrite(sorted(budgets.values(), key=lambda b: b.month))
        return removed


def initialize(data_dir: Path) -> list[str]:
    """저장 폴더/파일이 없으면 만든다. 사용자에게 보여 줄 안내 문구 목록을 반환."""
    notes: list[str] = []
    if not data_dir.exists():
        try:
            data_dir.mkdir(parents=True)
        except OSError as e:
            raise StorageError(f"저장 폴더를 만들 수 없습니다: {data_dir} ({e.strerror})", "--data-dir 로 쓸 수 있는 다른 폴더를 지정하세요.") from None
        notes.append(f"[초기화] 저장 폴더를 만들었습니다: {data_dir}")
    categories = CategoryStore(data_dir)
    if not categories.names():
        # 카테고리가 비어 있을 때의 정책: (안 A) 기본 카테고리 자동 생성
        names = categories.seed_defaults()
        notes.append(f"[초기화] 기본 카테고리 {len(names)}개를 등록했습니다: {', '.join(names)}")
    for key in ("transactions", "budgets"):
        path = data_dir / FILE_NAMES[key]
        if not path.exists():
            path.touch()
    return notes
