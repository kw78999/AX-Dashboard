import streamlit as st


def render() -> None:
    st.title("시스템 아키텍처")
    st.markdown("검증된 월별 판매 기록을 바탕으로 대시보드, 자연어 분석, 경영 보고서를 제공합니다.")
    with st.container(border=True):
        st.subheader("데이터 처리 흐름")
        st.graphviz_chart("""
digraph {
  graph [rankdir=TB, bgcolor="transparent", pad="0.24", ranksep="0.48", nodesep="0.24"]
  node [shape=box, style="rounded,filled", fillcolor="#fff2ed", color="#efbbab",
        fontcolor="#1e2229", fontname="Arial", margin="0.24,0.12"]
  edge [color="#a93629"]
  input [label="CSV / XLSX"]
  validate [label="Schema validation · Pandas / Openpyxl"]
  engine [label="Deterministic analytics · Pandas / DuckDB"]
  dashboard [label="Dashboard\nStreamlit / Plotly"]
  agent [label="AI Analyst\nOpenAI Tool Calling"]
  report [label="Report Generator\nMarkdown / Word"]
  input -> validate -> engine
  engine -> dashboard
  engine -> agent
  engine -> report
}
""")
    with st.container(border=True):
        st.subheader("AI 분석 및 보고서")
        st.markdown(
            "1. 질문과 기본 분석 범위를 OpenAI에 전달합니다.\n"
            "2. 선택된 도구와 인자를 허용 목록, 자료형, 날짜 및 범주 규칙으로 검증합니다.\n"
            "3. 분석 엔진이 판매량과 성장률을 계산해 결과를 돌려줍니다.\n"
            "4. AI Analyst는 계산 근거와 그래프를 표시합니다. 보고서는 확정 수치를 공통으로 사용하고, "
            "요청 시 AI 분석을 포함합니다."
        )
        st.caption("API를 사용하는 경우 질문과 계산 결과가 OpenAI로 전송됩니다.")
    with st.container(border=True):
        st.subheader("품질 검증 및 배포")
        st.markdown(
            "GitHub Actions가 Push와 Pull Request마다 Python 3.12 환경에서 Ruff, Pytest, "
            "커버리지를 실행하도록 구성했습니다. Streamlit Community Cloud에서 `app.py`를 배포합니다."
        )
