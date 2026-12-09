"""모든 화면이 같이 쓰는 것: DB 연결, 스타일(CSS), 위쪽 메뉴, 알림"""
import html as _html

import streamlit as st

import db as dbm
from logic import DAYS, now_kst

# 메뉴 순서 = 탐색 화면(3D 지도) 위쪽 메뉴 버튼 순서
PAGES = [("views/explore.py", "탐색"), ("views/peaks.py", "봉우리 관리"), ("views/courses.py", "코스 관리"),
         ("views/hikes.py", "등반 기록"), ("views/stats.py", "통계")]

# st.html 은 인라인 svg 를 지우므로 data URI 이미지로 넣는다
MARK = '<img alt="" width="20" height="20" src="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyMCIgaGVpZ2h0PSIyMCIgdmlld0JveD0iMCAwIDI0IDI0Ij48cGF0aCBkPSJNMiAxOSBMOSA4IEwxMyAxNCBMMTYgMTAgTDIyIDE5IFoiIGZpbGw9IiNDOUYyM0QiLz48L3N2Zz4=">'


@st.cache_resource(show_spinner="데이터베이스에 연결하는 중…")
def get_db():
    try:
        secrets = dict(st.secrets)
    except Exception:          # secrets.toml 이 없으면 로컬 SQLite 사용
        secrets = {}
    d = dbm.connect(secrets)
    dbm.ensure_schema(d)
    dbm.migrate(d)
    return d


def esc(v):
    return _html.escape("" if v is None else str(v))


CSS = """
<style>
@font-face { font-family: 'Archivo'; src: url('app/static/fonts/Archivo.ttf') format('truetype'); font-weight: 100 900; font-stretch: 62% 125%; }
:root { --paper: #E6E7E3; --ink: #111312; --muted: #6C726D; --lime: #C9F23D; --line: rgba(17,19,18,.10);
        --glass: rgba(244,245,242,.72); --display: 'Archivo', 'Pretendard', sans-serif; }
.stApp { background: var(--paper); }
/* 한국어 줄바꿈: 단어 중간에서 끊지 않고(keep-all), 마지막 줄이 너무 짧지 않게(pretty) */
.stApp, .stApp p, .stApp li, .stApp span, .stApp label, .stApp td, .stApp th { word-break: keep-all; overflow-wrap: break-word; }
.stApp p, .stApp li { text-wrap: pretty; }
.o-head h1, .stApp h2, .stApp h3, .stApp h4 { text-wrap: balance; }
[data-testid="stHeader"] { display: none; }
[data-testid="stMainBlockContainer"] { padding: 18px 28px 64px; max-width: 1280px; }
h1, h2, h3 { letter-spacing: -.02em; }

/* 위쪽 메뉴: 3D 지도 화면과 같은 자리와 크기 (가운데 640px, 버튼 5칸 같은 폭) */
.st-key-topbar { position: fixed; top: 0; left: 0; right: 0; z-index: 99; padding: 18px 20px 16px;
                 background: linear-gradient(var(--paper) 72%, rgba(230,231,227,0)); }
.st-key-topbar [data-testid="stHorizontalBlock"] { display: grid !important; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 12px; }
.st-key-topbar [data-testid="stColumn"] { width: auto !important; flex: none !important; min-width: 0; }
.o-brand { display: flex; align-items: center; gap: 12px; text-decoration: none; color: var(--ink); }
.o-brand .wm { font-family: var(--display); font-stretch: 125%; font-weight: 800; font-size: 22px; letter-spacing: .04em; }
.st-key-navpills { position: relative; width: 640px; background: var(--glass); border: 1px solid rgba(255,255,255,.85); border-radius: 999px; padding: 5px;
                   box-shadow: 0 10px 28px rgba(25,30,27,.08); backdrop-filter: blur(18px); gap: 0 !important; }
.st-key-navpills [data-testid="stHorizontalBlock"] { display: flex !important; gap: 0 !important; position: relative; z-index: 1; }
.st-key-navpills [data-testid="stColumn"] { flex: 1 1 0 !important; width: auto !important; }
.st-key-navpills [data-testid="stElementContainer"]:has(.o-ind) { position: absolute; inset: 5px; width: auto !important; margin: 0; z-index: 0; pointer-events: none; }
.o-ind { position: absolute; top: 0; bottom: 0; left: calc(var(--to) * 20%); width: 20%; border-radius: 999px; background: var(--ink);
         animation: o-slide .38s cubic-bezier(.3, .7, .2, 1); }
@keyframes o-slide { from { left: calc(var(--from) * 20%); } }
.st-key-navpills [class*="st-key-nav"] { width: 100%; }
.st-key-navpills [class*="st-key-nav"] [data-testid="stElementContainer"], .st-key-navpills [data-testid="stPageLink"],
.st-key-navpills [data-testid="stPageLink"] > div { width: 100% !important; }
.st-key-navpills { height: auto !important; padding: 5px !important; }
.st-key-navpills [data-testid="stHorizontalBlock"], .st-key-navpills [data-testid="stColumn"], .st-key-navpills [class*="st-key-nav"] { height: 40px; min-height: 40px; align-items: stretch !important; }
.st-key-navpills [class*="st-key-nav"] > [data-testid="stElementContainer"] { width: 100% !important; height: 40px; margin: 0 !important; }
.st-key-navpills [data-testid="stPageLink"], .st-key-navpills [data-testid="stPageLink"] > div { width: 100% !important; height: 40px; }
.st-key-navpills [data-testid="stPageLink-NavLink"], .st-key-navpills [data-testid="stPageLink"] a {
  width: 100%; height: 40px; margin: 0; padding: 0; display: flex; justify-content: center; border-radius: 999px; background: transparent !important; }
.st-key-navpills [data-testid="stPageLink"] p { font-weight: 600; font-size: 14px; color: #3B403C; white-space: nowrap; transition: color .25s; }
.o-clock { display: flex; justify-content: flex-end; }
.o-clock span { display: inline-flex; align-items: center; gap: 8px; height: 44px; padding: 0 18px; border-radius: 999px;
                background: var(--glass); border: 1px solid rgba(255,255,255,.85); font-weight: 700; font-size: 14px; font-variant-numeric: tabular-nums; }
[data-testid="stMainBlockContainer"] { padding-top: 92px !important; }
/* 화면 바뀔 때 이전 화면이 흐려졌다 사라지는 효과 끄기 (깜빡임 방지) */
[data-stale="true"] { opacity: 1 !important; transition: none !important; }
/* 선택 목록(드롭다운): 기본 흰 목록 대신 반투명 메뉴 */
[data-baseweb="popover"] > div { background: transparent !important; box-shadow: none !important; }
[data-baseweb="popover"] ul[role="listbox"], [data-baseweb="popover"] [data-baseweb="menu"] {
  background: rgba(244,245,242,.88) !important; backdrop-filter: blur(18px); border: 1px solid rgba(255,255,255,.9) !important;
  border-radius: 18px !important; padding: 6px !important; box-shadow: 0 18px 40px rgba(25,30,27,.16) !important; }
[data-baseweb="popover"] [role="option"] { border-radius: 999px !important; font-weight: 600; }
[data-baseweb="popover"] [role="option"]:hover { background: rgba(17,19,18,.07) !important; }
[data-baseweb="popover"] [role="option"][aria-selected="true"] { background: var(--ink) !important; color: var(--lime) !important; }

/* 제목 */
.o-head { margin: 10px 0 18px; }
.o-head .eyebrow { font-size: 13px; font-weight: 700; color: var(--muted); }
.o-head h1 { font-family: var(--display); font-stretch: 112%; font-size: clamp(30px, 4vw, 44px); font-weight: 800; line-height: 1.05; margin: 4px 0 8px; padding: 0; }
.o-head p { margin: 0; color: #3B403C; font-size: 15.5px; max-width: 760px; }

/* 카드, 버튼 */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) { border-radius: 22px; }
.stButton button, .stFormSubmitButton button, .stDownloadButton button, [data-testid="stPageLink"] a { border-radius: 999px !important; }
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primaryFormSubmit"] {
  background: var(--lime); color: var(--ink); border: 0; font-weight: 700; }
.stButton button[kind="primary"]:hover, .stFormSubmitButton button[kind="primaryFormSubmit"]:hover { background: #B8E22A; color: var(--ink); }
.stButton button[kind="secondary"], .stFormSubmitButton button[kind="secondaryFormSubmit"] {
  background: rgba(255,255,255,.6); border: 1px solid rgba(17,19,18,.14); color: var(--ink); font-weight: 600; }
[class*="st-key-danger"] .stButton button[kind="primary"] { background: #E9572B; color: #fff; }
[class*="st-key-danger"] .stButton button[kind="primary"]:hover { background: #D24A20; color: #fff; }
[data-testid="stForm"] { background: rgba(255,255,255,.55); border: 1px solid rgba(255,255,255,.9); border-radius: 22px; padding: 22px 22px 8px; }
[data-testid="stDataFrame"] { border-radius: 16px; overflow: hidden; }
.stTabs [data-baseweb="tab-list"], .stTabs [role="tablist"] { gap: 8px; }
.stTabs [data-baseweb="tab"], .stTabs [role="tab"] {
  height: 42px !important; padding: 0 22px !important; border-radius: 10px !important; border: 1px solid rgba(255,255,255,.9) !important;
  background: rgba(255,255,255,.55) !important; color: #3B403C !important; font-weight: 600; }
.stTabs [data-baseweb="tab"] p, .stTabs [role="tab"] p { font-size: 14.5px; font-weight: 600; }
.stTabs [aria-selected="true"] { background: var(--ink) !important; color: var(--lime) !important; border-color: var(--ink) !important; }
.stTabs [aria-selected="true"] p { color: var(--lime) !important; }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"], .stTabs .react-aria-SelectionIndicator { display: none !important; }  /* 선택 탭 아래 검은 밑줄 숨김 */

/* 숫자 카드, 태그 */
.o-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin: 4px 0 18px; }
.o-kpi { background: #111312; color: #E9ECE8; border-radius: 22px; padding: 16px 18px; }
.o-kpi .l { font-size: 12.5px; font-weight: 600; color: #8A918B; }
.o-kpi .v { font-family: var(--display); font-stretch: 112%; font-size: 34px; font-weight: 700; line-height: 1.1; margin-top: 6px; }
.o-kpi .v small { font-size: 14px; color: #8A918B; margin-left: 3px; }
.o-kpi.lime { background: var(--lime); color: var(--ink); } .o-kpi.lime .l, .o-kpi.lime .v small { color: #3B4A10; }
.o-tag { display: inline-flex; align-items: center; height: 26px; padding: 0 10px; border-radius: 999px; font-size: 12.5px; font-weight: 700;
         background: rgba(17,19,18,.07); margin: 0 4px 4px 0; }
.o-tag.ink { background: var(--ink); color: var(--lime); }
.o-note { font-size: 13px; color: var(--muted); }
.o-info { background: rgba(255,255,255,.55); border: 1px solid rgba(255,255,255,.9); border-radius: 16px; padding: 14px 18px; font-size: 14.5px; color: #3B403C; }
@media (max-width: 900px) {
  [data-testid="stMainBlockContainer"] { padding: 12px 14px 48px; }
  .st-key-navpills { width: calc(100vw - 40px); } .st-key-topbar [data-testid="stHorizontalBlock"] { grid-template-columns: 1fr; }
  .o-brand { display: none; }
  .o-clock { display: none; }
}
</style>
/* 삭제 확인 창: 휴대폰 알림처럼 작은 카드, 가운데 문장, 아래 두 버튼(취소 | 삭제) */
[data-testid="stDialog"]:has([class*="st-key-alert"]) { align-items: center !important; }
[data-testid="stDialog"] > div:has([class*="st-key-alert"]) { width: 300px !important; max-width: 86vw !important; border-radius: 16px !important;
  overflow: hidden; margin: 0 auto !important; background: rgba(250, 250, 248, .97) !important; }
section[role="dialog"]:has([class*="st-key-alert"]) { width: 100% !important; border-radius: 0 !important; }
section[role="dialog"]:has([class*="st-key-alert"]) > button,
section[role="dialog"]:has([class*="st-key-alert"]) > h2 { display: none !important; }
section[role="dialog"]:has([class*="st-key-alert"]) > div { padding: 22px 20px 0 !important; }
[class*="st-key-alert"] { gap: 6px !important; text-align: center; }
[class*="st-key-alert"] [data-testid="stMarkdown"], [class*="st-key-alert"] [data-testid="stMarkdownContainer"] { text-align: center !important; width: 100%; }
.o-q { font-size: 16.5px; font-weight: 600; color: #111312; line-height: 1.45; word-break: keep-all; }
.o-sub { font-size: 13.5px; color: #6b6f6c; line-height: 1.5; word-break: keep-all; margin-top: 4px; }
[class*="st-key-alert"] [data-testid="stLayoutWrapper"]:has([data-testid="stHorizontalBlock"]) { margin: 14px 0 0 !important; width: 100% !important; align-self: stretch !important; }
[class*="st-key-alert"] [data-testid="stHorizontalBlock"] { gap: 0 !important; margin: 0 !important; width: 100% !important; border-top: 1px solid rgba(17, 19, 18, .12); }
[class*="st-key-alert"] [data-testid="stHorizontalBlock"] > div { padding: 0 !important; min-width: 0; }
[class*="st-key-alert"] [data-testid="stHorizontalBlock"] > div:first-child { border-right: 1px solid rgba(17, 19, 18, .12); }
[class*="st-key-alert"] .stButton button { background: transparent !important; border: 0 !important; border-radius: 0 !important; height: 50px;
  width: 100%; font-size: 16px; color: #111312 !important; box-shadow: none !important; }
[class*="st-key-alert"] .stButton button:hover { background: rgba(17, 19, 18, .05) !important; }
[class*="st-key-alert"] [data-testid="stHorizontalBlock"] > div:last-child .stButton button { color: #E5484D !important; font-weight: 600; }
"""

EXPLORE_CSS = """
<style>
[data-testid="stHeader"] { display: none; }
[data-testid="stMainBlockContainer"] { padding: 0 !important; max-width: none !important; }
[data-testid="stMain"] { overflow: hidden; }
.stApp { background: #E6E7E3; }
[data-testid="stVerticalBlock"] { gap: 0 !important; }
iframe[title^="oreum_explore"], iframe[title*="oreum_explore"] { display: block; }
</style>
"""


def setup(explore=False):
    st.html(EXPLORE_CSS if explore else CSS)


def topbar(active):
    """위쪽 메뉴: 로고와 페이지 버튼(검은 알약이 직전 메뉴에서 미끄러져 옴)"""
    idx = next((i for i, (_, label) in enumerate(PAGES) if label == active), 0)
    prev = st.session_state.get("_nav_prev", idx)
    st.session_state["_nav_prev"] = idx
    with st.container(key="topbar"):
        c1, c2, c3 = st.columns(3, vertical_alignment="center")
        c1.html('<div class="o-brand"><span class="wm">OREUM</span></div>')
        with c2:
            with st.container(key="navpills"):
                # 알약 + 지금 메뉴 글자색 (매번 새로 그려져서 애니메이션이 다시 재생됨)
                st.html(f'<div class="o-ind" style="--from:{prev};--to:{idx}"></div>'
                        f'<style>.st-key-nav{idx} [data-testid="stPageLink"] p {{ color: var(--lime) !important; }}</style>')
                cols = st.columns(len(PAGES))
                for i, (col, (path, label)) in enumerate(zip(cols, PAGES)):
                    with col:
                        with st.container(key=f"nav{i}"):
                            st.page_link(path, label=label)
        c3.html('<div class="o-clock"></div>')     # 시계는 3D 지도 화면에만 (오른쪽 칸은 메뉴를 가운데 두려고 비워 둠)


def head(eyebrow, title, desc=None):
    st.html(f'<div class="o-head"><div class="eyebrow">{esc(eyebrow)}</div><h1>{esc(title)}</h1>'
            + (f'<p>{esc(desc)}</p>' if desc else '') + '</div>')


def kpis(items):
    """items: [(라벨, 값, 단위, lime 여부)]"""
    cells = "".join(f'<div class="o-kpi{" lime" if lime else ""}"><div class="l">{esc(l)}</div>'
                    f'<div class="v">{esc(v)}<small>{esc(u)}</small></div></div>' for l, v, u, lime in items)
    st.html(f'<div class="o-kpis">{cells}</div>')


def flash(msg):
    """다음 화면에서 한 번 보여줄 알림"""
    st.session_state["_flash"] = msg


def show_flash():
    msg = st.session_state.pop("_flash", None)
    if msg:
        st.toast(msg)


def note(text):
    """안내 문구 (기본 파란 알림 대신 서비스 색에 맞춘 상자)"""
    st.html(f'<div class="o-info">{esc(text)}</div>')


def errors(items):
    st.error("다시 확인해 주세요.\n\n" + "\n".join(f"- {e}" for e in items))


def focus_peak():
    """다른 화면(3D 지도 등)에서 넘겨준 봉우리 id: ?peak= 주소(한 번 읽고 지움) 또는 세션"""
    qp = st.query_params
    if str(qp.get("peak", "")).isdigit():
        st.session_state["focus_peak"] = int(qp["peak"])
        st.session_state.pop("focus_course", None)
    if str(qp.get("course", "")).isdigit():
        st.session_state["focus_course"] = int(qp["course"])
    for k in ("peak", "course"):
        if k in qp:
            del qp[k]
    return st.session_state.get("focus_peak")


def obj(word):
    """목적격 조사: 받침이 있으면 '을', 없으면 '를' (한글이 아니면 '을(를)')"""
    ch = (word or " ")[-1]
    if "가" <= ch <= "힣":
        return "을" if (ord(ch) - 0xAC00) % 28 else "를"
    return "을(를)"


def alert_text(question, detail):
    """삭제 확인 창의 문장: 굵은 질문 한 줄과 회색 설명 한 줄"""
    st.markdown(f'<div class="o-q">{_html.escape(question)}</div><div class="o-sub">{_html.escape(detail)}</div>',
                unsafe_allow_html=True)


def cascade_note(parts):
    """[(이름, 개수)] 중 0개가 아닌 것만 골라 '코스 1개, 등반 기록 2개도 함께 지워지고, 되돌릴 수 없어요.'"""
    items = [f"{name} {n}개" for name, n in parts if n]
    return (", ".join(items) + "도 함께 지워지고, 되돌릴 수 없어요.") if items else "삭제하면 되돌릴 수 없어요."
