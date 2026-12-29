import tomllib
from pathlib import Path

from src.agent import ask
from src.analytics import Scope
from src.data_loader import load_demo
from src.data_validator import validate_sales
from src.llm_client import configured_client

SECRETS = Path(__file__).resolve().parents[1] / ".streamlit" / "secrets.toml"


def main() -> int:
    try:
        secrets = tomllib.loads(SECRETS.read_text(encoding="utf-8-sig")) if SECRETS.is_file() else {}
    except (OSError, ValueError):
        print("Streamlit Secrets 파일을 읽을 수 없습니다. TOML 형식을 확인하세요.")
        return 1

    client, model = configured_client(secrets)
    if client is None:
        print("OPENAI_API_KEY를 환경 변수 또는 .streamlit/secrets.toml에 설정하세요.")
        return 1

    data = validate_sales(load_demo()).data
    scope = Scope("2026-01", "2026-12", markets=("Overseas",), products=("Base Oil",))
    with client:
        answer = ask("2026년 해외 기유 판매량 기준 1위 국가를 알려줘.", data, scope, client, model)
    if answer.mode != "OpenAI":
        print(answer.text)
        return 1
    completed = {trace.name for trace in answer.traces if not trace.error}
    if not completed:
        print("OpenAI 응답에서 실행된 분석 도구를 확인할 수 없습니다.")
        return 1
    print(f"OpenAI 연결 확인 · {model} · 분석 도구 {', '.join(sorted(completed))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
