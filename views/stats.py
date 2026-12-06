"""통계: GROUP BY · JOIN 결과를 숫자 카드와 차트로 (쓰인 SQL 도 함께 보여줌)"""
import altair as alt
import pandas as pd
import streamlit as st

import queries as q
import ui

db = ui.get_db()
ui.head("GROUP BY · JOIN · 집계 함수", "통계", "데이터베이스에 저장된 봉우리·코스·기록을 SQL 로 모아 본 결과예요. 각 표 아래에서 쓰인 SQL 을 볼 수 있어요.")

s = db.query(q.SQL_STATS_SUMMARY)[0]
ui.kpis([("봉우리", s["peaks"], "곳", True), ("코스", s["courses"], "개", False),
         ("지도 경로가 있는 코스", s["courses_with_path"], "개", False), ("등반 기록", s["hikes"], "건", False),
         ("평균 별점", s["avg_rating"] if s["avg_rating"] is not None else "-", "/ 5", False)])


def block(title, sql, chart=None, note=None):
    st.markdown(f"#### {title}")
    df = pd.DataFrame(db.query(sql))
    if df.empty:
        ui.note("아직 데이터가 없어요.")
    else:
        if chart:
            x, y = chart
            # SQL 의 ORDER BY 순서를 그대로 쓰고(가나다순 재정렬 방지), 항목이 적으면 글자를 눕히지 않음
            angle = 0 if len(df) <= 6 else -40
            ch = (alt.Chart(df).mark_bar(color="#111312", cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
                  .encode(x=alt.X(f"{x}:N", sort=None, axis=alt.Axis(labelAngle=angle, title=None)),
                          y=alt.Y(f"{y}:Q", title=None), tooltip=[x, y])
                  .properties(height=240))
            st.altair_chart(ch, use_container_width=True)
        st.dataframe(df, hide_index=True, use_container_width=True)
    if note:
        st.caption(note)
    with st.expander("쓰인 SQL 보기"):
        st.code(sql.strip(), language="sql")


c1, c2 = st.columns(2, gap="large")
with c1:
    block("권역별 봉우리", q.SQL_STATS_AREA, ("권역", "봉우리수"), "regions LEFT JOIN peaks → 권역으로 GROUP BY")
with c2:
    block("해발 구간별 봉우리", q.SQL_STATS_ELEVATION, ("해발구간", "봉우리수"), "CASE 로 구간을 나눈 뒤 GROUP BY")
c3, c4 = st.columns(2, gap="large")
with c3:
    block("비고가 큰 오름 TOP 10", q.SQL_STATS_TOP_PROMINENCE, ("봉우리", "비고"), "비고 = 주변 땅보다 솟은 높이")
with c4:
    block("난이도별 코스", q.SQL_STATS_DIFFICULTY, ("난이도", "코스수"), "추정값개수 = 비고로 추정한 코스 수 (SUM(is_estimated))")
block("코스별 등반 기록", q.SQL_STATS_HIKES, None, "3개 테이블 JOIN · 실제 걸린 시간 평균과 안내 시간을 나란히 비교")
