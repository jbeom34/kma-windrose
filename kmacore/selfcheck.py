"""공통 모듈 판 번호와 내용 지문 보기: python -m kmacore.selfcheck
두 저장소에서 같은 지문이 나오면 같은 파일입니다."""
import hashlib
from pathlib import Path

from . import VERSION

here = Path(__file__).resolve().parent
h = hashlib.sha256()
for p in sorted(x for x in here.rglob("*") if x.is_file() and "__pycache__" not in x.parts):
    h.update(p.relative_to(here).as_posix().encode())
    h.update(p.read_bytes())
print(f"kmacore {VERSION}  지문 {h.hexdigest()[:12]}")
