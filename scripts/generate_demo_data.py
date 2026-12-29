from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
BASELINES = {
    "South Korea": (11200, 4400, 0.018, 0.035),
    "United States": (9100, 2100, 0.074, 0.088),
    "China": (10200, 2600, -0.047, -0.032),
    "Japan": (5900, 1750, -0.014, 0.006),
    "India": (5300, 1580, 0.13, 0.19),
    "Vietnam": (2300, 840, 0.11, 0.15),
    "Singapore": (4300, 680, 0.039, 0.041),
    "Germany": (3600, 1260, 0.025, 0.057),
    "Netherlands": (3100, 660, 0.046, 0.05),
    "United Arab Emirates": (2750, 890, 0.083, 0.097),
}
SEASONALITY = (0.91, 0.87, 1.02, 1.00, 1.04, 1.06, 0.97, 0.94, 1.03, 1.06, 1.09, 1.01)
YEAR_EFFECTS = (1.0, 1.018, 0.98, 1.027, 1.041)
EVENTS = {
    ("China", "Base Oil", "2024-08"): 0.42,
    ("United States", "Base Oil", "2025-11"): 1.52,
    ("South Korea", "Lubricants", "2023-02"): 0.56,
    ("India", "Lubricants", "2026-09"): 1.45,
}


def generate(seed: int = 2026) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    records = []
    for date in pd.date_range("2022-01-01", periods=60, freq="MS"):
        elapsed = date.year - 2022
        month_factor = SEASONALITY[date.month - 1]
        for country, (base_oil, lubricants, oil_growth, lube_growth) in BASELINES.items():
            market = "Domestic" if country == "South Korea" else "Overseas"
            for product, baseline, growth in (
                ("Base Oil", base_oil, oil_growth),
                ("Lubricants", lubricants, lube_growth),
            ):
                season = month_factor if product == "Base Oil" else 1 + (month_factor - 1) * 1.25
                demand = (
                    1.12 if date.year >= 2025 and country == "India" and product == "Lubricants" else 1.0
                )
                shock = EVENTS.get((country, product, date.strftime("%Y-%m")), 1.0)
                volume = baseline * (1 + growth) ** elapsed * YEAR_EFFECTS[elapsed]
                volume *= season * demand * shock * rng.lognormal(0, 0.032)
                records.append((date.year, date.month, date, market, country, product, round(volume, 2)))
    return pd.DataFrame(
        records, columns=["year", "month", "date", "market", "country", "product", "sales_volume_ton"]
    )


def write_files(directory: Path = DATA_DIR) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    data = generate()
    data.to_csv(directory / "demo_sales.csv", index=False, encoding="utf-8-sig", date_format="%Y-%m-%d")
    dictionary = pd.DataFrame(
        {
            "Column": ["About", *data.columns],
            "Type": ["Note", "Integer", "Integer", "Date", "Text", "Text", "Text", "Decimal"],
            "Description": [
                "기유·윤활유 기본 판매 데이터. 데이터 구성과 생성 방식은 README에 있습니다.",
                "판매 연도",
                "판매 월",
                "판매 월의 첫날",
                "Domestic / Overseas",
                "판매 국가",
                "Base Oil / Lubricants",
                "월 판매량(톤, 0 이상)",
            ],
        }
    )
    with pd.ExcelWriter(
        directory / "demo_sales.xlsx",
        engine="openpyxl",
        date_format="YYYY-MM-DD",
        datetime_format="YYYY-MM-DD",
    ) as workbook:
        data.to_excel(workbook, sheet_name="Sales", index=False)
        dictionary.to_excel(workbook, sheet_name="Data Dictionary", index=False)
        sales_sheet = workbook.sheets["Sales"]
        sales_sheet.freeze_panes = "D2"
        sales_sheet.auto_filter.ref = sales_sheet.dimensions
        for column, width in zip("ABCDEFG", (12, 12, 16, 16, 25, 18, 22), strict=True):
            sales_sheet.column_dimensions[column].width = width
        for column, width in zip("ABC", (23, 12, 75), strict=True):
            workbook.sheets["Data Dictionary"].column_dimensions[column].width = width

    invalid = data.head(24).copy()
    invalid["date"] = invalid["date"].dt.strftime("%Y-%m-%d")
    invalid["sales_volume_ton"] = invalid["sales_volume_ton"].astype(object)
    invalid.loc[0, "sales_volume_ton"] = None
    invalid.loc[1, "date"] = "2022-02-30"
    invalid.loc[2, "sales_volume_ton"] = -100
    invalid.loc[3, "sales_volume_ton"] = "invalid"
    invalid = pd.concat([invalid, invalid.iloc[[4]]], ignore_index=True)
    invalid.to_csv(directory / "invalid_sales.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    write_files()
