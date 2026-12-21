"""실제 실행 기록 만들기: 빈 폴더에서 명령을 차례로 실행하고, 화면 출력과 종료 코드를 그대로 docs/demo.md 에 적는다.

    python scripts/demo.py            → docs/demo.md

손으로 적은 예시가 아니라 이 스크립트가 진짜 `python -m budget_app ...` 프로세스를 띄워 받은 결과다.
"""

from __future__ import annotations

import os
import platform
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "demo.md"

# (설명, 명령 인자, 대화형 입력 줄들)
STEPS: list[tuple[str, list[str], list[str]]] = [
    ("## 1. 도움말과 첫 실행", [], []),
    ("전체 도움말 (`-help`, `--help`, `-h` 모두 같음)", ["-help"], []),
    ("명령별 도움말", ["list", "--help"], []),
    ("저장 파일이 없을 때 첫 실행 → 폴더·파일 자동 생성 + 기본 카테고리 등록 (안 A)", ["list"], []),
    ("", ["category", "list"], []),

    ("## 2. 가져오기(import) 와 거래 추가(add)", [], []),
    ("예시 CSV 18건 가져오기", ["import", "--from", "samples/import_sample.csv"], []),
    ("`--strict`: 틀린 줄이 하나라도 있으면 아무것도 저장하지 않음 (전부 아니면 전부)", ["import", "--from", "samples/import_with_errors.csv", "--strict"], []),
    ("기본(부분 성공): 올바른 줄만 저장, 틀린 줄은 줄 번호와 이유 표시", ["import", "--from", "samples/import_with_errors.csv"], []),
    ("대화형 추가: 없는 날짜·잘못된 타입·없는 카테고리·음수 금액을 차례로 넣어 재입력 흐름 확인",
     ["add"], ["2026-13-40", "2026-12-21", "spend", "expense", "Cafe", "y", "-4800", "4,800", "아이스 아메리카노", "cafe, 아침 ,cafe"]),

    ("## 3. 조회: list / search", [], []),
    ("최신순 5건 (`--limit`)", ["list", "--limit", "5"], []),
    ("월 + 카테고리 검색", ["search", "--month", "2026-12", "--category", "food"], []),
    ("메모 키워드 + 태그 검색 (과제 문서 표기 `-q`, `-tag` 그대로)", ["search", "-q", "카페", "-tag", "cafe"], []),
    ("기간 + 타입 검색", ["search", "-from", "2026-11-01", "-to", "2026-11-30", "-type", "income"], []),

    ("## 4. 예산과 월별 요약", [], []),
    ("", ["budget", "set", "--month", "2026-12", "--amount", "300000"], []),
    ("", ["budget", "set", "--month", "2026-11", "--amount", "200000"], []),
    ("예산 초과 달 → [경고]", ["summary", "--month", "2026-12", "--top", "3"], []),
    ("예산 안쪽 달", ["summary", "--month", "2026-11"], []),
    ("거래가 없는 달 → 데이터 없음", ["summary", "--month", "2026-10"], []),
    ("", ["budget", "show"], []),

    ("## 5. 수정(update) / 삭제(delete) - 없는 id 처리 포함", [], []),
    ("옵션 방식으로 바꿀 항목만 수정", ["update", "--id", "TX-000021", "--amount", "5300", "--tags", "cafe"], []),
    ("없는 id 수정 → 종료 코드 3", ["update", "--id", "TX-000999", "--amount", "100"], []),
    ("", ["delete", "--id", "TX-000020"], []),
    ("이미 지운 id 다시 삭제 → 없는 데이터", ["delete", "--id", "TX-000020"], []),

    ("## 6. 카테고리 관리 - 사용 중인 카테고리 삭제", [], []),
    ("", ["category", "add", "--name", "gift"], []),
    ("이미 있는 카테고리", ["category", "add", "--name", "food"], []),
    ("사용 중(cafe 거래 1건) → 삭제 막힘", ["category", "remove", "--name", "cafe"], []),
    ("대체 카테고리로 거래를 옮기고 삭제", ["category", "remove", "--name", "cafe", "--replace", "food"], []),
    ("", ["category", "list"], []),

    ("## 7. 내보내기(export)", [], []),
    ("기간 조건 없이 → 사용법 오류", ["export", "--out", "export.csv"], []),
    ("", ["export", "--out", "export.csv", "--month", "2026-12"], []),
    ("같은 파일에 다시 → 덮어쓰기 보호", ["export", "--out", "export.csv", "--month", "2026-12"], []),
    ("@cat export.csv", [], []),

    ("## 8. 오류 처리 - 스택트레이스 없이 원인 + 힌트, 0 이 아닌 종료 코드", [], []),
    ("", ["summary", "--month", "2026-13"], []),
    ("", ["list", "--limit", "0"], []),
    ("", ["search", "--from", "2026-12-31", "--to", "2026-12-01"], []),
    ("", ["search", "--category", "travel"], []),
    ("", ["import", "--from", "nope.csv"], []),
    ("없는 명령", ["report"], []),
    ("입력 도중 끝남(EOF) → 아무것도 저장하지 않음", ["add"], ["2026-12-21", "expense"]),

    ("## 9. 보너스: 백업 · 반복 내역 · 시간 측정", [], []),
    ("", ["backup"], []),
    ("", ["recurring", "add"], ["25", "income", "salary", "450000", "알바 월급", "part-time"]),
    ("31일 규칙 → 짧은 달에는 말일", ["recurring", "add"], ["31", "expense", "rent", "350000", "월세", ""]),
    ("", ["recurring", "apply", "--month", "2027-02"], []),
    ("같은 달에 다시 적용 → 중복 생성 안 함", ["recurring", "apply", "--month", "2027-02"], []),
    ("@env BUDGET_TIMING=1", ["summary", "--month", "2027-02"], []),
    ("", ["backup", "--list"], []),

    ("## 10. 저장 파일 (data 폴더)", [], []),
    ("@files", [], []),
]


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="budget_demo_"))
    try:
        shutil.copytree(ROOT / "samples", work / "samples")
        md = [
            "# 실행 기록 (자동 생성)",
            "",
            f"- 생성: {datetime.now():%Y-%m-%d %H:%M:%S} · Python {platform.python_version()} · {platform.system()} {platform.release()}",
            "- 만든 방법: `python scripts/demo.py` 가 빈 폴더에서 아래 명령을 실제 프로세스로 차례로 실행하고, 화면 출력과 종료 코드를 그대로 옮겼다.",
            "- 대화형 입력은 파이프로 넣었고, 넣은 값이 보이도록 `BUDGET_ECHO_INPUT=1` 로 실행했다.",
            "",
        ]
        env_extra: dict[str, str] = {}
        for title, args, inputs in STEPS:
            if title.startswith("## "):
                md += [title, ""]
                continue
            if title == "@files":
                md += files_section(work / "data")
                continue
            if title.startswith("@cat "):
                name = title[5:]
                md += [f"```text\n$ cat {name}", (work / name).read_text(encoding="utf-8").rstrip(), "```", ""]
                continue
            if title.startswith("@env "):
                key, value = title[5:].split("=", 1)
                env_extra = {key: value}
                title = f"환경변수 `{key}={value}` → `@timed` 데코레이터가 걸린 시간을 보여 줌"
            md += run_step(work, title, args, inputs, env_extra)
            env_extra = {}
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text("\n".join(md).rstrip() + "\n", encoding="utf-8")
        print(f"   {OUT.relative_to(ROOT)} 작성 ({sum(1 for s in STEPS if s[1])}개 명령 실행)")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_step(work: Path, title: str, args: list[str], inputs: list[str], env_extra: dict[str, str]) -> list[str]:
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1",
           "BUDGET_ECHO_INPUT": "1", **env_extra}
    env.pop("BUDGET_DATA_DIR", None)
    stdin = "".join(line + "\n" for line in inputs)
    proc = subprocess.run([sys.executable, "-m", "budget_app", *args], cwd=work, env=env, input=stdin,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", timeout=60)
    shown = " ".join(shlex.quote(a) for a in args)
    prefix = "".join(f"{k}={v} " for k, v in env_extra.items())
    out = [f"**{title}**", ""] if title else []
    out += ["```text", f"$ {prefix}python -m budget_app {shown}".rstrip(), proc.stdout.rstrip(), f"→ 종료 코드 {proc.returncode}", "```", ""]
    return out


def files_section(data: Path) -> list[str]:
    out = ["저장 폴더 구조 (JSONL: 한 줄 = 거래/카테고리/예산 1건)", "", "```text"]
    for p in sorted(data.iterdir()):
        out.append(f"data/{p.name}{'/' if p.is_dir() else ''}")
    out.append("```")
    out.append("")
    for name, lines in (("transactions.jsonl", 3), ("categories.jsonl", 3), ("budgets.jsonl", 2), ("meta.json", 1),
                        ("recurring.jsonl", 2), ("app.log", 6)):
        text = (data / name).read_text(encoding="utf-8").splitlines()
        part = text[-lines:] if name == "app.log" else text[:lines]
        more = f"   … (총 {len(text)}줄)" if len(text) > lines else ""
        out += ["```text", f"$ {'tail' if name == 'app.log' else 'head'} -n {lines} data/{name}{more}", *part, "```", ""]
    return out


if __name__ == "__main__":
    sys.exit(main())
