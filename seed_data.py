"""샘플 데이터
- 봉우리 150곳: 카카오맵 위치(2026-11-16)
  - 해발, 비고, 형태: 제주특별자치도 '오름 현황'(공공데이터, 2024-03-31 기준) 142곳,
    한라산은 공식 해발 1,947m, 나머지 6곳은 NASA SRTM 고도로 계산 (data/peaks.csv 의 height_src)
- 한라산 탐방로 7개 + 계절별 입산 규칙: 언론 보도와 안내 글을 교차 확인 (2026-11)
- 탐방로 경로 좌표: OpenStreetMap 기여자(ODbL) (data/routes.json)
- 그 밖의 오름 정상 탐방로: 소요시간은 비고로 추정한 값 (is_estimated = 1)
- 등반 기록: '샘플'로 표시한 예시
"""
import csv
import json
import math
from pathlib import Path

from logic import estimate_course, parse_hhmm

ROOT = Path(__file__).parent

AREA = {"구좌읍": "동부", "조천읍": "동부", "성산읍": "동부", "표선면": "동부",
        "애월읍": "서부", "한림읍": "서부", "한경면": "서부", "대정읍": "서부", "안덕면": "서부",
        "남원읍": "남부", "중문동": "남부", "보목동": "남부", "서호동": "남부", "서홍동": "남부",
        "도두일동": "북부", "오라이동": "북부", "해안동": "북부"}

# (봉우리, 코스, 출발, 도착, 거리km, 편도분, 난이도)
OFFICIAL_COURSES = [
    ("한라산", "성판악 탐방로", "성판악 탐방안내소", "백록담(동능 정상)", 9.6, 270, "어려움"),
    ("한라산", "관음사 탐방로", "관음사 지구 야영장", "백록담(동능 정상)", 8.7, 300, "어려움"),
    ("한라산", "돈내코 탐방로", "돈내코 탐방안내소", "남벽분기점", 7.0, 210, "어려움"),
    ("한라산", "석굴암 탐방로", "충혼묘지 주차장", "석굴암", 1.5, 50, "쉬움"),
    ("윗세오름", "영실 탐방로", "영실 휴게소", "윗세오름", 3.7, 90, "보통"),
    ("윗세오름", "어리목 탐방로", "어리목 탐방안내소", "윗세오름", 4.7, 120, "보통"),
    ("어승생", "어승생악 탐방로", "어리목 탐방안내소", "어승생악 정상", 1.3, 30, "쉬움"),
]

# (코스, 동절기 마감, 동절기 하산마감, 하절기 마감, 하절기 하산마감, 비고)   입산 시작은 05:00
RULES = [
    ("성판악 탐방로", "11:30", "13:30", "12:30", "14:30", "진달래밭 통제소 통과도 같은 시각에 마감"),
    ("관음사 탐방로", "11:30", "13:30", "12:30", "14:30", "삼각봉 통제소 통과도 같은 시각에 마감"),
    ("돈내코 탐방로", "10:00", "14:00", "11:00", "15:00", "남벽분기점에서 하산 시작 마감"),
    ("영실 탐방로", "12:00", "15:00", "15:00", "17:00", "윗세오름에서 하산 시작 마감"),
    ("어리목 탐방로", "12:00", "15:00", "15:00", "17:00", "윗세오름에서 하산 시작 마감"),
    ("어승생악 탐방로", "17:00", None, "17:00", None, None),
    ("석굴암 탐방로", "17:00", None, "17:00", None, None),
]

CLOSED_SUMMIT = {"산방산": "정상부 출입 제한 구역이 있어요. 방문 전 통제 여부를 확인하세요.",
                 "송악산": "정상부 자연휴식년 통제 여부를 방문 전 확인하세요."}

# (코스, 날짜, 걸린 분, 별점, 내용)
HIKES = [
    ("성판악 탐방로", "2026-10-03", 285, 5, "샘플 기록. 진달래밭까지 여유 있게 통과"),
    ("관음사 탐방로", "2026-10-11", 320, 4, "샘플 기록. 삼각봉 구간 경사가 셈"),
    ("영실 탐방로", "2026-10-18", 95, 5, "샘플 기록. 병풍바위 구간"),
    ("어리목 탐방로", "2026-10-25", 130, 4, "샘플 기록"),
    ("어승생악 탐방로", "2026-11-01", 28, 4, "샘플 기록. 짧은 코스"),
    ("다랑쉬오름 정상 탐방로", "2026-10-05", 40, 5, "샘플 기록"),
    ("새별오름 정상 탐방로", "2026-10-12", 25, 4, "샘플 기록"),
    ("용눈이오름 정상 탐방로", "2026-10-19", 20, 4, "샘플 기록"),
    ("거문오름 정상 탐방로", "2026-10-26", 30, 3, "샘플 기록"),
    ("백약이오름 정상 탐방로", "2026-11-02", 25, 5, "샘플 기록"),
    ("금오름 정상 탐방로", "2026-11-08", 35, 4, "샘플 기록"),
    ("성산일출봉 정상 탐방로", "2026-11-09", 25, 5, "샘플 기록"),
]


def read_peaks():
    with open(ROOT / "data" / "peaks.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_routes():
    path = ROOT / "data" / "routes.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"hallasan": {}, "oreum": {}}


def path_km(path):
    """[[경도, 위도], ...] 의 길이(km)"""
    total = 0.0
    for (x1, y1), (x2, y2) in zip(path, path[1:]):
        total += math.hypot((x2 - x1) * 111320 * math.cos(math.radians(33.4)), (y2 - y1) * 110950)
    return total / 1000


def seed_statements():
    peaks = read_peaks()
    stmts = []
    cities = {}
    for p in peaks:
        cities[p["region"]] = p["city"]
    for name in sorted(cities):
        stmts.append(("INSERT INTO regions(city, name, area) VALUES (?, ?, ?)", (cities[name], name, AREA[name])))

    routes = read_routes()
    official_peaks = {c[0] for c in OFFICIAL_COURSES}
    for pid, p in enumerate(peaks, start=1):
        stmts.append((
            "INSERT INTO peaks(peak_id, name, kind, region_id, latitude, longitude, elevation_m, prominence_m,"
            " shape, height_source, address, kakao_place_id, memo)"
            " VALUES (?, ?, ?, (SELECT region_id FROM regions WHERE name = ?), ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (pid, p["name"], p["kind"], p["region"], float(p["lat"]), float(p["lon"]), int(p["elevation_m"]),
             int(p["prominence_m"]), p.get("shape") or None, p.get("height_src") or None, p["address"],
             p["kakao_id"], CLOSED_SUMMIT.get(p["name"]))))
        if p["name"] not in official_peaks and p["name"] not in CLOSED_SUMMIT and int(p["prominence_m"]) >= 20:
            dist, dur, diff = estimate_course(int(p["prominence_m"]))
            path = routes["oreum"].get(p["kakao_id"])
            if path:                                    # 실제 탐방로 선형이 있으면 거리도 실제 길이로
                dist = max(0.1, round(path_km(path), 1))
            stmts.append((
                "INSERT INTO courses(peak_id, name, start_point, end_point, distance_km, duration_min, difficulty,"
                " is_estimated, path) VALUES (?, ?, '탐방로 입구', '정상', ?, ?, ?, 1, ?)",
                (pid, f"{p['name']} 정상 탐방로", dist, dur, diff, json.dumps(path) if path else None)))

    for peak, name, start, end, dist, dur, diff in OFFICIAL_COURSES:
        path = routes["hallasan"].get(name)
        stmts.append((
            "INSERT INTO courses(peak_id, name, start_point, end_point, distance_km, duration_min, difficulty,"
            " is_estimated, path) VALUES ((SELECT peak_id FROM peaks WHERE name = ?), ?, ?, ?, ?, ?, ?, 0, ?)",
            (peak, name, start, end, dist, dur, diff, json.dumps(path) if path else None)))

    for course, wc, wd, sc, sd, note in RULES:
        for season, sm, em, close, desc in (("동절기", 10, 3, wc, wd), ("하절기", 4, 9, sc, sd)):
            stmts.append((
                "INSERT INTO trail_rules(course_id, season, start_month, end_month, entry_open_min,"
                " entry_close_min, descent_by_min, note)"
                " VALUES ((SELECT course_id FROM courses WHERE name = ?), ?, ?, ?, 300, ?, ?, ?)",
                (course, season, sm, em, parse_hhmm(close), parse_hhmm(desc), note)))

    for i, (course, day, dur, rating, comment) in enumerate(HIKES):
        stmts.append((
            "INSERT INTO hikes(course_id, nickname, hiked_on, duration_min, rating, comment, created_at)"
            " VALUES ((SELECT course_id FROM courses WHERE name = ?), '샘플', ?, ?, ?, ?, ?)",
            (course, day, dur, rating, comment, f"{day} 18:{i * 4:02d}:00")))
    return stmts
