"""명령 하나를 실행하는 데 필요한 저장소·서비스를 한 번에 만들어 묶어 둔다."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from budget_app.services import LedgerService
from budget_app.storage import BudgetStore, CategoryStore, TransactionRepository, initialize


@dataclass(slots=True)
class AppContext:
    data_dir: Path
    service: LedgerService

    @classmethod
    def open(cls, data_dir: Path) -> AppContext:
        """저장 파일이 없으면 만들고(초기화 안내 출력), 서비스를 준비한다."""
        for note in initialize(data_dir):
            print(note)
        service = LedgerService(TransactionRepository(data_dir), CategoryStore(data_dir), BudgetStore(data_dir))
        return cls(data_dir=data_dir, service=service)
