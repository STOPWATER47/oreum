# OREUM: 제주 오름 3D 지도

제주 오름과 산 150곳을 실제 지형 3D 지도 위에서 찾아보고, 봉우리, 코스, 입산 규칙, 등반 기록을 관리하는 웹 데이터베이스 응용시스템입니다.

- 웹: Streamlit (Python)
- 데이터베이스: Turso (SQLite 호환 클라우드 DB). 접속 정보가 없으면 로컬 SQLite 파일(`oreum.db`)로 동작
- 배포: GitHub → Streamlit Community Cloud
- 공개 URL: `https://<앱 이름>.streamlit.app` (배포 후 채워 넣기)

## 화면

| 메뉴 | 하는 일 | 쓰는 테이블 |
|---|---|---|
| 탐색 | 3D 지형 지도에서 오름 검색과 필터, 탐방로 경로, 코스별 "지금 입산 가능한지" | 전체 (조회) |
| 봉우리 관리 | 조건 검색, 추가(입력값 검증), 수정, 삭제(확인 화면 + 연쇄 삭제 건수 표시), 지역 관리 | peaks, regions |
| 코스 관리 | 봉우리별 코스와 계절별 입산 규칙의 추가, 수정, 삭제 | courses, trail_rules |
| 등반 기록 | 기록 남기기, 찾아보기, 수정, 삭제 | hikes |
| 통계 | GROUP BY와 JOIN 집계 결과와 쓰인 SQL | 전체 (조회) |

## 데이터베이스 (테이블 5개)

```
regions 1 ──< N peaks 1 ──< N courses 1 ──< N trail_rules
                                     1 ──< N hikes
```

| 테이블 | 기본키 | 외래키 | 주요 열 | 행 수(초기) |
|---|---|---|---|---|
| regions (지역) | region_id | - | city, name(UNIQUE), area | 17 |
| peaks (봉우리) | peak_id | region_id → regions (ON DELETE RESTRICT) | name, kind, latitude, longitude, elevation_m, prominence_m, shape | 150 |
| courses (코스) | course_id | peak_id → peaks (ON DELETE CASCADE) | name, distance_km, duration_min, difficulty, is_estimated, path | 149 |
| trail_rules (입산 규칙) | rule_id | course_id → courses (ON DELETE CASCADE) | season, start_month, end_month, entry_open_min, entry_close_min | 14 |
| hikes (등반 기록) | hike_id | course_id → courses (ON DELETE CASCADE) | nickname, hiked_on, duration_min, rating, comment | 12 |

전체 정의는 [`schema.sql`](schema.sql), 화면에서 쓰는 SQL 은 [`queries.py`](queries.py) 에 있습니다.

## 내 컴퓨터에서 실행

Python 3.10 이상이 필요합니다.

```bash
pip install -r requirements.txt
streamlit run app.py
```

Windows 에서는 

## Turso 연결과 배포

1. Turso 에서 데이터베이스를 만들고 접속 주소와 토큰을 발급받습니다.
   ```bash
   turso db create oreum
   turso db show oreum --url
   turso db tokens create oreum
   ```
2. `.streamlit/secrets.toml.example` 을 `secrets.toml` 로 복사해 값을 채우면 로컬에서도 Turso 를 사용합니다. (secrets.toml 은 GitHub 에 올라가지 않습니다)
3. 이 저장소를 GitHub 에 올리고, Streamlit Community Cloud 에서 `app.py` 를 메인 파일로 지정해 배포합니다.
4. 앱 설정 → Secrets 에 `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN` 을 넣습니다. 처음 접속할 때 표와 샘플 데이터가 자동으로 만들어집니다.

## 폴더 구성

```
app.py                 진입점 (페이지 등록)
views/                 화면 5개 (explore, peaks, courses, hikes, stats)
ui.py                  공통 스타일, 위쪽 메뉴, DB 연결
db.py                  Turso(HTTP) / 로컬 SQLite 연결, 테이블 생성
schema.sql             테이블 정의
seed_data.py           샘플 데이터
queries.py             SQL 모음
validate.py            입력값 검사
logic.py               입산 가능 여부 계산
components/            3D 지도 (three.js) 와 Streamlit 연결
data/                  봉우리 목록, 탐방로 경로
static/                폰트, 지형 데이터, 봉우리 이미지
tools/                 지형과 이미지를 만드는 스크립트 (배포에는 필요 없음)
```

## 데이터 출처

- 해발, 비고, 분화구 형태: 제주특별자치도 「오름 현황」 공공데이터 (2024-03-31 기준, 142곳). 한라산은 공식 해발 1,947m, 나머지 7곳은 NASA SRTM 고도로 계산
- 지형: NASA SRTM 1 arc-second (약 30m 격자)
- 위치: 카카오맵 (2026-11)
- 탐방로 경로: © OpenStreetMap 기여자 (ODbL). 한라산 탐방로 선형은 mw48795472/Halla-GeoData 정리본 사용
- 한라산 입산 통제 시간: 국립공원 안내와 언론 보도를 교차 확인 (2026-11)
- 아이콘: Heroicons (MIT), 글꼴: Pretendard, Archivo (SIL OFL)

3D 지도의 지형 높이는 보기 쉽게 2.5배 강조했고, 나무는 고도와 경사로 그린 장식입니다. 숫자로 보여주는 해발과 비고 값은 실제 값입니다.
