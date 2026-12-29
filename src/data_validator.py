from dataclasses import dataclass

import numpy as np
import pandas as pd

COLUMNS = ("year", "month", "date", "market", "country", "product", "sales_volume_ton")
MARKETS = ("Domestic", "Overseas")
PRODUCTS = ("Base Oil", "Lubricants")
SERIES_KEYS = ["country", "product"]
RECORD_KEYS = ["date", *SERIES_KEYS]


@dataclass
class Validation:
    data: pd.DataFrame
    issues: pd.DataFrame
    input_rows: int
    schema_valid: bool = True

    @property
    def excluded(self) -> int:
        return self.input_rows - len(self.data)


def iqr_anomalies(data: pd.DataFrame, min_observations: int = 12) -> pd.DataFrame:
    """Use Tukey fences per country and product over the available history."""
    volume = data.groupby(SERIES_KEYS)["sales_volume_ton"]
    first = volume.transform("quantile", q=0.25)
    third = volume.transform("quantile", q=0.75)
    spread = third - first
    lower = (first - 1.5 * spread).clip(lower=0)
    upper = third + 1.5 * spread
    sales = data["sales_volume_ton"]
    mask = volume.transform("size").ge(min_observations) & ((sales < lower) | (sales > upper))
    return (
        data.loc[mask]
        .assign(
            lower_bound=lower[mask],
            upper_bound=upper[mask],
            direction=np.where(sales[mask] > upper[mask], "High", "Low"),
        )
        .sort_values(RECORD_KEYS)
    )


def validate_sales(raw: pd.DataFrame) -> Validation:
    issue_rows = []

    def issue(mask: pd.Series, code: str, column: str, message: str, level: str = "오류") -> None:
        issue_rows.extend((int(index) + 2, level, code, column, message) for index in mask.index[mask])

    issue_columns = ["행", "수준", "코드", "컬럼", "내용"]
    missing = [column for column in COLUMNS if column not in raw.columns]
    if missing or raw.empty:
        issue_rows.extend((None, "오류", "missing_column", c, "필수 컬럼 누락") for c in missing)
        if raw.empty:
            issue_rows.append((None, "오류", "empty_data", "", "데이터 행이 없습니다."))
        return Validation(
            pd.DataFrame(columns=COLUMNS),
            pd.DataFrame(issue_rows, columns=issue_columns),
            len(raw),
            False,
        )

    data = raw.loc[:, list(COLUMNS)].reset_index(drop=True).copy()
    errors = pd.Series(False, index=data.index)
    for column in COLUMNS:
        data[column] = data[column].map(lambda value: value.strip() if isinstance(value, str) else value)
        blank = data[column].isna() | data[column].eq("")
        issue(blank, "missing_value", column, "필수 값이 비어 있습니다.")
        errors |= blank

    for column, lower, upper in [("year", 1900, 2200), ("month", 1, 12)]:
        original = data[column]
        boolean = original.map(lambda item: isinstance(item, (bool, np.bool_)))
        value = pd.to_numeric(original.mask(boolean), errors="coerce")
        invalid = ~(value.between(lower, upper) & value.eq(value.round()))
        issue(
            invalid & original.notna() & original.ne(""),
            "invalid_type",
            column,
            "허용 범위의 정수가 필요합니다.",
        )
        errors |= invalid
        data[column] = value

    original = data["date"]
    date_text = original.astype(str).str.extract(r"^(\d{4}-\d{2}-\d{2})(?: 00:00:00)?$")[0]
    data["date"] = pd.to_datetime(date_text, format="%Y-%m-%d", errors="coerce")
    invalid_date = data["date"].isna() | data["date"].dt.day.ne(1)
    issue(
        invalid_date & original.notna() & original.ne(""),
        "invalid_date",
        "date",
        "월 첫날(YYYY-MM-01)이 필요합니다.",
    )
    inconsistent = ~invalid_date & (
        data["date"].dt.year.ne(data["year"]) | data["date"].dt.month.ne(data["month"])
    )
    issue(inconsistent & ~errors, "date_mismatch", "date", "날짜의 연·월이 year, month와 다릅니다.")
    errors |= invalid_date | inconsistent

    for column, choices in [("market", MARKETS), ("product", PRODUCTS)]:
        invalid = ~data[column].isin(choices)
        issue(
            invalid & data[column].notna() & data[column].ne(""),
            "invalid_category",
            column,
            f"허용 값은 {', '.join(choices)}입니다.",
        )
        errors |= invalid
    invalid_country = ~data["country"].map(lambda value: isinstance(value, str))
    issue(
        invalid_country & data["country"].notna(),
        "invalid_type",
        "country",
        "국가명은 문자열이어야 합니다.",
    )
    errors |= invalid_country
    mismatch = (data["country"].eq("South Korea") != data["market"].eq("Domestic")) & ~errors
    issue(mismatch, "market_mismatch", "market", "South Korea는 Domestic, 그 외 국가는 Overseas입니다.")
    errors |= mismatch

    original = data["sales_volume_ton"]
    volume = pd.to_numeric(original, errors="coerce")
    invalid_volume = ~np.isfinite(volume) | original.map(
        lambda value: isinstance(value, (bool, np.bool_))
    )
    negative = volume.lt(0)
    issue(
        invalid_volume & original.notna() & original.ne(""),
        "invalid_type",
        "sales_volume_ton",
        "유한한 숫자가 필요합니다.",
    )
    issue(negative, "negative_volume", "sales_volume_ton", "판매량은 0 이상이어야 합니다.")
    errors |= invalid_volume | negative
    data["sales_volume_ton"] = volume

    valid_keys = (
        ~invalid_date & ~invalid_country & data["country"].ne("") & data["product"].isin(PRODUCTS)
    )
    duplicate = data.duplicated(RECORD_KEYS, keep=False) & valid_keys
    issue(duplicate, "duplicate_key", "date, country, product", "동일 키를 가진 모든 행을 제외합니다.")
    clean = data.loc[~(errors | duplicate)].astype(
        {"year": int, "month": int, "sales_volume_ton": float}
    )

    flagged = iqr_anomalies(clean).index
    issue(
        pd.Series(clean.index.isin(flagged), index=clean.index),
        "iqr_outlier",
        "sales_volume_ton",
        "국가·제품별 IQR 범위를 벗어났습니다. 분석에 포함됩니다.",
        "주의",
    )
    return Validation(
        clean.sort_values(RECORD_KEYS).reset_index(drop=True),
        pd.DataFrame(issue_rows, columns=issue_columns).sort_values(["행", "수준"], na_position="first"),
        len(raw),
    )
