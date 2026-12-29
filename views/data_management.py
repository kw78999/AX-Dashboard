import streamlit as st

from src.data_loader import DATA_DIR, read_sales, workbook_sheets
from src.data_validator import COLUMNS, validate_sales


def render(active_data, source: str, apply_dataset, reset_dataset) -> None:
    st.title("데이터 관리")
    with st.container(border=True):
        st.subheader("현재 분석 데이터")
        st.write(f"{source} · {len(active_data):,}개 판매 기록")
        st.dataframe(active_data.head(10), hide_index=True)
        if st.button("기본 데이터로 복원", disabled=st.session_state.get("data_override") is None):
            reset_dataset()
    with st.container(border=True):
        st.subheader("새 판매 파일 검증")
        st.caption("CSV는 UTF-8, CP949, EUC-KR을 지원합니다. XLSX는 분석할 시트를 선택하세요.")
        upload = st.file_uploader("판매 데이터 파일", type=["csv", "xlsx"], key="sales_upload")
        if upload is not None:
            content = upload.getvalue()
            sheet = 0
            try:
                if upload.name.lower().endswith(".xlsx"):
                    sheet = st.selectbox("분석할 Excel 시트", workbook_sheets(content))
                raw = read_sales(content, upload.name, sheet)
            except ValueError as exc:
                st.error(str(exc))
                return
            result = validate_sales(raw)
            st.markdown("#### 업로드 원본 미리보기")
            st.dataframe(raw.head(30), hide_index=True)
            st.markdown("#### 검증 결과")
            st.write(
                f"입력 {result.input_rows:,}행 · 사용 가능 {len(result.data):,}행 · 제외 대상 {result.excluded:,}행"
            )
            if result.issues.empty:
                st.success("필수 컬럼, 형식, 중복, 판매량 검증을 통과했습니다.")
            else:
                st.dataframe(result.issues, hide_index=True)
                st.caption(
                    "행 번호는 헤더를 1행으로 보는 표 기준입니다. 이상치 주의 행은 분석에 포함됩니다."
                )
            if result.schema_valid and not result.data.empty:
                confirmed = not result.excluded or st.checkbox(
                    "오류를 확인했습니다. 제외 대상 행을 빼고 유효한 행만 사용합니다.",
                    key=f"confirm_upload_{upload.file_id}_{sheet}",
                )
                if st.button("분석에 적용", disabled=not confirmed, type="primary"):
                    label = upload.name + (f" · {sheet}" if isinstance(sheet, str) else "")
                    apply_dataset(result.data, label)
            else:
                st.error("분석에 사용할 수 있는 데이터가 없습니다. 원본 파일을 수정해 주세요.")
    st.subheader("기본 데이터 다운로드")
    left, right = st.columns(2)
    for column, filename, label, download_name, mime in [
        (left, "demo_sales.csv", "CSV 다운로드", "sales_reference.csv", "text/csv"),
        (
            right,
            "demo_sales.xlsx",
            "Excel 다운로드",
            "sales_reference.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ),
    ]:
        column.download_button(label, (DATA_DIR / filename).read_bytes(), download_name, mime)
    with st.expander("필수 컬럼과 입력 규칙"):
        st.code(", ".join(COLUMNS), language=None)
        st.caption(
            "필수 컬럼을 사용하며, 앞뒤 공백을 제거하고 날짜와 수치를 지정된 자료형으로 변환합니다."
        )
        st.write(
            "월의 첫날을 YYYY-MM-01 형식으로 입력하세요. South Korea는 Domestic, 그 외 국가는 Overseas입니다. "
            "제품군은 Base Oil 또는 Lubricants이며 판매량은 0 이상이어야 합니다."
        )
