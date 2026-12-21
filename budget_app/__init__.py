"""나만의 용돈 기입장 - 파일(JSONL) 기반 콘솔 가계부.

계층 구조
    models      데이터 구조(Transaction 등)와 값 규칙
    validators  사용자가 입력한 문자열 → 올바른 값으로 바꾸는 함수
    storage     파일 입출력(JSONL 스트리밍 읽기, 추가, 원자적 재작성)
    services    기능 규칙(추가·검색·요약·예산·카테고리)
    commands    명령어별 CLI(입력 받기 → 서비스 호출 → 출력)
"""

__version__ = "1.0.0"
