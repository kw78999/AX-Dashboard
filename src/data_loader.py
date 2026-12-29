from io import BytesIO
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
CSV_ENCODINGS = ("utf-8-sig", "cp949", "euc-kr")


def workbook_sheets(content: bytes) -> list[str]:
    try:
        with pd.ExcelFile(BytesIO(content), engine="openpyxl") as book:
            return book.sheet_names
    except Exception as exc:
        raise ValueError("XLSX 통합 문서를 열 수 없습니다. 파일 형식과 손상 여부를 확인하세요.") from exc


def read_sales(content: bytes, filename: str, sheet: str | int = 0) -> pd.DataFrame:
    suffix = Path(filename).suffix.lower()
    if suffix == ".xlsx":
        try:
            return pd.read_excel(BytesIO(content), engine="openpyxl", sheet_name=sheet, dtype=object)
        except Exception as exc:
            raise ValueError("XLSX 시트를 읽을 수 없습니다. 파일과 시트 이름을 확인하세요.") from exc
    if suffix != ".csv":
        raise ValueError("CSV 또는 XLSX 파일을 선택하세요.")
    for encoding in CSV_ENCODINGS:
        try:
            return pd.read_csv(BytesIO(content), encoding=encoding, dtype=str, keep_default_na=False)
        except UnicodeDecodeError:
            continue
        except (pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
            raise ValueError("CSV에 읽을 수 있는 표가 없습니다. 헤더와 쉼표 구분을 확인하세요.") from exc
    raise ValueError("CSV를 UTF-8, CP949 또는 EUC-KR로 저장한 후 다시 업로드하세요.")


def load_demo() -> pd.DataFrame:
    path = DATA_DIR / "demo_sales.csv"
    return read_sales(path.read_bytes(), path.name)
