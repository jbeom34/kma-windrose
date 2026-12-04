"""올해 1월 1일부터 어제까지의 ASOS 시간자료를 받아 data/raw에 저장한다(실행할 때마다 덮어씀).

사용법: python collector/fetch_recent.py [지점번호]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kmacore import asos  # noqa: E402

if __name__ == "__main__":
    stn = int(sys.argv[1]) if len(sys.argv) > 1 else asos.default_station()
    if not asos.fetch_recent(stn):
        raise SystemExit(1)
