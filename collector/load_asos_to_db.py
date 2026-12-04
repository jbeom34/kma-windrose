"""data/raw의 ASOS 시간자료 텍스트를 읽어 결측을 정리하고 SQLite에 저장한다 (공통 모듈 kmacore.asos 사용).

사용법: python collector/load_asos_to_db.py [파일 ...]   (파일을 빼면 data/raw/*.txt 전부)
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kmacore import asos  # noqa: E402


def report(conn):
    df = pd.read_sql(f"SELECT * FROM {asos.TABLE}", conn)
    print("\n=== 검증 ===")
    print(f"총 행 수: {len(df)}")
    print(f"지점: {sorted(df['STN'].unique().tolist())}")
    print(f"기간: {df['TM'].min()} ~ {df['TM'].max()}")
    miss = (df.isna().mean() * 100).round(1)
    miss = miss[miss > 0].sort_values(ascending=False)
    print("\n결측 비율(%) - 결측이 있는 컬럼만:")
    print(miss.to_string())
    print("\n원본 유지 컬럼 중 값이 정확히 -9.0인 행 수 (결측인지 실제값인지 확인 필요):")
    for c in asos.KEEP_RAW:
        print(f"  {c}: {(df[c] == -9.0).sum()}")
    print(f"\n기온(TA) 범위: {df['TA'].min()} ~ {df['TA'].max()}")


def main():
    paths = [Path(p) for p in sys.argv[1:]] or sorted(asos.raw_dir().glob("*.txt"))
    if not paths:
        raise SystemExit("data/raw에 읽을 .txt 파일이 없습니다.")
    with asos.connect() as conn:
        for p in paths:
            df, bad = asos.load_file(p)
            asos.save(df, conn)
            print(f"{p.name}: {len(df)}행 저장 (형식이 다른 줄 {bad}개 건너뜀)")
        report(conn)


if __name__ == "__main__":
    main()
