"""CSV 가져오기/내보내기.

고정 스키마 (UTF-8, 헤더 포함)
    date      필수  YYYY-MM-DD
    type      필수  income / expense
    category  필수  등록된 카테고리
    amount    필수  양의 정수
    memo      선택  문자열
    tags      선택  쉼표(,) 구분 문자열
"""

from __future__ import annotations

import csv
import io
import os
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from budget_app.decorators import timed
from budget_app.errors import AppError, ConflictError, NotFoundError, StorageError, ValidationError
from budget_app.models import Transaction
from budget_app.services import LedgerService, TransactionFilter
from budget_app.storage import replace_file
from budget_app.validators import parse_amount, parse_category_name, parse_date, parse_memo, parse_tags, parse_type

CSV_FIELDS: tuple[str, ...] = ("date", "type", "category", "amount", "memo", "tags")
REQUIRED_FIELDS: tuple[str, ...] = ("date", "type", "category", "amount")
SCHEMA_HINT = "헤더(첫 줄)는 date,type,category,amount,memo,tags 여야 합니다 (memo, tags 는 생략 가능). samples/import_sample.csv 를 참고하세요."


@dataclass(slots=True)
class ImportReport:
    imported: list[Transaction] = field(default_factory=list)
    skipped: list[tuple[int, str]] = field(default_factory=list)   # (CSV 줄 번호, 이유)
    dry_run: bool = False
    aborted: bool = False    # --strict 인데 틀린 줄이 있어 아무것도 저장하지 않음


def _read_rows(path: Path) -> Iterator[tuple[int, dict[str, str]]]:
    """(줄 번호, {열: 값}) 을 한 줄씩. 헤더 검사도 여기서."""
    if not path.is_file():
        raise NotFoundError(f"가져올 파일이 없습니다: {path}", "경로를 확인하세요. 예: import --from samples/import_sample.csv")
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as f:   # utf-8-sig: 엑셀이 붙이는 BOM 도 처리
            reader = csv.DictReader(f)
            header = [h.strip().lower() for h in (reader.fieldnames or [])]
            missing = [c for c in REQUIRED_FIELDS if c not in header]
            if missing:
                raise ValidationError(f"CSV 에 필수 열이 없습니다: {', '.join(missing)}", SCHEMA_HINT)
            reader.fieldnames = header
            for row in reader:
                if not any((v or "").strip() for v in row.values() if isinstance(v, str)):
                    continue   # 빈 줄
                yield reader.line_num, {k: (v or "") for k, v in row.items() if isinstance(k, str)}
    except UnicodeDecodeError:
        raise ValidationError(f"{path.name} 이(가) UTF-8 형식이 아닙니다.", "엑셀이라면 '다른 이름으로 저장 → CSV UTF-8(쉼표로 분리)' 로 저장하세요.") from None
    except csv.Error as e:
        raise ValidationError(f"CSV 형식을 읽을 수 없습니다: {e}", SCHEMA_HINT) from None


def _duplicate_key(tx: Transaction) -> tuple[object, ...]:
    return (tx.date, tx.type, tx.category, tx.amount, tx.memo)


@timed("CSV 가져오기")
def import_csv(service: LedgerService, path: Path, *, dry_run: bool = False, skip_duplicates: bool = False,
               strict: bool = False) -> ImportReport:
    """CSV 를 끝까지 검사한 뒤 저장은 마지막에 한 번에 한다.

    - 기본(부분 성공): 올바른 줄만 저장하고, 틀린 줄은 줄 번호와 이유를 모아 돌려준다
    - strict=True(전부 아니면 전부): 틀린 줄이 하나라도 있으면 아무것도 저장하지 않는다
    어느 쪽이든 검사가 끝나기 전에는 파일에 쓰지 않으므로 '반쯤 들어간 상태' 가 생기지 않는다.
    """
    report = ImportReport(dry_run=dry_run)
    categories = set(service.categories.names())
    existing: set[tuple[object, ...]] = set()
    if skip_duplicates:   # 중복 검사는 기존 거래의 '키' 만 모은다 (거래 객체 전체를 들고 있지 않음)
        existing = {_duplicate_key(tx) for tx in service.transactions.stream()}
    drafts: list[tuple[int, Transaction]] = []
    for line_no, row in _read_rows(path):
        try:
            category = parse_category_name(row.get("category", ""))
            if category not in categories:
                raise NotFoundError(f"등록되지 않은 카테고리 '{category}'")
            tx = Transaction(id="TX-000000", type=parse_type(row.get("type", "")), date=parse_date(row.get("date", "")),
                             amount=parse_amount(row.get("amount", "")), category=category,
                             memo=parse_memo(row.get("memo", "")), tags=parse_tags(row.get("tags", "")))
        except AppError as e:
            report.skipped.append((line_no, e.message))
            continue
        if skip_duplicates and _duplicate_key(tx) in existing:
            report.skipped.append((line_no, "이미 있는 거래와 같음 (--skip-duplicates)"))
            continue
        existing.add(_duplicate_key(tx))
        drafts.append((line_no, tx))
    if strict and report.skipped:
        report.aborted = True
        return report
    if drafts and not dry_run:
        ids = service.transactions.next_ids(len(drafts))
        report.imported = [tx.with_changes(id=tx_id) for (_, tx), tx_id in zip(drafts, ids)]
        service.transactions.add_many(report.imported)   # 한 번의 쓰기로 모두 추가
    else:
        report.imported = [tx for _, tx in drafts]
    return report


@timed("CSV 내보내기")
def export_csv(service: LedgerService, path: Path, flt: TransactionFilter, *, overwrite: bool = False, bom: bool = False) -> int:
    """조건에 맞는 거래를 날짜순(오래된 것부터)으로 CSV 에 쓴다. 쓴 건수를 반환."""
    if path.exists() and not overwrite:
        raise ConflictError(f"파일이 이미 있습니다: {path}", "덮어쓰려면 --force 를 붙이거나 다른 파일 이름을 쓰세요.")
    if path.exists() and path.is_dir():
        raise ValidationError(f"폴더 이름입니다: {path}", "파일 이름까지 적어 주세요. 예: --out export.csv")
    rows = sorted(service.iter_matching(flt), key=Transaction.sort_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(CSV_FIELDS)
            for tx in rows:
                writer.writerow([tx.date.isoformat(), tx.type, tx.category, tx.amount, tx.memo, ",".join(tx.tags)])
        replace_file(tmp, path)
    except OSError as e:
        Path(tmp).unlink(missing_ok=True)
        raise StorageError(f"{path} 에 쓸 수 없습니다 ({e.strerror}).", "파일이 엑셀 등에서 열려 있으면 닫고 다시 시도하세요.") from None
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return len(rows)


def schema_text() -> str:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerow(CSV_FIELDS)
    return buf.getvalue().strip()
