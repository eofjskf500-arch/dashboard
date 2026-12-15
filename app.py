import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

st.set_page_config(page_title="응급의료 접근성 대시보드", layout="wide")


@st.cache_data
def load_data():
    # 프로젝트 폴더에 merged.csv가 있으면 우선 사용하고,
    # 없으면 업로드된 merged(1).csv를 사용합니다.
    for file_name in ["merged.csv", "merged(1).csv"]:
        try:
            df = pd.read_csv(file_name)
            break
        except FileNotFoundError:
            continue
    else:
        raise FileNotFoundError(
            "CSV 파일을 찾을 수 없습니다. app.py와 같은 폴더에 "
            "merged.csv 또는 merged(1).csv를 넣어 주세요."
        )

    required = [
        "연도", "시도", "시군구", "지역유형", "응급의료기관_수",
        "총인구", "고령화율_pct", "인구10만명당_응급기관수",
        "구급_출동건수", "구급_이송건수", "구급_이송인원"
    ]
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"CSV에 필요한 열이 없습니다: {', '.join(missing)}")

    return df


def filter_data(df, year, sido_list, aging_range):
    out = df[df["연도"] == year].copy()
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
    per_100k = (
        round((total_hosp / total_pop) * 100000, 2)
        if total_pop > 0 else 0.0
    )
    avg_aging = round(float(filtered_df["고령화율_pct"].mean()), 1)
    return total_hosp, zero_cnt, per_100k, avg_aging


def plot_bar(filtered_df):
    grp = (
        filtered_df.groupby("지역유형", as_index=False)
        ["인구10만명당_응급기관수"]
        .mean()
        .round(2)
    )
    fig = px.bar(
        grp,
        x="지역유형",
        y="인구10만명당_응급기관수",
        text="인구10만명당_응급기관수",
        title="근거 1: 시군구 유형별 인구 10만 명당 응급의료기관 수(평균)"
    )
    fig.update_traces(textposition="outside")
    return fig


def plot_scatter(filtered_df):
    return px.scatter(
        filtered_df,
        x="고령화율_pct",
        y="인구10만명당_응급기관수",
        color="지역유형",
        hover_data=["시도", "시군구", "응급의료기관_수"],
        title="근거 2: 고령화율(%)과 인구 10만 명당 응급의료기관 수 분포"
    )


def plot_trend(df_all, sido_list):
    # 응급의료기관 수는 시군구 단위 자료이므로 그대로 연도별 합계
    sub = df_all.copy()
    if sido_list:
        sub = sub[sub["시도"].isin(sido_list)]

    hospital = (
        sub.groupby("연도", as_index=False)["응급의료기관_수"]
        .sum()
        .sort_values("연도")
    )

    # 119 구급 자료는 같은 시도 값이 시군구 행마다 반복되어 있으므로
    # 연도·시도별로 한 번만 남긴 뒤 전국(또는 선택 시도) 합계를 계산
    rescue_unique = sub.drop_duplicates(subset=["연도", "시도"])
    rescue = (
        rescue_unique.groupby("연도", as_index=False)[
            ["구급_출동건수", "구급_이송건수", "구급_이송인원"]
        ]
        .sum()
        .sort_values("연도")
    )

    grp = pd.merge(hospital, rescue, on="연도", how="inner")

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=grp["연도"],
            y=grp["응급의료기관_수"],
            name="응급의료기관 수",
            mode="lines+markers"
        ),
        secondary_y=False
    )

    fig.add_trace(
        go.Scatter(
            x=grp["연도"],
            y=grp["구급_출동건수"],
            name="119 구급 출동건수",
            mode="lines+markers"
        ),
        secondary_y=True
    )
    fig.add_trace(
        go.Scatter(
            x=grp["연도"],
            y=grp["구급_이송건수"],
            name="119 구급 이송건수",
            mode="lines+markers"
        ),
        secondary_y=True
    )

    fig.update_layout(
        title="근거 3: 연도별 응급의료기관 및 119 구급 추이",
        hovermode="x unified",
        legend_title="항목"
    )
    fig.update_xaxes(title_text="연도", tickmode="linear", dtick=1)
    fig.update_yaxes(title_text="응급의료기관 수(개)", secondary_y=False)
    fig.update_yaxes(title_text="119 구급 건수(건)", secondary_y=True)
    return fig


try:
    df = load_data()
except (FileNotFoundError, ValueError) as e:
    st.error(str(e))
    st.stop()


st.title("고령화율과 응급의료 접근성 격차 분석 대시보드")
st.caption("시군구 유형 및 고령화 수준에 따른 응급의료기관 배치와 119 구급 이송 추이")

st.sidebar.header("조회 조건 필터")
years = sorted(df["연도"].unique().tolist(), reverse=True)
sel_year = st.sidebar.selectbox("연도 선택", years, index=0)

sidos = sorted(df["시도"].dropna().unique().tolist())
sel_sidos = st.sidebar.multiselect(
    "시도 선택 (미선택 시 전체)", sidos, default=[]
)

min_a = float(df["고령화율_pct"].min())
max_a = float(df["고령화율_pct"].max())
sel_aging = st.sidebar.slider(
    "고령화율(%) 범위", min_a, max_a, (min_a, max_a)
)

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

    st.plotly_chart(
        plot_trend(df, sel_sidos),
        use_container_width=True
    )
