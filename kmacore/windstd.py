"""기상청 바람장미 기준과 분포 비교 계산 (표준 라이브러리만 사용).

기준: 기상자료개방포털 바람장미
  - 매 정시 시간자료, 정온 = 풍속 0.4 m/s 이하(그림 가운데)
  - 16방위, 풍속 계급 0.5~3.3 · 3.4~7.9 · 8.0~13.8 · 13.9 이상 m/s
    (보퍼트 풍력계급 2단계 · 3~4단계 · 5~6단계 · 7단계 이상)
  - 정온·방위·계급별 출현빈도(%)로 표시
분포 차이를 재는 공식 지표는 기상청 지침에 없어서, 공식 표 단위 그대로 읽히는 값을 씁니다.
  - freq_diff : 칸별 출현빈도 차이 절댓값 합의 절반(총변동거리). 0.10 = 출현빈도 10%p가 다른 칸으로 옮겨 감
  - freq_sq   : 칸별 출현빈도 차이 제곱합. 회전량을 고를 때만 씀(총변동거리는 꺾인 직선이라 소수 칸 추정이 거칢)

kma-windrose, 내부망 오자료 감시 프로그램(바람 분석)이 같은 파일을 씁니다.
"""
import math

CALM_MAX = 0.4                                    # 정온: 이 값 이하 (m/s)
DIR_NAMES = ["북", "북북동", "북동", "동북동", "동", "동남동", "남동", "남남동",
             "남", "남남서", "남서", "서남서", "서", "서북서", "북서", "북북서"]
DIR_EN = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
SPEED_LABELS = ["0.5~3.3", "3.4~7.9", "8.0~13.8", "13.9 이상"]
SPEED_STARTS = [0.5, 3.4, 8.0, 13.9]              # 각 계급의 시작값 (소수 첫째 자리로 반올림한 값 기준)
NCLS = len(SPEED_LABELS)

# 풍속계 건강도 (kma-anomaly에서 부산 ASOS 풍속계 교체 2건으로 정한 값)
HEALTH_WINDOW_H = 168        # 직전 7일
HEALTH_MIN_VALID = 120       # 창 안 유효 시간이 이보다 적으면 계산하지 않음
HEALTH_FLOOR = 8.0           # 풍속 0 비율 기준 하한(%)
HEALTH_MIN_DAYS = 8          # 단발 정온 하루는 7일 창에서 최대 7일 이어지므로 8일 이상일 때만 징후

# 인접 지점 풍향 비교 / 계단 탐지 (kma-windrose)
PAIR_MIN_WS = 2.0            # 두 지점 모두 이 풍속 이상인 시간만
STEP_MIN_DEG = 20.0
STEP_MIN_T = 4.0
STEP_MIN_SEG = 4


def speed_class(ws):
    """풍속(m/s) → 계급 번호. 정온이면 -1, 0~3 = SPEED_LABELS 순서."""
    w = round(float(ws), 1)
    if w <= CALM_MAX:
        return -1
    k = 0
    for i, s in enumerate(SPEED_STARTS):
        if w >= s:
            k = i
    return k


def sector16(deg):
    """풍향(도, 1~360) → 16방위 번호 0(북)~15(북북서)."""
    return int((float(deg) + 11.25) // 22.5) % 16


def _norm(v):
    s = float(sum(v))
    return [x / s for x in v] if s > 0 else None


def freq_diff(a, b):
    """두 출현빈도 분포의 차이(0~1, 총변동거리). 합이 1이 아니어도 됨. 빈 분포면 None."""
    pa, pb = _norm(a), _norm(b)
    if pa is None or pb is None:
        return None
    return 0.5 * sum(abs(x - y) for x, y in zip(pa, pb))


def freq_sq(a, b):
    """회전량 고르기용: 칸별 출현빈도 차이 제곱합. 빈 분포면 None."""
    pa, pb = _norm(a), _norm(b)
    if pa is None or pb is None:
        return None
    return sum((x - y) ** 2 for x, y in zip(pa, pb))


def rotate16(v, f):
    """길이 16 목록을 f칸(+ = 시계 방향) 돌림. 소수는 이웃 칸에 나눠 담음."""
    k = int(math.floor(f))
    r = f - k
    a = [v[(i - k) % 16] for i in range(16)]
    return [(1 - r) * a[i] + r * a[(i - 1) % 16] for i in range(16)]


def wrap180(x):
    """각도를 -180~180도로."""
    return (x + 180.0) % 360.0 - 180.0


def detect_step(vals, min_seg=STEP_MIN_SEG):
    """값 목록에서 앞뒤 평균 차이가 가장 뚜렷한 곳(두 구간 평균 차이의 t 값 최대).
    돌려줌: {"k": 나뉘는 위치, "before", "after", "delta", "t"} 또는 None"""
    n = len(vals)
    best = None
    if n < 2 * min_seg or n <= 2:
        return None
    for k in range(min_seg, n - min_seg + 1):
        a, b = vals[:k], vals[k:]
        ma, mb = sum(a) / len(a), sum(b) / len(b)
        ss = sum((x - ma) ** 2 for x in a) + sum((x - mb) ** 2 for x in b)
        sd = math.sqrt(ss / (n - 2))
        t = abs(mb - ma) / (sd * math.sqrt(1.0 / len(a) + 1.0 / len(b))) if sd > 0 else 0.0
        if best is None or t > best["t"]:
            best = {"k": k, "before": ma, "after": mb, "delta": mb - ma, "t": t}
    return best


def is_step(st, min_deg=STEP_MIN_DEG, min_t=STEP_MIN_T):
    return bool(st) and abs(st["delta"]) >= min_deg and st["t"] >= min_t
