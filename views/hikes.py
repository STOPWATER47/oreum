"""등반 기록: 남기기, 찾아보기, 수정, 삭제"""
from datetime import date

import pandas as pd
import streamlit as st

import queries as q
import ui
import validate as V
from db import DBError
from logic import fmt_dur, now_kst

ui.show_flash()
db = ui.get_db()
ui.head("hikes 테이블", "등반 기록",
        "다녀온 오름과 코스를 기록해요. 실제로 걸린 시간을 남기면 통계에서 안내 시간과 비교할 수 있어요.")

peaks = sorted(q.search_peaks(db, order="name"), key=lambda r: r["name"])
peaks = [p for p in peaks if p["course_count"]]           # 코스가 있는 봉우리만 기록 가능
pids = [p["peak_id"] for p in peaks]
plabel = {p["peak_id"]: f'{p["name"]} ({p["region"]})' for p in peaks}
today = now_kst().date()
STARS = {i: "★" * i + "☆" * (5 - i) for i in range(1, 6)}


def hike_fields(key, d, course_ids, clabel):
    """기록 입력 칸 (form 안에서 호출)"""
    c1, c2 = st.columns([2, 1])
    cid = c1.selectbox("코스 *", course_ids, format_func=clabel.get,
                       index=course_ids.index(d["course_id"]) if d.get("course_id") in course_ids else 0, key=f"{key}_course")
    nick = c2.text_input("닉네임 *", d.get("nickname", ""), max_chars=20, placeholder="예: 오름러버", key=f"{key}_nick")
    c3, c4, c5 = st.columns(3)
    hd = d.get("hiked_on")
    hd = date.fromisoformat(hd) if isinstance(hd, str) else (hd or today)
    day = c3.date_input("다녀온 날 *", hd, min_value=date(2000, 1, 1), max_value=today, key=f"{key}_day")
    dur = c4.number_input("실제 걸린 시간(분, 편도)", 0, 900, int(d.get("duration_min") or 0), step=5,
                          help="모르면 0 으로 두세요.", key=f"{key}_dur")
    rating = c5.select_slider("별점 *", options=[1, 2, 3, 4, 5], value=int(d.get("rating") or 5),
                              format_func=STARS.get, key=f"{key}_rating")
    comment = st.text_area("한 줄 후기", d.get("comment") or "", max_chars=300, height=80,
                           placeholder="예: 정상 분화구 둘레길 바람이 엄청 셌어요", key=f"{key}_comment")
    return {"course_id": cid, "nickname": nick, "hiked_on": day, "duration_min": dur, "rating": rating, "comment": comment}


def save(fn, form, ok_msg):
    clean, errs = V.hike(form, today=today)
    if errs:
        ui.errors(errs)
        return
    try:
        fn(clean)
        ui.flash(ok_msg)
        st.rerun()
    except DBError as err:
        st.error(V.friendly_db_error(err))


@st.dialog("기록 삭제")
def confirm_delete(h):
    with st.container(key="alert-hike"):
        where = h["course_name"] if h["peak_name"] in h["course_name"] else f"{h['peak_name']} {h['course_name']}"
        ui.alert_text("이 기록을 삭제할까요?", f"{h['nickname']} 님의 {where} 기록({h['hiked_on']})은 되돌릴 수 없어요.")
        b1, b2 = st.columns(2)
        if b1.button("취소", key="alert_hike_cancel", use_container_width=True):
            st.rerun()
        if b2.button("삭제", key="alert_hike_ok", use_container_width=True):
            q.delete_hike(db, h["hike_id"])
            ui.flash("기록을 삭제했어요.")
            st.rerun()


tab_add, tab_list = st.tabs(["기록 남기기", "기록 찾아보기, 수정, 삭제"])

with tab_add:
    fid = ui.focus_peak()
    pid = st.selectbox("어디에 다녀왔나요?", pids, index=pids.index(fid) if fid in pids else None,
                       format_func=plabel.get, placeholder="예: 한라산", key="hike_peak")
    if pid:
        if pid != fid:
            st.session_state["focus_peak"] = pid
        cs = q.courses(db, pid)
        cids = [c["course_id"] for c in cs]
        clabel = {c["course_id"]: f'{c["name"]} (편도 {fmt_dur(c["duration_min"])}, {c["difficulty"]})' for c in cs}
        start = {"course_id": st.session_state.get("focus_course")}
        with st.form(f"add_hike_{pid}", border=False):
            form = hike_fields(f"add_{pid}", start, cids, clabel)
            if st.form_submit_button("기록 저장", type="primary"):
                save(lambda c: q.insert_hike(db, c["course_id"], c["nickname"], c["hiked_on"], c["duration_min"],
                                             c["rating"], c["comment"]),
                     form, "등반 기록을 저장했어요. '기록 찾아보기'에서 확인할 수 있어요.")
    else:
        ui.note("봉우리를 고르면 코스와 기록 칸이 나와요. 3D 지도에서 '등반 기록' 버튼을 누르면 자동으로 골라져요.")

with tab_list:
    f1, f2 = st.columns([2, 1])
    fp = f1.selectbox("봉우리", [None] + pids, format_func=lambda i: "전체 봉우리" if i is None else plabel[i], key="hike_filter_peak")
    fn = f2.text_input("닉네임", placeholder="예: 오름러버", key="hike_filter_nick")
    hs = q.search_hikes(db, peak_id=fp, nickname=fn.strip() or None)
    st.caption(f"기록 {len(hs)}건. '샘플'은 예시로 넣어 둔 기록이에요.")
    if hs:
        df = pd.DataFrame([{"날짜": h["hiked_on"], "닉네임": h["nickname"], "봉우리": h["peak_name"], "코스": h["course_name"],
                            "걸린 시간": fmt_dur(h["duration_min"]) if h["duration_min"] else "-",
                            "안내 시간": fmt_dur(h["guide_min"]), "별점": STARS[h["rating"]], "후기": h["comment"] or ""} for h in hs])
        event = st.dataframe(df, hide_index=True, use_container_width=True, on_select="rerun",
                             selection_mode="single-row", key="hike_tbl")
        picked = event.selection.rows if event and event.selection else []
        if picked:
            h = hs[picked[0]]
            st.divider()
            a1, a2 = st.columns([3, 1], vertical_alignment="bottom")
            a1.subheader(f"{h['peak_name']}, {h['nickname']}")
            if a2.button("이 기록 삭제", key=f"del_hike_{h['hike_id']}", use_container_width=True):
                confirm_delete(h)
            cs = q.courses(db, h["peak_id"])
            cids = [c["course_id"] for c in cs]
            clabel = {c["course_id"]: f'{c["name"]} (편도 {fmt_dur(c["duration_min"])})' for c in cs}
            with st.form(f"edit_hike_{h['hike_id']}", border=False):
                form = hike_fields(f"edit_{h['hike_id']}", h, cids, clabel)
                if st.form_submit_button("변경 내용 저장", type="primary"):
                    save(lambda c: q.update_hike(db, h["hike_id"], c["course_id"], c["nickname"], c["hiked_on"],
                                                 c["duration_min"], c["rating"], c["comment"]), form, "기록을 저장했어요.")
        else:
            ui.note("표에서 기록을 고르면 수정하거나 삭제할 수 있어요.")
    else:
        ui.note("조건에 맞는 기록이 없어요.")
