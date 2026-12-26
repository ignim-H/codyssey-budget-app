"""화면 출력 형식(포맷터). 외부 라이브러리 없이 문자열 폭을 계산해 표처럼 줄을 맞춘다.

한글·이모지는 터미널에서 2칸, 영문·숫자는 1칸을 차지한다 → unicodedata.east_asian_width 로 계산.
출력 모양은 전부 이 파일에만 있으므로, 서비스/저장소 코드를 건드리지 않고 화면만 바꿀 수 있다.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from typing import Literal

from budget_app.models import TYPE_LABELS, Budget, MonthlySummary, Transaction

Align = Literal["left", "right"]


def money(amount: int) -> str:
    return f"{amount:,}원"


def display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def truncate(text: str, width: int) -> str:
    """화면 폭 width 를 넘으면 잘라서 … 을 붙인다."""
    if display_width(text) <= width:
        return text
    out, used = "", 0
    for ch in text:
        w = display_width(ch)
        if used + w > width - 1:
            break
        out += ch
        used += w
    return out + "…"


def pad(text: str, width: int, align: Align = "left") -> str:
    space = " " * max(0, width - display_width(text))
    return space + text if align == "right" else text + space


def table(headers: Sequence[str], rows: Sequence[Sequence[str]], aligns: Sequence[Align] | None = None) -> list[str]:
    aligns = list(aligns or ["left"] * len(headers))
    widths = [display_width(h) for h in headers]
    for row in rows:
        widths = [max(w, display_width(cell)) for w, cell in zip(widths, row)]

    def line(cells: Sequence[str]) -> str:
        return "  ".join(pad(c, w, a) for c, w, a in zip(cells, widths, aligns)).rstrip()

    return [line(headers), "  ".join("-" * w for w in widths), *(line(r) for r in rows)]


def transaction_table(txs: Sequence[Transaction]) -> list[str]:
    rows = [
        [tx.id, tx.date.isoformat(), TYPE_LABELS[tx.type], tx.category,
         f"{tx.amount:,}", truncate(tx.memo, 24), truncate(",".join(tx.tags), 16)]
        for tx in txs
    ]
    return table(["ID", "날짜", "구분", "카테고리", "금액(원)", "메모", "태그"], rows,
                 ["left", "left", "left", "left", "right", "left", "left"])


def transaction_detail(tx: Transaction) -> str:
    tags = f" #{' #'.join(tx.tags)}" if tx.tags else ""
    memo = f" | {tx.memo}" if tx.memo else ""
    return f"{tx.id} | {tx.date} | {TYPE_LABELS[tx.type]} | {tx.category} | {money(tx.amount)}{memo}{tags}"


def summary_lines(s: MonthlySummary) -> list[str]:
    lines = [f"[{s.month} 월별 요약] 거래 {s.count}건"]
    if not s.has_data:
        lines.append("데이터 없음: 이 달에 기록된 거래가 없습니다.")
    figures = [("총 수입", s.income), ("총 지출", s.expense), ("잔액", s.balance)]
    if s.budget is not None:
        figures.append(("예산", s.budget))
    num_w = max(len(f"{v:,}") for _, v in figures)
    label_w = max(display_width(k) for k, _ in figures)
    for label, value in figures:
        line = f"{pad(label, label_w)} : {f'{value:,}'.rjust(num_w)}원"
        if label == "예산" and s.budget_usage is not None:
            line += f"  (사용률 {s.budget_usage:.1f}%)"
        lines.append(line)
    if s.budget is None:
        lines.append(f"예산 미설정  (설정: budget set --month {s.month} --amount <금액>)")
    elif s.over_budget:
        lines.append(f"[경고] 예산을 {money(s.over_budget)} 초과했습니다! 지출 내역을 점검하세요.")
    elif s.budget_usage is not None and s.budget_usage >= 80:
        lines.append(f"[주의] 예산의 {s.budget_usage:.1f}%를 썼습니다. 남은 예산: {money(s.budget - s.expense)}")
    if s.prev_month:
        if s.expense_change is None:
            lines.append(f"전월({s.prev_month}) 대비: 비교할 전월 기록이 없습니다.")
        else:
            sign = "+" if s.expense_change > 0 else ""
            pct = f" ({sign}{s.expense_change_pct:.1f}%)" if s.expense_change_pct is not None else ""
            trend = "늘었습니다" if s.expense_change > 0 else ("줄었습니다" if s.expense_change < 0 else "같습니다")
            lines.append(f"전월({s.prev_month}) 대비 지출 {sign}{s.expense_change:,}원{pct} - 지난달보다 {trend}.")
    if s.top_expenses:
        lines.append("")
        lines.append(f"지출 TOP {len(s.top_expenses)}")
        name_w = max(display_width(t.category) for t in s.top_expenses)
        amt_w = max(len(f"{t.amount:,}") for t in s.top_expenses)
        for rank, t in enumerate(s.top_expenses, start=1):
            bar = "■" * max(1, round(t.ratio * 20))
            lines.append(f"{rank}) {pad(t.category, name_w)}  {f'{t.amount:,}'.rjust(amt_w)}원  {t.ratio * 100:5.1f}%  {bar}")
    return lines


def budget_lines(budgets: Sequence[Budget]) -> list[str]:
    return table(["월", "예산(원)", "수정 시각"], [[b.month, f"{b.amount:,}", b.updated_at] for b in budgets],
                 ["left", "right", "left"])
