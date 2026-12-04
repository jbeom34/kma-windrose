"""지점 이름·위치: 기상청 API허브 지점정보(stn_inf.php, inf=SFC)를 한 번 받아 data/stations.json에 보관.

python -m kmacore.stations   # 받아서 저장 (인증키 필요, 1회 호출)
이름을 못 찾으면 지점번호를 그대로 보여 줍니다.
"""
import json
import math
from datetime import datetime

from . import asos

URL = "https://apihub.kma.go.kr/api/typ01/url/stn_inf.php"


def cache_path():
    return asos.db_path().parent / "stations.json"


def parse(text):
    """stn_inf.php 응답 → {지점번호: {"name", "lon", "lat", "ht"}} (공백 구분, 11번째 칸이 한글 지점명)"""
    out = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        t = line.split()
        if len(t) < 11 or not t[0].isdigit():
            continue
        try:
            out[int(t[0])] = {"name": t[10], "lon": float(t[1]), "lat": float(t[2]), "ht": float(t[4])}
        except ValueError:
            continue
    return out


def fetch():
    import requests
    key = asos.auth_key()
    if not key:
        raise SystemExit(".env 파일에 KMA_AUTH_KEY가 없습니다.")
    r = requests.get(URL, params={"inf": "SFC", "stn": "", "tm": datetime.now().strftime("%Y%m%d%H%M"),
                                  "help": 0, "authKey": key}, timeout=60)
    if r.status_code != 200:
        raise SystemExit(f"지점정보를 받지 못했습니다 (HTTP {r.status_code}).")
    raw = r.content
    for enc in ("utf-8", "cp949"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    st = parse(text)
    if not st:
        raise SystemExit("지점정보 형식을 읽지 못했습니다.")
    p = cache_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({str(k): v for k, v in st.items()}, ensure_ascii=False), encoding="utf-8")
    print(f"지점 {len(st)}곳 저장 -> {p}")
    return st


def load():
    p = cache_path()
    if not p.exists():
        return {}
    try:
        return {int(k): v for k, v in json.loads(p.read_text(encoding="utf-8")).items()}
    except (ValueError, OSError):
        return {}


def name_of(stn, table=None):
    st = (table if table is not None else load()).get(int(stn))
    return st["name"] if st else str(stn)


def dist_km(a, b):
    """두 지점({"lon","lat"}) 사이 거리(km)."""
    r = 6371.0
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp, dl = p2 - p1, math.radians(b["lon"] - a["lon"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


if __name__ == "__main__":
    fetch()
