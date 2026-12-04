"""바람장미 특이점 웹 서버.
실행(저장소 최상위 폴더에서): uvicorn app.main:app --host 127.0.0.1 --port 8001
"""
import json
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, Path as P, Request
from fastapi.responses import FileResponse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
import wr_lib as L  # noqa: E402
from kmacore import stations  # noqa: E402

KMACORE_WEB = ROOT / "kmacore" / "web"
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"),
}
# 보고서 계산은 한 번에 하나만 (새로 고침을 여러 번 눌러도 계산이 겹치지 않음)
REPORT_LOCK = threading.Lock()
app = FastAPI(title="바람장미 특이점")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    for k, v in SECURITY_HEADERS.items():
        resp.headers.setdefault(k, v)
    return resp


def report_path(stn, year):
    return ROOT / "reports" / f"{stn}_{year}.json"


def shape(t):
    """65칸 비율 -> 정온 비율(%)과 풍속 계급별 16방위 비율(%)."""
    return {"calm": round(float(t[0]) * 100, 2),
            "speeds": [[round(float(t[1 + k * 4 + s]) * 100, 2) for k in range(16)] for s in range(4)]}


def build_report(stn, year, refresh):
    """보고서를 만듦. 다른 계산이 돌고 있으면 기다리지 않고 바로 알려 줌."""
    if not REPORT_LOCK.acquire(blocking=False):
        raise HTTPException(409, "다른 보고서를 만드는 중입니다. 잠시 뒤 다시 눌러 주세요.")
    try:
        cmd = [sys.executable, "src/report.py", str(stn), str(year)] + (["--refresh"] if refresh else [])
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=900)
        if r.returncode != 0:
            raise HTTPException(500, f"보고서 생성 실패: {(r.stderr or r.stdout)[-500:]}")
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "보고서 생성이 15분을 넘어 멈췄습니다.")
    finally:
        REPORT_LOCK.release()


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(ROOT / "web" / "index.html")


@app.get("/app.js", include_in_schema=False)
def app_js():
    return FileResponse(ROOT / "web" / "app.js", media_type="application/javascript")


@app.get("/kmacore/{name}", include_in_schema=False)
def kmacore_web(name: str):
    """공통 화면 파일(common.css, chart.umd.js)만 줌."""
    if name not in ("common.css", "chart.umd.js"):
        raise HTTPException(404)
    return FileResponse(KMACORE_WEB / name)


@app.get("/api/stations")
def station_list():
    """지점 이름은 API허브 지점정보(python -m kmacore.stations로 한 번 받음), 없으면 번호."""
    names = stations.load()
    return [{"stn": s, "name": stations.name_of(s, names)} for s in L.available_stations()]


@app.get("/api/report/{stn}/{year}")
def report(stn: int = P(..., ge=1, le=99999), year: int = P(..., ge=2000, le=2100)):
    path = report_path(stn, year)
    if not path.exists():
        build_report(stn, year, refresh=False)
    return json.loads(path.read_text(encoding="utf-8"))


@app.post("/api/report/{stn}/{year}/refresh")
def report_refresh(request: Request, stn: int = P(..., ge=1, le=99999), year: int = P(..., ge=2000, le=2100)):
    """월별 집계·QC부터 다시 만듦 (화면의 '보고서 다시 만들기').
    다른 사이트가 몰래 계산을 시키지 못하게 JSON 요청이고 Origin이 이 서버일 때만 받음."""
    ctype = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    origin = (request.headers.get("origin") or "").rstrip("/")
    if ctype != "application/json" or (origin and origin != f"{request.url.scheme}://{request.url.netloc}"):
        raise HTTPException(403, "허용되지 않은 요청입니다.")
    build_report(stn, year, refresh=True)
    return json.loads(report_path(stn, year).read_text(encoding="utf-8"))


@app.get("/api/rose/{stn}/{year}/{month}")
def rose(stn: int = P(..., ge=1, le=99999), year: int = P(..., ge=2000, le=2100), month: int = P(..., ge=1, le=12)):
    if not L.has_monthly(stn):
        raise HTTPException(404, "월별 집계가 없습니다. 보고서를 먼저 만드세요.")
    p, lab = L.load_month_matrix(stn)
    if (year, month) not in p.index:
        raise HTTPException(404, "해당 달 자료가 없습니다")
    good = L.good_years(p, lab, year, month)
    t = p.loc[(year, month)].values
    out = {"stn": stn, "year": year, "month": month, "base_years": good, "dirs": L.DIR_NAMES,
           "raw": shape(t), "corrected": None, "correction_deg": 0.0,
           "base": shape(np.array([p.loc[(y, month)].values for y in good]).mean(axis=0)) if good else None}
    path = report_path(stn, year)
    if path.exists():
        c = json.loads(path.read_text(encoding="utf-8")).get("correction") or {}
        if c.get("after") and c.get("deg"):
            after = tuple(int(x) for x in c["after"].split("-"))
            if (year, month) >= after:
                out["corrected"] = shape(L.rotate_cells(t, -c["deg"] / 22.5))
                out["correction_deg"] = c["deg"]
    return out
