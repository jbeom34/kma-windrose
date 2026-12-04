"""kmacore: kma-anomaly·kma-windrose가 함께 쓰는 공통 모듈.

두 저장소에 **같은 파일**로 들어 있습니다. 한쪽을 고치면 다른 쪽에도 그대로 복사하세요
(`python -m kmacore.selfcheck`가 판 번호와 내용 지문을 보여 줍니다).

- asos.py    : 기상청 API허브 ASOS 시간자료 수집·적재·결측 정리(R1~R6)
- windstd.py : 기상청 바람장미 기준(정온·16방위·풍속 4계급)과 분포 비교 계산
- web/       : 공통 화면 디자인(common.css)과 그래프 라이브러리(Chart.js, 인터넷 없이 동작)
"""
VERSION = "1.0.0"
