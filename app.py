import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="응급의료 접근성 대시보드", layout="wide")

@st.cache_data
def load_data():
    return pd.read_csv("merged.csv")

def filter_data(df, year, sido_list, aging_range):
    out = df[df["연도"] == year]
    if sido_list:
        out = out[out["시도"].isin(sido_list)]
    out = out[
        (out["고령화율_pct"] >= aging_range[0]) &
        (out["고령화율_pct"] <= aging_range[1])
    ]
    return out

def calc_kpi(filtered_df):
    if filtered_df.empty:
        return 0, 0, 0.0, 0.0
    total_hosp = int(filtered_df["응급의료기관_수"].sum())
    zero_cnt = int((filtered_df["응급의료기관_수"] == 0).sum())
    total_pop = filtered_df["총인구"].sum()
    per_100k = round((total_hosp / total_pop) * 100000, 2) if total_pop > 0 else 0.0
    avg_aging = round(float(filtered_df["고령화율_pct"].mean()), 1)
    return total_hosp, zero_cnt, per_100k, avg_aging

def plot_bar(filtered_df):
    grp = (
        filtered_df.groupby("지역유형", as_index=False)["인구10만명당_응급기관수"]
        .mean()
        .round(2)
    )
    fig = px.bar(
        grp, x="지역유형", y="인구10만명당_응급기관수",
        text="인구10만명당_응급기관수",
        title="근거 1: 시군구 유형별 인구 10만 명당 응급의료기관 수(평균)"
    )
    fig.update_traces(textposition="outside")
    return fig

def plot_scatter(filtered_df):
    return px.scatter(
        filtered_df, x="고령화율_pct", y="인구10만명당_응급기관수",
        color="지역유형", hover_data=["시도", "시군구", "응급의료기관_수"],
        title="근거 2: 고령화율(%)과 인구 10만 명당 응급의료기관 수 분포"
    )

def plot_trend(df_all, sido_list):
    sub = df_all[df_all["시도"].isin(sido_list)] if sido_list else df_all
    ems_cols = [c for c in sub.columns if "이송" in c or "구급" in c]
    ems_col = ems_cols[0] if ems_cols else None
    agg_dict = {"응급의료기관_수": "sum"}
    if ems_col and pd.api.types.is_numeric_dtype(sub[ems_col]):
        agg_dict[ems_col] = "mean"
    grp = sub.groupby("연도", as_index=False).agg(agg_dict).sort_values("연도")
    y_cols = [c for c in ["응급의료기관_수", ems_col] if c and c in grp.columns]
    return px.line(grp, x="연도", y=y_cols, markers=True, title="근거 3: 연도별 응급기관 및 119 구급 추이")

df = load_data()

st.title("고령화율과 응급의료 접근성 격차 분석 대시보드")
st.caption("시군구 유형 및 고령화 수준에 따른 응급의료기관 배치와 119 구급 이송 추이")

# 사이드바 필터 (한곳에 배치)
st.sidebar.header("조회 조건 필터")
years = sorted(df["연도"].unique().tolist(), reverse=True)
sel_year = st.sidebar.selectbox("연도 선택", years, index=0)

sidos = sorted(df["시도"].unique().tolist())
sel_sidos = st.sidebar.multiselect("시도 선택 (미선택 시 전체)", sidos, default=[])

min_a, max_a = float(df["고령화율_pct"].min()), float(df["고령화율_pct"].max())
sel_aging = st.sidebar.slider("고령화율(%) 범위", min_a, max_a, (min_a, max_a))

filtered = filter_data(df, sel_year, sel_sidos, sel_aging)

if filtered.empty:
    st.warning("선택한 조건에 해당하는 데이터가 없습니다. 필터 범위를 넓혀 주세요.")
else:
    total_hosp, zero_cnt, per_100k, avg_aging = calc_kpi(filtered)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("총 응급의료기관 수", f"{total_hosp:,}개")
    c2.metric("응급기관 미설치 시군구", f"{zero_cnt}곳")
    c3.metric("인구 10만 명당 기관 수", f"{per_100k}개")
    c4.metric("평균 고령화율", f"{avg_aging}%")

    st.divider()
    col_left, col_right = st.columns(2)
    with col_left:
        st.plotly_chart(plot_bar(filtered), use_container_width=True)
    with col_right:
        st.plotly_chart(plot_scatter(filtered), use_container_width=True)

    st.plotly_chart(plot_trend(df, sel_sidos), use_container_width=True)
