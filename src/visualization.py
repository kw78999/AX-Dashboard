import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.analytics import Analytics

RED = "#b95365"
ORANGE = "#b97147"
TEAL = "#437e70"
NAVY = "#0e306d"
GRID = "#eae9ed"
PALETTE = [RED, TEAL, ORANGE, NAVY, "#68127a"]
NAMES = {
    "country": "국가",
    "market": "시장",
    "product": "제품군",
    "volume_ton": "판매량 (톤)",
    "date": "판매 월",
    "year": "연도",
    "growth_pct": "YoY (%)",
    "share_pct": "구성 (%)",
    "change_ton": "증감량 (톤)",
    "sales_volume_ton": "판매량 (톤)",
    "direction": "구분",
}
CATEGORIES = {"Domestic": TEAL, "Overseas": RED, "Base Oil": RED, "Lubricants": ORANGE}


def finish(figure: go.Figure, height: int = 310) -> go.Figure:
    figure.update_layout(
        height=height,
        margin=dict(l=8, r=12, t=12, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Arial, sans-serif", size=12, color="#4d535e"),
        legend=dict(orientation="h", x=0, y=1.03, yanchor="bottom", title_text=""),
        hoverlabel=dict(bgcolor="#25272d", font_color="#ffffff", bordercolor="#25272d"),
        separators=".,",
    )
    figure.update_xaxes(showgrid=False, zeroline=False, automargin=True)
    figure.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True)
    return figure


def annual(engine: Analytics) -> go.Figure:
    frame = engine.totals("year").sort_values("year")
    fig = px.bar(
        frame, x=frame["year"].astype(str), y="volume_ton", labels=NAMES, color_discrete_sequence=[RED]
    )
    fig.update_traces(hovertemplate="%{x}<br>%{y:,.0f} 톤<extra></extra>")
    fig.update_xaxes(title=None, type="category")
    return finish(fig, 270)


def monthly(engine: Analytics, group: str | None = None) -> go.Figure:
    frame = engine.trend(group)
    fig = go.Figure()
    if group:
        for index, (name, rows) in enumerate(frame.groupby(group)):
            color = CATEGORIES.get(name, PALETTE[index % len(PALETTE)])
            fig.add_scatter(x=rows["date"], y=rows["volume_ton"], name=name, line=dict(color=color))
    else:
        fig.add_trace(
            go.Scatter(
                x=frame["date"],
                y=frame["volume_ton"],
                name="월별 판매량",
                mode="lines",
                line=dict(color=RED, width=2.6),
                fill="tozeroy",
                fillcolor="rgba(185,83,101,0.10)",
            )
        )
        fig.add_scatter(
            x=frame["date"],
            y=frame["rolling_3m_ton"],
            name="3개월 이동평균",
            mode="lines",
            line=dict(color=ORANGE, dash="dash", width=2),
        )
    fig.update_traces(hovertemplate="%{x|%Y-%m}<br>%{y:,.0f} 톤")
    fig.update_yaxes(title="판매량 (톤)", tickformat="~s")
    fig.update_xaxes(tickformat="%y.%m", dtick="M6" if len(engine.months) > 24 else None)
    return finish(fig, 300)


def category_bar(engine: Analytics, dimension: str, limit: int | None = None) -> go.Figure:
    frame = engine.totals(dimension).head(limit).sort_values("volume_ton")
    fig = px.bar(
        frame,
        x="volume_ton",
        y=dimension,
        orientation="h",
        color=dimension if dimension in {"product", "market"} else None,
        color_discrete_map=CATEGORIES,
        color_discrete_sequence=[RED],
        labels=NAMES,
    )
    fig.update_layout(showlegend=False)
    fig.update_traces(hovertemplate="%{y}<br>%{x:,.0f} 톤<extra></extra>")
    fig.update_yaxes(title=None, categoryorder="total ascending")
    fig.update_xaxes(tickformat="~s", showgrid=True, gridcolor=GRID)
    return finish(fig, 350 if dimension == "country" else 245)


def mix(engine: Analytics) -> go.Figure:
    fig = px.bar(
        engine.market_mix(),
        y="product",
        x="share_pct",
        color="market",
        orientation="h",
        labels=NAMES,
        color_discrete_map=CATEGORIES,
    )
    fig.update_xaxes(range=[0, 100], ticksuffix="%")
    fig.update_yaxes(title=None)
    fig.update_traces(hovertemplate="%{y}<br>%{x:.1f}%")
    return finish(fig, 245)


def country_change(frame: pd.DataFrame, column: str = "growth_pct") -> go.Figure:
    frame = frame.dropna(subset=[column]).sort_values(column)
    fig = go.Figure(
        go.Bar(
            y=frame["country"],
            x=frame[column],
            orientation="h",
            marker_color=[TEAL if value >= 0 else RED for value in frame[column]],
            hovertemplate="%{y}<br>%{x:,.1f}"
            + ("%" if column == "growth_pct" else " 톤")
            + "<extra></extra>",
        )
    )
    fig.update_xaxes(
        title=NAMES[column],
        ticksuffix="%" if column == "growth_pct" else "",
        showgrid=True,
        gridcolor=GRID,
    )
    return finish(fig, 350)


def heatmap(engine: Analytics) -> go.Figure:
    table = engine.heatmap().sort_index(ascending=False)
    fig = go.Figure(
        go.Heatmap(
            x=[f"{month}월" for month in table.columns],
            y=table.index.astype(str),
            z=table.to_numpy(),
            colorscale=[[0, "#f8eeea"], [0.5, "#d09a82"], [1, "#a14d5c"]],
            colorbar=dict(title="톤", tickformat="~s", thickness=11),
            hovertemplate="%{y}년 %{x}<br>%{z:,.0f} 톤<extra></extra>",
            hoverongaps=False,
            xgap=3,
            ygap=3,
        )
    )
    fig.update_yaxes(type="category")
    return finish(fig, 285)


def anomalies(engine: Analytics) -> go.Figure:
    flagged = engine.anomalies()
    fig = px.scatter(
        flagged,
        x="date",
        y="sales_volume_ton",
        color="direction",
        symbol="direction",
        hover_data=["country", "product", "lower_bound", "upper_bound"],
        labels=NAMES,
        color_discrete_map={"High": RED, "Low": NAVY},
    )
    fig.update_traces(marker_size=10)
    fig.update_xaxes(tickformat="%y.%m")
    return finish(fig, 265)
