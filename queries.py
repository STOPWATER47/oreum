"""화면에서 사용하는 SQL 모음"""
from logic import now_kst

# ---------------------------------------------------------------- 조회 (검색)
SQL_PEAKS = """
SELECT p.peak_id, p.name, p.kind, p.latitude, p.longitude, p.elevation_m, p.prominence_m,
       p.shape, p.height_source, p.address, p.kakao_place_id, p.memo,
       r.region_id, r.name AS region, r.city, r.area,
       COUNT(DISTINCT c.course_id)                      AS course_count,
       MIN(c.duration_min)                              AS min_duration,
       COUNT(h.hike_id)                                 AS hike_count,
       ROUND(AVG(h.rating), 1)                          AS avg_rating
FROM peaks p
JOIN regions r       ON r.region_id = p.region_id
LEFT JOIN courses c  ON c.peak_id = p.peak_id
LEFT JOIN hikes h    ON h.course_id = c.course_id
WHERE 1 = 1
"""


def search_peaks(db, areas=None, kinds=None, elev_range=None, difficulties=None, keyword=None,
                 max_duration=None, order="elevation"):
    sql, params = SQL_PEAKS, []
    if areas:
        sql += f" AND r.area IN ({','.join('?' * len(areas))})"
        params += list(areas)
    if kinds:
        sql += f" AND p.kind IN ({','.join('?' * len(kinds))})"
        params += list(kinds)
    if elev_range:
        sql += " AND p.elevation_m BETWEEN ? AND ?"
        params += list(elev_range)
    if difficulties:
        sql += (f" AND EXISTS (SELECT 1 FROM courses c2 WHERE c2.peak_id = p.peak_id"
                f" AND c2.difficulty IN ({','.join('?' * len(difficulties))}))")
        params += list(difficulties)
    if max_duration:
        sql += " AND EXISTS (SELECT 1 FROM courses c3 WHERE c3.peak_id = p.peak_id AND c3.duration_min <= ?)"
        params.append(max_duration)
    if keyword:
        sql += (" AND (p.name LIKE ? OR p.address LIKE ? OR r.name LIKE ?"
                " OR EXISTS (SELECT 1 FROM courses ck WHERE ck.peak_id = p.peak_id"
                " AND (ck.name LIKE ? OR ck.start_point LIKE ? OR ck.end_point LIKE ?)))")
        params += [f"%{keyword}%"] * 6
    sql += " GROUP BY p.peak_id"
    sql += {"elevation": " ORDER BY p.elevation_m DESC", "prominence": " ORDER BY p.prominence_m DESC",
            "name": " ORDER BY p.name"}.get(order, " ORDER BY p.elevation_m DESC")
    return db.query(sql, params)


def peak(db, pid):
    rows = db.query(SQL_PEAKS + " AND p.peak_id = ? GROUP BY p.peak_id", [pid])
    return rows[0] if rows else None


def regions(db):
    return db.query("SELECT * FROM regions ORDER BY area, name")


def courses(db, peak_id=None):
    sql = """SELECT c.*, p.name AS peak_name, p.elevation_m,
                    COUNT(h.hike_id) AS hike_count, ROUND(AVG(h.rating), 1) AS avg_rating
             FROM courses c JOIN peaks p ON p.peak_id = c.peak_id
             LEFT JOIN hikes h ON h.course_id = c.course_id"""
    params = []
    if peak_id:
        sql += " WHERE c.peak_id = ?"
        params.append(peak_id)
    return db.query(sql + " GROUP BY c.course_id ORDER BY c.is_estimated, c.duration_min", params)


def rules(db, course_ids=None):
    sql = "SELECT * FROM trail_rules"
    params = []
    if course_ids is not None:
        if not course_ids:
            return {}
        sql += f" WHERE course_id IN ({','.join('?' * len(course_ids))})"
        params = list(course_ids)
    out = {}
    for r in db.query(sql + " ORDER BY course_id, start_month", params):
        out.setdefault(r["course_id"], []).append(r)
    return out


def hikes(db, peak_id=None, limit=50):
    sql = """SELECT h.*, c.name AS course_name, p.name AS peak_name, p.peak_id
             FROM hikes h JOIN courses c ON c.course_id = h.course_id
             JOIN peaks p ON p.peak_id = c.peak_id"""
    params = []
    if peak_id:
        sql += " WHERE p.peak_id = ?"
        params.append(peak_id)
    return db.query(sql + " ORDER BY h.hiked_on DESC, h.hike_id DESC LIMIT ?", params + [limit])


# ---------------------------------------------------------------- 추가 / 수정 / 삭제
def duplicate_peak(db, name, region_id, exclude_id=None):
    sql, params = "SELECT 1 FROM peaks WHERE name = ? AND region_id = ?", [name, region_id]
    if exclude_id:
        sql += " AND peak_id <> ?"
        params.append(exclude_id)
    return bool(db.query(sql, params))


def insert_peak(db, p, course=None):
    """봉우리 + (선택) 첫 코스를 하나의 트랜잭션으로 저장"""
    new_id = db.query("SELECT COALESCE(MAX(peak_id), 0) + 1 AS n FROM peaks")[0]["n"]
    stmts = [("INSERT INTO peaks(peak_id, name, kind, region_id, latitude, longitude, elevation_m, prominence_m,"
              " shape, height_source, address, memo) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '직접 입력', ?, ?)",
              (new_id, p["name"], p["kind"], p["region_id"], p["latitude"], p["longitude"], p["elevation_m"],
               p["prominence_m"], p.get("shape"), p["address"], p["memo"]))]
    if course:
        stmts.append(_course_insert(new_id, course))
    db.transaction(stmts)
    return new_id


def update_peak(db, pid, p):
    db.execute("UPDATE peaks SET name=?, kind=?, region_id=?, latitude=?, longitude=?, elevation_m=?,"
               " prominence_m=?, shape=?, height_source=CASE WHEN elevation_m=? AND prominence_m=? THEN height_source"
               " ELSE '직접 입력' END, address=?, memo=? WHERE peak_id=?",
               [p["name"], p["kind"], p["region_id"], p["latitude"], p["longitude"], p["elevation_m"],
                p["prominence_m"], p.get("shape"), p["elevation_m"], p["prominence_m"], p["address"], p["memo"], pid])


def delete_peak(db, pid):
    # courses → trail_rules, hikes 까지 ON DELETE CASCADE 로 함께 삭제
    return db.execute("DELETE FROM peaks WHERE peak_id = ?", [pid])[0]


def _course_insert(pid, c):
    return ("INSERT INTO courses(peak_id, name, start_point, end_point, distance_km, duration_min, difficulty,"
            " is_estimated) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (pid, c["name"], c["start_point"], c["end_point"], c["distance_km"], c["duration_min"],
             c["difficulty"], int(c.get("is_estimated", 0))))


def insert_course(db, pid, c):
    db.execute(*_course_insert(pid, c))


def update_course(db, cid, c):
    db.execute("UPDATE courses SET name=?, start_point=?, end_point=?, distance_km=?, duration_min=?,"
               " difficulty=?, is_estimated=0 WHERE course_id=?",
               [c["name"], c["start_point"], c["end_point"], c["distance_km"], c["duration_min"],
                c["difficulty"], cid])


def delete_course(db, cid):
    db.execute("DELETE FROM courses WHERE course_id=?", [cid])


def insert_hike(db, cid, nickname, hiked_on, duration_min, rating, comment):
    return db.execute("INSERT INTO hikes(course_id, nickname, hiked_on, duration_min, rating, comment)"
                      " VALUES (?, ?, ?, ?, ?, ?)",
                      [cid, nickname, hiked_on, duration_min, rating, comment])[1]


def delete_hike(db, hid):
    db.execute("DELETE FROM hikes WHERE hike_id=?", [hid])


def course(db, cid):
    rows = db.query("SELECT c.*, p.name AS peak_name FROM courses c JOIN peaks p ON p.peak_id = c.peak_id"
                    " WHERE c.course_id = ?", [cid])
    return rows[0] if rows else None


def duplicate_course(db, pid, name, exclude_id=None):
    sql, params = "SELECT 1 FROM courses WHERE peak_id = ? AND name = ?", [pid, name]
    if exclude_id:
        sql += " AND course_id <> ?"
        params.append(exclude_id)
    return bool(db.query(sql, params))


def course_cascade_counts(db, cid):
    return db.query("""SELECT (SELECT COUNT(*) FROM trail_rules WHERE course_id = ?) AS rules,
                              (SELECT COUNT(*) FROM hikes WHERE course_id = ?) AS hikes""", [cid, cid])[0]


# ---------------------------------------------------------------- 입산 규칙
def insert_rule(db, cid, r):
    db.execute("INSERT INTO trail_rules(course_id, season, start_month, end_month, entry_open_min, entry_close_min,"
               " descent_by_min, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
               [cid, r["season"], r["start_month"], r["end_month"], r["entry_open_min"], r["entry_close_min"],
                r["descent_by_min"], r["note"]])


def update_rule(db, rid, r):
    db.execute("UPDATE trail_rules SET season=?, start_month=?, end_month=?, entry_open_min=?, entry_close_min=?,"
               " descent_by_min=?, note=? WHERE rule_id=?",
               [r["season"], r["start_month"], r["end_month"], r["entry_open_min"], r["entry_close_min"],
                r["descent_by_min"], r["note"], rid])


def delete_rule(db, rid):
    db.execute("DELETE FROM trail_rules WHERE rule_id=?", [rid])


# ---------------------------------------------------------------- 등반 기록
def search_hikes(db, peak_id=None, nickname=None, limit=200):
    sql = """SELECT h.hike_id, h.hiked_on, h.nickname, p.name AS peak_name, c.name AS course_name,
                    h.duration_min, c.duration_min AS guide_min, h.rating, h.comment, h.course_id, p.peak_id
             FROM hikes h JOIN courses c ON c.course_id = h.course_id
             JOIN peaks p ON p.peak_id = c.peak_id WHERE 1 = 1"""
    params = []
    if peak_id:
        sql += " AND p.peak_id = ?"
        params.append(peak_id)
    if nickname:
        sql += " AND h.nickname LIKE ?"
        params.append(f"%{nickname}%")
    return db.query(sql + " ORDER BY h.hiked_on DESC, h.hike_id DESC LIMIT ?", params + [limit])


def update_hike(db, hid, cid, nickname, hiked_on, duration_min, rating, comment):
    db.execute("UPDATE hikes SET course_id=?, nickname=?, hiked_on=?, duration_min=?, rating=?, comment=?"
               " WHERE hike_id=?", [cid, nickname, hiked_on, duration_min, rating, comment, hid])


# ---------------------------------------------------------------- 지역 (참조 무결성: 봉우리가 있으면 삭제 불가)
def regions_with_counts(db):
    return db.query("""SELECT r.region_id, r.city, r.name, r.area, COUNT(p.peak_id) AS peak_count
                       FROM regions r LEFT JOIN peaks p ON p.region_id = r.region_id
                       GROUP BY r.region_id ORDER BY r.city, r.area, r.name""")


def insert_region(db, city, name, area):
    db.execute("INSERT INTO regions(city, name, area) VALUES (?, ?, ?)", [city, name, area])


def delete_region(db, rid):
    db.execute("DELETE FROM regions WHERE region_id = ?", [rid])


def cascade_counts(db, pid):
    return db.query("""SELECT (SELECT COUNT(*) FROM courses WHERE peak_id = ?) AS courses,
                              (SELECT COUNT(*) FROM trail_rules t JOIN courses c USING(course_id) WHERE c.peak_id = ?) AS rules,
                              (SELECT COUNT(*) FROM hikes h JOIN courses c USING(course_id) WHERE c.peak_id = ?) AS hikes""",
                    [pid, pid, pid])[0]


# ---------------------------------------------------------------- 통계
SQL_STATS_AREA = """
SELECT r.area AS 권역, COUNT(p.peak_id) AS 봉우리수,
       ROUND(AVG(p.elevation_m)) AS 평균해발, MAX(p.elevation_m) AS 최고해발
FROM regions r LEFT JOIN peaks p ON p.region_id = r.region_id
GROUP BY r.area ORDER BY 봉우리수 DESC
"""

SQL_STATS_TOP_PROMINENCE = """
SELECT p.name AS 봉우리, r.name AS 지역, p.elevation_m AS 해발, p.prominence_m AS 비고
FROM peaks p JOIN regions r ON r.region_id = p.region_id
WHERE p.kind = '오름'
ORDER BY p.prominence_m DESC LIMIT 10
"""

SQL_STATS_DIFFICULTY = """
SELECT difficulty AS 난이도, COUNT(*) AS 코스수, ROUND(AVG(duration_min)) AS 평균소요분,
       SUM(is_estimated) AS 추정값개수
FROM courses GROUP BY difficulty
ORDER BY CASE difficulty WHEN '쉬움' THEN 1 WHEN '보통' THEN 2 ELSE 3 END
"""

SQL_STATS_HIKES = """
SELECT p.name AS 봉우리, c.name AS 코스, COUNT(h.hike_id) AS 기록수, ROUND(AVG(h.rating), 1) AS 평균별점,
       ROUND(AVG(h.duration_min)) AS 평균소요분, c.duration_min AS 안내소요분
FROM hikes h JOIN courses c ON c.course_id = h.course_id JOIN peaks p ON p.peak_id = c.peak_id
GROUP BY c.course_id ORDER BY 기록수 DESC, 평균별점 DESC
"""


def today_str():
    return now_kst().date().isoformat()


SQL_STATS_ELEVATION = """
SELECT CASE WHEN elevation_m < 200 THEN '0-199m'  WHEN elevation_m < 400 THEN '200-399m'
            WHEN elevation_m < 600 THEN '400-599m' WHEN elevation_m < 800 THEN '600-799m'
            WHEN elevation_m < 1000 THEN '800-999m' ELSE '1000m 이상' END AS 해발구간,
       COUNT(*) AS 봉우리수
FROM peaks GROUP BY 해발구간 ORDER BY MIN(elevation_m)
"""

SQL_STATS_SUMMARY = """
SELECT (SELECT COUNT(*) FROM peaks)                         AS peaks,
       (SELECT COUNT(*) FROM courses)                       AS courses,
       (SELECT COUNT(*) FROM courses WHERE path IS NOT NULL) AS courses_with_path,
       (SELECT COUNT(*) FROM hikes)                         AS hikes,
       (SELECT ROUND(AVG(rating), 1) FROM hikes)            AS avg_rating,
       (SELECT COUNT(*) FROM regions)                       AS regions
"""
