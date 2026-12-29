from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from src.agent import Answer
from src.data_loader import DATA_DIR
from src.web_research import WebResearch
from views.ai_analyst import DEFAULT_QUESTION

BASE = """
from app import REFERENCE_SOURCE, demo_data
from src.analytics import Analytics, Scope
data = demo_data()
scope = Scope("2022-01", "2026-12")
engine = Analytics(data, scope)
"""


def test_dashboard_normal_entry_and_filters(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    app = AppTest.from_file("../app.py", default_timeout=45).run()
    assert not app.exception
    assert app.title[0].value == "판매 실적 대시보드"
    assert len(app.get("plotly_chart")) == 9
    app.multiselect(key="scope_years_0").set_value([2026]).run()
    assert app.session_state["stored_scope"][1].years == (2026,)
    assert not app.exception
    app.selectbox(key="scope_end_0").set_value("2022-01").run()
    assert "선택한 조건" in app.info[0].value
    app.selectbox(key="scope_start_0").set_value("2022-02").run()
    assert "종료 월" in app.error[0].value


def test_data_manager_requires_confirmation_and_selects_excel_sheet():
    app = AppTest.from_string(
        BASE
        + """
import streamlit as st
from views.data_management import render
def activate(frame, source):
    st.session_state["activated"] = (len(frame), source)
def reset():
    st.session_state["activated"] = None
render(data, REFERENCE_SOURCE, activate, reset)
""",
        default_timeout=45,
    ).run()
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    uploaded = DATA_DIR / "demo_sales.xlsx"
    app.file_uploader[0].upload(uploaded.name, uploaded.read_bytes(), mime).run()
    assert app.selectbox[0].options == ["Sales", "Data Dictionary"]
    assert not app.error
    assert app.dataframe[-1].value["코드"].eq("iqr_outlier").all()
    app.selectbox[0].select("Data Dictionary").run()
    assert app.error
    uploaded = DATA_DIR / "invalid_sales.csv"
    app.file_uploader[0].set_value((uploaded.name, uploaded.read_bytes(), "text/csv")).run()
    assert app.button[1].proto.disabled
    app.checkbox[0].check().run()
    app.button[1].click().run()
    assert not app.exception
    assert app.session_state["activated"] == (19, "invalid_sales.csv")


def test_ai_analyst_hides_quick_analysis():
    app = AppTest.from_string(
        BASE
        + """
from views.ai_analyst import render
render(data, scope, None, "", 0)
""",
        default_timeout=45,
    ).run()
    assert app.text_area[0].proto.disabled
    assert not app.exception
    assert not app.selectbox
    assert [button.label for button in app.button] == ["질문 분석"]
    assert all(heading.value != "빠른 분석" for heading in app.subheader)


def test_ai_analyst_web_search_checkbox_and_citations(monkeypatch):
    url = "https://www.eia.gov/"
    ask = Mock(
        return_value=Answer(
            "공개 유가 [1](<https://www.eia.gov/>)",
            "OpenAI",
            web_research=WebResearch("EIA 자료 [1]", (url,)),
        )
    )
    monkeypatch.setattr("views.ai_analyst.ask", ask)
    app = AppTest.from_string(
        BASE
        + """
from views.ai_analyst import render
render(data, scope, object(), "gpt-5.4-mini", 0)
""",
        default_timeout=45,
    ).run()
    ask.assert_not_called()
    assert app.text_area[0].label == "판매 데이터에 대해 질문하세요. (GPT-5.4 mini Ver)"
    assert app.text_area[0].value == DEFAULT_QUESTION
    assert app.checkbox[0].value
    next(button for button in app.button if button.label == "질문 분석").click().run()
    assert not app.exception
    assert ask.call_args.args[0] == DEFAULT_QUESTION
    assert ask.call_args.kwargs == {"web_search": True, "synthetic_data": True}
    assert any("EIA 자료 [1](<https://www.eia.gov/>)" in markdown.value for markdown in app.markdown)

    app.text_area[0].set_value("2025년 미국 판매량만 집계해 줘.")
    app.checkbox[0].uncheck()
    next(button for button in app.button if button.label == "질문 분석").click().run()
    assert not app.exception
    assert ask.call_args.args[0] == "2025년 미국 판매량만 집계해 줘."
    assert ask.call_args.kwargs["web_search"] is False


@pytest.mark.parametrize("language, title", [("ko", "경영진 요약"), ("en", "Executive Summary")])
def test_report_page_downloads_both_formats(language, title):
    app = AppTest.from_string(
        BASE
        + """
from views.report_generator import render
render(engine, None, "", REFERENCE_SOURCE, 0)
""",
        default_timeout=45,
    ).run()
    app.radio[0].set_value(language).run()
    app.button[0].click().run()
    assert not app.exception
    assert len(app.get("download_button")) == 2
    _, report, word = app.session_state["sales_report"]
    assert title in report.markdown()
    assert word.startswith(b"PK")


def test_report_page_passes_opt_in_web_search_to_report(monkeypatch):
    from src.report import Report

    report = Report("판매 실적", (), [], "정형 분석")
    generate = Mock(return_value=report)
    monkeypatch.setattr("views.report_generator.generate_report", generate)
    app = AppTest.from_string(
        BASE
        + '\nfrom views.report_generator import render\nrender(engine, object(), "gpt-5.4-mini", REFERENCE_SOURCE, 0)',
        default_timeout=45,
    ).run()
    assert not app.checkbox[0].value
    generate.assert_not_called()
    app.checkbox[0].check().run()
    app.button[0].click().run()
    assert not app.exception
    assert generate.call_args.kwargs["web_search"] is True
    assert len(app.get("download_button")) == 2


def test_architecture_page():
    app = AppTest.from_string("from views.architecture import render\nrender()").run()
    assert not app.exception
    assert app.title[0].value == "시스템 아키텍처"
    assert len(app.get("graphviz_chart")) == 1
