"""import / export: CSV 가져오기·내보내기."""

from __future__ import annotations

import argparse
from pathlib import Path

from budget_app.commands import SubParsers, new_command, opt
from budget_app.commands.search_cmd import FILTER_RULES, add_filter_options, build_filter, describe
from budget_app.context import AppContext
from budget_app.csv_io import export_csv, import_csv, schema_text
from budget_app.decorators import validate_options
from budget_app.errors import UsageError, ValidationError

NAME = "import"

SCHEMA = f"""
CSV 형식 (UTF-8, 첫 줄은 헤더):
  {schema_text()}
  date(필수) YYYY-MM-DD / type(필수) income|expense / category(필수) 등록된 카테고리
  amount(필수) 양의 정수 / memo(선택) / tags(선택) 쉼표 구분 - 쉼표가 있으면 "meal,friend" 처럼 따옴표로 감쌈
"""

IMPORT_EPILOG = SCHEMA + """
틀린 줄은 건너뛰고 줄 번호와 이유를 보여 줍니다. 올바른 줄은 한 번에 저장합니다(부분 성공).
--strict 를 주면 틀린 줄이 하나라도 있을 때 아무것도 저장하지 않습니다(전부 아니면 전부).

예시:
  python -m budget_app import --from samples/import_sample.csv
  python -m budget_app import --from bank.csv --dry-run            저장하지 않고 검사만
  python -m budget_app import --from bank.csv --skip-duplicates    이미 있는 거래와 같은 줄은 건너뜀
  python -m budget_app import --from bank.csv --strict             한 줄이라도 틀리면 저장 안 함
"""

EXPORT_EPILOG = SCHEMA + """
기간 조건(--month 또는 --from/--to) 중 하나는 꼭 필요합니다. 날짜순(오래된 것부터)으로 씁니다.

예시:
  python -m budget_app export --out export.csv --month 2024-01
  python -m budget_app export --out q1.csv --from 2024-01-01 --to 2024-03-31 --type expense
  python -m budget_app export --out 2024-01.csv --month 2024-01 --bom    엑셀에서 바로 열 파일
"""


def register(sub: SubParsers) -> None:
    p = new_command(sub, "import", "CSV 가져오기 (거래 일괄 등록)", epilog=IMPORT_EPILOG)
    opt(p, "from", dest="source", required=True, metavar="CSV", help="가져올 CSV 파일")
    opt(p, "dry-run", dest="dry_run", action="store_true", help="저장하지 않고 검사 결과만 보기")
    opt(p, "skip-duplicates", dest="skip_duplicates", action="store_true", help="날짜·타입·카테고리·금액·메모가 같은 거래는 건너뜀")
    opt(p, "strict", action="store_true", help="틀린 줄이 하나라도 있으면 아무것도 저장하지 않음")
    p.set_defaults(func=run_import)

    p = new_command(sub, "export", "CSV 내보내기 (기간 조건 필수)", epilog=EXPORT_EPILOG)
    opt(p, "out", required=True, metavar="CSV", help="저장할 CSV 파일")
    add_filter_options(p)
    opt(p, "force", action="store_true", help="같은 이름의 파일이 있으면 덮어쓰기")
    opt(p, "bom", action="store_true", help="엑셀용 BOM 을 붙여 저장 (UTF-8 with BOM)")
    p.set_defaults(func=run_export)


def run_import(args: argparse.Namespace) -> int:
    ctx = AppContext.open(args.data_dir)
    report = import_csv(ctx.service, Path(args.source), dry_run=args.dry_run, skip_duplicates=args.skip_duplicates,
                        strict=args.strict)
    for line_no, reason in report.skipped:
        print(f"  [{'틀림' if report.aborted else '건너뜀'}] {line_no}번째 줄: {reason}")
    if report.aborted:
        raise ValidationError(f"틀린 줄이 {len(report.skipped)}개 있어 아무것도 저장하지 않았습니다 (--strict).",
                              "위 줄을 고쳐 다시 실행하거나, --strict 없이 실행하면 올바른 줄만 저장합니다.")
    label = "검사 완료(저장 안 함)" if report.dry_run else "완료"
    ids = f" (id {report.imported[0].id} ~ {report.imported[-1].id})" if report.imported and not report.dry_run else ""
    print(f"[{label}] imported={len(report.imported)}, skipped={len(report.skipped)}{ids}")
    return 0


@validate_options(**FILTER_RULES)
def run_export(args: argparse.Namespace) -> int:
    if not (args.month or args.date_from or args.date_to):
        raise UsageError("export 에는 기간 조건이 필요합니다.", "--month YYYY-MM 또는 --from YYYY-MM-DD --to YYYY-MM-DD 를 함께 쓰세요.")
    ctx = AppContext.open(args.data_dir)
    flt = build_filter(args, ctx.service)
    count = export_csv(ctx.service, Path(args.out), flt, overwrite=args.force, bom=args.bom)
    print(f"[완료] {args.out} ({count} records)  조건: {describe(flt)}")
    return 0
