"""봉우리 관리: 검색, 추가, 수정, 삭제와 지역 관리"""
import pandas as pd
import streamlit as st

import queries as q
import ui
import validate as V
from db import DBError
from logic import DIFFICULTY

ui.show_flash()
db = ui.get_db()
ui.head("peaks, regions 테이블", "봉우리 관리",
        "오름과 산을 조건으로 찾고, 새로 추가하거나 고치고 지울 수 있어요. 봉우리를 지우면 그 코스와 입산 규칙, 등반 기록도 함께 지워져요.")

regions = q.regions(db)
REGION_LABEL = {r["region_id"]: f'{r["name"]} ({r["city"]} {r["area"]})' for r in regions}
SHAPES = ["", "원형", "원추형", "말굽형", "복합형", "기타"]


def peak_form(key, d=None, with_course=False):
    """봉우리 입력 칸. d 가 있으면 수정용(기존 값으로 채움). 제출되면 입력값 dict, 아니면 None"""
    d = d or {}
    with st.form(key, border=False, clear_on_submit=False):
        c1, c2, c3 = st.columns([2, 1, 2])
        name = c1.text_input("이름 *", d.get("name", ""), max_chars=30, placeholder="예: 다랑쉬오름", key=f"{key}_name")
        kind = c2.selectbox("종류 *", V.KINDS, index=V.KINDS.index(d["kind"]) if d.get("kind") in V.KINDS else 0, key=f"{key}_kind")
        ids = list(REGION_LABEL)
        region_id = c3.selectbox("지역(읍·면·동) *", ids, format_func=REGION_LABEL.get,
                                 index=ids.index(d["region_id"]) if d.get("region_id") in ids else None,
                                 placeholder="예: 조천읍", key=f"{key}_region")
        c4, c5, c6, c7 = st.columns(4)
        lat = c4.number_input("위도 *", 33.0, 34.0, float(d.get("latitude") or 33.40), step=0.0001, format="%.5f", key=f"{key}_lat")
        lon = c5.number_input("경도 *", 126.0, 127.0, float(d.get("longitude") or 126.55), step=0.0001, format="%.5f", key=f"{key}_lon")
        elev = c6.number_input("해발(m) *", 0, 2000, int(d.get("elevation_m") or 0), step=1, key=f"{key}_elev")
        prom = c7.number_input("비고(m) *", 0, 2000, int(d.get("prominence_m") or 0), step=1,
                               help="주변 땅보다 솟은 높이. 해발보다 클 수 없어요.", key=f"{key}_prom")
        c8, c9 = st.columns([1, 3])
        shape_now = d.get("shape") or ""
        shape_opts = SHAPES if shape_now in SHAPES or not shape_now else SHAPES + [shape_now]
        shape = c8.selectbox("분화구 형태", shape_opts, index=shape_opts.index(shape_now),
                             format_func=lambda s: s or "모름", key=f"{key}_shape")
        address = c9.text_input("주소", d.get("address") or "", max_chars=100, key=f"{key}_addr")
        memo = st.text_area("메모", d.get("memo") or "", max_chars=200, height=80,
                            placeholder="예: 정상부 출입 통제(자연휴식년제)", key=f"{key}_memo")
        course = None
        if with_course:
            st.markdown("**첫 코스도 같이 등록** (선택)")
            add_course = st.checkbox("코스도 함께 저장해요", value=False, key=f"{key}_addc")
            k1, k2, k3 = st.columns([2, 1.2, 1.2])
            cname = k1.text_input("코스 이름", placeholder="예: 정상 탐방로", key=f"{key}_cname")
            cstart = k2.text_input("출발 지점", placeholder="예: 주차장", key=f"{key}_cstart")
            cend = k3.text_input("도착 지점", placeholder="예: 정상", key=f"{key}_cend")
            k4, k5, k6 = st.columns(3)
            cdist = k4.number_input("거리(km)", 0.0, 30.0, 1.0, step=0.1, key=f"{key}_cdist")
            cdur = k5.number_input("편도 소요시간(분)", 0, 600, 30, step=5, key=f"{key}_cdur")
            cdiff = k6.selectbox("난이도", DIFFICULTY, index=1, key=f"{key}_cdiff")
            if add_course:
                course = {"name": cname, "start_point": cstart, "end_point": cend, "distance_km": cdist,
                          "duration_min": cdur, "difficulty": cdiff}
        label = "변경 내용 저장" if d else "봉우리 추가"
        if st.form_submit_button(label, type="primary"):
            return {"name": name, "kind": kind, "region_id": region_id, "latitude": lat, "longitude": lon,
                    "elevation_m": elev, "prominence_m": prom, "shape": shape, "address": address,
                    "memo": memo}, course
    return None, None


@st.dialog("봉우리 삭제")
def confirm_delete(p):
    c = q.cascade_counts(db, p["peak_id"])
    with st.container(key="alert-peak"):
        ui.alert_text(f"{p['name']}{ui.obj(p['name'])} 삭제할까요?",
                      ui.cascade_note([("코스", c["courses"]), ("입산 규칙", c["rules"]), ("등반 기록", c["hikes"])]))
        b1, b2 = st.columns(2)
        if b1.button("취소", key="alert_peak_cancel", use_container_width=True):
            st.rerun()
        if b2.button("삭제", key="alert_peak_ok", use_container_width=True):
            try:
                q.delete_peak(db, p["peak_id"])
            except DBError as err:
                st.error(V.friendly_db_error(err))
                return
            st.session_state.pop("focus_peak", None)
            ui.flash(f"{p['name']}{ui.obj(p['name'])} 삭제했어요.")
            st.rerun()


@st.dialog("지역 삭제")
def confirm_delete_region(r):
    with st.container(key="alert-region"):
        detail = (f"봉우리 {r['peak_count']}곳이 이 지역에 있어서, DB가 삭제를 막을 거예요 (RESTRICT)." if r["peak_count"]
                  else "삭제하면 되돌릴 수 없어요.")
        ui.alert_text(f"{r['name']}{ui.obj(r['name'])} 삭제할까요?", detail)
        b1, b2 = st.columns(2)
        if b1.button("취소", key="alert_region_cancel", use_container_width=True):
            st.rerun()
        if b2.button("삭제", key="alert_region_ok", use_container_width=True):
            try:
                q.delete_region(db, r["region_id"])
            except DBError as err:
                st.error(V.friendly_db_error(err) + " 이 지역의 봉우리를 먼저 다른 지역으로 옮기거나 지워 주세요.")
                return
            ui.flash(f"지역 {r['name']}{ui.obj(r['name'])} 삭제했어요.")
            st.rerun()


tab_list, tab_add, tab_region = st.tabs(["검색, 수정, 삭제", "새 봉우리 추가", "지역 관리"])

# ------------------------------------------------------------------ 검색
with tab_list:
    f1, f2, f3, f4 = st.columns([2.2, 1.4, 1.2, 1.4])
    keyword = f1.text_input("검색", placeholder="예: 관음사, 조천읍", label_visibility="collapsed")
    areas = f2.multiselect("권역", V.AREAS, placeholder="권역 전체", label_visibility="collapsed")
    kinds = f3.multiselect("종류", V.KINDS, placeholder="종류 전체", label_visibility="collapsed")
    order = f4.selectbox("정렬", ["elevation", "prominence", "name"], label_visibility="collapsed",
                         format_func={"elevation": "해발 높은 순", "prominence": "비고 큰 순", "name": "이름순"}.get)
    g1, g2, g3 = st.columns([2.2, 1.6, 1.6])
    elev = g1.slider("해발(m)", 0, 2000, (0, 2000), step=50)
    diffs = g2.multiselect("코스 난이도", DIFFICULTY, placeholder="난이도 전체")
    max_dur = g3.selectbox("편도 소요시간", [None, 30, 60, 120, 240], format_func=lambda v: "전체" if v is None else f"{v}분 이내")

    rows = q.search_peaks(db, areas=areas, kinds=kinds, elev_range=elev if elev != (0, 2000) else None,
                          difficulties=diffs, keyword=keyword.strip() or None, max_duration=max_dur, order=order)
    st.caption(f"조건에 맞는 봉우리 {len(rows)}곳. 표에서 한 줄을 누르면 아래에서 수정하거나 삭제할 수 있어요.")
    df = pd.DataFrame([{
        "이름": r["name"], "종류": r["kind"], "권역": r["area"], "지역": r["region"],
        "해발(m)": r["elevation_m"], "비고(m)": r["prominence_m"], "형태": r["shape"] or "",
        "코스": r["course_count"], "최단 편도(분)": "" if r["min_duration"] is None else str(r["min_duration"]),
        "기록": r["hike_count"], "별점": "" if r["avg_rating"] is None else f'{r["avg_rating"]:.1f}', "높이 출처": r["height_source"] or ""} for r in rows])
    event = st.dataframe(df, hide_index=True, use_container_width=True, height=360, on_select="rerun",
                         selection_mode="single-row", key="peaks_tbl")

    sel = None
    picked = event.selection.rows if event and event.selection else []
    if picked:
        sel = rows[picked[0]]
        st.session_state["focus_peak"] = sel["peak_id"]
    else:
        fid = ui.focus_peak()
        sel = next((r for r in rows if r["peak_id"] == fid), None) or (q.peak(db, fid) if fid else None)

    if sel:
        st.divider()
        h1, h2 = st.columns([3, 1], vertical_alignment="bottom")
        h1.subheader(f"{sel['name']}")
        tags = [sel["kind"], f"{sel['area']} {sel['region']}", f"해발 {sel['elevation_m']:,}m", f"비고 {sel['prominence_m']}m"]
        if sel.get("shape"):
            tags.append(sel["shape"])
        h1.html("".join(f'<span class="o-tag{" ink" if i == 0 else ""}">{ui.esc(t)}</span>' for i, t in enumerate(tags)))
        with h2:
            if st.button("이 봉우리 삭제", key=f"del_{sel['peak_id']}", use_container_width=True):
                confirm_delete(sel)
            st.page_link("views/courses.py", label="코스 관리로")
        form, _ = peak_form(f"edit_{sel['peak_id']}", sel)
        if form:
            clean, errs = V.peak(form)
            if not errs and q.duplicate_peak(db, clean["name"], clean["region_id"], exclude_id=sel["peak_id"]):
                errs.append("같은 지역에 같은 이름의 봉우리가 이미 있어요.")
            if errs:
                ui.errors(errs)
            else:
                try:
                    q.update_peak(db, sel["peak_id"], clean)
                    ui.flash(f"'{clean['name']}' 정보를 저장했어요.")
                    st.rerun()
                except DBError as err:
                    st.error(V.friendly_db_error(err))
    else:
        ui.note("표에서 봉우리를 고르면 여기에서 수정하거나 삭제할 수 있어요.")

# ------------------------------------------------------------------ 추가
with tab_add:
    st.markdown("새 오름이나 산을 등록해요. **\\*** 는 꼭 입력해야 하는 칸이에요.")
    form, course = peak_form("add_peak", None, with_course=True)
    if form:
        clean, errs = V.peak(form)
        ccourse = None
        if course is not None:
            ccourse, cerrs = V.course(course)
            errs += [f"코스: {e}" for e in cerrs]
        if not errs and q.duplicate_peak(db, clean["name"], clean["region_id"]):
            errs.append("같은 지역에 같은 이름의 봉우리가 이미 있어요.")
        if errs:
            ui.errors(errs)
        else:
            try:
                new_id = q.insert_peak(db, clean, ccourse)     # 봉우리 + 첫 코스를 한 트랜잭션으로
                st.session_state["focus_peak"] = new_id
                ui.flash(f"{clean['name']}{ui.obj(clean['name'])} 추가했어요." + (" 첫 코스도 함께 저장했어요." if ccourse else ""))
                st.rerun()
            except DBError as err:
                st.error(V.friendly_db_error(err))

# ------------------------------------------------------------------ 지역
with tab_region:
    st.markdown("봉우리는 지역(읍·면·동)을 **외래키**로 참조해요. 봉우리가 남아 있는 지역은 지울 수 없어요 (ON DELETE RESTRICT).")
    regs = q.regions_with_counts(db)
    st.dataframe(pd.DataFrame([{"행정시": r["city"], "읍·면·동": r["name"], "권역": r["area"], "봉우리 수": r["peak_count"]}
                               for r in regs]), hide_index=True, use_container_width=True, height=260)
    r1, r2 = st.columns(2)
    with r1:
        with st.form("add_region", border=False):
            st.markdown("**지역 추가**")
            a1, a2, a3 = st.columns([1.4, 1, 1])
            rname = a1.text_input("읍·면·동", placeholder="예: 우도면")
            rcity = a2.selectbox("행정시", V.CITIES)
            rarea = a3.selectbox("권역", V.AREAS)
            if st.form_submit_button("지역 추가", type="primary"):
                clean, errs = V.region({"name": rname, "city": rcity, "area": rarea})
                if errs:
                    ui.errors(errs)
                else:
                    try:
                        q.insert_region(db, clean["city"], clean["name"], clean["area"])
                        ui.flash(f"지역 {clean['name']}{ui.obj(clean['name'])} 추가했어요.")
                        st.rerun()
                    except DBError as err:
                        st.error(V.friendly_db_error(err))
    with r2:
        st.markdown("**지역 삭제**")
        rid = st.selectbox("삭제할 지역", [r["region_id"] for r in regs], index=None, placeholder="예: 우도면",
                           format_func=lambda i: next(f'{r["name"]} (봉우리 {r["peak_count"]}곳)' for r in regs if r["region_id"] == i))
        if rid and st.button("이 지역 삭제", key="del_region"):
            confirm_delete_region(next(r for r in regs if r["region_id"] == rid))
