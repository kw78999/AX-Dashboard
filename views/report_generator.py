import streamlit as st

from src.report import generate_report


def render(engine, client, model, source: str, version: int) -> None:
    st.title("경영 보고서 생성")
    st.caption(f"보고서 분석 범위 · {engine.scope.describe()}")
    with st.container(border=True):
        language = st.radio(
            "보고서 언어",
            ["ko", "en"],
            horizontal=True,
            format_func=lambda key: "한국어" if key == "ko" else "English",
        )
        ai_enabled = client is not None and st.toggle("AI 분석 포함", value=True)
        web_search = st.checkbox(
            "외부 웹 검색 포함",
            help="선택한 기간과 시장의 유가, 정책금리, 경기 지표 및 산업 이슈를 검색해 출처와 함께 보고서에 넣습니다.",
            disabled=client is None,
        )
        if engine.data.empty:
            st.info("선택한 조건에 판매 기록이 없습니다. 보고서를 생성하려면 필터를 조정하세요.")
        signature = (engine.scope, version, language, ai_enabled, web_search)
        if st.button("보고서 생성", type="primary", disabled=engine.data.empty):
            report_source = source
            if language == "en" and st.session_state.get("data_override") is None:
                report_source = "Reference sales dataset"
            with st.spinner("판매 데이터를 집계하고 보고서를 작성하는 중입니다."):
                report = generate_report(
                    engine,
                    language,
                    report_source,
                    client,
                    model,
                    web_search=web_search,
                    ai_enabled=ai_enabled,
                    synthetic_data=st.session_state.get("data_override") is None,
                )
                st.session_state["sales_report"] = (signature, report, report.word())
    saved = st.session_state.get("sales_report")
    if saved and saved[0] == signature:
        _, report, word = saved
        if report.api_error:
            st.warning("AI 분석을 불러오지 못해 집계 결과로 보고서를 작성했습니다.")
        left, right = st.columns(2)
        left.download_button(
            "Markdown 다운로드", report.markdown(), f"ax_sales_report_{language}.md", "text/markdown"
        )
        right.download_button(
            "Word 다운로드",
            word,
            f"ax_sales_report_{language}.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        with st.container(border=True):
            st.markdown(report.markdown())
