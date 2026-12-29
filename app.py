from base64 import b64encode
from pathlib import Path

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from src.analytics import Analytics, Scope
from src.data_loader import load_demo
from src.data_validator import validate_sales
from src.llm_client import DEFAULT_MODEL, configured_client
from views import ai_analyst, architecture, dashboard, data_management, report_generator

ROOT = Path(__file__).resolve().parent
REFERENCE_SOURCE = "기본 판매 데이터"
CSS = ROOT / "views" / "style.css"
LOGO_URL = (
    "data:image/jpeg;base64," + b64encode((ROOT / "assets" / "skenmove-logo.jpg").read_bytes()).decode()
)


@st.cache_data
def demo_data():
    return validate_sales(load_demo()).data


def _activate(data=None, source: str = REFERENCE_SOURCE) -> None:
    st.session_state["data_override"] = data
    st.session_state["data_source"] = source
    st.session_state["data_version"] = st.session_state.get("data_version", 0) + 1
    for key in ("analyst_answer", "sales_report"):
        st.session_state.pop(key, None)
    st.rerun()


def _credentials():
    try:
        return configured_client(st.secrets)
    except StreamlitSecretNotFoundError:
        return configured_client()
    except (ValueError, TypeError):
        st.warning("AI 설정 파일을 읽을 수 없습니다. Streamlit Secrets 형식을 확인하세요.")
        return None, DEFAULT_MODEL


def _filters(data, version: int) -> Scope | None:
    periods = sorted(data["date"].dt.strftime("%Y-%m").unique())
    saved = st.session_state.get("stored_scope")
    current = saved[1] if saved and saved[0] == version else Scope(periods[0], periods[-1])
    st.markdown('<div class="ax-sidebar-title">분석 범위</div>', unsafe_allow_html=True)
    with st.expander("기간 · 시장 · 국가 · 제품", expanded=True):
        for field in ("start", "end", "years", "markets", "countries", "products"):
            key = f"scope_{field}_{version}"
            if key not in st.session_state:
                value = getattr(current, field)
                st.session_state[key] = list(value) if isinstance(value, tuple) else value

        start = st.selectbox("시작 월", periods, key=f"scope_start_{version}")
        end = st.selectbox("종료 월", periods, key=f"scope_end_{version}")
        years = st.multiselect(
            "연도",
            sorted(map(int, data["year"].unique())),
            key=f"scope_years_{version}",
            placeholder="전체 연도",
        )
        markets = st.multiselect(
            "시장",
            sorted(data["market"].unique()),
            key=f"scope_markets_{version}",
            placeholder="전체 시장",
        )
        countries = st.multiselect(
            "국가",
            sorted(data["country"].unique()),
            key=f"scope_countries_{version}",
            placeholder="전체 국가",
        )
        products = st.multiselect(
            "제품군",
            sorted(data["product"].unique()),
            key=f"scope_products_{version}",
            placeholder="전체 제품군",
        )
    scope = Scope(start, end, tuple(years), tuple(markets), tuple(countries), tuple(products))
    st.session_state["stored_scope"] = (version, scope)
    if start > end:
        st.error("종료 월을 시작 월과 같거나 이후로 선택하세요.")
        return None
    return scope


def main() -> None:
    st.set_page_config(
        page_title="SK엔무브 | AX Business Analyst", page_icon=":material/monitoring:", layout="wide"
    )
    st.html(CSS)
    data = st.session_state.get("data_override")
    if data is None:
        data = demo_data()
    source = st.session_state.get("data_source", REFERENCE_SOURCE)
    version = st.session_state.get("data_version", 0)
    scope = None
    client, model = _credentials()

    def dashboard_page():
        if scope:
            dashboard.render(Analytics(data, scope))

    def data_page():
        data_management.render(data, source, _activate, _activate)

    def analyst_page():
        if scope:
            ai_analyst.render(data, scope, client, model, version)

    def report_page():
        if scope:
            report_generator.render(Analytics(data, scope), client, model, source, version)

    pages = [
        st.Page(dashboard_page, title="Dashboard", icon=":material/space_dashboard:", default=True),
        st.Page(
            data_page, title="Data Management", icon=":material/database:", url_path="data-management"
        ),
        st.Page(analyst_page, title="AI Analyst", icon=":material/insights:", url_path="ai-analyst"),
        st.Page(
            report_page, title="Report Generator", icon=":material/description:", url_path="reports"
        ),
        st.Page(
            architecture.render,
            title="System Architecture",
            icon=":material/account_tree:",
            url_path="architecture",
        ),
    ]
    selected = st.navigation(pages, position="hidden")
    with st.sidebar:
        st.html(
            '<div class="ax-brand">'
            f'<img src="{LOGO_URL}" alt="SK엔무브" width="162" height="91">'
            '<span class="ax-brand-title">AX Business Analyst</span></div>'
        )
        for page in pages:
            st.page_link(page, width="stretch")
        if selected.title in {"Dashboard", "AI Analyst", "Report Generator"}:
            scope = _filters(data, version)

    selected.run()


if __name__ == "__main__":
    main()
