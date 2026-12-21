"""화면 출력 형식(포맷터). 지금은 ' | ' 로 이어 붙이는 단순한 형태."""

from __future__ import annotations

from collections.abc import Sequence

from budget_app.models import Budget, MonthlySummary, Transaction


def money(amount: int) -> str:
    return f"{amount:,}원"


def table(headers: Sequence[str], rows: Sequence[Sequence[str]], aligns: Sequence[str] | None = None) -> list[str]:
    return [" | ".join(headers), *(" | ".join(r) for r in rows)]


def transaction_table(txs: Sequence[Transaction]) -> list[str]:
    return [f"{tx.id} | {tx.date} | {tx.type} | {tx.category} | {tx.amount} | {tx.memo}" for tx in txs]


def transaction_detail(tx: Transaction) -> str:
    tags = f" #{' #'.join(tx.tags)}" if tx.tags else ""
    memo = f" | {tx.memo}" if tx.memo else ""
    return f"{tx.id} | {tx.date} | {tx.type} | {tx.category} | {money(tx.amount)}{memo}{tags}"


def summary_lines(s: MonthlySummary) -> list[str]:
    lines = [f"[{s.month} 월별 요약] 거래 {s.count}건"]
    if not s.has_data:
        lines.append("데이터 없음: 이 달에 기록된 거래가 없습니다.")
    lines += [f"총 수입: {money(s.income)}", f"총 지출: {money(s.expense)}", f"잔액: {money(s.balance)}"]
    if s.budget is not None and s.budget_usage is not None:
        lines.append(f"예산: {money(s.budget)} (사용률 {s.budget_usage:.1f}%)")
        if s.over_budget:
            lines.append(f"[경고] 예산을 {money(s.over_budget)} 초과했습니다! 지출 내역을 점검하세요.")
    if s.top_expenses:
        lines += ["", f"지출 TOP {len(s.top_expenses)}"]
        lines += [f"{i}) {t.category} {money(t.amount)}" for i, t in enumerate(s.top_expenses, start=1)]
    return lines


def budget_lines(budgets: Sequence[Budget]) -> list[str]:
    return [f"{b.month} : {money(b.amount)}" for b in budgets]
