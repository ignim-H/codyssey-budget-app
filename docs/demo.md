# 실행 기록 (자동 생성)

- 생성: 2026-12-26 21:12:40 · Python 3.10.4 · Windows 10
- 만든 방법: `python scripts/demo.py` 가 빈 폴더에서 아래 명령을 실제 프로세스로 차례로 실행하고, 화면 출력과 종료 코드를 그대로 옮겼다.
- 대화형 입력은 파이프로 넣었고, 넣은 값이 보이도록 `BUDGET_ECHO_INPUT=1` 로 실행했다.

## 1. 도움말과 첫 실행

**전체 도움말 (`-help`, `--help`, `-h` 모두 같음)**

```text
$ python -m budget_app -help
사용법: python -m budget_app [-h] [-V] <명령> ...

나만의 용돈 기입장 v1.0.0 - 파일(JSONL)에 저장하는 콘솔 가계부

명령:
  <명령>
    add                    거래 추가 (대화형 입력)
    list                   거래 목록 (최신순)
    search                 거래 검색 (조건에 맞는 거래, 최신순)
    summary                월별 요약 + 예산 사용률
    budget                 월 예산 설정/조회 (summary 에 사용률 표시)
    category               카테고리 관리 (add / list / remove)
    update                 거래 수정 (옵션 방식: --id + 바꿀 항목)
    delete                 거래 삭제 (--id)
    import                 CSV 가져오기 (거래 일괄 등록)
    export                 CSV 내보내기 (기간 조건 필수)
    backup                 백업 만들기 / 목록 / 복원
    recurring              반복 내역 (add / list / remove / apply)

옵션:
  -h, -help, --help        사용 방법을 보여 주고 끝냅니다
  -V, --version, -version  버전을 보여 줍니다

예시:
  python -m budget_app add                                   거래 추가 (대화형)
  python -m budget_app list --limit 10                       최신순 10건
  python -m budget_app search --from 2024-01-01 --to 2024-01-31 --category food
  python -m budget_app summary --month 2024-01 --top 3       월별 요약 + 예산 사용률
  python -m budget_app budget set --month 2024-01 --amount 500000
  python -m budget_app <명령> --help                         명령별 자세한 사용법

옵션은 --limit 과 -limit 두 표기를 모두 받습니다.
종료 코드: 0 성공 / 1 입력·규칙 오류 / 2 사용법 오류 / 3 없는 데이터 / 4 저장 파일 오류 / 130 중단
→ 종료 코드 0
```

**명령별 도움말**

```text
$ python -m budget_app list --help
사용법: python -m budget_app list [-h] [--data-dir DIR] [--limit N]

거래 목록 (최신순)

옵션:
  -h, -help, --help              사용 방법을 보여 주고 끝냅니다
  --data-dir DIR, -data-dir DIR  저장 폴더 (기본: ./data, 환경변수 BUDGET_DATA_DIR 로도 지정 가능)
  --limit N, -limit N            보여 줄 건수 (기본 20)

저장 파일을 한 번에 읽지 않고 한 줄씩 흘려보내며(제너레이터) 최신 N건만 남깁니다.

예시:
  python -m budget_app list               최신순 20건
  python -m budget_app list --limit 5     최신순 5건
→ 종료 코드 0
```

**저장 파일이 없을 때 첫 실행 → 폴더·파일 자동 생성 + 기본 카테고리 등록 (안 A)**

```text
$ python -m budget_app list
[초기화] 저장 폴더를 만들었습니다: data
[초기화] 기본 카테고리 8개를 등록했습니다: food, transport, rent, shopping, culture, salary, allowance, etc
기록된 거래가 없습니다. add 로 첫 거래를 추가해 보세요.
→ 종료 코드 0
```

```text
$ python -m budget_app category list
카테고리 8개
카테고리   사용 거래 수
---------  ------------
food                0건
transport           0건
rent                0건
shopping            0건
culture             0건
salary              0건
allowance           0건
etc                 0건
→ 종료 코드 0
```

## 2. 가져오기(import) 와 거래 추가(add)

**예시 CSV 18건 가져오기**

```text
$ python -m budget_app import --from samples/import_sample.csv
[완료] imported=18, skipped=0 (id TX-000001 ~ TX-000018)
→ 종료 코드 0
```

**`--strict`: 틀린 줄이 하나라도 있으면 아무것도 저장하지 않음 (전부 아니면 전부)**

```text
$ python -m budget_app import --from samples/import_with_errors.csv --strict
  [틀림] 3번째 줄: 존재하지 않는 날짜입니다: 2026-13-01
  [틀림] 4번째 줄: 허용되지 않은 타입입니다: 'spend'
  [틀림] 5번째 줄: 등록되지 않은 카테고리 'cafe'
  [틀림] 6번째 줄: 금액은 0보다 커야 합니다: -3000
  [틀림] 7번째 줄: 금액은 0보다 커야 합니다: 0
[오류] 틀린 줄이 5개 있어 아무것도 저장하지 않았습니다 (--strict).
[힌트] 위 줄을 고쳐 다시 실행하거나, --strict 없이 실행하면 올바른 줄만 저장합니다.
→ 종료 코드 1
```

**기본(부분 성공): 올바른 줄만 저장, 틀린 줄은 줄 번호와 이유 표시**

```text
$ python -m budget_app import --from samples/import_with_errors.csv
  [건너뜀] 3번째 줄: 존재하지 않는 날짜입니다: 2026-13-01
  [건너뜀] 4번째 줄: 허용되지 않은 타입입니다: 'spend'
  [건너뜀] 5번째 줄: 등록되지 않은 카테고리 'cafe'
  [건너뜀] 6번째 줄: 금액은 0보다 커야 합니다: -3000
  [건너뜀] 7번째 줄: 금액은 0보다 커야 합니다: 0
[완료] imported=2, skipped=5 (id TX-000019 ~ TX-000020)
→ 종료 코드 0
```

**대화형 추가: 없는 날짜·잘못된 타입·없는 카테고리·음수 금액을 차례로 넣어 재입력 흐름 확인**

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
→ 종료 코드 0
```

## 3. 조회: list / search

**최신순 5건 (`--limit`)**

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
→ 종료 코드 0
```

**월 + 카테고리 검색**

```text
$ python -m budget_app search --month 2026-12 --category food
검색 조건: 기간 2026-12-01 ~ 2026-12-31 / 카테고리 food
결과 4건 (최신순)
ID         날짜        구분  카테고리  금액(원)  메모            태그
---------  ----------  ----  --------  --------  --------------  -----------
TX-000019  2026-12-19  지출  food        12,000  점심            meal
TX-000017  2026-12-18  지출  food         7,200  카페            cafe
TX-000014  2026-12-10  지출  food        32,000  동기 생일 저녁  meal,friend
TX-000011  2026-12-02  지출  food         9,000  학식            meal
합계: 수입 0원 / 지출 60,200원
→ 종료 코드 0
```

**메모 키워드 + 태그 검색 (과제 문서 표기 `-q`, `-tag` 그대로)**

```text
$ python -m budget_app search -q '카페' -tag cafe
검색 조건: 메모 '카페' 포함 / 태그 #cafe
결과 2건 (최신순)
ID         날짜        구분  카테고리  금액(원)  메모  태그
---------  ----------  ----  --------  --------  ----  ----
TX-000017  2026-12-18  지출  food         7,200  카페  cafe
TX-000008  2026-11-22  지출  food         6,500  카페  cafe
합계: 수입 0원 / 지출 13,700원
→ 종료 코드 0
```

**기간 + 타입 검색**

```text
$ python -m budget_app search -from 2026-11-01 -to 2026-11-30 -type income
검색 조건: 기간 2026-11-01 ~ 2026-11-30 / 타입 income(수입)
결과 2건 (최신순)
ID         날짜        구분  카테고리   금액(원)  메모         태그
---------  ----------  ----  ---------  --------  -----------  ---------
TX-000006  2026-11-15  수입  salary      450,000  편의점 알바  part-time
TX-000001  2026-11-01  수입  allowance   300,000  11월 용돈
합계: 수입 750,000원 / 지출 0원
→ 종료 코드 0
```

## 4. 예산과 월별 요약

```text
$ python -m budget_app budget set --month 2026-12 --amount 300000
[저장 완료] 2026-12 예산 300,000원
→ 종료 코드 0
```

```text
$ python -m budget_app budget set --month 2026-11 --amount 200000
[저장 완료] 2026-11 예산 200,000원
→ 종료 코드 0
```

**예산 초과 달 → [경고]**

```text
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
→ 종료 코드 0
```

**예산 안쪽 달**

```text
$ python -m budget_app summary --month 2026-11
[2026-11 월별 요약] 거래 9건
총 수입 : 750,000원
총 지출 : 158,000원
잔액    : 592,000원
예산    : 200,000원  (사용률 79.0%)
전월(2026-10) 대비: 비교할 전월 기록이 없습니다.

지출 TOP 3
1) transport  55,000원   34.8%  ■■■■■■■
2) shopping   39,000원   24.7%  ■■■■■
3) food       38,000원   24.1%  ■■■■■
→ 종료 코드 0
```

**거래가 없는 달 → 데이터 없음**

```text
$ python -m budget_app summary --month 2026-10
[2026-10 월별 요약] 거래 0건
데이터 없음: 이 달에 기록된 거래가 없습니다.
총 수입 : 0원
총 지출 : 0원
잔액    : 0원
예산 미설정  (설정: budget set --month 2026-10 --amount <금액>)
전월(2026-09) 대비: 비교할 전월 기록이 없습니다.
→ 종료 코드 0
```

```text
$ python -m budget_app budget show
월       예산(원)  수정 시각
-------  --------  -------------------
2026-11   200,000  2026-12-26T21:12:43
2026-12   300,000  2026-12-26T21:12:43
→ 종료 코드 0
```

## 5. 수정(update) / 삭제(delete) - 없는 id 처리 포함

**옵션 방식으로 바꿀 항목만 수정**

```text
$ python -m budget_app update --id TX-000021 --amount 5300 --tags cafe
[수정 완료] id=TX-000021
  금액: 4800 → 5300
  태그: cafe,아침 → cafe
  TX-000021 | 2026-12-21 | 지출 | cafe | 5,300원 | 아이스 아메리카노 #cafe
→ 종료 코드 0
```

**없는 id 수정 → 종료 코드 3**

```text
$ python -m budget_app update --id TX-000999 --amount 100
[오류] 없는 데이터입니다: id=TX-000999
[힌트] list 또는 search 로 id 를 확인하세요.
→ 종료 코드 3
```

```text
$ python -m budget_app delete --id TX-000020
[삭제 완료] id=TX-000020
  TX-000020 | 2026-12-20 | 수입 | allowance | 50,000원 | 이모 용돈 #gift
→ 종료 코드 0
```

**이미 지운 id 다시 삭제 → 없는 데이터**

```text
$ python -m budget_app delete --id TX-000020
[오류] 없는 데이터입니다: id=TX-000020
[힌트] list 또는 search 로 id 를 확인하세요.
→ 종료 코드 3
```

## 6. 카테고리 관리 - 사용 중인 카테고리 삭제

```text
$ python -m budget_app category add --name gift
[저장 완료] category=gift
→ 종료 코드 0
```

**이미 있는 카테고리**

```text
$ python -m budget_app category add --name food
[오류] 이미 있는 카테고리입니다: food
[힌트] category list 로 등록된 카테고리를 확인하세요.
→ 종료 코드 1
```

**사용 중(cafe 거래 1건) → 삭제 막힘**

```text
$ python -m budget_app category remove --name cafe
[오류] 'cafe' 카테고리를 쓰는 거래가 1건 있어 삭제할 수 없습니다.
[힌트] 다른 카테고리로 옮기면서 지우려면: category remove --name cafe --replace <대체 카테고리>
→ 종료 코드 1
```

**대체 카테고리로 거래를 옮기고 삭제**

```text
$ python -m budget_app category remove --name cafe --replace food
[이동 완료] 'cafe' 거래 1건 → 'food'
[삭제 완료] category=cafe
→ 종료 코드 0
```

```text
$ python -m budget_app category list
카테고리 9개
카테고리   사용 거래 수
---------  ------------
food                8건
transport           2건
rent                0건
shopping            2건
culture             2건
salary              2건
allowance           2건
etc                 2건
gift                0건
→ 종료 코드 0
```

## 7. 내보내기(export)

**기간 조건 없이 → 사용법 오류**

```text
$ python -m budget_app export --out export.csv
[오류] export 에는 기간 조건이 필요합니다.
[힌트] --month YYYY-MM 또는 --from YYYY-MM-DD --to YYYY-MM-DD 를 함께 쓰세요.
→ 종료 코드 2
```

```text
$ python -m budget_app export --out export.csv --month 2026-12
[완료] export.csv (11 records)  조건: 기간 2026-12-01 ~ 2026-12-31
→ 종료 코드 0
```

**같은 파일에 다시 → 덮어쓰기 보호**

```text
$ python -m budget_app export --out export.csv --month 2026-12
[오류] 파일이 이미 있습니다: export.csv
[힌트] 덮어쓰려면 --force 를 붙이거나 다른 파일 이름을 쓰세요.
→ 종료 코드 1
```

```text
$ cat export.csv
date,type,category,amount,memo,tags
2026-12-01,income,allowance,300000,12월 용돈,
2026-12-02,expense,food,9000,학식,meal
2026-12-04,expense,transport,55000,교통카드 충전,
2026-12-06,expense,shopping,129000,겨울 패딩 (반값 세일),
2026-12-10,expense,food,32000,동기 생일 저녁,"meal,friend"
2026-12-13,expense,culture,45000,콘서트 예매,weekend
2026-12-15,income,salary,450000,편의점 알바,part-time
2026-12-18,expense,food,7200,카페,cafe
2026-12-19,expense,food,12000,점심,meal
2026-12-20,expense,etc,25000,크리스마스 선물,friend
2026-12-21,expense,food,5300,아이스 아메리카노,cafe
```

## 8. 오류 처리 - 스택트레이스 없이 원인 + 힌트, 0 이 아닌 종료 코드

```text
$ python -m budget_app summary --month 2026-13
[오류] 존재하지 않는 월입니다: 2026-13
[힌트] 월은 01~12 사이여야 합니다.
→ 종료 코드 1
```

```text
$ python -m budget_app list --limit 0
[오류] --limit은(는) 1 이상의 정수여야 합니다: '0'
[힌트] 예: 10
→ 종료 코드 1
```

```text
$ python -m budget_app search --from 2026-12-31 --to 2026-12-01
[오류] 시작일(2026-12-31)이 종료일(2026-12-01)보다 늦습니다.
[힌트] --from 은 --to 보다 같거나 이른 날짜여야 합니다.
→ 종료 코드 1
```

```text
$ python -m budget_app search --category travel
[오류] 등록되지 않은 카테고리입니다: travel
[힌트] 등록된 카테고리: food, transport, rent, shopping, culture, salary, allowance, etc, gift / 새로 쓰려면 먼저 category add 로 등록하세요.
→ 종료 코드 3
```

```text
$ python -m budget_app import --from nope.csv
[오류] 가져올 파일이 없습니다: nope.csv
[힌트] 경로를 확인하세요. 예: import --from samples/import_sample.csv
→ 종료 코드 3
```

**없는 명령**

```text
$ python -m budget_app report
사용법: python -m budget_app [-h] [-V] <명령> ...
[오류] 명령/옵션 사용법이 올바르지 않습니다: <명령> 에 쓸 수 없는 값입니다: 'report' (가능한 값: 'add', 'list', 'search', 'summary', 'budget', 'category', 'update', 'delete', 'import', 'export', 'backup', 'recurring')
[힌트] 'python -m budget_app --help' 로 사용 방법과 예시를 확인하세요.
→ 종료 코드 2
```

**입력 도중 끝남(EOF) → 아무것도 저장하지 않음**

```text
$ python -m budget_app add
거래를 추가합니다. (취소: Ctrl+C)
날짜(YYYY-MM-DD, 엔터=오늘): 2026-12-21
타입(income/expense): expense
카테고리 [food, transport, rent, shopping, culture, salary, allowance, etc, gift]: 
[오류] 입력이 끝나 작업을 취소했습니다. 저장된 내용은 없습니다.
[힌트] 다시 실행해서 끝까지 입력해 주세요.
→ 종료 코드 1
```

## 9. 보너스: 백업 · 반복 내역 · 시간 측정

```text
$ python -m budget_app backup
[백업 완료] data\backups\backup-20261226-211247 (파일 4개, 3,253 B)
→ 종료 코드 0
```

```text
$ python -m budget_app recurring add
반복 규칙을 등록합니다. (취소: Ctrl+C)
매월 며칠(1~31): 25
타입(income/expense): income
카테고리 [food, transport, rent, shopping, culture, salary, allowance, etc, gift]: salary
금액(양수): 450000
메모(선택): 알바 월급
태그(쉼표로 구분, 없으면 엔터): part-time
[저장 완료] id=RC-0001 (매월 25일 수입 salary 450,000원)
→ 종료 코드 0
```

**31일 규칙 → 짧은 달에는 말일**

```text
$ python -m budget_app recurring add
반복 규칙을 등록합니다. (취소: Ctrl+C)
매월 며칠(1~31): 31
타입(income/expense): expense
카테고리 [food, transport, rent, shopping, culture, salary, allowance, etc, gift]: rent
금액(양수): 350000
메모(선택): 월세
태그(쉼표로 구분, 없으면 엔터): 
[저장 완료] id=RC-0002 (매월 31일 지출 rent 350,000원)
→ 종료 코드 0
```

```text
$ python -m budget_app recurring apply --month 2027-02
  [생성] TX-000022 | 2027-02-25 | 수입 | salary | 450,000원 | 알바 월급 #part-time
  [생성] TX-000023 | 2027-02-28 | 지출 | rent | 350,000원 | 월세
[완료] 2027-02 반복 내역 created=2, skipped=0
→ 종료 코드 0
```

**같은 달에 다시 적용 → 중복 생성 안 함**

```text
$ python -m budget_app recurring apply --month 2027-02
  [건너뜀] RC-0001 salary 450,000원 - 이미 이 달에 생성됨
  [건너뜀] RC-0002 rent 350,000원 - 이미 이 달에 생성됨
[완료] 2027-02 반복 내역 created=0, skipped=2
→ 종료 코드 0
```

**환경변수 `BUDGET_TIMING=1` → `@timed` 데코레이터가 걸린 시간을 보여 줌**

```text
$ BUDGET_TIMING=1 python -m budget_app summary --month 2027-02
[시간] 월별 요약: 0.9ms
[2027-02 월별 요약] 거래 2건
총 수입 : 450,000원
총 지출 : 350,000원
잔액    : 100,000원
예산 미설정  (설정: budget set --month 2027-02 --amount <금액>)
전월(2027-01) 대비: 비교할 전월 기록이 없습니다.

지출 TOP 1
1) rent  350,000원  100.0%  ■■■■■■■■■■■■■■■■■■■■
→ 종료 코드 0
```

```text
$ python -m budget_app backup --list
백업 이름 (최신순)      파일     크기
----------------------  ----  -------
backup-20261226-211247   4개  3,253 B
→ 종료 코드 0
```

## 10. 저장 파일 (data 폴더)

저장 폴더 구조 (JSONL: 한 줄 = 거래/카테고리/예산 1건)

```text
data/app.log
data/backups/
data/budgets.jsonl
data/categories.jsonl
data/meta.json
data/recurring.jsonl
data/transactions.jsonl
```

```text
$ head -n 3 data/transactions.jsonl   … (총 22줄)
{"id":"TX-000001","type":"income","date":"2026-11-01","amount":300000,"category":"allowance","memo":"11월 용돈","tags":[]}
{"id":"TX-000002","type":"expense","date":"2026-11-03","amount":8500,"category":"food","memo":"학식","tags":["meal"]}
{"id":"TX-000003","type":"expense","date":"2026-11-05","amount":55000,"category":"transport","memo":"교통카드 충전","tags":[]}
```

```text
$ head -n 3 data/categories.jsonl   … (총 9줄)
{"name":"food","created_at":"2026-12-26T21:12:41"}
{"name":"transport","created_at":"2026-12-26T21:12:41"}
{"name":"rent","created_at":"2026-12-26T21:12:41"}
```

```text
$ head -n 2 data/budgets.jsonl
{"month":"2026-11","amount":200000,"updated_at":"2026-12-26T21:12:43"}
{"month":"2026-12","amount":300000,"updated_at":"2026-12-26T21:12:43"}
```

```text
$ head -n 1 data/meta.json
{"last_rule": 2, "last_tx": 23}
```

```text
$ head -n 2 data/recurring.jsonl
{"id":"RC-0001","day":25,"type":"income","category":"salary","amount":450000,"memo":"알바 월급","tags":["part-time"]}
{"id":"RC-0002","day":31,"type":"expense","category":"rent","amount":350000,"memo":"월세","tags":[]}
```

```text
$ tail -n 6 data/app.log   … (총 41줄)
2026-12-26T21:12:47 | OK   | 0 | 0.009s | recurring action=add
2026-12-26T21:12:47 | OK   | 0 | 0.008s | recurring action=add
2026-12-26T21:12:47 | OK   | 0 | 0.010s | recurring action=apply month=2027-02
2026-12-26T21:12:48 | OK   | 0 | 0.003s | recurring action=apply month=2027-02
2026-12-26T21:12:48 | OK   | 0 | 0.003s | summary month=2027-02 top=3
2026-12-26T21:12:48 | OK   | 0 | 0.003s | backup show_list=True
```
