from dataclasses import dataclass

import duckdb
import pandas as pd

from src.data_validator import MARKETS, PRODUCTS, iqr_anomalies


@dataclass(frozen=True)
class Scope:
    start: str
    end: str
    years: tuple[int, ...] = ()
    markets: tuple[str, ...] = ()
    countries: tuple[str, ...] = ()
    products: tuple[str, ...] = ()

    def months(self) -> pd.PeriodIndex:
        months = pd.period_range(self.start, self.end, freq="M")
        return months[months.year.isin(self.years)] if self.years else months

    def describe(self) -> str:
        parts = [f"{self.start} ~ {self.end}"]
        for values in (self.years, self.markets, self.countries, self.products):
            if values:
                parts.append(", ".join(map(str, values)))
        return " · ".join(parts)


def growth_rate(current: float | None, previous: float | None) -> float | None:
    if current is None or previous is None or previous == 0:
        return None
    return (current - previous) / previous * 100


class Analytics:
    def __init__(self, data: pd.DataFrame, scope: Scope):
        self.scope = scope
        mask = pd.Series(True, index=data.index)
        for column, values in (
            ("market", scope.markets),
            ("country", scope.countries),
            ("product", scope.products),
        ):
            if values:
                mask &= data[column].isin(values)
        self.history = data.loc[mask].copy()
        self.history["period"] = pd.to_datetime(self.history["date"]).dt.to_period("M")
        self.months = scope.months()
        self.data = self.history[self.history["period"].isin(self.months)]

    @staticmethod
    def covered_total(data: pd.DataFrame, months: pd.PeriodIndex) -> float | None:
        if not len(months):
            return None
        rows = data[data["period"].isin(months)]
        if rows["period"].nunique() != len(months):
            return None
        return float(rows["sales_volume_ton"].sum())

    def growth(self, kind: str = "yoy", years_back: int = 1) -> dict:
        months = self.months[-1:] if kind == "mom" else self.months
        previous = months - (1 if kind == "mom" else 12 * years_back)
        now_ton = self.covered_total(self.history, months)
        past_ton = self.covered_total(self.history, previous)
        return {
            "current_months": months.astype(str).tolist(),
            "previous_months": previous.astype(str).tolist(),
            "current_ton": now_ton,
            "previous_ton": past_ton,
            "growth_pct": growth_rate(now_ton, past_ton),
        }

    def kpis(self) -> dict:
        def dimension_sum(column: str, category: str) -> float:
            return float(self.data.loc[self.data[column].eq(category), "sales_volume_ton"].sum())

        total = float(self.data["sales_volume_ton"].sum())
        domestic, overseas = (dimension_sum("market", market) for market in MARKETS)
        oil, lube = (dimension_sum("product", product) for product in PRODUCTS)
        return {
            "total_ton": total,
            "domestic_ton": domestic,
            "overseas_ton": overseas,
            "overseas_share_pct": overseas / total * 100 if total else None,
            "yoy_pct": self.growth()["growth_pct"],
            "mom_pct": self.growth("mom")["growth_pct"],
            "base_oil_ton": oil,
            "lubricants_ton": lube,
        }

    def totals(self, dimension: str) -> pd.DataFrame:
        if dimension not in {"year", "market", "country", "product"}:
            raise ValueError("지원하지 않는 집계 기준입니다.")
        with duckdb.connect() as connection:
            connection.register("sales", self.data[[dimension, "sales_volume_ton"]])
            return connection.execute(
                f"SELECT {dimension}, SUM(sales_volume_ton) AS volume_ton FROM sales "
                f"GROUP BY {dimension} ORDER BY volume_ton DESC, {dimension}"
            ).df()

    def market_mix(self) -> pd.DataFrame:
        mix = self.data.groupby(["product", "market"], as_index=False)["sales_volume_ton"].sum()
        mix = mix.rename(columns={"sales_volume_ton": "volume_ton"})
        totals = mix.groupby("product")["volume_ton"].transform("sum")
        return mix.assign(share_pct=mix["volume_ton"].div(totals.where(totals.ne(0))) * 100)

    def monthly(self, group: str | None = None) -> pd.DataFrame:
        if group not in {None, "market", "country", "product"}:
            raise ValueError("지원하지 않는 추세 기준입니다.")
        dates = self.months.to_timestamp()

        def series(rows: pd.DataFrame) -> pd.Series:
            return rows.groupby("date")["sales_volume_ton"].sum().reindex(dates)

        if group is None:
            return series(self.data).rename_axis("date").reset_index(name="volume_ton")
        frames = [
            series(rows).rename_axis("date").reset_index(name="volume_ton").assign(**{group: key})
            for key, rows in self.data.groupby(group, sort=True)
        ]
        return (
            pd.concat(frames, ignore_index=True)
            if frames
            else pd.DataFrame(columns=["date", "volume_ton", group])
        )

    def trend(self, group: str | None = None) -> pd.DataFrame:
        frame = self.monthly(group)
        if group:
            frame["rolling_3m_ton"] = frame.groupby(group)["volume_ton"].transform(
                lambda values: self._rolling(values, frame.loc[values.index, "date"])
            )
        else:
            frame["rolling_3m_ton"] = self._rolling(frame["volume_ton"], frame["date"])
        return frame

    @staticmethod
    def _rolling(values: pd.Series, dates: pd.Series) -> pd.Series:
        series = pd.Series(values.to_numpy(), index=pd.DatetimeIndex(dates), dtype=float)
        return pd.Series(
            series.asfreq("MS").rolling(3, min_periods=3).mean().reindex(series.index).to_numpy(),
            index=values.index,
        )

    def seasonality(self) -> pd.DataFrame:
        monthly = self.monthly().dropna()
        if monthly.empty:
            return pd.DataFrame(columns=["month", "average_ton", "observations"])
        return (
            monthly.assign(month=monthly["date"].dt.month)
            .groupby("month", as_index=False)
            .agg(average_ton=("volume_ton", "mean"), observations=("volume_ton", "size"))
        )

    def heatmap(self) -> pd.DataFrame:
        monthly = self.monthly()
        return (
            monthly.assign(year=monthly["date"].dt.year, month=monthly["date"].dt.month)
            .pivot(index="year", columns="month", values="volume_ton")
            .reindex(columns=range(1, 13))
        )

    def anomalies(self) -> pd.DataFrame:
        flagged = iqr_anomalies(self.history)
        return flagged.loc[flagged["period"].isin(self.months)].drop(columns="period")

    def country_growth(self, months: pd.PeriodIndex | None = None, years_back: int = 1) -> pd.DataFrame:
        current = self.months if months is None else months
        prior = current - 12 * years_back
        relevant = self.history[self.history["period"].isin(current.union(prior))]
        records = []
        for country, history in relevant.groupby("country"):
            now_ton = self.covered_total(history, current)
            past_ton = self.covered_total(history, prior)
            delta = now_ton - past_ton if now_ton is not None and past_ton is not None else None
            records.append((country, now_ton, past_ton, delta, growth_rate(now_ton, past_ton)))
        return pd.DataFrame(
            records, columns=["country", "current_ton", "previous_ton", "change_ton", "growth_pct"]
        ).sort_values(["change_ton", "country"], ascending=[False, True], ignore_index=True)

    def contribution(self, years_back: int | None = None) -> tuple[dict, pd.DataFrame]:
        current = self.months
        if len(current) and years_back is None:
            first, last = int(current[0].year), int(current[-1].year)
            years_back = max(1, last - first)
            if first != last:
                first_months = current[current.year == first].month
                current = current[(current.year == last) & current.month.isin(first_months)]
        years_back = years_back or 1
        frame = self.country_growth(current, years_back)
        comparable = frame["change_ton"].notna()
        net = float(frame.loc[comparable, "change_ton"].sum()) if comparable.any() else None
        frame["contribution_pct"] = frame["change_ton"].div(net) * 100 if net else None
        return {
            "current_months": current.astype(str).tolist(),
            "previous_months": (current - years_back * 12).astype(str).tolist(),
            "net_change_ton": net,
            "comparable_countries": int(comparable.sum()),
        }, frame
