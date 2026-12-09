"""입력값 검사 (화면에서 저장하기 전에 한 번 더 확인)
DB 에도 CHECK, UNIQUE, FK 제약이 있지만, 사용자가 알아보기 쉬운 한국어 메시지를 먼저 보여주기 위해 사용한다.
각 함수는 (정리된 값 dict, 오류 메시지 list) 를 돌려준다."""
from datetime import date

from logic import DIFFICULTY, parse_hhmm

# 제주도 본섬 + 우도, 비양도, 가파도, 마라도가 들어가는 범위
LAT_RANGE = (33.10, 33.60)
LON_RANGE = (126.10, 127.00)
KINDS = ["오름", "산"]
SEASONS = ["동절기", "하절기"]
AREAS = ["동부", "서부", "남부", "북부"]
CITIES = ["제주시", "서귀포시"]


def _text(v):
    return (v or "").strip()


def _num(v, cast, label, errors):
    try:
        if v is None or str(v).strip() == "":
            raise ValueError
        return cast(v)
    except (TypeError, ValueError):
        errors.append(f"{label}에 숫자를 넣어 주세요.")
        return None


def peak(form):
    e = []
    name = _text(form.get("name"))
    if not name:
        e.append("이름을 입력해 주세요.")
    elif len(name) > 30:
        e.append("이름은 30자 이내로 입력해 주세요.")
    kind = form.get("kind")
    if kind not in KINDS:
        e.append("종류는 오름 또는 산 중에서 골라 주세요.")
    if not form.get("region_id"):
        e.append("지역(읍·면·동)을 골라 주세요.")
    lat = _num(form.get("latitude"), float, "위도", e)
    lon = _num(form.get("longitude"), float, "경도", e)
    if lat is not None and not LAT_RANGE[0] <= lat <= LAT_RANGE[1]:
        e.append(f"위도는 제주도 범위({LAT_RANGE[0]}~{LAT_RANGE[1]}) 안이어야 해요.")
    if lon is not None and not LON_RANGE[0] <= lon <= LON_RANGE[1]:
        e.append(f"경도는 제주도 범위({LON_RANGE[0]}~{LON_RANGE[1]}) 안이어야 해요.")
    elev = _num(form.get("elevation_m"), int, "해발", e)
    prom = _num(form.get("prominence_m"), int, "비고", e)
    if elev is not None and not 0 <= elev <= 2000:
        e.append("해발은 0~2,000m 사이여야 해요. (한라산이 1,947m)")
    if prom is not None and prom < 0:
        e.append("비고는 0 이상이어야 해요.")
    if elev is not None and prom is not None and prom > elev:
        e.append("비고(주변보다 솟은 높이)는 해발보다 클 수 없어요.")
    memo = _text(form.get("memo"))
    if len(memo) > 200:
        e.append("메모는 200자 이내로 입력해 주세요.")
    clean = {"name": name, "kind": kind, "region_id": form.get("region_id"), "latitude": lat, "longitude": lon,
             "elevation_m": elev, "prominence_m": prom, "shape": _text(form.get("shape")) or None,
             "address": _text(form.get("address")) or None, "memo": memo or None}
    return clean, e


def course(form):
    e = []
    name = _text(form.get("name"))
    if not name:
        e.append("코스 이름을 입력해 주세요.")
    elif len(name) > 40:
        e.append("코스 이름은 40자 이내로 입력해 주세요.")
    dist = _num(form.get("distance_km"), float, "거리", e)
    dur = _num(form.get("duration_min"), int, "편도 소요시간", e)
    if dist is not None and not 0 < dist <= 30:
        e.append("거리는 0km 보다 크고 30km 이하여야 해요.")
    if dur is not None and not 5 <= dur <= 600:
        e.append("편도 소요시간은 5~600분 사이여야 해요.")
    diff = form.get("difficulty")
    if diff not in DIFFICULTY:
        e.append("난이도를 골라 주세요.")
    clean = {"name": name, "start_point": _text(form.get("start_point")) or None,
             "end_point": _text(form.get("end_point")) or None, "distance_km": dist, "duration_min": dur,
             "difficulty": diff}
    return clean, e


def rule(form):
    e = []
    season = form.get("season")
    if season not in SEASONS:
        e.append("계절을 골라 주세요.")
    sm, em = form.get("start_month"), form.get("end_month")
    if sm not in range(1, 13) or em not in range(1, 13):
        e.append("적용 기간(월)은 1~12 사이여야 해요.")
    times = {}
    for key, label, required in (("entry_open", "입산 시작", True), ("entry_close", "입산 마감", True),
                                 ("descent_by", "하산 시작 마감", False)):
        try:
            v = parse_hhmm(form.get(key))
            if v is None and required:
                e.append(f"{label} 시각을 입력해 주세요. (예: 05:00)")
            times[key] = v
        except ValueError as err:
            e.append(f"{label}: {err}")
            times[key] = None
    if times.get("entry_open") is not None and times.get("entry_close") is not None \
            and times["entry_open"] >= times["entry_close"]:
        e.append("입산 마감은 입산 시작보다 늦어야 해요.")
    if times.get("descent_by") is not None and times.get("entry_close") is not None \
            and times["descent_by"] < times["entry_close"]:
        e.append("하산 시작 마감은 입산 마감보다 늦어야 해요.")
    note = _text(form.get("note"))
    clean = {"season": season, "start_month": sm, "end_month": em, "entry_open_min": times.get("entry_open"),
             "entry_close_min": times.get("entry_close"), "descent_by_min": times.get("descent_by"),
             "note": note or None}
    return clean, e


def hike(form, today=None):
    e = []
    today = today or date.today()
    if not form.get("course_id"):
        e.append("코스를 골라 주세요.")
    nick = _text(form.get("nickname"))
    if not nick:
        e.append("닉네임을 입력해 주세요.")
    elif len(nick) > 20:
        e.append("닉네임은 20자 이내로 입력해 주세요.")
    d = form.get("hiked_on")
    if not isinstance(d, date):
        e.append("등반한 날짜를 골라 주세요.")
    elif d > today:
        e.append("아직 오지 않은 날짜는 기록할 수 없어요.")
    elif d.year < 2000:
        e.append("2000년 이후 날짜만 기록할 수 있어요.")
    dur = form.get("duration_min")
    if dur in (None, "", 0):
        dur = None
    else:
        dur = _num(dur, int, "걸린 시간", e)
        if dur is not None and not 1 <= dur <= 900:
            e.append("걸린 시간은 1~900분 사이여야 해요.")
    rating = form.get("rating")
    if rating not in (1, 2, 3, 4, 5):
        e.append("별점은 1~5 중에서 골라 주세요.")
    comment = _text(form.get("comment"))
    if len(comment) > 300:
        e.append(f"한 줄 후기는 300자 이내로 입력해 주세요. (지금 {len(comment)}자)")
    clean = {"course_id": form.get("course_id"), "nickname": nick,
             "hiked_on": d.isoformat() if isinstance(d, date) else None, "duration_min": dur,
             "rating": rating, "comment": comment or None}
    return clean, e


def region(form):
    e = []
    name = _text(form.get("name"))
    if not name:
        e.append("읍·면·동 이름을 입력해 주세요.")
    elif not name.endswith(("읍", "면", "동", "리")):
        e.append("이름은 '읍·면·동(리)'로 끝나야 해요. (예: 조천읍, 해안동)")
    if form.get("city") not in CITIES:
        e.append("행정시를 골라 주세요.")
    if form.get("area") not in AREAS:
        e.append("권역을 골라 주세요.")
    return {"name": name, "city": form.get("city"), "area": form.get("area")}, e


def friendly_db_error(err):
    """DB 제약 위반 메시지를 사용자용 문장으로"""
    msg = str(err)
    if "UNIQUE" in msg:
        if "peaks" in msg:
            return "같은 지역에 같은 이름의 봉우리가 이미 있어요."
        if "courses" in msg:
            return "이 봉우리에 같은 이름의 코스가 이미 있어요."
        if "trail_rules" in msg:
            return "이 코스에는 같은 계절의 입산 규칙이 이미 있어요. 기존 규칙을 수정해 주세요."
        if "regions" in msg:
            return "같은 이름의 지역이 이미 있어요."
        return "이미 같은 값이 있어요."
    if "FOREIGN KEY" in msg:
        return "이 항목을 참조하는 다른 데이터가 있어서 처리할 수 없어요. (참조 무결성)"
    if "CHECK" in msg:
        return "입력값이 허용 범위를 벗어났어요."
    return f"저장하지 못했어요: {msg}"
