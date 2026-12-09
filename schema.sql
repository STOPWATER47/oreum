-- =========================================================
--  OREUM: 제주 오름과 산 코스 지도 - 데이터베이스 스키마 (SQLite / Turso 공용)
--  시각은 "자정 기준 분(minute)" 정수로 저장 (예: 11:30 → 690)
-- =========================================================

-- 1) 지역 (읍·면·동과 권역)
CREATE TABLE IF NOT EXISTS regions (
    region_id INTEGER PRIMARY KEY AUTOINCREMENT,
    city      TEXT NOT NULL CHECK (city IN ('제주시', '서귀포시')),
    name      TEXT NOT NULL UNIQUE,                  -- 예: 구좌읍, 해안동
    area      TEXT NOT NULL CHECK (area IN ('동부', '서부', '남부', '북부'))
);

-- 2) 봉우리 (오름과 산)        지역 1:N 봉우리
CREATE TABLE IF NOT EXISTS peaks (
    peak_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT    NOT NULL CHECK (length(name) BETWEEN 1 AND 30),
    kind           TEXT    NOT NULL CHECK (kind IN ('오름', '산')),
    region_id      INTEGER NOT NULL REFERENCES regions(region_id) ON DELETE RESTRICT,
    latitude       REAL    NOT NULL CHECK (latitude  BETWEEN 33.0 AND 34.0),
    longitude      REAL    NOT NULL CHECK (longitude BETWEEN 126.0 AND 127.0),
    elevation_m    INTEGER NOT NULL CHECK (elevation_m BETWEEN 0 AND 2000),   -- 해발 높이
    prominence_m   INTEGER NOT NULL CHECK (prominence_m BETWEEN 0 AND 2000),  -- 비고 (주변보다 솟은 높이)
    shape          TEXT,                                                       -- 분화구 형태 (말굽형, 원형, 원추형, 복합형)
    height_source  TEXT,                                                       -- 높이 출처 (오름현황 / 공식 / SRTM)
    address        TEXT,
    kakao_place_id TEXT    UNIQUE,
    memo           TEXT,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now', '+9 hours')),
    UNIQUE (name, region_id),
    CHECK (prominence_m <= elevation_m)
);

-- 3) 코스                       봉우리 1:N 코스
CREATE TABLE IF NOT EXISTS courses (
    course_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    peak_id      INTEGER NOT NULL REFERENCES peaks(peak_id) ON DELETE CASCADE,
    name         TEXT    NOT NULL,                   -- 예: 성판악 탐방로
    start_point  TEXT,                               -- 출발 지점
    end_point    TEXT,                               -- 도착 지점 (예: 백록담)
    distance_km  REAL    NOT NULL CHECK (distance_km > 0 AND distance_km <= 30),
    duration_min INTEGER NOT NULL CHECK (duration_min BETWEEN 5 AND 600),   -- 편도 소요시간
    difficulty   TEXT    NOT NULL CHECK (difficulty IN ('쉬움', '보통', '어려움')),
    is_estimated INTEGER NOT NULL DEFAULT 0 CHECK (is_estimated IN (0, 1)), -- 1 = 비고로 추정한 값
    path         TEXT,                               -- 경로 좌표 JSON [[경도, 위도], ...] (OpenStreetMap)
    UNIQUE (peak_id, name)
);

-- 4) 입산 규칙                  코스 1:N 규칙 (계절별)
CREATE TABLE IF NOT EXISTS trail_rules (
    rule_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id       INTEGER NOT NULL REFERENCES courses(course_id) ON DELETE CASCADE,
    season          TEXT    NOT NULL CHECK (season IN ('동절기', '하절기')),
    start_month     INTEGER NOT NULL CHECK (start_month BETWEEN 1 AND 12),
    end_month       INTEGER NOT NULL CHECK (end_month BETWEEN 1 AND 12),
    entry_open_min  INTEGER NOT NULL CHECK (entry_open_min BETWEEN 0 AND 1440),
    entry_close_min INTEGER NOT NULL CHECK (entry_close_min BETWEEN 0 AND 1440),
    descent_by_min  INTEGER CHECK (descent_by_min BETWEEN 0 AND 1440),     -- 목적지에서 하산 시작 마감
    note            TEXT,
    UNIQUE (course_id, season),
    CHECK (entry_open_min < entry_close_min)
);

-- 5) 등반 기록                  코스 1:N 기록
CREATE TABLE IF NOT EXISTS hikes (
    hike_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id    INTEGER NOT NULL REFERENCES courses(course_id) ON DELETE CASCADE,
    nickname     TEXT    NOT NULL CHECK (length(nickname) BETWEEN 1 AND 20),
    hiked_on     TEXT    NOT NULL,                   -- YYYY-MM-DD
    duration_min INTEGER CHECK (duration_min BETWEEN 1 AND 900),  -- 실제 걸린 시간 (편도)
    rating       INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment      TEXT    CHECK (comment IS NULL OR length(comment) <= 300),
    created_at   TEXT    NOT NULL DEFAULT (datetime('now', '+9 hours'))
);

-- 인덱스: 자주 쓰는 검색 조건
CREATE INDEX IF NOT EXISTS idx_peaks_region     ON peaks(region_id);
CREATE INDEX IF NOT EXISTS idx_peaks_elevation  ON peaks(elevation_m);
CREATE INDEX IF NOT EXISTS idx_courses_peak     ON courses(peak_id);
CREATE INDEX IF NOT EXISTS idx_rules_course     ON trail_rules(course_id);
CREATE INDEX IF NOT EXISTS idx_hikes_course     ON hikes(course_id);
