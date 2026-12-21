"""백업/복원 (보너스). data/backups/backup-YYYYMMDD-HHMMSS/ 폴더에 저장 파일을 통째로 복사한다."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from budget_app.errors import NotFoundError, StorageError

BACKUP_DIR_NAME = "backups"
BACKUP_PATTERNS = ("*.jsonl", "meta.json")


@dataclass(frozen=True, slots=True)
class BackupInfo:
    name: str
    path: Path
    files: int
    size: int


def _data_files(data_dir: Path) -> list[Path]:
    files: list[Path] = []
    for pattern in BACKUP_PATTERNS:
        files += sorted(p for p in data_dir.glob(pattern) if p.is_file())
    return files


def create_backup(data_dir: Path, label: str = "backup") -> BackupInfo:
    files = _data_files(data_dir)
    if not files:
        raise NotFoundError(f"백업할 저장 파일이 없습니다: {data_dir}", "--data-dir 경로가 맞는지 확인하세요.")
    root = data_dir / BACKUP_DIR_NAME
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = root / f"{label}-{stamp}"
    n = 2
    while target.exists():   # 같은 초에 두 번 만들면 -2, -3 …
        target = root / f"{label}-{stamp}-{n}"
        n += 1
    try:
        target.mkdir(parents=True)
        for f in files:
            shutil.copy2(f, target / f.name)   # copy2: 수정 시각도 함께 보존
    except OSError as e:
        raise StorageError(f"백업을 만들지 못했습니다 ({e.strerror}).", "남은 용량과 폴더 권한을 확인하세요.") from None
    return _info(target)


def list_backups(data_dir: Path) -> list[BackupInfo]:
    root = data_dir / BACKUP_DIR_NAME
    if not root.is_dir():
        return []
    return [_info(p) for p in sorted(root.iterdir(), reverse=True) if p.is_dir()]


def restore_backup(data_dir: Path, name: str) -> tuple[BackupInfo, BackupInfo]:
    """name 백업으로 되돌린다. 되돌리기 전 현재 상태를 'before-restore-…' 로 먼저 백업한다.
    (복원한 백업, 복원 전 자동 백업) 을 돌려준다."""
    source = data_dir / BACKUP_DIR_NAME / name
    if not source.is_dir() or not any(source.glob("*.jsonl")):
        names = ", ".join(b.name for b in list_backups(data_dir)[:5]) or "(없음)"
        raise NotFoundError(f"없는 백업입니다: {name}", f"backup --list 로 이름을 확인하세요. 최근 백업: {names}")
    safety = create_backup(data_dir, label="before-restore")
    try:
        for f in _data_files(data_dir):          # 백업에 없는 파일이 남지 않게 현재 파일을 먼저 치우고
            f.unlink()
        for f in sorted(source.iterdir()):
            if f.is_file():
                shutil.copy2(f, data_dir / f.name)
    except OSError as e:
        raise StorageError(f"복원 중 오류가 났습니다 ({e.strerror}).", f"복원 직전 상태가 {safety.name} 에 있습니다. backup --restore {safety.name}") from None
    return _info(source), safety


def _info(path: Path) -> BackupInfo:
    files = [p for p in path.iterdir() if p.is_file()]
    return BackupInfo(name=path.name, path=path, files=len(files), size=sum(p.stat().st_size for p in files))
