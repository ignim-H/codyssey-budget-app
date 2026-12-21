"""backup: 저장 파일 백업/목록/복원 (보너스)."""

from __future__ import annotations

import argparse

from budget_app.backup import create_backup, list_backups, restore_backup
from budget_app.commands import SubParsers, new_command, opt
from budget_app.context import AppContext
from budget_app.formatting import table

NAME = "backup"

EPILOG = """
백업 위치: <저장 폴더>/backups/backup-YYYYMMDD-HHMMSS/
복원할 때는 지금 상태를 before-restore-… 로 먼저 자동 백업하므로, 복원도 되돌릴 수 있습니다.

예시:
  python -m budget_app backup                                  지금 상태 백업
  python -m budget_app backup --list                           백업 목록
  python -m budget_app backup --restore backup-20241231-235959 그 시점으로 복원
"""


def register(sub: SubParsers) -> None:
    p = new_command(sub, NAME, "백업 만들기 / 목록 / 복원", epilog=EPILOG)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--list", "-list", dest="show_list", action="store_true", help="백업 목록 보기")
    group.add_argument("--restore", "-restore", metavar="NAME", help="이 백업으로 되돌리기")
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    ctx = AppContext.open(args.data_dir)
    if args.show_list:
        backups = list_backups(ctx.data_dir)
        if not backups:
            print("백업이 없습니다. 'backup' 으로 만들 수 있습니다.")
            return 0
        rows = [[b.name, f"{b.files}개", f"{b.size:,} B"] for b in backups]
        for line in table(["백업 이름 (최신순)", "파일", "크기"], rows, ["left", "right", "right"]):
            print(line)
        return 0
    if args.restore:
        restored, safety = restore_backup(ctx.data_dir, args.restore.strip())
        print(f"[복원 완료] {restored.name} 시점으로 되돌렸습니다 (파일 {restored.files}개)")
        print(f"  복원 직전 상태는 {safety.name} 에 백업해 두었습니다.")
        return 0
    info = create_backup(ctx.data_dir)
    print(f"[백업 완료] {info.path} (파일 {info.files}개, {info.size:,} B)")
    return 0
