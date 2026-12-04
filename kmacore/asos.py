"""기상청 API허브 ASOS 시간자료(kma_sfctm3) 수집·적재·결측 정리.

kma-anomaly와 kma-windrose가 같은 파일을 씁니다. 경로는 저장소 최상위 기준이며
환경변수 KMA_DB(DB 파일), KMA_RAW_DIR(원자료 폴더)로 바꿀 수 있습니다.
인증키는 .env의 KMA_AUTH_KEY에서 읽으며 화면·로그에 절대 출력하지 않습니다.
"""
import os
import sqlite3
import time
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "https://apihub.kma.go.kr/api/typ01/url/kma_sfctm3.php"
CHUNK_DAYS = 30            # 한 번에 요청 가능한 최대 기간


def load_env():
    """저장소 최상위의 .env를 읽음 (python-dotenv가 있으면 사용)."""
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        p = ROOT / ".env"
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())


def db_path():
    return Path(os.environ.get("KMA_DB") or ROOT / "data" / "kma.db")


def raw_dir():
    return Path(os.environ.get("KMA_RAW_DIR") or ROOT / "data" / "raw")


def auth_key():
    load_env()
    return os.environ.get("KMA_AUTH_KEY")


def default_station():
    """기본 지점: 환경변수 KMA_STN, 없으면 159(부산)."""
    load_env()
    try:
        return int(os.environ.get("KMA_STN") or 159)
    except ValueError:
        return 159


# ---------------------------------------------------------------- 수집
def chunks(start, end, days=CHUNK_DAYS):
    cur = start
    while cur <= end:
        last = min(cur + timedelta(days=days - 1), end)
        yield cur, last
        cur = last + timedelta(days=1)


def fetch(stn, tm1, tm2, tries=5, timeout=90):
    """성공하면 응답 줄 목록, 실패하면 None. 오류 메시지에 인증키가 나오지 않게 주소는 출력하지 않음."""
    import requests
    key = auth_key()
    if not key:
        raise SystemExit(".env 파일에 KMA_AUTH_KEY가 없습니다.")
    params = {"tm1": tm1, "tm2": tm2, "stn": stn, "help": 1, "authKey": key}
    err = ""
    for n in range(1, tries + 1):
        try:
            r = requests.get(URL, params=params, timeout=timeout)
            if r.status_code == 200:
                lines = r.text.splitlines()
                if any(x.strip() and not x.startswith("#") for x in lines):
                    return lines
                err = f"자료 없음: {r.text[:200]}"
            else:
                err = f"HTTP {r.status_code}: {r.text[:200]}"
        except requests.RequestException as e:
            err = type(e).__name__
        print(f"  재시도 {n}/{tries}: {err}")
        time.sleep(3 * n)
    return None


def fetch_period(stn, start, end, out_path, pause=0.5):
    """start~end(날짜) 시간자료를 받아 out_path에 저장. 한 구간이라도 실패하면 저장하지 않고 False."""
    header, rows = [], []
    for a, b in chunks(start, end):
        lines = fetch(stn, f"{a:%Y%m%d}0000", f"{b:%Y%m%d}2300")
        if lines is None:
            print(f"{a}~{b} 구간을 받지 못해 중단합니다. 기존 파일은 그대로 둡니다.")
            return False
        if not header:
            header = [x for x in lines if x.startswith("#")]
        rows += [x for x in lines if x.strip() and not x.startswith("#")]
        time.sleep(pause)            # 서버 부담을 줄이기 위한 대기
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(header + rows) + "\n", encoding="utf-8")
    expected = ((end - start).days + 1) * 24
    note = "" if len(rows) == expected else f"  [주의] 예상 {expected}행과 다름"
    print(f"{start} ~ {end}: {len(rows)}행 저장{note} -> {out_path.name}")
    return True


def fetch_year(stn, year):
    path = raw_dir() / f"asos_hourly_{stn}_{year}0101_{year}1231.txt"
    if path.exists():
        print(f"{year}: 이미 있음, 건너뜀")
        return True
    return fetch_period(stn, date(year, 1, 1), date(year, 12, 31), path)


def fetch_recent(stn):
    """올해 1월 1일부터 어제까지 (실행할 때마다 덮어씀)."""
    today = date.today()
    start, end = date(today.year, 1, 1), today - timedelta(days=1)
    if end < start:
        raise SystemExit("받을 최근 자료가 없습니다(새해 첫날).")
    return fetch_period(stn, start, end, raw_dir() / f"asos_hourly_{stn}_recent.txt")


# ---------------------------------------------------------------- 적재
TABLE = "asos_hourly"
# 파일 헤더의 컬럼 순서(46개)와 같은 순서로 붙인 이름
COLS = [
    "TM", "STN", "WD", "WS", "GST_WD", "GST_WS", "GST_TM", "PA", "PS", "PT",
    "PR", "TA", "TD", "HM", "PV", "RN", "RN_DAY", "RN_JUN", "RN_INT",
    "SD_HR3", "SD_DAY", "SD_TOT", "WC", "WP", "WW", "CA_TOT", "CA_MID",
    "CH_MIN", "CT", "CT_TOP", "CT_MID", "CT_LOW", "VS", "SS", "SI", "ST_GD",
    "TS", "TE_005", "TE_01", "TE_02", "TE_03", "ST_SEA", "WH", "BF", "IR", "IX",
]
TEXT_COLS = ["WW", "CT"]                      # 결측이 '-'인 문자 컬럼
KEEP_RAW = ["TA", "TD", "PR", "TS", "TE_005", "TE_01", "TE_02", "TE_03"]  # 음수 가능 -> -9.0 자동변환 안 함
HEAD_N, TAIL_N = 24, 21                       # WW 앞 24개, 뒤 21개 컬럼은 고정


def parse_line(line):
    """한 줄을 46개 값으로 나눈다. WW는 공백이 있어도 가운데 부분을 합쳐서 처리."""
    t = line.split()
    if len(t) < len(COLS):
        return None
    ww = " ".join(t[HEAD_N:len(t) - TAIL_N])
    return t[:HEAD_N] + [ww] + t[-TAIL_N:]


def load_file(path):
    import pandas as pd
    rows, bad = [], 0
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        row = parse_line(line)
        if row is None:
            bad += 1
        else:
            rows.append(row)
    df = pd.DataFrame(rows, columns=COLS)
    df["TM"] = pd.to_datetime(df["TM"], format="%Y%m%d%H%M").dt.strftime("%Y-%m-%d %H:%M:%S")
    num_cols = [c for c in COLS if c not in TEXT_COLS and c != "TM"]
    df[num_cols] = df[num_cols].apply(pd.to_numeric, errors="coerce")
    to_mask = [c for c in num_cols if c not in KEEP_RAW and c != "STN"]
    df[to_mask] = df[to_mask].mask(df[to_mask] == -9)       # -9, -9.0, -9.00 -> 결측
    df[TEXT_COLS] = df[TEXT_COLS].mask(df[TEXT_COLS] == "-")  # '-' -> 결측
    return df, bad


def save(df, conn):
    exists = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (TABLE,)).fetchone()
    if exists:  # 같은 지점·기간을 다시 넣어도 중복되지 않게 먼저 지운다
        for stn in df["STN"].unique():
            sub = df[df["STN"] == stn]
            conn.execute(f"DELETE FROM {TABLE} WHERE STN=? AND TM BETWEEN ? AND ?",
                         (int(stn), sub["TM"].min(), sub["TM"].max()))
    df.to_sql(TABLE, conn, if_exists="append", index=False)
    conn.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS ux_{TABLE} ON {TABLE} (STN, TM)")
    conn.commit()


def connect(readonly=False):
    p = db_path()
    if readonly:
        return sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    p.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(p)


# ---------------------------------------------------------------- 결측 정리 (R1~R6)
CLEAN = "asos_hourly_clean"
TEMP_COLS = ["TA", "TD", "TS", "TE_005", "TE_01", "TE_02", "TE_03"]
CORE = ["TM", "STN", "WD", "WS", "PA", "PS", "PR", "TA", "TD", "HM", "PV",
        "RN", "RN_STATUS", "WS_SUSPECT", "CA_TOT", "VS", "SS", "SI",
        "TS", "TE_005", "TE_01", "TE_02", "TE_03"]


def dewpoint(ta, hm):
    """기온(℃)과 상대습도(%)로 이슬점(℃)을 계산한다 (Magnus 식)."""
    import numpy as np
    hm = hm.where(hm > 0)
    g = np.log(hm / 100) + 17.62 * ta / (243.12 + ta)
    return 243.12 * g / (17.62 - g)


def mark_ws_persistence(df, min_run=8):
    """R6: 풍속 0이 min_run시간 이상 연속된 시각을 관측 의심(1)으로 표시한다. 값은 유지."""
    import pandas as pd
    df = df.sort_values(["STN", "TM"]).reset_index(drop=True)
    t = pd.to_datetime(df["TM"])
    zero = df["WS"] == 0
    new_run = ((zero != zero.shift()) | (df["STN"] != df["STN"].shift())
               | (t.diff() != pd.Timedelta(hours=1)))   # 빠진 시각 앞뒤는 이어 붙이지 않음
    run_len = zero.groupby(new_run.cumsum()).transform("sum")
    df["WS_SUSPECT"] = (zero & (run_len >= min_run)).astype(int)
    return df


def clean(df):
    import numpy as np
    df = df.copy()
    log = {}
    # R1: -99 계열은 결측 코드 (기온류가 -90℃ 이하일 수 없음)
    for c in TEMP_COLS:
        m = df[c] <= -90
        log[f"R1  {c}: -99 계열 -> 결측"] = int(m.sum())
        df.loc[m, c] = np.nan
    # R2: 이슬점 -9.0은 기온·습도로 계산한 값과 맞으면 실제값, 아니면 결측
    m = df["TD"] == -9.0
    diff = (df["TD"] - dewpoint(df["TA"], df["HM"])).abs()
    real = m & (diff <= 1.0)
    log["R2  TD -9.0 중 실제값(계산 이슬점과 1도 이내, 유지)"] = int(real.sum())
    log["R2  TD -9.0 중 결측 처리"] = int((m & ~real).sum())
    df.loc[m & ~real, "TD"] = np.nan
    # R3: 지면온도 -9.0인데 기온이 0도 이상이면 결측
    m = (df["TS"] == -9.0) & (df["TA"] >= 0)
    log["R3  TS -9.0 (기온 0도 이상) -> 결측"] = int(m.sum())
    df.loc[m, "TS"] = np.nan
    # R4: 기압변화량(PR)은 3시간 간격 관측이라 나머지 시각은 -9.0(결측)
    m = df["PR"] == -9.0
    log["R4  PR -9.0 -> 결측"] = int(m.sum())
    df.loc[m, "PR"] = np.nan
    # R5: 강수. IR=3(무강수)이면 RN을 0으로 채우고 상태를 기록
    log["참고  IR=3(무강수)인데 RN>0인 행"] = int(((df["IR"] == 3) & (df["RN"] > 0)).sum())
    log["참고  IR=4인데 RN 값이 있는 행"] = int(((df["IR"] == 4) & df["RN"].notna()).sum())
    log["참고  그중 RN>0인 행"] = int(((df["IR"] == 4) & (df["RN"] > 0)).sum())
    df["RN_STATUS"] = np.where(df["RN"].notna(), "관측", np.where(df["IR"] == 3, "무강수", "불명"))
    df.loc[df["RN_STATUS"] == "무강수", "RN"] = 0.0
    # R6: 지속성 검사. 풍속 0이 8시간 이상 이어지면 관측 의심으로 표시(값은 유지)
    df = mark_ws_persistence(df)
    log["R6  풍속 0 연속 8시간 이상 -> 관측 의심 표시(시간 수)"] = int(df["WS_SUSPECT"].sum())
    return df, log
