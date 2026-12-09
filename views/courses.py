"""코스 관리: 봉우리별 코스 + 계절별 입산 규칙 (추가, 수정, 삭제)"""
import pandas as pd
import streamlit as st

import queries as q
import ui
import validate as V
from db import DBError
from logic import DIFFICULTY, entry_status, fmt, fmt_dur, now_kst

ui.show_flash()
db = ui.get_db()
ui.head("courses, trail_rules 테이블", "코스 관리",
        "봉우리를 고르면 그 코스와 계절별 입산 규칙을 관리할 수 있어요. 한라산 탐방로처럼 입산 마감이 있는 코스는 규칙을 등록해 두면 지도에서 '지금 입산 가능한지'를 계산해요.")

peaks = sorted(q.search_peaks(db, order="name"), key=lambda r: r["name"])
ids = [p["peak_id"] for p in peaks]
label = {p["peak_id"]: f'{p["name"]} ({p["region"]}, 해발 {p["elevation_m"]:,}m, 코스 {p["course_count"]}개)' for p in peaks}
fid = ui.focus_peak()
if fid not in ids:                      # 처음 들어오면 코스가 가장 많은 한라산을 보여줌
    fid = next((p["peak_id"] for p in peaks if p["name"] == "한라산"), None)
pid = st.selectbox("봉우리", ids, index=ids.index(fid) if fid in ids else None, format_func=label.get,
                   placeholder="예: 한라산", key="course_peak")
if not pid:
    ui.note("먼저 봉우리를 골라 주세요. 3D 지도에서 봉우리를 고른 뒤 '코스 관리'로 오면 자동으로 선택돼요.")
    st.stop()
if pid != fid:
    st.session_state["focus_peak"] = pid
    st.session_state.pop("focus_course", None)
peak = next(p for p in peaks if p["peak_id"] == pid)


def course_form(key, d=None):
    d = d or {}
    with st.form(key, border=False):
        c1, c2, c3 = st.columns([2, 1.3, 1.3])
        name = c1.text_input("코스 이름 *", d.get("name", ""), max_chars=40, placeholder="예: 성판악 탐방로", key=f"{key}_name")
        start = c2.text_input("출발 지점", d.get("start_point") or "", max_chars=40, key=f"{key}_start")
        end = c3.text_input("도착 지점", d.get("end_point") or "", max_chars=40, key=f"{key}_end")
        c4, c5, c6 = st.columns(3)
        dist = c4.number_input("거리(km) *", 0.0, 30.0, float(d.get("distance_km") or 1.0), step=0.1, key=f"{key}_dist")
        dur = c5.number_input("편도 소요시간(분) *", 0, 600, int(d.get("duration_min") or 30), step=5, key=f"{key}_dur")
        diff = c6.selectbox("난이도 *", DIFFICULTY, index=DIFFICULTY.index(d["difficulty"]) if d.get("difficulty") in DIFFICULTY else 1,
                            key=f"{key}_diff")
        if d.get("is_estimated"):
            st.caption("지금 값은 비고로 추정한 값이에요. 저장하면 '확인된 값'으로 바뀌어요.")
        if st.form_submit_button("변경 내용 저장" if d else "코스 추가", type="primary"):
            return {"name": name, "start_point": start, "end_point": end, "distance_km": dist,
                    "duration_min": dur, "difficulty": diff}
    return None


def rule_form(key, d=None):
    d = d or {}
    with st.form(key, border=False):
        c1, c2, c3 = st.columns(3)
        season = c1.selectbox("계절 *", V.SEASONS, index=V.SEASONS.index(d["season"]) if d.get("season") in V.SEASONS else 0,
                              key=f"{key}_season")
        sm = c2.selectbox("시작 월 *", list(range(1, 13)), index=(d.get("start_month") or 10) - 1, format_func=lambda m: f"{m}월",
                          key=f"{key}_sm")
        em = c3.selectbox("끝 월 *", list(range(1, 13)), index=(d.get("end_month") or 3) - 1, format_func=lambda m: f"{m}월",
                          key=f"{key}_em")
        c4, c5, c6 = st.columns(3)
        op = c4.text_input("입산 시작 *", fmt(d.get("entry_open_min")) or "05:00", placeholder="05:00", key=f"{key}_open")
        cl = c5.text_input("입산 마감 *", fmt(d.get("entry_close_min")) or "", placeholder="12:00", key=f"{key}_close")
        de = c6.text_input("하산 시작 마감", fmt(d.get("descent_by_min")) or "", placeholder="13:30 (없으면 비워 두기)",
                           key=f"{key}_descent")
        note = st.text_input("메모", d.get("note") or "", max_chars=100, key=f"{key}_note")
        if st.form_submit_button("규칙 저장" if d else "규칙 추가", type="primary"):
            return {"season": season, "start_month": sm, "end_month": em, "entry_open": op, "entry_close": cl,
                    "descent_by": de, "note": note}
    return None


@st.dialog("코스 삭제")
def confirm_delete(c):
    n = q.course_cascade_counts(db, c["course_id"])
    with st.container(key="alert-course"):
        ui.alert_text(f"{c['name']}{ui.obj(c['name'])} 삭제할까요?",
                      ui.cascade_note([("입산 규칙", n["rules"]), ("등반 기록", n["hikes"])]))
        b1, b2 = st.columns(2)
        if b1.button("취소", key="alert_course_cancel", use_container_width=True):
            st.rerun()
        if b2.button("삭제", key="alert_course_ok", use_container_width=True):
            try:
                q.delete_course(db, c["course_id"])
            except DBError as err:
                st.error(V.friendly_db_error(err))
                return
            st.session_state.pop("focus_course", None)
            ui.flash(f"{c['name']}{ui.obj(c['name'])} 삭제했어요.")
            st.rerun()


@st.dialog("규칙 삭제")
def confirm_delete_rule(r):
    with st.container(key="alert-rule"):
        ui.alert_text(f"{r['season']} 입산 규칙을 삭제할까요?", "삭제하면 되돌릴 수 없어요.")
        b1, b2 = st.columns(2)
        if b1.button("취소", key="alert_rule_cancel", use_container_width=True):
            st.rerun()
        if b2.button("삭제", key="alert_rule_ok", use_container_width=True):
            q.delete_rule(db, r["rule_id"])
            ui.flash("입산 규칙을 삭제했어요.")
            st.rerun()


# ------------------------------------------------------------------ 코스 목록
courses = q.courses(db, pid)
rules = q.rules(db, [c["course_id"] for c in courses])
now = now_kst()
if peak.get("memo"):
    st.warning(peak["memo"])

rows = []
for c in courses:
    code, text, _ = entry_status(rules.get(c["course_id"], []), c["duration_min"], now.month, now.hour * 60 + now.minute)
    rows.append({"코스": c["name"], "출발 → 도착": f'{c["start_point"] or "-"} → {c["end_point"] or "-"}',
                 "거리(km)": c["distance_km"], "편도": fmt_dur(c["duration_min"]), "난이도": c["difficulty"],
                 "값": "추정" if c["is_estimated"] else "확인", "지도 경로": "있음" if c.get("path") else "없음",
                 "입산 규칙": len(rules.get(c["course_id"], [])), "지금": text, "기록": c["hike_count"]})
tab_list, tab_add = st.tabs([f"코스 {len(courses)}개, 수정과 삭제", "새 코스 추가"])

with tab_list:
    if not courses:
        ui.note("아직 등록된 코스가 없어요. '새 코스 추가'에서 등록해 주세요.")
        sel = None
    else:
        event = st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, on_select="rerun",
                             selection_mode="single-row", key=f"course_tbl_{pid}")
        picked = event.selection.rows if event and event.selection else []
        fc = st.session_state.get("focus_course")
        sel = courses[picked[0]] if picked else next((c for c in courses if c["course_id"] == fc), None)
        if picked:
            st.session_state["focus_course"] = sel["course_id"]

    if sel:
        st.divider()
        h1, h2 = st.columns([3, 1], vertical_alignment="bottom")
        h1.subheader(sel["name"])
        with h2:
            if st.button("이 코스 삭제", key=f"del_course_{sel['course_id']}", use_container_width=True):
                confirm_delete(sel)
        form = course_form(f"edit_course_{sel['course_id']}", sel)
        if form:
            clean, errs = V.course(form)
            if not errs and q.duplicate_course(db, pid, clean["name"], exclude_id=sel["course_id"]):
                errs.append("이 봉우리에 같은 이름의 코스가 이미 있어요.")
            if errs:
                ui.errors(errs)
            else:
                try:
                    q.update_course(db, sel["course_id"], clean)
                    ui.flash(f"'{clean['name']}' 코스를 저장했어요.")
                    st.rerun()
                except DBError as err:
                    st.error(V.friendly_db_error(err))

        # ---------------- 입산 규칙
        st.markdown("#### 계절별 입산 규칙")
        st.caption("동절기와 하절기마다 하나씩 등록할 수 있어요 (UNIQUE: 코스와 계절). 시각은 24시간 형식으로 입력해요.")
        crules = rules.get(sel["course_id"], [])
        for r in crules:
            with st.expander(f'{r["season"]} {r["start_month"]}\\~{r["end_month"]}월, 입산 {fmt(r["entry_open_min"])}\\~{fmt(r["entry_close_min"])}'
                             + (f', 하산 시작 마감 {fmt(r["descent_by_min"])}' if r["descent_by_min"] is not None else "")):
                rf = rule_form(f"rule_{r['rule_id']}", r)
                if rf:
                    clean, errs = V.rule(rf)
                    if errs:
                        ui.errors(errs)
                    else:
                        try:
                            q.update_rule(db, r["rule_id"], clean)
                            ui.flash("입산 규칙을 저장했어요.")
                            st.rerun()
                        except DBError as err:
                            st.error(V.friendly_db_error(err))
                if st.button("이 규칙 삭제", key=f"del_rule_{r['rule_id']}"):
                    confirm_delete_rule(r)
        if len(crules) < 2:
            with st.expander("규칙 추가", expanded=not crules):
                rf = rule_form(f"add_rule_{sel['course_id']}")
                if rf:
                    clean, errs = V.rule(rf)
                    if errs:
                        ui.errors(errs)
                    else:
                        try:
                            q.insert_rule(db, sel["course_id"], clean)
                            ui.flash("입산 규칙을 추가했어요.")
                            st.rerun()
                        except DBError as err:
                            st.error(V.friendly_db_error(err))
    elif courses:
        ui.note("표에서 코스를 고르면 수정하거나 삭제하고 입산 규칙을 관리할 수 있어요.")

with tab_add:
    form = course_form(f"add_course_{pid}")
    if form:
        clean, errs = V.course(form)
        if not errs and q.duplicate_course(db, pid, clean["name"]):
            errs.append("이 봉우리에 같은 이름의 코스가 이미 있어요.")
        if errs:
            ui.errors(errs)
        else:
            try:
                q.insert_course(db, pid, clean)
                ui.flash(f"'{clean['name']}' 코스를 추가했어요.")
                st.rerun()
            except DBError as err:
                st.error(V.friendly_db_error(err))
