# 나만의 용돈 기입장 (budget_app)

파일(JSONL)에 저장하는 **콘솔 가계부**입니다. 수입·지출을 기록하고, 조건으로 검색하고, 월별 요약과 예산 초과 경고를 보고, CSV 로 가져오고 내보낼 수 있습니다.

- **표준 라이브러리만** 사용합니다. `pip install` 할 것이 없습니다. Python **3.10 이상**이면 됩니다.
- 저장 파일을 한 번에 읽지 않습니다. **제너레이터로 한 줄씩 흘려보내며** 처리합니다.
- 예외 처리, 실행 로그, **입력 검증**, 시간 측정, 재시도 같은 공통 기능은 **데코레이터**로 분리했습니다.
- 모든 함수와 데이터 구조에 **타입 힌트**를 달았고, `mypy --strict` 를 통과합니다.
- 계층별로 모듈을 나눴습니다: **모델 / 검증 / 저장소 / 서비스 / CLI**.

> 실제로 실행한 화면은 [docs/demo.md](docs/demo.md)(명령 44개의 출력과 종료 코드)와 [docs/screenshots](docs/screenshots)(Windows 터미널 캡처)에 있습니다.

---

## 목차

1. [기능](#1-기능)
2. [실행 방법](#2-실행-방법)
3. [주요 명령 예시](#3-주요-명령-예시)
4. [저장 파일 위치와 형식](#4-저장-파일-위치와-형식)
5. [import / export CSV 스키마](#5-import--export-csv-스키마)
6. [입력 방식과 규칙](#6-입력-방식과-규칙)
7. [구조: 계층과 모듈의 책임](#7-구조-계층과-모듈의-책임)
8. [제너레이터 스트리밍](#8-제너레이터-스트리밍)
9. [데코레이터로 분리한 공통 관심사](#9-데코레이터로-분리한-공통-관심사)
10. [타입 힌트로 정한 입출력 계약](#10-타입-힌트로-정한-입출력-계약)
11. [오류 처리와 종료 코드](#11-오류-처리와-종료-코드)
12. [데이터 안전장치](#12-데이터-안전장치)
13. [테스트](#13-테스트)
14. [실행 화면](#14-실행-화면)
15. [요구사항 대응표](#15-요구사항-대응표)
16. [Git 작업 흐름](#16-git-작업-흐름)

---

## 1. 기능

| # | 기능 | 명령 | 입력 방식 | 결과 |
| --- | --- | --- | --- | --- |
| 1 | 거래 추가 | `add` | 대화형 (날짜→타입→카테고리→금액→메모→태그) | `[저장 완료] id=TX-000012` |
| 2 | 거래 목록 | `list` | `--limit N` (기본 20) | 최신순 목록 (스트리밍) |
| 3 | 거래 검색 | `search` | `--from --to --month --category --type -q --tag --limit` | 조건에 맞는 거래 (최신순) + 합계 |
| 4 | 월별 요약 | `summary` | `--month YYYY-MM --top N` | 총수입/총지출/잔액 + 지출 TOP N + 예산 사용률 + **전월 대비 지출 증감** |
| 5 | 예산 | `budget set/show/remove` | `--month --amount` | 저장 메시지, summary 에 사용률·초과 경고 |
| 6 | 카테고리 관리 | `category add/list/remove` | `--name`, `--replace` | 사용 중이면 삭제를 막거나 대체 카테고리로 옮김 |
| 7 | 거래 수정 | `update` | **옵션 방식으로 고정** `--id` + 바꿀 항목 | 바뀐 항목 전/후, 없는 id 는 종료 코드 3 |
| 8 | 거래 삭제 | `delete` | `--id` | 삭제한 거래, 없는 id 는 종료 코드 3 |
| 9 | 가져오기 | `import` | `--from CSV [--strict] [--dry-run] [--skip-duplicates]` | `imported=N, skipped=M` + 건너뛴 줄 번호·이유 |
| 10 | 내보내기 | `export` | `--out CSV` + `--month` 또는 `--from/--to` **필수** | `[완료] export.csv (N records)` |
| 보너스 | 백업·복원 | `backup [--list] [--restore NAME]` | 옵션 | 타임스탬프 폴더에 저장 파일 복사 |
| 보너스 | 반복 내역 | `recurring add/list/remove/apply` | 대화형 / 옵션 | 월급·월세 같은 거래를 특정 월에 자동 생성 |
| 보너스 | 표 정렬 출력 | (모든 목록) | - | 한글 폭(2칸)까지 계산해 열을 맞춤 |
| 보너스 | 저장 원자성 | (update/delete 등) | - | 임시 파일에 쓴 뒤 `os.replace` 로 교체 |

모든 명령은 `-help` / `--help` / `-h` 로 사용법과 예시를 보여 줍니다.

## 2. 실행 방법

```bash
git clone https://github.com/ignim-H/codyssey-budget-app.git
cd codyssey-budget-app

python -m budget_app --help          # Windows 에서 python 이 없으면: py -m budget_app --help
python -m budget_app import --from samples/import_sample.csv    # 예시 데이터 18건 넣기
python -m budget_app summary --month 2026-12
```

- 설치 과정이 없습니다. 저장소 폴더에서 `python -m budget_app <명령> [옵션]` 으로 실행합니다.
- **옵션 표기**: 과제 문서 표기인 `-limit`, `-from`, `-month` 와 리눅스 표준인 `--limit`, `--from`, `--month` 를 **같은 옵션으로** 받습니다. 도움말에는 두 표기가 함께 나옵니다.
- 저장 폴더는 기본값이 `./data` 입니다. 바꾸려면 `--data-dir 폴더` 옵션이나 환경변수 `BUDGET_DATA_DIR` 을 쓰세요.
- Git Bash 에서도 한글이 깨지지 않습니다. Git Bash 를 감지하면 입출력 인코딩을 UTF-8 로 맞춥니다.
- 환경변수 `BUDGET_TIMING=1` 을 주면 `@timed` 데코레이터가 측정한 시간을 함께 보여 줍니다.

테스트와 검사:

```bash
python -m unittest discover -s tests -v      # 단위·통합 테스트 75개
python scripts/demo.py                       # 빈 폴더에서 명령 44개를 실제로 실행 → docs/demo.md
python scripts/stream_benchmark.py           # 스트리밍 vs 전체 읽기 메모리 측정 → docs/stream_benchmark.md
mypy --strict budget_app                     # (선택) 타입 검사. mypy 는 개발용이라 실행에는 필요 없음
```

## 3. 주요 명령 예시

아래 출력은 `scripts/demo.py` 로 실제 실행한 결과에서 옮겼습니다. 전체 기록은 [docs/demo.md](docs/demo.md) 에 있습니다.

**거래 추가 (대화형).** 없는 날짜, 잘못된 타입, 없는 카테고리, 음수 금액을 차례로 넣어 본 기록입니다. 틀릴 때마다 원인과 힌트를 보여 주고 다시 묻습니다.

```text
$ python -m budget_app add
거래를 추가합니다. (취소: Ctrl+C)
날짜(YYYY-MM-DD, 엔터=오늘): 2026-13-40
[오류] 존재하지 않는 날짜입니다: 2026-13-40
[힌트] 월은 01~12, 일은 그 달의 마지막 날까지 입력하세요. 예: 2024-02-29
       다시 입력해 주세요. (1/5)
날짜(YYYY-MM-DD, 엔터=오늘): 2026-12-21
타입(income/expense): spend
[오류] 허용되지 않은 타입입니다: 'spend'
[힌트] income 또는 expense 중 하나를 입력하세요.
       다시 입력해 주세요. (1/5)
타입(income/expense): expense
카테고리 [food, transport, rent, shopping, culture, salary, allowance, etc]: Cafe
[오류] 등록되지 않은 카테고리입니다: cafe
[힌트] 위 목록에서 고르거나, 이 이름을 새 카테고리로 등록할 수 있습니다.
       'cafe' 을(를) 새 카테고리로 등록할까요? (y/N): y
[저장 완료] category=cafe
금액(양수): -4800
[오류] 금액은 0보다 커야 합니다: -4800
[힌트] 지출도 양수로 입력하고, 구분은 타입(expense)으로 합니다.
       다시 입력해 주세요. (1/5)
금액(양수): 4,800
메모(선택): 아이스 아메리카노
태그(쉼표로 구분, 없으면 엔터): cafe, 아침 ,cafe
[저장 완료] id=TX-000021
  TX-000021 | 2026-12-21 | 지출 | cafe | 4,800원 | 아이스 아메리카노 #cafe #아침
```

**목록과 검색**

```text
$ python -m budget_app list --limit 5
최신순 5건 (전체 21건)
ID         날짜        구분  카테고리   금액(원)  메모               태그
---------  ----------  ----  ---------  --------  -----------------  ---------
TX-000021  2026-12-21  지출  cafe          4,800  아이스 아메리카노  cafe,아침
TX-000020  2026-12-20  수입  allowance    50,000  이모 용돈          gift
TX-000018  2026-12-20  지출  etc          25,000  크리스마스 선물    friend
TX-000019  2026-12-19  지출  food         12,000  점심               meal
TX-000017  2026-12-18  지출  food          7,200  카페               cafe

$ python -m budget_app search --month 2026-12 --category food
$ python -m budget_app search -q 카페 -tag cafe
$ python -m budget_app search -from 2026-11-01 -to 2026-11-30 -type income
```

**예산과 월별 요약**

```text
$ python -m budget_app budget set --month 2026-12 --amount 300000
[저장 완료] 2026-12 예산 300,000원

$ python -m budget_app summary --month 2026-12 --top 3
[2026-12 월별 요약] 거래 12건
총 수입 : 800,000원
총 지출 : 319,000원
잔액    : 481,000원
예산    : 300,000원  (사용률 106.3%)
[경고] 예산을 19,000원 초과했습니다! 지출 내역을 점검하세요.
전월(2026-11) 대비 지출 +161,000원 (+101.9%) - 지난달보다 늘었습니다.

지출 TOP 3
1) shopping   129,000원   40.4%  ■■■■■■■■
2) food        60,200원   18.9%  ■■■■
3) transport   55,000원   17.2%  ■■■
```

예산을 80% 이상 썼으면 `[주의]` 를 보여 줍니다. 거래가 없는 달은 `데이터 없음: 이 달에 기록된 거래가 없습니다.` 를 출력합니다.

**수정과 삭제** (없는 id 포함)

```text
$ python -m budget_app update --id TX-000021 --amount 5300 --tags cafe
[수정 완료] id=TX-000021
  금액: 4800 → 5300
  태그: cafe,아침 → cafe
  TX-000021 | 2026-12-21 | 지출 | cafe | 5,300원 | 아이스 아메리카노 #cafe

$ python -m budget_app update --id TX-000999 --amount 100
[오류] 없는 데이터입니다: id=TX-000999
[힌트] list 또는 search 로 id 를 확인하세요.          ← 종료 코드 3
```

**카테고리와 가져오기·내보내기**

```text
$ python -m budget_app category remove --name cafe
[오류] 'cafe' 카테고리를 쓰는 거래가 1건 있어 삭제할 수 없습니다.
[힌트] 다른 카테고리로 옮기면서 지우려면: category remove --name cafe --replace <대체 카테고리>

$ python -m budget_app category remove --name cafe --replace food
[이동 완료] 'cafe' 거래 1건 → 'food'
[삭제 완료] category=cafe

$ python -m budget_app import --from samples/import_with_errors.csv
  [건너뜀] 3번째 줄: 존재하지 않는 날짜입니다: 2026-13-01
  [건너뜀] 4번째 줄: 허용되지 않은 타입입니다: 'spend'
  [건너뜀] 5번째 줄: 등록되지 않은 카테고리 'cafe'
  [건너뜀] 6번째 줄: 금액은 0보다 커야 합니다: -3000
  [건너뜀] 7번째 줄: 금액은 0보다 커야 합니다: 0
[완료] imported=2, skipped=5 (id TX-000019 ~ TX-000020)

$ python -m budget_app export --out export.csv --month 2026-12
[완료] export.csv (11 records)  조건: 기간 2026-12-01 ~ 2026-12-31
```

## 4. 저장 파일 위치와 형식

- **위치**: 기본값은 `./data/`. `--data-dir DIR` 또는 환경변수 `BUDGET_DATA_DIR` 로 바꿀 수 있습니다. 우선순위는 옵션 > 환경변수 > 기본값입니다.
- **형식**: **JSONL** 로 정했습니다(UTF-8, 한 줄에 JSON 객체 하나). 파일 끝에 한 줄만 붙이면 추가가 끝나고, 한 줄씩 읽을 수 있어 스트리밍과 잘 맞습니다. 왜 CSV 가 아닌지는 바로 아래 표에 정리했습니다.

### JSONL 과 CSV 비교: 왜 저장은 JSONL, 주고받기는 CSV 인가

| 비교 항목 | JSONL (저장에 사용) | CSV (import/export 에 사용) | 이 프로그램에서의 영향 |
| --- | --- | --- | --- |
| 값의 타입 | 숫자·문자열·리스트·null 이 그대로 구분됨 (`"amount":15000`) | 모든 칸이 문자열. 읽을 때마다 `int()` 등으로 바꿔야 함 | 금액이 문자열 `"15000"` 으로 섞여 들어갈 위험이 없음 |
| 여러 값을 가진 필드 | `"tags":["meal","friend"]` 처럼 리스트를 그대로 저장 | `"meal,friend"` 처럼 구분자를 정하고 따옴표로 감싸야 함 | 태그에 쉼표 처리 규칙을 따로 둘 필요가 없음 |
| 쉼표·따옴표·줄바꿈이 든 메모 | JSON 이 자동으로 이스케이프 | 따옴표 규칙이 틀리면 열이 밀리거나 줄이 쪼개짐 | 메모에 무엇을 적어도 한 줄 = 한 건이 유지됨 |
| 필드 추가 (스키마 변경) | 새 키만 추가. 예전 줄은 키가 없을 뿐 그대로 읽힘 (`source` 필드를 나중에 추가함) | 헤더와 모든 줄의 열 개수를 맞춰 다시 써야 함 | 보너스(반복 내역)를 붙일 때 기존 파일을 고치지 않았음 |
| 추가(append) | 한 줄 덧붙이면 끝 | 한 줄 덧붙이면 끝 (헤더가 이미 있어야 함) | 둘 다 가능 |
| 한 줄씩 스트리밍 | 줄마다 독립된 JSON → 한 줄씩 바로 해석 | `csv` 모듈로 가능. 단, 따옴표 안 줄바꿈 때문에 '줄 = 레코드' 가 깨질 수 있음 | 깨진 줄의 위치를 정확히 "N번째 줄" 로 알려 줄 수 있음 |
| 사람이 보기·엑셀 | 텍스트 편집기로는 읽을 만하지만 엑셀에서 표로 바로 안 열림 | 엑셀·구글 시트에서 바로 열림 | 그래서 **사람과 주고받는 형식은 CSV** 로 둠 |
| 파일 크기 | 줄마다 키 이름이 반복되어 더 큼 (10만 건 14MB) | 키 이름이 헤더에 한 번뿐이라 더 작음 | 개인 가계부 규모에서는 문제 되지 않음 |

결론: 프로그램이 직접 읽고 쓰는 **저장 형식은 타입과 구조를 지키는 JSONL** 로 정했습니다. 사람이 엑셀로 보거나 은행 내역을 옮겨 올 때 쓰는 **교환 형식은 CSV** 로 두었습니다. 둘 사이의 변환과 검사는 `csv_io.py` 한 곳에서만 합니다.

| 파일 | 내용 | 한 줄 예시 |
| --- | --- | --- |
| `transactions.jsonl` | 거래 | `{"id":"TX-000012","type":"expense","date":"2024-01-15","amount":15000,"category":"food","memo":"점심","tags":["meal"]}` |
| `categories.jsonl` | 카테고리 | `{"name":"food","created_at":"2026-12-21T14:10:57"}` |
| `budgets.jsonl` | 월 예산 (월마다 1줄) | `{"month":"2024-01","amount":500000,"updated_at":"2026-12-21T14:10:58"}` |
| `meta.json` | 마지막으로 발급한 id 번호 | `{"last_rule":2,"last_tx":23}` |
| `recurring.jsonl` | (보너스) 반복 규칙 | `{"id":"RC-0001","day":25,"type":"income","category":"salary","amount":450000,...}` |
| `app.log` | 명령 실행 기록 (`@log_execution`) | `2026-12-21T14:10:58 \| OK   \| 0 \| 0.002s \| list limit=5` |
| `backups/` | (보너스) `backup` 결과 | `backups/backup-20261221-141059/*.jsonl` |

- 반복 규칙으로 만든 거래에는 `"source":"RC-0001@2027-02"` 가 붙습니다. 같은 달에 다시 적용해도 중복으로 만들지 않기 위해서입니다.
- **처음 실행할 때**(저장 파일이 없을 때)는 폴더와 3개 파일을 자동으로 만들고 `[초기화]` 안내를 출력합니다.
- **껐다 켜도 그대로 남습니다.** 명령 하나가 곧 프로세스 하나입니다. 예를 들어 `add` 로 저장하고 프로그램이 끝난 뒤 새로 `list` 를 실행하면 방금 거래가 보입니다. [docs/demo.md](docs/demo.md) 의 명령 44개도 모두 따로 실행한 프로세스입니다. 앞 명령이 저장한 내용을 다음 명령이 파일에서 다시 읽어 이어 갑니다.
- **예산의 흐름.** `budget set` → `budgets.jsonl` 에 그 달 한 줄 저장(같은 달이면 교체) → `summary` 가 같은 달 예산을 읽어 사용률(지출 ÷ 예산)과 `[경고]`/`[주의]` 를 붙입니다.
- **인코딩 규칙.** 모든 저장 파일은 **UTF-8 로 쓰고**, 읽을 때는 `utf-8-sig` 로 읽습니다. 메모장 등이 맨 앞에 BOM 을 붙여도 읽힙니다. JSON 은 `ensure_ascii=False` 로 써서 한글이 그대로 보입니다.
- **카테고리 파일이 비어 있으면 (안 A)** 기본 카테고리 8개를 자동으로 만듭니다: `food, transport, rent, shopping, culture, salary, allowance, etc`.
- `data/` 는 개인 가계부 데이터라 `.gitignore` 로 저장소에서 뺐습니다. 실제 파일 내용 예시는 [docs/demo.md의 10번](docs/demo.md#10-저장-파일-data-폴더)에 있습니다.

## 5. import / export CSV 스키마

UTF-8, 첫 줄은 헤더로 고정합니다.

| column | required | 설명 |
| --- | --- | --- |
| date | Y | YYYY-MM-DD |
| type | Y | income / expense |
| category | Y | 등록된 카테고리 |
| amount | Y | 양수 정수 |
| memo | N | 문자열 |
| tags | N | 쉼표(,) 구분 문자열. 쉼표가 있으면 `"meal,friend"` 처럼 따옴표로 감쌈 |

```csv
date,type,category,amount,memo,tags
2026-12-10,expense,food,32000,동기 생일 저녁,"meal,friend"
2026-12-15,income,salary,450000,편의점 알바,part-time
```

**인코딩 규칙**

| | 읽기 (import) | 쓰기 (export) |
| --- | --- | --- |
| 인코딩 | `utf-8-sig`: UTF-8, BOM 이 있어도 됨 | `utf-8` (과제 규칙). `--bom` 을 주면 `utf-8-sig` |
| 줄 끝 | `newline=""` 로 `csv` 모듈에 맡김 (CRLF/LF 모두) | `\n` |
| 헤더 | 대소문자·앞뒤 공백 무시, 필수 4개 열이 없으면 오류 | 항상 `date,type,category,amount,memo,tags` 순서 (`CSV_FIELDS` 상수) |
| UTF-8 이 아님 (cp949 등) | 오류 + "엑셀에서 CSV UTF-8 로 저장" 안내 | - |

- **import**
  - 틀린 줄은 건너뛰고 `N번째 줄: 이유` 를 보여 줍니다. 올바른 줄은 마지막에 **한 번의 쓰기로** 저장합니다.
  - `--strict` 를 주면 틀린 줄이 하나라도 있을 때 **아무것도 저장하지 않습니다**.
  - `--dry-run` 은 저장하지 않고 검사만 합니다. `--skip-duplicates` 는 이미 있는 거래와 같은 줄을 건너뜁니다.
  - 엑셀이 붙이는 BOM(UTF-8 with BOM)도 읽습니다. UTF-8 이 아닌 파일(cp949)이면 엑셀에서 어떻게 저장해야 하는지 안내합니다.
  - 예시 파일:
    - [samples/import_sample.csv](samples/import_sample.csv): 정상 18건
    - [samples/import_with_errors.csv](samples/import_with_errors.csv): 틀린 줄 5개 포함
- **export**
  - `--month YYYY-MM` 또는 `--from/--to` 중 하나는 **반드시** 있어야 합니다. 없으면 사용법 오류(종료 코드 2)를 냅니다.
  - `--category`, `--type` 으로 더 좁힐 수 있습니다. 날짜순(오래된 것부터)으로 씁니다.
  - 같은 이름의 파일이 있으면 덮어쓰지 않습니다(`--force` 로 허용). `--bom` 을 주면 엑셀에서 바로 열리는 파일로 저장합니다.
  - 내보낸 파일을 그대로 다시 import 할 수 있습니다(테스트로 확인).

### 깨진 줄 처리: 부분 성공 vs 전부 아니면 전부

| 전략 | 동작 | 좋은 점 | 아쉬운 점 | 이 프로그램 |
| --- | --- | --- | --- | --- |
| 부분 성공 | 올바른 줄만 저장, 틀린 줄은 번호·이유 보고 | 은행 내역 100줄 중 2줄만 틀려도 98줄은 바로 반영 | 틀린 줄을 고쳐 다시 넣을 때 중복 주의 | **기본값** (`--skip-duplicates` 로 중복 방지) |
| 전부 아니면 전부 (롤백) | 한 줄이라도 틀리면 아무것도 저장 안 함 | 파일 단위로 "들어갔다/안 들어갔다" 가 분명함 | 작은 실수 하나로 전체가 막힘 | `--strict` |
| 줄마다 바로 저장 | 읽는 즉시 한 줄씩 추가 | 구현이 단순 | 중간에 오류·종료되면 **반쯤 들어간 상태**가 남음 | 쓰지 않음 |

기본값을 부분 성공으로 정한 이유가 있습니다. 가계부 import 는 사람이 만든 CSV(엑셀, 은행 내보내기)를 넣는 경우가 대부분입니다. 그래서 틀린 몇 줄 때문에 전체를 막기보다, 무엇이 왜 빠졌는지 정확히 알려 주는 편이 쓰기 좋습니다.

어느 전략이든 **파일을 끝까지 검사한 뒤 마지막에 한 번만 씁니다**. 그래서 세 번째 방식의 문제(반쯤 들어간 상태)는 생기지 않습니다. 저장이 끝나기 전에는 id 번호표도 쓰지 않습니다.

## 6. 입력 방식과 규칙

**입력 방식**

- 기본은 **대화형**입니다.
  - `add`, `recurring add` 는 `input()` 으로 항목을 차례로 묻습니다.
  - `category add` 는 `--name` 을 주지 않으면 이름을 묻습니다.
- `search, list, summary, export, import, delete` 는 **옵션 인자 방식**입니다.
- **`update` 는 옵션 방식(안 A)으로 고정했습니다.** `update --id <id> [--date] [--type] [--category] [--amount] [--memo] [--tags]` 처럼 바꿀 항목만 적고, 적지 않은 항목은 그대로 둡니다. 메모나 태그를 비우려면 `--memo ""` 를 씁니다.

**입력 규칙** (`validators.py` 에 모았습니다. 대화형과 옵션이 같은 함수를 씁니다. 적용하는 공통 장치는 [§9](#9-데코레이터로-분리한-공통-관심사)에 있습니다)

| 항목 | 규칙 | 틀렸을 때 |
| --- | --- | --- |
| 날짜 | `YYYY-MM-DD` 자릿수 고정 + 실제 있는 날짜 (`2023-02-29` 거부, 윤년 처리) | 대화형: 재입력 / 옵션: 오류 후 종료 |
| 타입 | `income` / `expense` (`수입`/`지출`, 대소문자도 허용) | 〃 |
| 카테고리 | 등록된 것만. 소문자로 통일, 공백·쉼표 없이 20자 이내 | add: 새로 등록할지 물음 / 그 외: 오류(종료 코드 3) |
| 금액 | 양의 정수 (`15,000`, `15000원` 허용). 0·음수·소수·1조 초과는 거부 | 재입력 / 오류 |
| 메모 | 선택, 200자 이내 | 〃 |
| 태그 | 선택, 쉼표 구분, 앞뒤 공백 제거·소문자·중복 제거 | 〃 |
| id | `TX-000012`, `tx-12`, `12` 모두 `TX-000012` 로 인식 | 오류 |

대화형 재입력은 최대 5번입니다. 입력이 끝나 버리면(EOF) **아무것도 저장하지 않고** 종료 코드 1로 끝납니다.

## 7. 구조: 계층과 모듈의 책임

```text
budget_app/
├── __main__.py      python -m budget_app 진입점 (sys.exit(main()))
├── cli.py           명령줄 해석 → @handle_errors @log_execution 로 감싼 dispatch 실행
├── commands/        명령별 CLI: 입력 받기 → 서비스 호출 → 출력 (파일 1개 = 명령 1개)
│   ├── __init__.py  한국어 도움말 Parser, -opt/--opt 함께 등록, 명령 자동 발견(discover)
│   ├── add.py  list_cmd.py  search_cmd.py  summary_cmd.py  budget_cmd.py  category_cmd.py
│   └── update_cmd.py  delete_cmd.py  io_cmd.py  backup_cmd.py  recurring_cmd.py
├── services.py      [서비스] 기능 규칙: 등록된 카테고리만 허용, 사용 중 카테고리 삭제 규칙, 검색 조건, 요약 집계
├── csv_io.py        [서비스] CSV 가져오기/내보내기
├── backup.py        [서비스·보너스] 백업/복원
├── recurring.py     [서비스+저장소·보너스] 반복 규칙
├── storage.py       [저장소] JSONL 스트리밍 읽기, 추가, 원자적 재작성, id 발급, 초기화
├── models.py        [모델] Transaction · Category · Budget · MonthlySummary (dataclass, frozen)
├── validators.py    [모델 규칙] 문자열 → 검사된 값 (날짜·월·금액·타입·카테고리·태그·id)
├── formatting.py    [출력] 표 정렬, 금액 표시, 요약 화면
├── prompts.py       [입력] 대화형 입력 + 재입력
├── decorators.py    [공통] handle_errors · log_execution · timed · retry
├── context.py       명령 하나에 필요한 저장소·서비스 묶음 (저장 폴더 결정, 초기화)
└── errors.py        AppError 계층 + 종료 코드
```

| 계층 | 하는 일 | 하지 않는 일 |
| --- | --- | --- |
| **모델** (`models`, `validators`) | 데이터 모양과 값 규칙. `Transaction` 은 만들 때 금액·타입·카테고리를 한 번 더 확인 | 파일, 화면 |
| **저장소** (`storage`) | 어떻게 읽고 쓰는지: 한 줄씩 읽기, 끝에 추가, 임시 파일 + 교체, id 번호표 | "이 카테고리를 써도 되는지" 같은 규칙 판단 |
| **서비스** (`services`, `csv_io`, `backup`, `recurring`) | 무엇을 허용하는지: 카테고리 존재 확인, 사용 중 카테고리 삭제 정책, 검색·요약 계산 | `print`, `input`. 결과를 객체로 돌려줌 → 테스트가 쉬움 |
| **CLI** (`cli`, `commands`, `prompts`, `formatting`) | 옵션 해석, 대화형 입력, 화면 출력 | 파일을 직접 열지 않음 |

**대표 클래스 짝: 무엇을 나눠 맡나**

| 짝 | 앞쪽이 맡는 것 | 뒤쪽이 맡는 것 | 경계 예시 |
| --- | --- | --- | --- |
| `TransactionRepository` ↔ `LedgerService` | 거래를 **어떻게** 읽고 쓰나: 한 줄씩 읽기, 끝에 추가, 임시 파일+교체, id 번호표 | 거래를 **해도 되나**: 등록된 카테고리인지, 바뀌는 내용이 있는지, 검색·요약 계산 | `delete("TX-9")` 는 저장소가 "없음" 을 알려 주고, 사용자에게 보여 줄 문장은 서비스·CLI 가 정함 |
| `CategoryStore` ↔ `LedgerService.remove_category` | 카테고리 줄을 추가·삭제·나열 | 사용 중인지 세고, 대체 카테고리를 검사하고, 거래를 먼저 옮긴 뒤 지우는 **순서** | 저장소는 사용 중 여부를 모름 |
| `JsonlFile[T]` ↔ `Transaction`/`Budget`/`Category` | 형식(JSONL)과 파일 안전(원자적 교체, 깨진 줄 위치) | 데이터 모양과 값 규칙 (`to_dict`/`from_dict`, `__post_init__` 검사) | 같은 `JsonlFile` 하나를 4종류 데이터가 함께 씀 (제네릭) |
| `Parser`(argparse) ↔ `@validate_options` ↔ `validators` | 옵션 **이름과 개수** (필수 여부, 알 수 없는 옵션) | 옵션 **값**이 맞는지 (`validators` 의 규칙을 명령 실행 전에 적용) | `--limit` 이 빠졌는지는 Parser, `--limit 0` 이 틀렸는지는 검증 데코레이터 |

**명령 하나가 처리되는 흐름** (`summary --month 2024-01`)

```text
main(argv)
 └ build_parser() ─ commands/ 폴더의 모듈을 자동 등록
 └ parse_args → args.func = summary_cmd.run
 └ dispatch(args)                       ← @handle_errors(예외→[오류]/[힌트]+종료코드) · @log_execution(app.log 기록)
     └ summary_cmd.run(args)            ← @validate_options(month=parse_month, top=positive("--top"))
         │                                 파일을 열기 전에 옵션 값 검사·변환. 틀리면 여기서 멈춤
         ├ AppContext.open(data_dir)    ← storage.initialize: 파일 없으면 생성
         ├ service.summarize(month)     ← @timed · storage.stream() 을 한 줄씩 더함
         └ print(summary_lines(...))    ← formatting
```

새 명령은 `commands/` 에 `NAME` 과 `register()` 를 가진 파일 하나만 추가하면 됩니다. `cli.py` 는 고칠 필요가 없습니다.

## 8. 제너레이터 스트리밍

**왜 필요한가.** 가계부는 계속 쌓이기만 합니다. `f.readlines()` 로 파일 전체를 리스트로 읽는 방식은 거래 수에 비례해 메모리를 씁니다. 10만 건이면 77MB 가 필요합니다. `list --limit 5` 는 5건만 보여 주면 되는데도 그렇습니다.

**어떻게 동작하나.**

```python
# storage.py - 파일을 한 줄씩 읽어 객체를 하나씩 내보내는 제너레이터
def stream(self) -> Iterator[T]:
    with self.path.open("r", encoding="utf-8-sig") as f:
        for line_no, line in enumerate(f, start=1):     # 파일 객체도 한 줄씩 읽는 이터레이터
            if line.strip():
                yield self._decode(json.loads(line))     # 하나 내보내고 여기서 멈춤 → 다음 요청 때 이어서

# services.py - 제너레이터를 이어 붙인 파이프라인 (파일 → 조건 검사 → 통과한 것만)
def iter_matching(self, flt: TransactionFilter) -> Iterator[Transaction]:
    return (tx for tx in self.transactions.stream() if flt.matches(tx))

# 최신순 N건: 흐름을 끝까지 보되 메모리에는 N개만 남김
heapq.nlargest(limit, items, key=Transaction.sort_key)
```

- `yield` 를 만나면 함수가 값을 하나 내주고 그 자리에서 **멈춥니다**. 호출한 쪽이 다음 값을 달라고 할 때 이어서 실행됩니다. 메모리에는 **지금 보고 있는 한 줄**만 있습니다.
- 호출한 쪽이 필요한 만큼만 꺼내고 멈추면, 나머지 줄은 **읽지도 않습니다**.
  - 테스트 `test_stops_reading_when_caller_stops` 로 확인합니다. 2번째 줄이 깨져 있어도 첫 줄만 꺼내면 오류가 나지 않습니다.
- 명령별로 메모리에 남는 것:
  - `summary`: 한 줄씩 더하면서 **카테고리별 합계만** 남깁니다.
  - `list`: 최신 N건만 남깁니다. 과거 날짜를 나중에 입력할 수 있어 파일 순서가 날짜순이라는 보장이 없습니다. 그래서 끝까지 훑어야 하지만, `heapq.nlargest` 로 N건만 붙잡고 있습니다.
  - `update` / `delete` 도 스트리밍입니다. 원본을 한 줄씩 읽으면서 바뀐 줄만 바꿔 임시 파일에 바로 씁니다.

**측정 결과** (`python scripts/stream_benchmark.py`, 전체는 [docs/stream_benchmark.md](docs/stream_benchmark.md))

<!-- BENCH:START -->
측정: 거래 **100,000건** (파일 14.0 MB) · Python 3.12.10 · Windows · `python scripts/stream_benchmark.py` 로 직접 다시 잴 수 있음

| 작업 | 제너레이터 스트리밍 (이 프로그램) | 전체를 리스트로 읽기 | 메모리 차이 |
| --- | --- | --- | --- |
| `list --limit 5` | **0.32 MB** · 2.09s | 76.9 MB · 2.17s | 약 244배 |
| `summary --month 2023-06` | **0.06 MB** · 2.27s | 76.9 MB · 2.23s | 약 1370배 |
| `search --category culture (금액 9만 이상)` | **0.84 MB** · 1.70s | 76.9 MB · 1.77s | 약 91배 |
<!-- BENCH:END -->

시간은 두 방식 모두 파일 전체를 한 번 읽으므로 비슷합니다. 차이는 **메모리**에서 납니다. 스트리밍은 거래가 늘어도 메모리 사용량이 거의 그대로입니다.

**더 커지면 (10만 건 이상): 시간을 줄이는 다음 단계 아이디어**

스트리밍은 메모리 문제를 풀었지만, 명령마다 파일 전체를 한 번 읽는 비용(위 표의 약 2초)은 그대로입니다. 거래가 수십만 건을 넘으면 아래 순서로 개선하는 것이 좋습니다. 이번 과제 범위에서는 구현하지 않았습니다.

| 방법 | 내용 | 효과 | 대가 |
| --- | --- | --- | --- |
| 월별 파일 나누기 | `transactions/2026-12.jsonl` 처럼 달마다 파일 분리 | `summary --month`, `search --month` 가 그 달 파일만 읽음 | 날짜를 바꾸는 update 는 파일 두 개를 고쳐야 함 |
| 위치 색인 | `id → 파일 안 바이트 위치`, `월 → 시작 위치` 를 `index.json` 에 저장 | `update/delete --id` 가 처음부터 훑지 않고 바로 찾아감 | 쓰기마다 색인도 원자적으로 갱신해야 함 |
| 월별 요약 캐시 | 월별 합계를 저장해 두고, 그 달 거래가 바뀔 때만 다시 계산 | `summary` 가 거래 수와 무관하게 즉시 | 캐시와 원본이 어긋나지 않게 무효화 규칙 필요 |
| SQLite (표준 라이브러리 `sqlite3`) | 날짜·카테고리 열에 인덱스 | 검색이 O(log n) | "파일(JSONL/CSV) 저장" 이라는 이번 과제 조건과 다름 |

## 9. 데코레이터로 분리한 공통 관심사

명령 함수에는 **기능 코드만** 남겼습니다. 모든 명령에 똑같이 필요한 일은 `decorators.py` 의 데코레이터가 감싸서 처리합니다.

```python
# cli.py - 모든 명령이 이 한 곳을 지난다
@handle_errors      # 바깥: AppError → "[오류] 원인 / [힌트] 해결" + 종료 코드, 예상 못 한 예외도 스택트레이스 없이
@log_execution      # 안쪽: 시각 | OK/FAIL | 종료 코드 | 걸린 시간 | 명령과 옵션 → data/app.log
def dispatch(args: argparse.Namespace) -> int:
    return args.func(args)

# services.py - 인자를 받는 데코레이터(데코레이터 팩토리)
@timed("월별 요약")                   # BUDGET_TIMING=1 이면 "[시간] 월별 요약: 0.3ms"
def summarize(self, month: str, top: int = 3) -> MonthlySummary: ...

# commands/*.py - 입력 검증도 공통 장치로: 옵션 이름 → 검사 함수(validators.py) 를 적어 두기만 하면 된다
@validate_options(month=parse_month, amount=parse_amount)
def run_set(args: argparse.Namespace) -> int:      # 여기 들어올 때 args.month/amount 는 이미 검사·변환된 값
    previous = ctx.service.set_budget(args.month, args.amount)

# storage.py - Windows 에서 백신·탐색기가 파일을 잠깐 잡고 있을 때(WinError 5) 대비
@retry(times=5, delay=0.2, exceptions=(PermissionError,))
def replace_file(src: str, dst: Path) -> None:
    os.replace(src, dst)
```

| 데코레이터 | 관심사 | 적용 위치 | 분리해서 얻은 것 |
| --- | --- | --- | --- |
| `handle_errors` | 예외 처리 · 종료 코드 | `cli.dispatch` (모든 명령) | 명령 12개에 try/except 를 한 줄도 쓰지 않음. 오류 출력 형식이 전부 같음 |
| `log_execution` | 실행 로그 | `cli.dispatch` | 실패한 명령도 원인과 함께 기록됨. 예상 못 한 예외는 화면 대신 로그에 트레이스를 남김 |
| `validate_options(**rules)` | **입력 검증** | 옵션 값을 받는 명령 함수 12개 (`list`, `search`, `summary`, `budget set/show/remove`, `category add/remove`, `update`, `delete`, `export`, `recurring apply`) | 명령마다 있던 `parse_xxx(...) if args.x else None` 반복이 사라짐. 파일을 열기 **전에** 검사가 끝나 잘못된 값으로 파일이 바뀌지 않음 |
| `timed(label)` | 시간 측정 | `list_recent`, `search`, `summarize`, `import_csv`, `export_csv` | 측정 코드가 기능 코드에 섞이지 않음. 필요할 때만 환경변수로 켬 |
| `retry(...)` | 일시적 실패 재시도 | `storage.replace_file` | Windows 파일 잠금 문제를 한 곳에서 해결 |

**검증을 어떻게 공통으로 묶었나.** 검증은 세 겹이고, 각 겹이 한 곳에만 있습니다.

| 겹 | 어디에 | 하는 일 |
| --- | --- | --- |
| 1. 규칙 | `validators.py` | 문자열 → 검사된 값. 틀리면 `ValidationError(원인, 힌트)`. 규칙이 바뀌면 여기만 고침 |
| 2. 적용 장치 | `@validate_options` (옵션 입력) · `prompts.ask()` (대화형 입력) | 같은 규칙 함수를 받아서, 옵션이면 실행 전에 한 번에 검사하고, 대화형이면 틀릴 때 다시 묻는다 |
| 3. 마지막 방어선 | `Transaction.__post_init__` | 어떤 경로로 만들든(파일에서 읽기, CSV import, 반복 내역) 금액 ≤ 0·잘못된 타입이면 객체 자체가 만들어지지 않음 |

명령 함수에는 검증 코드가 없고, `@validate_options(...)` 에 "어떤 옵션에 어떤 규칙" 만 적습니다. 어느 명령이 무엇을 검사하는지는 `함수.validation_rules` 로 확인할 수 있습니다. 옵션을 받는 명령에 모두 붙어 있는지는 테스트(`test_every_command_with_options_validates_through_the_decorator`)가 확인합니다.

**순서가 중요한 이유.** `@handle_errors` 가 바깥에 있어야 `@log_execution` 이 예외를 먼저 보고 기록한 뒤 다시 던질 수 있습니다. 순서를 바꾸면 예외가 이미 종료 코드로 바뀐 뒤라 로그에 원인이 남지 않습니다.

모든 데코레이터에 `functools.wraps` 를 써서 원래 함수 이름과 docstring 을 유지합니다. `ParamSpec` 으로 감싼 함수의 인자 타입도 그대로 보존합니다.

## 10. 타입 힌트로 정한 입출력 계약

```python
TxType = Literal["income", "expense"]               # 타입은 두 값 중 하나뿐이라는 계약

@dataclass(frozen=True, slots=True)
class Transaction:
    id: str
    type: TxType
    date: dt.date                                    # 문자열이 아니라 날짜 객체 → 비교·정렬이 정확
    amount: int
    category: str
    memo: str = ""
    tags: tuple[str, ...] = ()                       # 튜플: 바꿀 수 없는 값
    source: str | None = None

def parse_date(text: str) -> date: ...              # 문자열을 받아 '검사된' 날짜를 돌려준다 (틀리면 예외)
def stream(self) -> Iterator[Transaction]: ...       # 리스트가 아니라 '하나씩 나오는 흐름' 을 돌려준다는 약속
def update_transaction(self, tx_id: str, **changes: object) -> tuple[Transaction, Transaction]: ...  # (수정 전, 수정 후)
class JsonlFile(Generic[T]): ...                     # 같은 저장 코드를 거래·카테고리·예산·반복 규칙이 함께 씀
```

얻은 것:

- **계층 사이의 약속이 코드에 남습니다.**
  - `validators` 는 `str` 을 받아 검사된 값(`date`, `int`, `TxType`)만 돌려줍니다.
  - 서비스는 이미 검사된 값만 받는다고 믿고 씁니다. 서비스 안에 "이 문자열이 날짜 형식인가?" 같은 코드가 없습니다.
- **실수를 실행 전에 잡습니다.** 실제로 `mypy --strict` 가 잡아 준 실수가 두 가지 있었습니다.
  - 데이터클래스 필드 이름 `date` 가 `datetime.date` 타입을 가린 문제. `import datetime as dt` 로 고쳤습니다.
  - 타입 정보가 없는 `lambda` 가 섞인 곳. 이름 있는 함수로 바꿨습니다.
- **잘못된 호출을 실행 전에 막습니다.** 예를 들어 `service.add_transaction(type="spend", ...)` 이나 `summarize(month=202401)` 처럼 쓰면 `mypy` 가 "`Literal['income','expense']` 가 아님", "`str` 이 아님" 으로 바로 알려 줍니다. 테스트를 돌리기도 전에 잡힙니다.
- **읽는 사람이 함수 안을 보지 않아도 됩니다.**
  - `-> Iterator[...]` 는 한 번만 순회할 수 있는 흐름이라는 뜻입니다.
  - `-> Budget | None` 은 예산이 없을 수 있다는 뜻입니다. 그래서 호출하는 쪽이 `None` 을 꼭 처리합니다.

## 11. 오류 처리와 종료 코드

모든 오류는 **스택트레이스 없이** `[오류] 원인` + `[힌트] 해결 방법` 으로 출력합니다(stderr). 성공하면 0, 실패하면 0이 아닌 값으로 끝납니다.

| 종료 코드 | 의미 | 예외 클래스 | 예 |
| --- | --- | --- | --- |
| 0 | 성공 | - | |
| 1 | 입력값·규칙 오류 | `ValidationError`, `ConflictError`, `InputAborted` | 날짜 형식, 음수 금액, 사용 중인 카테고리 삭제, 이미 있는 파일로 export |
| 2 | 사용법 오류 | `UsageError`, argparse | 없는 명령/옵션, export 에 기간 없음, update 에 바꿀 항목 없음 |
| 3 | 없는 데이터 | `NotFoundError` | 없는 id 수정/삭제, 등록되지 않은 카테고리, 없는 CSV 파일 |
| 4 | 저장 파일 오류 | `StorageError` | 파일의 N번째 줄이 깨짐, 쓰기 권한 없음 |
| 130 | Ctrl+C 중단 | `KeyboardInterrupt` | |

```text
$ python -m budget_app summary --month 2026-13
[오류] 존재하지 않는 월입니다: 2026-13
[힌트] 월은 01~12 사이여야 합니다.
→ 종료 코드 1
```

argparse 의 영어 오류도 한국어 `[오류]/[힌트]` 형식으로 바꿔서 보여 줍니다. 예상하지 못한 버그도 화면에는 원인 한 줄과 힌트만 보여 줍니다. 자세한 트레이스는 `data/app.log` 에 남깁니다.

## 12. 데이터 안전장치

- **원자적 교체 (보너스).**
  - `update`, `delete`, 카테고리 대체, 예산 변경은 같은 폴더의 임시 파일에 전체를 쓴 뒤 `fsync` 를 거쳐 `os.replace` 로 한 번에 바꿉니다.
  - 쓰는 도중 꺼지면 원본이 그대로 남습니다(테스트 `test_crash_while_writing_keeps_original`).
  - 없는 id 를 지우려 하면 교체하지 않고 임시 파일도 지웁니다.
  - 실패할 때의 순서:
    1. 같은 폴더에 `.transactions.jsonl.xxxx.tmp` 를 만든다.
    2. 원본을 한 줄씩 읽어 고친 내용을 임시 파일에 쓴다.
    3. 확인 단계(`before_replace`): 대상 id 가 있었나? 없으면 `NotFoundError` 를 낸다.
    4. 어느 단계에서든 예외가 나면 임시 파일만 지운다. 원본은 한 번도 열어서 쓰지 않았으므로 그대로다.
    5. 모두 성공했을 때만 `os.replace(임시, 원본)` 를 한다. 운영체제가 이름 바꾸기를 한 번에 처리하므로 중간 상태가 없다.
- **카테고리 삭제의 무결성 절차.** 카테고리가 사라졌는데 그 카테고리를 가리키는 거래가 남는 일이 없도록 아래 순서를 지킵니다.
  1. 삭제할 카테고리가 있는지 확인한다.
  2. 그 카테고리를 쓰는 거래 수를 센다.
  3. 1건 이상이면 `--replace` 가 있는지, 자기 자신이 아닌지, 등록된 카테고리인지 검사한다. 하나라도 아니면 아무것도 바꾸지 않고 멈춘다.
  4. 거래의 카테고리를 먼저 바꾼다(원자적 재작성).
  5. 그다음 카테고리를 지운다.
  6. 4와 5 사이에 꺼지면 '거래는 옮겨졌고 카테고리는 남은' 상태가 된다. 이것은 안전하며, 다시 실행하면 사용 0건이라 바로 지워진다.
  7. 테스트(`test_category_add_remove_rules`)가 삭제 뒤 옮겨진 거래를 검색해 확인한다.
- **추가는 덧붙이기.** `add` 와 `import` 는 파일 끝에 붙이기만 하고 기존 줄은 건드리지 않습니다. import 는 검사가 끝난 줄들을 한 번에 씁니다.
- **id 재사용 방지.** 마지막으로 발급한 번호를 `meta.json` 에 저장합니다. `TX-000020` 을 지운 뒤 새로 추가해도 `TX-000020` 이 다시 나오지 않습니다. `meta.json` 이 없으면 거래 파일을 한 번 훑어 다시 만듭니다.
- **깨진 파일 알림.** 파일을 손으로 고치다 JSON 이 깨지면 `transactions.jsonl 7번째 줄을 읽을 수 없습니다` 처럼 위치를 알려 주고 종료 코드 4 로 끝납니다. 조용히 건너뛰지 않습니다.
- **백업/복원 (보너스).**
  - `backup` 은 `data/backups/backup-YYYYMMDD-HHMMSS/` 에 저장합니다.
  - `backup --restore` 는 복원하기 직전 상태를 `before-restore-…` 로 먼저 백업합니다. 그래서 복원도 되돌릴 수 있습니다.
- **Windows 대비.** 파일 교체 시 잠깐 잠김(PermissionError)이 생기면 `@retry` 가 다시 시도합니다. 인코딩을 표현할 수 없는 글자가 있어도 프로그램이 죽지 않습니다.

## 13. 테스트

```bash
python -m unittest discover -s tests -v
```

<!-- TESTS:START -->
**75개 테스트 통과** (1.458초) · Python 3.12.10 · Windows 10.0.26300  
개발 중에는 Python 3.10 과 3.13 에서도 같은 테스트가 통과하는 것을 확인했습니다 (최소 버전 3.10 보장).
<!-- TESTS:END -->

| 파일 | 확인하는 것 |
| --- | --- |
| `test_models.py` | 입력 검증 규칙(날짜·월·금액·타입·카테고리·태그·id), `Transaction` 불변·변환, 예산 계산 |
| `test_storage.py` | 제너레이터인지·필요한 만큼만 읽는지, 원자적 교체(실패 시 원본 유지·임시 파일 정리), id 재사용 방지, 깨진 줄 위치 |
| `test_services.py` | 카테고리 규칙, 최신순·limit·전체 건수, 검색 조건 조합, 요약·예산 초과, 수정/삭제/없는 id |
| `test_decorators.py` | 오류 → 메시지·힌트·종료 코드(트레이스 없음), 로그 기록, `validate_options`(값 있는 옵션만 변환, 틀리면 본문 실행 전 중단), `timed`, `retry` |
| `test_cli.py` | 도움말 3가지 표기, 첫 실행 초기화, 대화형 재입력(오류 5종), `-limit`/`--limit`, 옵션 명령 12개에 검증 데코레이터 적용, 실제 프로세스 종료 코드 |
| `test_cli_edit.py` | update 옵션 방식·없는 id·검증 실패 시 파일 그대로, delete, id 재사용 안 됨 |
| `test_csv_io.py` | import(틀린 줄 보고, `--strict` 전부 아니면 전부, dry-run, 중복 건너뛰기, BOM/cp949), export(기간 필수, 덮어쓰기 보호, 다시 가져오기) |
| `test_bonus.py` | 백업·복원, 반복 내역(말일 보정, 같은 달 중복 방지) |
| `test_formatting.py` | 한글 2칸 폭 계산, 말줄임, 표 열 맞춤 |

테스트는 매번 임시 폴더를 저장 폴더로 써서 실제 `data/` 를 건드리지 않습니다. 결과 기록은 [docs/test_result.log](docs/test_result.log) 에 있습니다.

## 14. 실행 화면

Windows PC 의 터미널(Git Bash)에서 실제로 실행한 창을 캡처했습니다. 텍스트 전체 기록은 [docs/demo.md](docs/demo.md) 에 있습니다.

| 거래 추가 (재입력 흐름) | 목록 · 검색 |
| --- | --- |
| ![add](docs/screenshots/01_add.png) | ![list search](docs/screenshots/02_list_search.png) |
| **예산 · 월별 요약** | **수정 · 삭제 · 카테고리** |
| ![summary](docs/screenshots/03_budget_summary.png) | ![update delete](docs/screenshots/04_update_delete.png) |
| **가져오기 · 내보내기 · 오류 처리** | **보너스: 백업 · 반복 내역** |
| ![io errors](docs/screenshots/05_io_errors.png) | ![bonus](docs/screenshots/06_bonus.png) |

## 15. 요구사항 대응표

| 요구사항 | 구현 | 확인 |
| --- | --- | --- |
| 10개 기능 | §1 표 | [docs/demo.md](docs/demo.md) 2~7장 |
| `python -m budget_app <command>`, 모든 명령 `-help` | `__main__.py`, `commands.Parser` | `test_help_in_every_notation` |
| 대화형 기본 + 옵션 허용 | `prompts.ask`, 명령별 옵션 | §6 |
| update 방식 문서에 고정 | 옵션 방식(안 A) | §6, `update --help` |
| 옵션 `-` 표기 | `-limit` 과 `--limit` 모두 지원 | `test_list_limit_both_notations` |
| Transaction 필드·dataclass·클래스 2개 이상 | `models.py` dataclass 5개 + `TransactionRepository`·`CategoryStore`·`BudgetStore`·`LedgerService` 등 | §7 |
| 입력 검증 (날짜·금액·type·category) | `validators.py` 규칙 + `@validate_options`(옵션) · `ask()`(대화형 재입력) | `test_add_with_reprompt_on_every_kind_of_mistake`, `ValidateOptionsTest` |
| JSONL, 파일 3개 이상, `./data`, `--data-dir` | `storage.py` | §4 (JSONL vs CSV 비교 포함) |
| 초기 실행 안내 + 빈 카테고리 정책 | 자동 생성 + `[초기화]` 안내, 안 A | `test_first_run_initializes_files` |
| list 최신순·`--limit`·스트리밍 | `stream()` + `heapq.nlargest` | §8, `test_stream_is_a_lazy_generator` |
| update/delete 없는 id, 안전한 재작성 | `NotFoundError`(3), 원자적 교체 | `test_not_found_leaves_file_untouched` |
| search 6가지 조건·최신순·스트리밍 | `TransactionFilter`, `iter_matching` | `test_search_filters` |
| summary 합계·TOP N·데이터 없음 | `summarize` | `test_summary_*` |
| budget 저장 + 사용률·초과 경고 | `BudgetStore`, `summary_lines` | `test_budget_and_summary` |
| 사용 중 카테고리 삭제 시 막기/대체 | `remove_category(name, replace_with)` | `test_category_add_remove_rules` |
| import/export 스키마·기간 필수 | `csv_io.py` | `test_csv_io.py` |
| 데코레이터 1개 이상 | 5개 (`handle_errors`, `log_execution`, `validate_options`, `timed`, `retry`) | §9, `test_decorators.py` |
| 스택트레이스 금지, 원인+힌트, 종료 코드 | `handle_errors`, `ExitCode` | §11, `ProcessTest` |
| 모듈 3개 이상 | 모듈 15개 + 명령 모듈 11개 | §7 |
| 표준 라이브러리만, Python 3.10+ | import 는 표준 라이브러리뿐 | 3.10·3.13 에서 테스트 통과 |
| 보너스 4종 | backup · recurring · 표 정렬 · 원자적 교체 | §12, `test_bonus.py` |

**과제 목표에 대한 답**

- **파일 기반 CRUD/검색/요약/입출력:** §4, §5, §8 의 `stream()` · `rewrite()` · `append()` 로 구현했습니다.
- **계층별 책임:** §7 의 표에 있습니다. 서비스는 `print` 를 하지 않고 저장소는 규칙을 판단하지 않습니다.
- **제너레이터를 쓰는 이유와 동작:** §8 에 정리했습니다. `yield` 로 멈췄다 이어 가므로 메모리에는 한 줄만 있습니다. 10만 건 측정에서 스트리밍은 1MB 미만, 전체를 리스트로 읽으면 약 77MB 였습니다(§8 표).
- **데코레이터로 분리한 구조와 이유:** §9 에 정리했습니다. 명령 12개의 오류 처리와 로그를 한 곳에서 처리합니다. 입력 검증도 `@validate_options` 로 명령 12개에 공통 적용하며, 데코레이터 순서가 결과를 바꿉니다.
- **타입 힌트의 이점:** §10 에 정리했습니다. 계층 사이의 약속을 코드에 남기고, `mypy` 가 실제로 실수 두 가지를 잡았습니다.

## 16. Git 작업 흐름

기능 단위로 커밋했고, 보너스 기능은 브랜치에서 만든 뒤 `--no-ff` 로 병합했습니다.

- `feature/backup-recurring`: 백업·반복 내역
- `feature/table-format`: 표 정렬 출력

실제로 실행한 git 명령과 출력은 [docs/git_workflow.log](docs/git_workflow.log) 에 있습니다.

```bash
git log --oneline --graph --all
```
