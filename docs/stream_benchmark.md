# 스트리밍 처리 측정

측정: 거래 **100,000건** (파일 14.0 MB) · Python 3.12.10 · Windows · `python scripts/stream_benchmark.py` 로 직접 다시 잴 수 있음

| 작업 | 제너레이터 스트리밍 (이 프로그램) | 전체를 리스트로 읽기 | 메모리 차이 |
| --- | --- | --- | --- |
| `list --limit 5` | **0.32 MB** · 2.09s | 76.9 MB · 2.17s | 약 244배 |
| `summary --month 2023-06` | **0.06 MB** · 2.27s | 76.9 MB · 2.23s | 약 1370배 |
| `search --category culture (금액 9만 이상)` | **0.84 MB** · 1.70s | 76.9 MB · 1.77s | 약 91배 |
