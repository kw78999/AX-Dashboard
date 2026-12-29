from io import BytesIO

import pandas as pd
import pytest

from scripts.generate_demo_data import generate, write_files
from src.data_loader import DATA_DIR, load_demo, read_sales, workbook_sheets
from src.data_validator import RECORD_KEYS, validate_sales


def test_reproducible_full_grid(demo):
    expected = generate()
    pd.testing.assert_frame_equal(expected, generate())
    assert not expected.equals(generate(1))
    assert len(demo) == 1200
    assert demo["country"].nunique() == 10
    assert demo["date"].nunique() == 60
    assert demo.groupby(["date", "country"]).size().eq(2).all()
    assert demo["sales_volume_ton"].ge(0).all()
    assert not demo.duplicated(RECORD_KEYS).any()
    pd.testing.assert_frame_equal(demo, validate_sales(expected).data)


def test_csv_excel_and_validation_fixture(tmp_path, demo):
    write_files(tmp_path)
    workbook = (tmp_path / "demo_sales.xlsx").read_bytes()
    assert workbook_sheets(workbook) == ["Sales", "Data Dictionary"]
    xlsx = validate_sales(read_sales(workbook, "DATA.XLSX", "Sales"))
    csv = validate_sales(read_sales((tmp_path / "demo_sales.csv").read_bytes(), "demo_sales.csv"))
    pd.testing.assert_frame_equal(xlsx.data, demo)
    pd.testing.assert_frame_equal(csv.data, demo)
    errors = validate_sales(
        read_sales((DATA_DIR / "invalid_sales.csv").read_bytes(), "invalid_sales.csv")
    )
    assert {"negative_volume", "duplicate_key", "invalid_date", "missing_value", "invalid_type"} <= set(
        errors.issues["코드"]
    )
    assert errors.excluded == 6


def test_korean_and_corrupt_files():
    csv = "country,sales_volume_ton\n베트남,1\n".encode("cp949")
    assert read_sales(csv, "data.csv").iloc[0]["country"] == "베트남"
    with pytest.raises(ValueError, match="CSV"):
        read_sales(b"", "empty.csv")
    with pytest.raises(ValueError, match="CP949"):
        read_sales(b"country\n\xff\n", "wrong.csv")
    with pytest.raises(ValueError, match="XLSX"):
        workbook_sheets(b"csv")
    with pytest.raises(ValueError, match="XLSX"):
        read_sales(b"csv", "bad.xlsx")
    with pytest.raises(ValueError, match="CSV 또는 XLSX"):
        read_sales(b"csv", "bad.txt")
    output = BytesIO()
    pd.DataFrame({"a": [1]}).to_excel(output, index=False)
    with pytest.raises(ValueError, match="시트"):
        read_sales(output.getvalue(), "valid.xlsx", "missing")


def test_required_columns_types_categories_and_date():
    frame = load_demo().head(7).copy()
    assert not validate_sales(frame.drop(columns="country")).schema_valid
    assert "empty_data" in set(validate_sales(frame.head(0)).issues["코드"])
    frame.loc[0, "month"] = "13"
    frame.loc[1, "product"] = "Other"
    frame.loc[2, "date"] = "2022-02-01"
    frame.loc[3, "market"] = "Domestic"
    frame.loc[4, "sales_volume_ton"] = "inf"
    frame.loc[5, "date"] = "2022-01-02"
    result = validate_sales(frame)
    assert result.excluded == 6
    assert {
        "invalid_type",
        "invalid_category",
        "date_mismatch",
        "market_mismatch",
        "invalid_date",
    } <= set(result.issues["코드"])


def test_iqr_warnings_remain_in_dataset():
    result = validate_sales(load_demo())
    assert result.excluded == 0
    assert len(result.issues) > 0
    assert result.issues["코드"].eq("iqr_outlier").all()


def test_duplicate_key_is_flagged_even_when_one_row_has_invalid_values():
    first = load_demo().head(1)
    duplicate = first.assign(month=True, sales_volume_ton="invalid")
    result = validate_sales(pd.concat([first, duplicate], ignore_index=True))
    assert result.data.empty
    assert result.issues["코드"].eq("duplicate_key").sum() == 2
    assert set(result.issues.loc[result.issues["코드"].eq("invalid_type"), "컬럼"]) == {
        "month",
        "sales_volume_ton",
    }
