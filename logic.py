"""시간 · 계절 · 입산 가능 여부 계산 (DB와 화면에서 같이 사용)"""
import re
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    KST = ZoneInfo("Asia/Seoul")
except Exception:  # Windows 에서 tzdata 가 없을 때 대비
    KST = timezone(timedelta(hours=9))

DAYS = ["월", "화", "수", "목", "금", "토", "일"]
DIFFICULTY = ["쉬움", "보통", "어려움"]

# 입산 상태 코드 → (라벨, 색)
ENTRY = {
    "open":    ("지금 입산 가능", "#1E9E6A"),
    "tight":   ("입산 가능 · 하산 마감 빠듯", "#D99A00"),
    "before":  ("입산 시작 전", "#8A8F8B"),
    "closed":  ("오늘 입산 마감", "#E0562B"),
    "free":    ("입산 시간 제한 없음", "#3C7DD9"),
}


def now_kst():
    """서버가 해외(UTC)에 있어도 항상 한국 시간 기준으로 계산"""
    return datetime.now(KST)


_TIME_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")


def parse_hhmm(text):
    """'11:30' → 690. 빈칸이면 None. 형식 오류면 ValueError"""
    if text is None:
        return None
    text = str(text).strip()
    if text in ("", "None", "nan"):
        return None
    m = _TIME_RE.match(text)
    if not m:
        raise ValueError(f"시간 형식이 잘못됐어요: '{text}' (예: 11:30)")
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 24 or mi > 59 or (h == 24 and mi > 0):
        raise ValueError(f"없는 시간이에요: '{text}'")
    return h * 60 + mi


def fmt(minutes):
    if minutes is None:
        return ""
    if minutes == 1440:
        return "24:00"
    m = int(minutes) % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def fmt_dur(minutes):
    h, m = divmod(int(minutes), 60)
    if h and m:
        return f"{h}시간 {m}분"
    return f"{h}시간" if h else f"{m}분"


def in_season(rule, month):
    s, e = rule["start_month"], rule["end_month"]
    return s <= month <= e if s <= e else (month >= s or month <= e)   # 10~3월처럼 해를 넘기는 경우


def rule_for(rules, month):
    for r in rules:
        if in_season(r, month):
            return r
    return None


def entry_status(rules, duration_min, month, minute):
    """rules: 그 코스의 trail_rules 목록, duration_min: 편도 소요시간
    return (코드, 설명, 적용된 규칙)"""
    r = rule_for(rules, month)
    if r is None:
        return "free", "입산 시간 제한 없음 · 해 지기 전 하산 권장", None
    if minute < r["entry_open_min"]:
        return "before", f"{fmt(r['entry_open_min'])}부터 입산 · 마감 {fmt(r['entry_close_min'])}", r
    if minute >= r["entry_close_min"]:
        return "closed", f"{r['season']} 입산 마감 {fmt(r['entry_close_min'])} 지남", r
    left = r["entry_close_min"] - minute
    arrive = minute + duration_min
    if r.get("descent_by_min") is not None and arrive > r["descent_by_min"]:
        return "tight", f"지금 출발하면 {fmt(arrive)} 도착 · 하산 마감 {fmt(r['descent_by_min'])}보다 늦어요", r
    return "open", f"입산 마감까지 {fmt_dur(left)} · 지금 출발하면 {fmt(arrive)} 도착", r


def estimate_course(prominence_m):
    """정보가 없는 오름의 정상 탐방로를 비고로 대략 추정 (화면에 '추정'으로 표시)"""
    p = max(10, int(prominence_m))
    distance = round(0.2 + p * 0.004, 1)
    duration = 5 + round(p / 7)
    difficulty = "쉬움" if p < 80 else "보통" if p < 180 else "어려움"
    return distance, duration, difficulty
