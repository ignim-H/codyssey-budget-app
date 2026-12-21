# 나만의 용돈 기입장 (budget_app)

파일(JSONL)에 저장하는 콘솔 가계부. 표준 라이브러리만 사용 (Python 3.10 이상).

## 실행

```bash
python -m budget_app --help
```

## 진행 상황

- [x] 프로젝트 뼈대: 패키지 구조, 오류/종료 코드, 공통 데코레이터, CLI 진입점
- [ ] 데이터 모델 · 입력 검증
- [ ] JSONL 저장소 (제너레이터 스트리밍)
- [ ] 서비스 + 명령 (add / list / search / summary / budget / category)
- [ ] update / delete
- [ ] import / export
- [ ] 보너스 (백업, 반복 내역, 표 정렬)
- [ ] README 정리
