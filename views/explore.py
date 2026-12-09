"""탐색: 3D 지형 지도 (components/explore.html 을 Streamlit 컴포넌트로 띄움)"""
import streamlit as st

import ui
from components.explore_build import payload
from components.explore_component import explore   # 화면 틀(HTML)은 한 번만 등록, 봉우리 데이터는 매번 args 로 보냄


@st.cache_data(show_spinner=False, max_entries=4)
def map_data(version):
    """DB 가 바뀌지 않았으면(version 같음) 지난번 결과를 그대로 사용"""
    return payload(ui.get_db())


def handle(value):
    """지도 안의 메뉴와 '등반 기록' 버튼 신호 (주소 이동이 막힌 환경에서 쓰는 예비 경로)"""
    if not value or value.get("nonce") == st.session_state.get("explore_nonce"):
        return
    st.session_state["explore_nonce"] = value.get("nonce")
    st.session_state["explore_sel"] = value.get("sel")
    peak = value.get("peak") or value.get("sel")
    if peak:
        st.session_state["focus_peak"] = peak
    if value.get("course"):
        st.session_state["focus_course"] = value["course"]
    page = value.get("page", 0)
    if value.get("action") == "nav" and 0 < page < len(ui.PAGES):
        st.switch_page(ui.PAGES[page][0])


handle(st.session_state.get("explore"))       # 지도를 다시 그리기 전에 먼저 처리 → 이동이 빠름
db = ui.get_db()
value = explore(peaks=map_data(db.version), sel=st.session_state.get("explore_sel"),
                nav_from=st.session_state.get("_nav_from", 0), key="explore", default=None)
handle(value)
