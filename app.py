"""OREUM: 제주 오름 3D 지도 (Streamlit 진입점)

실행:  streamlit run app.py
- Turso 접속 정보가 .streamlit/secrets.toml 에 있으면 Turso, 없으면 로컬 SQLite(oreum.db) 를 사용
- 화면 파일은 views/ 폴더에 있음
"""
import streamlit as st

import seo
import ui

st.set_page_config(page_title="OREUM: 제주 오름 3D 지도", page_icon="static/favicon-16.png", layout="wide",
                   initial_sidebar_state="collapsed")
try:
    seo.inject(dict(st.secrets))
except Exception:
    seo.inject({})

pages = [st.Page("views/explore.py", title="탐색", url_path="explore", default=True),
         st.Page("views/peaks.py", title="봉우리 관리", url_path="peaks"),
         st.Page("views/courses.py", title="코스 관리", url_path="courses"),
         st.Page("views/hikes.py", title="등반 기록", url_path="hikes"),
         st.Page("views/stats.py", title="통계", url_path="stats")]
assert [p for p, _ in ui.PAGES] == ["views/explore.py", "views/peaks.py", "views/courses.py", "views/hikes.py", "views/stats.py"]

# 메뉴는 직접 만든 위쪽 메뉴와 3D 지도 안에 있으므로 기본 메뉴는 숨김
page = st.navigation(pages, position="hidden")
is_explore = page.url_path in ("", "explore")
# 스타일과 위쪽 메뉴를 여기서 먼저 그리면 화면을 바꿔도 같은 자리에 남아 있어 깜빡이지 않음
ui.setup(explore=is_explore)
if is_explore:
    st.session_state["_nav_from"] = st.session_state.get("_nav_prev", 0)   # 3D 지도 메뉴 알약이 여기서 출발
    st.session_state["_nav_prev"] = 0
else:
    ui.topbar(page.title)
page.run()
