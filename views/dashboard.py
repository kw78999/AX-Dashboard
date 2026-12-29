from html import escape

import streamlit as st

from src import visualization as charts
from src.analytics import Analytics


def show_chart(figure, key: str) -> None:
    st.plotly_chart(
        figure,
        width="stretch",
        key=key,
        config={
            "displayModeBar": False,
            "scrollZoom": False,
            "responsive": True,
        },
    )


def _metric_cards(engine: Analytics) -> None:
    kpis = engine.kpis()
    metrics = [
        ("총 판매량", "total_ton", "선택 기간 합계"),
        ("국내 판매량", "domestic_ton", "대한민국"),
        ("해외 판매량", "overseas_ton", "해외 시장 합계"),
        ("해외 판매 비중", "overseas_share_pct", "전체 판매량 기준"),
        ("전년 동기 대비", "yoy_pct", "선택 월과 전년 동일 월 비교"),
        ("전월 대비", "mom_pct", "마지막 선택 월과 직전 월 비교"),
        ("기유 판매량", "base_oil_ton", "Base Oil"),
        ("윤활유 판매량", "lubricants_ton", "Lubricants"),
    ]
    cards = []
    for title, key, note in metrics:
        number = kpis[key]
        unit = "%" if key.endswith("_pct") else "톤"
        direction = ""
        if number is None:
            value, unit = "N/A", ""
        elif key in {"yoy_pct", "mom_pct"}:
            value = f"{number:+.1f}" if number else "0.0"
            direction = "ax-rise" if number > 0 else "ax-fall" if number < 0 else ""
        else:
            value = f"{number:,.1f}" if unit == "%" else f"{number:,.0f}"
        cards.append(
            '<div class="ax-kpi"><span class="ax-kpi-label">'
            f'{title}</span><strong class="{direction}">{escape(value)} <small>{unit}</small></strong>'
            f'<span class="ax-kpi-note">{note}</span></div>'
        )
    st.html(f'<section class="ax-kpis" aria-label="핵심 판매 지표">{"".join(cards)}</section>')


def render(engine: Analytics) -> None:
    st.title("판매 실적 대시보드")
    st.caption(f"기유·윤활유 · {engine.scope.describe()}")
    if engine.data.empty:
        st.info("선택한 조건에 해당하는 판매 데이터가 없습니다. 필터를 조정하세요.")
        return

    _metric_cards(engine)
    st.subheader("판매 추이")
    with st.container(border=True, key="panel_monthly"):
        st.markdown("#### 월별 판매량")
        show_chart(charts.monthly(engine), "dashboard_monthly")
        seasonal = engine.seasonality()
        if not seasonal.empty:
            peak = seasonal.loc[seasonal["average_ton"].idxmax()]
            st.caption(
                f"선택 기간에서 월 평균 판매량이 가장 높은 달은 {int(peak['month'])}월입니다 "
                f"({peak['average_ton']:,.0f}톤, 관측 {int(peak['observations'])}회)."
            )

    left, right = st.columns(2, gap="medium")
    with left.container(border=True, key="panel_annual"):
        st.markdown("#### 연도별 판매량")
        show_chart(charts.annual(engine), "dashboard_annual")
    with right.container(border=True, key="panel_heatmap"):
        st.markdown("#### 연도·월별 판매량")
        show_chart(charts.heatmap(engine), "dashboard_heatmap")

    st.subheader("시장 및 제품 구성")
    left, right = st.columns(2, gap="medium")
    with left.container(border=True, key="panel_market"):
        st.markdown("#### 국내·해외 판매량")
        show_chart(charts.category_bar(engine, "market"), "dashboard_market")
    with right.container(border=True, key="panel_product"):
        st.markdown("#### 제품군별 판매량")
        show_chart(charts.category_bar(engine, "product"), "dashboard_product")
    with st.container(border=True, key="panel_mix"):
        st.markdown("#### 제품군별 시장 구성")
        show_chart(charts.mix(engine), "dashboard_mix")

    st.subheader("국가별 실적")
    left, right = st.columns(2, gap="medium")
    with left.container(border=True, key="panel_country"):
        st.markdown("#### 국가별 판매량 순위")
        show_chart(charts.category_bar(engine, "country", 20), "dashboard_country")
    with right.container(border=True, key="panel_country_yoy"):
        st.markdown("#### 국가별 YoY 성장률")
        year = engine.months[-1].year
        st.caption(f"선택 기간 중 {year}년의 선택 월과 전년 같은 달을 비교합니다.")
        growth = engine.country_growth(engine.months[engine.months.year == year])
        if growth["growth_pct"].notna().any():
            show_chart(charts.country_change(growth), "dashboard_growth")
        else:
            st.info("완전한 비교 기간과 0을 초과하는 기준 판매량이 있는 국가가 없습니다.")
        if growth["growth_pct"].isna().any():
            with st.expander("N/A 국가와 비교 근거"):
                st.dataframe(growth, hide_index=True)

    st.subheader("판매량 이상치")
    with st.container(border=True, key="panel_anomalies"):
        st.caption("국가·제품별 전체 관측 이력의 IQR 기준을 적용하고, 선택 기간의 이상치만 표시합니다.")
        flagged = engine.anomalies()
        if flagged.empty:
            st.info("선택한 조건에서 탐지된 이상치가 없습니다.")
        else:
            show_chart(charts.anomalies(engine), "dashboard_anomalies")
            st.dataframe(
                flagged[
                    [
                        "date",
                        "country",
                        "product",
                        "sales_volume_ton",
                        "lower_bound",
                        "upper_bound",
                        "direction",
                    ]
                ],
                hide_index=True,
            )
