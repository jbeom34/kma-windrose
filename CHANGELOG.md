# 변경 이력

이 프로젝트의 버전별 변경 내역입니다. 최신 버전이 위에 있습니다.
형식은 [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/)를 참고했습니다.

## [Unreleased]
### 문서
- 저장소를 GitHub 조직 [kma-develop](https://github.com/kma-develop)으로 옮김. 예전 주소(`jbeom34/kma-windrose`)도 새 주소로 자동 연결됨
- 폴더 구조 표의 kma-anomaly에 새 주소 링크 추가
- 실행 방법 첫 줄에 내려받기(`git clone`) 추가
- 주석·문서에서 이 저장소와 관계없는 프로그램 언급을 정리(코드 동작은 그대로)

## [v1.2] - 2026-12-04
### 추가
- 공통 모듈 `kmacore/` (kma-anomaly와 같은 파일): 수집·적재·정리, 기상청 바람장미 기준·분포 비교·계단 탐지(`windstd`), 지점정보, 공통 화면
- 지점 이름을 API허브 지점정보에서 받아 표시 (`python -m kmacore.stations`, 한 번만). 예전에는 4곳만 코드에 적혀 있었음
### 변경
- '보고서 다시 만들기'를 POST로 바꾸고, 계산은 한 번에 하나만(겹치면 "다른 보고서를 만드는 중" 안내), 계산 중에는 버튼을 잠금
- 그래프 라이브러리(Chart.js 4.4.1)를 저장소에 넣어 인터넷 없이도 동작
- 화면을 공통 디자인으로(kma-anomaly와 같은 색·글꼴, 어두운 화면 지원), 스크립트를 `web/app.js`로 분리
- 경로를 실행 폴더가 아니라 저장소 기준으로. kma-anomaly DB 위치는 `KMA_ANOMALY_DB` 환경변수로
### 삭제 (경량화, 사용자 승인)
- 탐색 단계 스크립트 12개: `anomaly.py`, `anomaly_rot.py`, `changepoint.py`, `explore_qc.py`, `explore_qc2.py`, `inspect_wind.py`, `pair_offset.py`, `rotation_test.py`, `run_table.py`, `station_offsets.py`, `step_timeline.py`, `yearly_profile.py` — 쓰던 계산은 모두 `wr_lib.py`·`report.py`에 들어 있음
### 보안
- 화면 보안 헤더(CSP 등), 다시 만들기 요청은 JSON·같은 출처만 받음, 주소 값 범위 확인

## [v1.1] - 2026-12-04
### 변경
- 분포 차이를 Jensen-Shannon 거리 대신 **출현빈도 차이(%p, 총변동거리)**로 계산. 기상청 바람장미가 출현빈도(%)로 표시하므로 같은 단위로 읽을 수 있게 함
- 회전량 추정은 출현빈도 차이 제곱합 최소로 계산 (총변동거리로 고르면 소수 칸 회전 추정이 거칠어짐: 가상 시험 400회 평균 오차 6.9° → 5.9°)
- 월별 판정 표에 '차이%p' 열 추가
- 풍속 계급·정온·16방위는 이미 기상자료개방포털 바람장미 기준과 같음(변경 없음). README에 기준 표 추가
### 주의
- 판정 지표가 바뀌어 기존 보고서의 거리비·순위가 조금 달라질 수 있습니다. `python src/report.py <지점> 2026 --refresh`로 다시 만들어 주세요
- 탐색 단계 스크립트(`anomaly.py`, `anomaly_rot.py`, `changepoint.py`, `rotation_test.py`)는 예전 지표 그대로 두었습니다
### 문서
- 만든 이유, 기술 스택, 패치 내역 항목을 README에 추가
- 실행 예시의 지점 번호를 `<지점번호>`로 바꿔 사례 지점이 드러나지 않게 함
- `CHANGELOG.md` 추가, `.gitignore`에 DB·로그 확장자 보강
### 정리
- 이미지 파일 권한 정리

## [v1.0] - 2026-11-26
### 추가
- 풍향 코드 변환표(36 눈금으로 환산된 16방위 17개 코드)와 월별 바람장미 집계(정온 + 16방위 × 풍속 4계급)
- 풍향 오자료 규칙 탐색, 월별 관측 품질 표(정온 비율 증감, 풍속 0 지속, 같은 방위 고착, 자료 부족)
- 월별 특이점 판정: Jensen-Shannon 거리, 기준 연도 leave-one-out 비교, 원인 칸(z ≥ 3, 차이 ≥ 2%p) 표시
- 관측 계통 변화 진단: 인접 지점 비교, 반월 비교, 연도별 프로필, 방위 회전 테스트, 지점 쌍 풍향 차이, 주 단위 계단 탐지
- 작업 이력 파일 형식(`config/maintenance.example.csv`)과, 작업 이력과 일치할 때만 하는 방위 회전 보정 후 재판정
- 기준 기간 안의 장비 교체 경고
- 통합 보고서(`src/report.py`, Markdown·JSON)와 공통 함수(`src/wr_lib.py`)
- 웹 화면(FastAPI + Chart.js), 주별 그래프의 이동평균·계단 평균선
### 검증
- 한 지점의 2025년 연간, 2026년 1~10월 집계표가 기상자료개방포털 바람장미 CSV와 모든 칸에서 일치
