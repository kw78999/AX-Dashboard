from dataclasses import replace

import pandas as pd
import pytest

from src.analytics import Analytics, Scope, growth_rate


def tiny():
    rows = [
        ("2025-01", "South Korea", "Domestic", "Base Oil", 50),
        ("2025-01", "India", "Overseas", "Lubricants", 10),
        ("2025-02", "South Korea", "Domestic", "Base Oil", 60),
        ("2025-02", "India", "Overseas", "Lubricants", 10),
        ("2025-12", "South Korea", "Domestic", "Base Oil", 90),
        ("2025-12", "India", "Overseas", "Lubricants", 10),
        ("2026-01", "South Korea", "Domestic", "Base Oil", 75),
        ("2026-01", "India", "Overseas", "Lubricants", 25),
        ("2026-02", "South Korea", "Domestic", "Base Oil", 84),
        ("2026-02", "India", "Overseas", "Lubricants", 36),
    ]
    frame = pd.DataFrame(rows, columns=["date", "country", "market", "product", "sales_volume_ton"])
    frame["date"] = pd.to_datetime(frame["date"])
    return frame.assign(year=frame["date"].dt.year, month=frame["date"].dt.month)


def test_hand_calculated_kpis_growth_and_rank():
    engine = Analytics(tiny(), Scope("2026-01", "2026-02"))
    assert engine.kpis() == pytest.approx(
        {
            "total_ton": 220,
            "domestic_ton": 159,
            "overseas_ton": 61,
            "overseas_share_pct": 61 / 220 * 100,
            "yoy_pct": (220 - 130) / 130 * 100,
            "mom_pct": 20,
            "base_oil_ton": 159,
            "lubricants_ton": 61,
        }
    )
    assert engine.totals("country")["country"].tolist() == ["South Korea", "India"]
    assert engine.totals("product")["volume_ton"].tolist() == [159, 61]
    assert engine.market_mix()["share_pct"].tolist() == [100, 100]
    assert engine.growth("mom")["previous_months"] == ["2026-01"]
    with pytest.raises(ValueError):
        engine.totals("date")
    with pytest.raises(ValueError):
        engine.monthly("unknown")


def test_filters_and_comparable_history(demo, scope):
    chosen = replace(
        scope, years=(2026,), markets=("Overseas",), countries=("India",), products=("Lubricants",)
    )
    engine = Analytics(demo, chosen)
    assert len(engine.data) == 12
    assert len(engine.history) == 60
    assert engine.data["country"].eq("India").all()
    assert engine.growth()["previous_months"] == [f"2025-{month:02}" for month in range(1, 13)]
    assert engine.kpis()["yoy_pct"] > 0
    assert engine.kpis()["domestic_ton"] == 0


def test_no_comparison_no_rows_and_zero():
    source = tiny()
    first = Analytics(source, Scope("2025-01", "2025-01"))
    assert first.kpis()["mom_pct"] is None and first.kpis()["yoy_pct"] is None
    gaps = Analytics(source, Scope("2026-01", "2026-03"))
    assert gaps.growth()["growth_pct"] is None
    assert gaps.growth("mom")["growth_pct"] is None
    assert pd.isna(gaps.monthly().iloc[-1]["volume_ton"])
    zero = Analytics(source.assign(sales_volume_ton=0), Scope("2026-01", "2026-02"))
    assert zero.kpis()["total_ton"] == 0
    assert zero.kpis()["overseas_share_pct"] is None
    assert zero.growth()["growth_pct"] is None
    assert zero.market_mix()["share_pct"].isna().all()
    assert growth_rate(0, 5) == -100
    empty = Analytics(source.head(0), Scope("2026-01", "2026-02"))
    assert empty.totals("country").empty
    assert empty.seasonality().empty
    assert empty.monthly("market").empty
    assert empty.country_growth().empty
    assert empty.contribution()[0]["net_change_ton"] is None


def test_trend_seasonality_anomalies_and_heatmap(demo, scope):
    analysis = Analytics(demo, scope)
    trend = analysis.trend()
    assert pd.isna(trend.loc[1, "rolling_3m_ton"])
    assert trend.loc[2, "rolling_3m_ton"] == pytest.approx(trend.loc[:2, "volume_ton"].mean())
    assert set(analysis.trend("market")["market"]) == {"Domestic", "Overseas"}
    assert analysis.seasonality()["observations"].eq(5).all()
    assert analysis.heatmap().shape == (5, 12)
    china = Analytics(demo, replace(scope, countries=("China",), products=("Base Oil",)))
    events = china.anomalies()
    assert ((events["date"] == "2024-08-01") & events["direction"].eq("Low")).any()


def test_growth_contribution_uses_common_months_and_excludes_gaps():
    source = tiny()
    engine = Analytics(source, Scope("2025-02", "2026-02"))
    context, frame = engine.contribution()
    assert context["current_months"] == ["2026-02"]
    assert context["previous_months"] == ["2025-02"]
    assert context["net_change_ton"] == 50
    assert frame.set_index("country").loc["India", "contribution_pct"] == 52
    incomplete = source.drop(source.index[-1])
    context, frame = Analytics(incomplete, Scope("2026-01", "2026-02")).contribution(1)
    assert context["comparable_countries"] == 1
    assert pd.isna(frame.set_index("country").loc["India", "change_ton"])
