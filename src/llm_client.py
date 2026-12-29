import os

from openai import (
    APIConnectionError,
    AuthenticationError,
    NotFoundError,
    OpenAI,
    OpenAIError,
    PermissionDeniedError,
    RateLimitError,
)

DEFAULT_MODEL = "gpt-5.4-mini"


def configured_client(secrets=None) -> tuple[OpenAI | None, str]:
    secrets = secrets or {}
    key = str(os.getenv("OPENAI_API_KEY") or secrets.get("OPENAI_API_KEY", "")).strip()
    model = str(os.getenv("OPENAI_MODEL") or secrets.get("OPENAI_MODEL") or DEFAULT_MODEL).strip()
    client = (
        OpenAI(api_key=key, base_url="https://api.openai.com/v1", timeout=25, max_retries=0)
        if key
        else None
    )
    return client, model or DEFAULT_MODEL


def api_error_message(error: OpenAIError) -> str:
    if isinstance(error, AuthenticationError):
        return "OpenAI 인증에 실패했습니다. 프로젝트 API 키가 유효한지 확인해 주세요."
    if isinstance(error, (PermissionDeniedError, NotFoundError)):
        return "현재 프로젝트에서 지정된 모델을 사용할 수 없습니다. 모델과 API 권한을 확인해 주세요."
    if isinstance(error, RateLimitError):
        billing_codes = {
            "api_key_spend_limit_exceeded",
            "billing_hard_limit_reached",
            "credit_balance_exhausted",
            "insufficient_quota",
            "organization_spend_limit_exceeded",
            "organization_usage_limit_exceeded",
            "project_spend_limit_exceeded",
        }
        billing_terms = ("billing", "payment", "credit balance", "current quota")
        if (
            error.code in billing_codes
            or error.type == "insufficient_quota"
            or any(term in error.message.casefold() for term in billing_terms)
        ):
            return "OpenAI API 사용 한도(429)에 도달했습니다. API 결제 상태, 크레딧 잔액과 프로젝트 한도를 확인해 주세요."
        return "OpenAI API 요청이 사용 한도에 도달했습니다. 잠시 후 다시 시도해 주세요."
    if isinstance(error, APIConnectionError):
        return "OpenAI에 접속할 수 없습니다. 네트워크 연결 상태를 확인해 주세요."
    return "AI 분석 요청에 실패했습니다. 잠시 후 다시 시도해 주세요."
