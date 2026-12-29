import pandas as pd
import streamlit as st

from src.agent import Answer, ask
from views.dashboard import show_chart

DEFAULT_QUESTION = (
    "2025년 11월 미국 시장 판매량이 급증한 이유를 해당 시점의 국제 유가, 기준금리, 주요 거시경제 지표 및 "
    "경제, 산업 이슈를 종합적으로 검토하여 판매량 변동의 잠재적 원인과 비즈니스 인사이트를 도출해 줘."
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
    model_name = {"gpt-5.4": "GPT-5.4", "gpt-5.4-mini": "GPT-5.4 mini"}.get(model, model)
    question_label = "판매 데이터에 대해 질문하세요."
    if client is not None and model_name:
        question_label += f" ({model_name} Ver)"
    with st.form("analyst_question", clear_on_submit=False):
        question = st.text_area(
            question_label,
            value=DEFAULT_QUESTION,
            height=155,
            max_chars=2000,
            disabled=client is None,
        )
        web_search = st.checkbox(
            "외부 웹 검색 포함",
            value=True,
            help="판매 분석으로 확인한 기간·국가·품목을 기준으로 공개 자료를 검색합니다. 판매 수치는 검색에 보내지 않습니다.",
            disabled=client is None,
        )
        submitted = st.form_submit_button("질문 하기", type="primary", disabled=client is None)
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

    saved = st.session_state.get("analyst_answer")
    if saved and saved[:2] == (version, scope) and saved[2].mode != "빠른 분석":
        with st.container(border=True):
            st.subheader("분석 결과")
            _show_answer(saved[2])
