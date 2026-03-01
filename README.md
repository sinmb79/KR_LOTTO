# Lotto MVP (취미/테스트용)

오락/데이터 탐색용 로또 추천기 시제품입니다.

## 기능
- 추천 모드 3개
  - 완전 랜덤
  - 통계 가중 랜덤
  - 사용자 조건 랜덤
- 탭 UI
  - 랜딩(소개)
  - 추천기
  - 통계
  - 백테스트
- 추천 결과 저장(JSONL), 공유 텍스트, CSV 다운로드
- 공유 페이지(저장된 추천 조회)
- 간단 이벤트 로그(JSONL)
- 과거 데이터 통계(번호 빈도, 합계 분포)
- 간단 백테스트(오락용)

## 가장 쉬운 실행 방법 (Windows)
1. `setup_windows.bat` 더블클릭 (처음 1회)
2. `run_app.bat` 더블클릭 (추천기 실행)
3. `run_analytics.bat` 더블클릭 (분석 대시보드 실행)

## 수동 실행
```bash
pip install -r prototypes/lotto_mvp/requirements.txt
streamlit run prototypes/lotto_mvp/app.py
```

분석 대시보드 실행:
```bash
streamlit run prototypes/lotto_mvp/analytics.py
```

## 데이터 형식
기본 CSV 경로: `prototypes/lotto_mvp/data/lotto_history_sample.csv`

필수 컬럼:
- draw_no (회차)
- n1,n2,n3,n4,n5,n6 (당첨번호)
- bonus (선택)
- date (선택)

## 출력 파일
- `prototypes/lotto_mvp/outputs/saved_sets.jsonl` : 저장된 추천 세트
- `prototypes/lotto_mvp/outputs/events.jsonl` : 방문/클릭 이벤트 로그

## 주의
- 당첨 확률 향상 보장 없음
- 오락/학습용
