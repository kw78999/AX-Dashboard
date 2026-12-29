import json
import re
from dataclasses import asdict, dataclass, field

import pandas as pd
from plotly.graph_objects import Figure

from src import visualization as charts
from src.analytics import Analytics, Scope
from src.data_validator import MARKETS, PRODUCTS

DESCRIPTIONS = {
    "get_sales_summary": "Calculate selected volume, market/product totals, overseas share, YoY and MoM.",
    "calculate_growth_rate": "Get YoY for selected months or MoM for the last selected month.",
    "rank_countries": "Rank countries by sales volume, volume increase (change_ton), or growth percentage.",
    "compare_products": "Compare base oil and lubricants by volume and domestic/overseas mix.",
    "compare_markets": "Compare Domestic and Overseas in tons and percentage share.",
    "analyze_monthly_trend": "Get monthly volume, 3-month moving average and monthly seasonality.",
    "detect_anomalies": "Detect IQR outliers per country/product over its available history.",
    "analyze_growth_contribution": "Compare first/last selected years over shared calendar months, or the "
    "selected period with the explicitly specified number of years back. Rank signed contributions.",
    "generate_chart": "Create an interactive chart from computed data and return its underlying values.",
}
MONTH = {
    "type": "string",
    "description": "YYYY-MM. Omitted uses UI filter.",
    "pattern": r"^\d{4}-(0[1-9]|1[0-2])$",
}
LIST = {"type": "array", "items": {"type": "string"}}
COMMON = {
    "start": MONTH,
    "end": MONTH,
    "years": {
        "type": "array",
        "items": {"type": "integer"},
        "description": "Optional year mask. [] clears UI mask.",
    },
    "markets": {"type": "array", "items": {"type": "string", "enum": list(MARKETS)}},
    "countries": LIST,
    "products": {"type": "array", "items": {"type": "string", "enum": list(PRODUCTS)}},
}
YEARS_BACK = {"type": "integer", "minimum": 1, "maximum": 20}
GROUP = {"type": "string", "enum": ["market", "product", "country"]}
EXTRAS = {
    "calculate_growth_rate": {
        "kind": {"type": "string", "enum": ["mom", "yoy"]},
        "years_back": YEARS_BACK,
    },
    "rank_countries": {
        "by": {"type": "string", "enum": ["volume_ton", "change_ton", "growth_pct"]},
        "limit": {"type": "integer", "minimum": 1, "maximum": 25},
        "years_back": YEARS_BACK,
    },
    "analyze_monthly_trend": {"group": GROUP},
    "analyze_growth_contribution": {"years_back": YEARS_BACK},
    "generate_chart": {
        "chart": {"type": "string", "enum": ["trend", "country_rank", "country_yoy", "anomalies"]},
        "group": GROUP,
    },
}


def definitions() -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": {
                    "type": "object",
                    "properties": COMMON | EXTRAS.get(name, {}),
                    "additionalProperties": False,
                },
            },
        }
        for name, description in DESCRIPTIONS.items()
    ]


def records(frame: pd.DataFrame, limit: int = 600) -> dict:
    rows = json.loads(
        frame.head(limit).to_json(orient="records", date_format="iso", double_precision=12)
    )
    return {"rows": rows, "row_count": len(frame), "truncated": len(frame) > limit}


@dataclass
class ToolResult:
    name: str
    arguments: dict
    scope: Scope | None = None
    result: dict = field(default_factory=dict)
    error: str | None = None
    figure: Figure | None = None

    def payload(self) -> dict:
        if self.error:
            return {"error": self.error}
        return {"scope": asdict(self.scope), **self.result}


def _validate_value(name: str, value, schema: dict) -> None:
    expected = {"string": str, "array": list, "integer": int}[schema["type"]]
    if type(value) is not expected:
        raise ValueError(f"{name} 필드의 자료형이 올바르지 않습니다.")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(f"{name} 필드에 지원하지 않는 값이 있습니다.")
    if "pattern" in schema and not re.fullmatch(schema["pattern"], value):
        raise ValueError(f"{name} 필드에는 YYYY-MM 형식이 필요합니다.")
    if "minimum" in schema and not schema["minimum"] <= value <= schema["maximum"]:
        raise ValueError(f"{name} 필드가 허용 범위를 벗어났습니다.")
    if expected is list:
        if len(value) > 200:
            raise ValueError(f"{name} 필드에 최대 200개 값을 지정할 수 있습니다.")
        for item in value:
            _validate_value(name, item, schema["items"])


def validate_arguments(name: str, args: dict, data: pd.DataFrame, default: Scope) -> Scope:
    if name not in DESCRIPTIONS:
        raise ValueError("등록된 분석 도구만 실행할 수 있습니다.")
    if not isinstance(args, dict):
        raise ValueError("도구 인자는 JSON 객체여야 합니다.")
    schema = COMMON | EXTRAS.get(name, {})
    if args.keys() - schema.keys():
        raise ValueError("등록되지 않은 도구 인자가 포함되었습니다.")
    for key, value in args.items():
        _validate_value(key, value, schema[key])

    if set(args.get("countries", ())) - set(data["country"]):
        raise ValueError("데이터에 존재하는 국가명을 사용하세요.")
    start, end = args.get("start", default.start), args.get("end", default.end)
    if start > end or not (1900 <= int(start[:4]) <= 2200 and 1900 <= int(end[:4]) <= 2200):
        raise ValueError("1900–2200 범위에서 시작 월이 종료 월보다 앞서거나 같아야 합니다.")
    base = asdict(default)
    # An explicit time span takes precedence over an inherited UI year mask.
    if "start" in args or "end" in args:
        base["years"] = ()
    updated = {
        key: tuple(dict.fromkeys(args.get(key, base[key])))
        for key in ("markets", "countries", "products", "years")
    }
    if any(year < 1900 or year > 2200 for year in updated["years"]):
        raise ValueError("분석 연도는 1900–2200 범위여야 합니다.")
    scope = Scope(start, end, **updated)
    if not len(scope.months()):
        raise ValueError("날짜 범위와 연도 필터에 공통으로 해당하는 월이 없습니다.")
    return scope


def execute(name: str, args: dict, data: pd.DataFrame, default: Scope) -> ToolResult:
    trace = ToolResult(name, args if isinstance(args, dict) else {})
    try:
        scope = validate_arguments(name, args, data, default)
        trace.scope = scope
        engine = Analytics(data, scope)
        result, figure = _calculate(name, args, engine)
        payload = {"observations": len(engine.data), **result}
        json.dumps(payload, allow_nan=False)
        trace.result, trace.figure = payload, figure
    except (ValueError, OverflowError) as exc:
        trace.error = str(exc)
    return trace


def _calculate(name: str, args: dict, engine: Analytics) -> tuple[dict, Figure | None]:
    group = args.get("group")
    years_back = args.get("years_back", 1)
    if name == "get_sales_summary":
        return engine.kpis(), None
    if name == "calculate_growth_rate":
        return engine.growth(args.get("kind", "yoy"), years_back), None
    if name == "rank_countries":
        column = args.get("by", "volume_ton")
        frame = (
            engine.totals("country")
            if column == "volume_ton"
            else engine.country_growth(years_back=years_back)
        )
        frame = frame.dropna(subset=[column]).sort_values([column, "country"], ascending=[False, True])
        return {"ranked_by": column, **records(frame, args.get("limit", 10))}, None
    if name == "compare_products":
        return {**records(engine.totals("product")), "market_mix": records(engine.market_mix())}, None
    if name == "compare_markets":
        frame = engine.totals("market")
        total = frame["volume_ton"].sum()
        frame["share_pct"] = frame["volume_ton"] / total * 100 if total else None
        return records(frame), None
    if name == "analyze_monthly_trend":
        return {**records(engine.trend(group)), "seasonality": records(engine.seasonality())}, None
    if name == "detect_anomalies":
        return {
            "method": "Tukey IQR (1.5×, min. 12 observations per country/product)",
            **records(engine.anomalies()),
        }, None
    if name == "analyze_growth_contribution":
        comparison, frame = engine.contribution(args.get("years_back"))
        return {**comparison, **records(frame)}, None
    chart = args.get("chart", "trend")
    if chart == "country_rank":
        return records(engine.totals("country"), 20), charts.category_bar(engine, "country", 20)
    if chart == "country_yoy":
        frame = engine.country_growth()
        return records(frame), charts.country_change(frame)
    if chart == "anomalies":
        return records(engine.anomalies()), charts.anomalies(engine)
    return records(engine.trend(group)), charts.monthly(engine, group)
