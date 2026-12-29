import json
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from docx import Document
from httpx import Request, Response
from openai import OpenAIError, RateLimitError

from scripts import check_openai
from src.agent import EXAMPLES, ask, run_example
from src.analytics import Analytics, Scope
from src.llm_client import api_error_message, configured_client
from src.report import HEADINGS, generate_report
from src.tools import definitions, execute
from src.web_research import WebResearch


def reply(content=None, calls=None):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=calls))]
    )


def call(name, arguments):
    function = SimpleNamespace(name=name, arguments=arguments)
    return Mock(
        id="call_1",
        function=function,
        model_dump=Mock(
            return_value={
                "id": "call_1",
                "type": "function",
                "function": {"name": name, "arguments": arguments},
            }
        ),
    )


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("unregistered", {}),
        ("rank_countries", {"query": "select 1"}),
        ("rank_countries", {"countries": ["Atlantis"]}),
        ("rank_countries", {"start": "2026-13"}),
        ("rank_countries", {"start": "2027-01", "end": "2026-01"}),
        ("rank_countries", {"years": [2027]}),
        ("rank_countries", {"limit": True}),
        ("rank_countries", {"limit": 999}),
        ("rank_countries", {"countries": "India"}),
        ("rank_countries", {"markets": ["Antarctica"]}),
        ("rank_countries", {"years": [2]}),
        ("rank_countries", []),
    ],
)
def test_invalid_tool_calls(demo, scope, name, args):
    assert execute(name, args, demo, scope).error


def test_tool_outputs_grounded(demo, scope):
    assert len(definitions()) == 9
    for entry in definitions():
        name = entry["function"]["name"]
        trace = execute(name, {}, demo, scope)
        assert not trace.error
        assert trace.result["observations"] == 1200
        json.dumps(trace.payload(), allow_nan=False)
    for chart in ("trend", "country_rank", "country_yoy", "anomalies"):
        trace = execute("generate_chart", {"chart": chart}, demo, scope)
        assert trace.figure is not None
    total = execute("get_sales_summary", {}, demo, scope).result["total_ton"]
    assert total == pytest.approx(demo["sales_volume_ton"].sum())
    limited = execute("rank_countries", {"limit": 1}, demo, scope)
    assert limited.result["truncated"] is True
    assert len(limited.result["rows"]) == 1
    assert (
        execute(
            "rank_countries", {"start": "2026-01"}, demo, Scope("2022-01", "2026-12", years=(2022,))
        ).scope.years
        == ()
    )


def test_live_tool_flow_is_mocked_and_uses_actual_data(demo, scope):
    client = Mock()
    client.chat.completions.create.side_effect = [
        reply(calls=[call("rank_countries", '{"limit":1,"start":"2026-01"}')]),
        reply("계산 결과를 확인하세요."),
    ]
    answer = ask("2026년 순위", demo, scope, client, "test")
    assert answer.mode == "OpenAI"
    assert len(answer.traces) == 1
    last = client.chat.completions.create.call_args.kwargs
    assert last["store"] is False
    payload = json.loads(last["messages"][-1]["content"])
    assert payload["scope"]["start"] == "2026-01"
    actual = demo[demo["year"].eq(2026)].groupby("country")["sales_volume_ton"].sum().idxmax()
    assert payload["rows"][0]["country"] == actual


def test_agent_missing_api_error_unverified_and_examples(demo, scope, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert configured_client()[0] is None
    assert configured_client({"OPENAI_API_KEY": "sk-test", "OPENAI_MODEL": "mock"})[1] == "mock"
    assert ask("판매량", demo, scope, None, "").mode == "API 미설정"
    assert ask("", demo, scope, None, "").mode == "입력 확인"
    client = Mock()
    client.chat.completions.create.side_effect = OpenAIError("fake")
    assert ask("판매량", demo, scope, client, "mock").mode == "API 오류"
    client.chat.completions.create.side_effect = [
        reply(calls=[call("rank_countries", "malformed-json")]),
        reply("imaginary sales"),
    ]
    answer = ask("판매량", demo, scope, client, "mock")
    assert answer.traces[0].error
    assert "imaginary sales" not in answer.text
    assert answer.mode == "분석 결과 없음"
    for index in range(len(EXAMPLES)):
        demo_answer = run_example(index, demo, scope)
        assert demo_answer.traces and all(not trace.error for trace in demo_answer.traces)


def test_connection_check_stops_without_credentials(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(check_openai, "SECRETS", tmp_path / "secrets.toml")
    ask = Mock()
    monkeypatch.setattr(check_openai, "ask", ask)
    assert check_openai.main() == 1
    assert "OPENAI_API_KEY" in capsys.readouterr().out
    ask.assert_not_called()


def test_opt_in_search_cites_public_sources_and_isolates_sales_context(demo, scope):
    question = "2025년 11월 미국 판매량 급증과 유가를 비교해 줘."
    client = Mock()
    sentence = "WTI averaged $60.06 per barrel."
    url = "https://www.eia.gov/dnav/pet/hist/rwtcm.htm"
    annotation = SimpleNamespace(type="url_citation", start_index=0, end_index=len(sentence), url=url)
    message = SimpleNamespace(
        type="message",
        content=[SimpleNamespace(type="output_text", text=sentence, annotations=[annotation])],
    )
    search = client.with_options.return_value.responses.create

    def search_after_internal_analysis(**kwargs):
        assert client.chat.completions.create.call_count == 2
        return SimpleNamespace(
            output=[SimpleNamespace(type="web_search_call", status="completed"), message]
        )

    search.side_effect = search_after_internal_analysis
    client.chat.completions.create.side_effect = [
        reply(
            calls=[
                call(
                    "get_sales_summary",
                    '{"start":"2025-11","end":"2025-11","countries":["United States"]}',
                )
            ]
        ),
        reply("월간 판매량을 집계했습니다."),
        reply("기유 중심으로 판매량이 증가했습니다. 같은 달 유가 자료는 [1]을 참고하세요."),
    ]

    answer = ask(question, demo, scope, client, "gpt-5.4-mini", web_search=True, synthetic_data=True)
    assert search.call_args.kwargs["model"] == "gpt-5.4-mini"
    search_input = search.call_args.kwargs["input"]
    assert "2025-11 (United States, Base Oil)" in search_input
    assert "Exclude retail sales" in search_input
    assert "23880" not in search_input and question not in search_input
    assert search.call_args.kwargs["tool_choice"] == "required"
    assert search.call_args.kwargs["max_output_tokens"] == 4000
    assert answer.web_research.sources == (url,)
    assert f"[1](<{url}>)" in answer.text
    assert [trace.name for trace in answer.traces] == ["get_sales_summary", "detect_anomalies"]
    assert answer.traces[-1].result["rows"][0]["product"] == "Base Oil"
    messages = client.chat.completions.create.call_args.kwargs["messages"]
    payload = json.loads(messages[1]["content"])
    assert payload["synthetic_sales"]
    assert sentence in payload["cited_public_context"]
    assert payload["internal_sales_evidence"][0]["total_ton"] == pytest.approx(23880.76)


def test_market_research_is_skipped_without_matching_sales(demo, scope):
    client = Mock()
    client.chat.completions.create.side_effect = [
        reply(calls=[call("get_sales_summary", '{"start":"2099-01","end":"2099-01"}')]),
        reply("선택 조건에 해당하는 판매 기록이 없습니다."),
    ]
    answer = ask("2099년 1월 판매량과 유가", demo, scope, client, "gpt-5.4-mini", web_search=True)
    assert answer.web_research is None
    assert answer.web_notice == "검색 범위를 정할 수 있는 판매 계산 결과가 없습니다."
    client.with_options.assert_not_called()


def test_unavailable_web_search_falls_back_to_internal_calculations(demo, scope):
    client = Mock()
    search = client.with_options.return_value.responses.create
    search.return_value = SimpleNamespace(output=[])
    client.chat.completions.create.side_effect = [
        reply(calls=[call("get_sales_summary", "{}")]),
        reply("내부 판매량 계산 결과입니다."),
    ]
    answer = ask("판매량과 유가", demo, scope, client, "gpt-5.4", web_search=True)
    assert answer.mode == "OpenAI"
    assert answer.web_research is None and answer.web_notice
    assert answer.traces


def test_connection_check_verifies_a_real_calculation_using_mocked_api(tmp_path, monkeypatch, capsys):
    secret_file = tmp_path / "secrets.toml"
    secret_file.write_text('OPENAI_API_KEY = "mock-secret"\n', encoding="utf-8")
    monkeypatch.setattr(check_openai, "SECRETS", secret_file)
    client = MagicMock()
    client.chat.completions.create.side_effect = [
        reply(calls=[call("rank_countries", '{"limit":1}')]),
        reply("계산 결과를 확인하세요."),
    ]
    configure = Mock(return_value=(client, "mock-model"))
    monkeypatch.setattr(check_openai, "configured_client", configure)
    assert check_openai.main() == 0
    output = capsys.readouterr().out
    assert "rank_countries" in output
    assert "mock-secret" not in output


def test_rate_limit_message_distinguishes_billing_from_temporary_limits():
    response = Response(429, request=Request("POST", "https://api.openai.com/v1/chat/completions"))
    billing = RateLimitError(
        "Check the balance.", response=response, body={"code": "credit_balance_exhausted"}
    )
    billing_message = RateLimitError(
        "Check your billing balance.", response=response, body={"code": None}
    )
    temporary = RateLimitError(
        "Request rate exceeded.", response=response, body={"code": "rate_limit_exceeded"}
    )
    assert "결제 상태" in api_error_message(billing)
    assert "결제 상태" in api_error_message(billing_message)
    assert "잠시 후" in api_error_message(temporary)


@pytest.mark.parametrize("language", ["ko", "en"])
def test_report_numeric_consistency_markdown_and_word(demo, language):
    engine = Analytics(demo, Scope("2026-01", "2026-12"))
    report = generate_report(engine, language, "Demo")
    md = report.markdown()
    paragraphs = "\n".join(p.text for p in Document(BytesIO(report.word())).paragraphs)
    for index, heading in enumerate(HEADINGS[language], 1):
        assert f"{index}. {heading}" in md and f"{index}. {heading}" in paragraphs
    for key in ("total_ton", "domestic_ton", "overseas_ton", "base_oil_ton", "lubricants_ton"):
        value = f"{engine.kpis()[key]:,.1f}"
        assert value in md and value in paragraphs
    assert report.mode in md and report.mode in paragraphs


def test_report_api_output_and_fallback(demo, scope):
    engine = Analytics(demo, scope)
    client = Mock()
    client.chat.completions.create.return_value = reply(
        '{"insight":"Sales mix informs planning.","follow_up":"Review shipment timing."}'
    )
    report = generate_report(engine, "en", "Demo", client, "mock")
    assert report.mode == "AI-assisted analysis"
    assert "Sales mix informs planning." in report.markdown()
    assert f"{engine.kpis()['total_ton']:,.1f}" in report.markdown()
    client.chat.completions.create.return_value = reply(
        '{"insight":"We sold 100 units.","follow_up":"Review shipment timing."}'
    )
    assert generate_report(engine, "en", "Demo", client, "mock").api_error
    client.chat.completions.create.side_effect = OpenAIError("fake")
    fallback = generate_report(engine, "en", "Demo", client, "mock")
    assert fallback.api_error and fallback.mode == "Rules-based analysis"
    assert generate_report(Analytics(demo.head(0), scope), "en", "Demo").mode == "Rules-based analysis"


def test_report_cites_public_context_in_markdown_and_word(demo, monkeypatch):
    url = "https://www.eia.gov/petroleum/prices/"
    search = Mock(return_value=WebResearch("WTI 월평균 자료 [1]", (url,)))
    monkeypatch.setattr("src.report.search_public_context", search)
    client = Mock()
    client.chat.completions.create.return_value = reply(
        '{"insight":"공개 시장 자료를 판매 변동의 배경으로 활용합니다.",'
        '"follow_up":"별도로 주문과 선적 일정을 대조해 보세요."}'
    )
    scope = Scope("2022-01", "2026-12", years=(2025,), countries=("United States",))
    engine = Analytics(demo, scope)
    report = generate_report(
        engine, "ko", "Reference", client, "gpt-5.4-mini", web_search=True, synthetic_data=True
    )
    assert not report.api_error and not report.web_notice
    prompt = search.call_args.args[2]
    assert "2025-01" in prompt and "2025-12" in prompt and "United States" in prompt
    assert "2025-11" in prompt and "2022" not in prompt and "23880" not in prompt
    synthesis = client.chat.completions.create.call_args.kwargs["messages"][-1]["content"]
    assert json.loads(synthesis)["public_market_context"] == "WTI 월평균 자료 [1]"
    assert json.loads(synthesis)["synthetic_sales"] is True
    assert f"WTI 월평균 자료 [1](<{url}>)" in report.markdown()
    document = Document(BytesIO(report.word()))
    assert any("외부 경제·산업 동향" in paragraph.text for paragraph in document.paragraphs)
    assert any(link.url == url for paragraph in document.paragraphs for link in paragraph.hyperlinks)


def test_report_web_search_failure_keeps_sales_report(demo, scope, monkeypatch):
    search = Mock(side_effect=OpenAIError("test"))
    monkeypatch.setattr("src.report.search_public_context", search)
    client = Mock()
    report = generate_report(
        Analytics(demo, scope),
        "en",
        "Reference",
        client,
        "gpt-5.4-mini",
        web_search=True,
        ai_enabled=False,
    )
    assert report.web_notice and report.web_research is None
    markdown = report.markdown()
    assert "Overall Sales Performance" in markdown
    assert "The external web search could not be completed." in markdown
    client.chat.completions.create.assert_not_called()
