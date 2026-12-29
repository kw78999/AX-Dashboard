import pandas as pd
import streamlit as st

from src.agent import EXAMPLES, Answer, ask, run_example
from views.dashboard import show_chart

DEFAULT_QUESTION = (
    "2025년 미국 시장의 판매량 데이터를 분석하여 유의미한 변동 추이 및 이상치를 식별하고, "
    "특이 사항이 발견될 경우 해당 시점의 국제 유가, 기준금리, 주요 거시경제 지표 및 경제·산업 이슈를 "
    "종합적으로 검토하여 판매량 변동의 잠재적 원인과 비즈니스 인사이트를 도출해 줘."
)


def _show_answer(answer: Answer) -> None:
    if answer.mode in {"API 오류", "입력 확인", "분석 결과 없음", "호출 한도"}:
        st.warning(answer.text)
    else:
        st.markdown(answer.text)
    if answer.web_notice:
        st.info(answer.web_notice)
    if answer.web_research:
        with st.expander("외부 지표와 출처", expanded=True):
            st.markdown(answer.web_research.link_references(answer.web_research.text))
    for index, trace in enumerate(answer.traces, 1):
        if trace.figure is not None:
            with st.container(border=True):
                show_chart(trace.figure, f"analyst_figure_{index}")
        with st.expander(f"{index}. {trace.name}"):
            if trace.scope:
                st.caption(trace.scope.describe())
            if trace.error:
                st.warning(trace.error)
            else:
                rows = trace.result.get("rows")
                if rows:
                    st.dataframe(pd.DataFrame(rows), hide_index=True)
                if trace.result.get("truncated"):
                    st.caption(f"결과 {trace.result['row_count']:,}건 중 응답에 포함된 행을 표시합니다.")
                st.json(trace.payload(), expanded=False)
            st.markdown("**호출 인자**")
            st.json(trace.arguments, expanded=False)


def render(data, scope, client, model, version: int) -> None:
    st.title("AI 영업 분석")
    st.caption(f"분석 범위 · {scope.describe()}")
    with st.form("analyst_question", clear_on_submit=False):
        question = st.text_area(
            "판매 데이터에 대해 질문하세요",
            value=DEFAULT_QUESTION,
            height=155,
            max_chars=2000,
            disabled=client is None,
        )
        web_search = st.checkbox(
            "외부 웹 검색 포함",
            value=True,
            help="질문을 공개 자료 검색에 사용합니다. 검색 요청에는 판매 파일과 집계 결과가 포함되지 않습니다.",
            disabled=client is None,
        )
        submitted = st.form_submit_button("질문 분석", type="primary", disabled=client is None)
        if client is None:
            st.caption("자연어 분석을 사용하려면 AI 연결 설정이 필요합니다.")
    if submitted:
        with st.spinner("판매 데이터를 분석하는 중입니다."):
            answer = ask(
                question,
                data,
                scope,
                client,
                model,
                web_search=web_search,
                synthetic_data=st.session_state.get("data_override") is None,
            )
        st.session_state["analyst_answer"] = (version, scope, answer)

    with st.container(border=True):
        st.subheader("빠른 분석")
        example = st.selectbox(
            "분석 항목", range(len(EXAMPLES)), format_func=lambda index: EXAMPLES[index]
        )
        if st.button("분석 실행", type="primary" if client is None else "secondary"):
            st.session_state["analyst_answer"] = (version, scope, run_example(example, data, scope))
    saved = st.session_state.get("analyst_answer")
    if saved and saved[:2] == (version, scope):
        with st.container(border=True):
            st.subheader("분석 결과")
            _show_answer(saved[2])
