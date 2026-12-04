"""ASOS 시간자료를 연도별 파일로 받아 data/raw에 저장한다 (공통 모듈 kmacore.asos 사용).

사용법: python collector/fetch_asos_hourly.py [지점번호] [시작연도] [종료연도]
예:     python collector/fetch_asos_hourly.py 159 2015 2025
지점번호를 빼면 .env의 KMA_STN(없으면 159). 이미 받은 연도는 건너뛰므로 다시 실행하면 이어서 받는다.
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kmacore import asos  # noqa: E402


def main():
    last_full = date.today().year - 1
    stn = int(sys.argv[1]) if len(sys.argv) > 1 else asos.default_station()
    y1 = int(sys.argv[2]) if len(sys.argv) > 2 else 2015
    y2 = int(sys.argv[3]) if len(sys.argv) > 3 else last_full
    if y2 > last_full:
        raise SystemExit(f"종료연도는 {last_full}년까지만 가능합니다(진행 중인 연도는 제외).")
    for year in range(y1, y2 + 1):
        if not asos.fetch_year(stn, year):
            break


if __name__ == "__main__":
    main()
