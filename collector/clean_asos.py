"""적재된 asos_hourly를 물리 규칙(R1~R6)으로 정리해 asos_hourly_clean 테이블을 만든다 (공통 모듈 kmacore.asos 사용)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kmacore import asos  # noqa: E402


def main():
    with asos.connect() as conn:
        df = pd.read_sql(f"SELECT * FROM {asos.TABLE}", conn)
        out, log = asos.clean(df)
        out = out[asos.CORE]
        out.to_sql(asos.CLEAN, conn, if_exists="replace", index=False)
        conn.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS ux_{asos.CLEAN} ON {asos.CLEAN} (STN, TM)")
        conn.commit()

    print(f"{asos.CLEAN}: {len(out)}행 저장\n")
    print("=== 규칙별 처리 건수 ===")
    for k, v in log.items():
        print(f"{k}: {v}")
    print("\n=== RN_STATUS ===")
    print(out["RN_STATUS"].value_counts().to_string())
    print("\n=== 정리 후 결측 비율(%) ===")
    miss = (out.isna().mean() * 100).round(1)
    print(miss[miss > 0].sort_values(ascending=False).to_string())
    print("\n=== 정리 후에도 값이 정확히 -9.0인 개수 (기온류) ===")
    print({c: int((out[c] == -9.0).sum()) for c in asos.TEMP_COLS})
    print(f"\n기온(TA) 범위: {out['TA'].min()} ~ {out['TA'].max()}")


if __name__ == "__main__":
    main()
