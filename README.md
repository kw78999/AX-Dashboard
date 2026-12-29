# AX Business Analyst

기유와 윤활유의 월별 판매 기록에서 국내·해외 실적과 국가별 변화를 비교하고, 분석 근거를 첨부한 자연어 답변과 경영 보고서를 만드는 Streamlit 포트폴리오입니다. 반복 집계와 보고서 작성을 자동화해 담당자가 판매량 변화의 원인을 조사하는 데 시간을 쓸 수 있도록 설계했습니다.

이 프로젝트는 SK엔무브의 기유·윤활유 사업을 주제로 한 독립 포트폴리오입니다. 앱의 로고와 브랜드 색상은 SK엔무브 CI를 참고했습니다. [SK엔무브 공식 CI](https://www.skenmove.com/company/ci)

## 주요 기능

| 화면 | 기능 |
| --- | --- |
| Dashboard | 8개 판매 KPI, 9개 시각화, 기간·연도·시장·국가·제품 필터 |
| Data Management | 한국어 CSV 인코딩, Excel 시트 선택, 원본 미리보기, 오류 행과 IQR 이상치 표시 |
| AI Analyst | OpenAI 네이티브 Tool Calling, 검증된 함수 9개, 도구 인자·범위·결과 및 그래프, 빠른 분석 |
| Report Generator | 한국어·영어 경영 보고서, Markdown·Word 다운로드, OpenAI 해석 또는 결정론적 템플릿 |
| System Architecture | 데이터 검증부터 시각화·AI·보고서까지의 흐름 |

## 시스템 아키텍처

```mermaid
flowchart LR
    A["내장 데모 · CSV · Excel"] --> B["입력 검증"]
    B --> C["세션 데이터"]
    C --> D["Pandas · DuckDB 분석"]
    D --> E["Streamlit · Plotly 대시보드"]
    D <--> F["AI Analyst 도구 호출"]
    F <--> G["OpenAI"]
    D --> H["보고서 집계 및 템플릿"]
    G -. 해석 .-> H
    H --> I["Markdown · Word"]
```

```mermaid
sequenceDiagram
    actor U as 사용자
    participant A as AI Analyst
    participant M as OpenAI
    participant T as 등록된 분석 도구
    U->>A: 질문 및 기본 분석 범위
    A->>M: 질문과 도구 스키마 전달
    M->>A: 도구명 및 JSON 인자
    A->>A: 도구 허용 목록 및 인자 검증
    A->>T: 기간과 필터를 적용해 계산
    T->>A: 검증된 판매량, 성장률, 그래프 근거
    A->>M: 집계 결과 전달
    M->>A: 자연어 해석
    A->>U: 답변, 그래프, 도구 실행 근거
```

| 기술 | 사용 이유 |
| --- | --- |
| Python 3.12 · Streamlit | 분석과 사용자 화면을 하나의 Python 프로젝트에서 유지보수 |
| Pandas · NumPy · DuckDB | 검증과 월별 비교, 재현 가능한 합성 데이터, 고정 SQL 집계 |
| Plotly · Openpyxl | 터치로 탐색할 수 있는 그래프와 Excel 시트 처리 |
| OpenAI Chat Completions · 네이티브 Tool Calling | 별도 오케스트레이션 라이브러리 없이 자연어 요청을 제한된 분석 함수로 연결 |
| Markdown · python-docx | 텍스트 검토와 문서 공유에 동일한 보고서 본문 사용 |
| Ruff · Pytest · GitHub Actions | 코드 스타일, 분석 공식, API 장애, 회귀와 커버리지 검증 |

계산 규칙과 모듈 책임은 [아키텍처 문서](docs/architecture.md)에 있습니다.

## 기본 데이터

기본 판매 데이터는 프로젝트에서 생성한 합성 자료입니다. 2022년 1월부터 2026년 12월까지 60개월, 10개 국가, 2개 제품군을 조합한 1,200개 행입니다. 국가·제품별 기준 판매량, 차등 성장, 월별 계절성, 일부 국가의 감소와 신규 수요, 일시적 급증·급감, 확률적 변동을 적용했습니다. 난수 시드는 2026입니다.

| 컬럼 | 형식 | 의미 |
| --- | --- | --- |
| year | 정수 | 판매 연도 |
| month | 정수 | 판매 월, 1–12 |
| date | 날짜 | 월의 첫날, YYYY-MM-01 |
| market | 문자열 | South Korea는 Domestic, 나머지는 Overseas |
| country | 문자열 | 판매 국가 |
| product | 문자열 | Base Oil 또는 Lubricants |
| sales_volume_ton | 실수 | 월간 판매량(톤), 유한한 0 이상의 값 |

10개 국가는 South Korea, United States, China, Japan, India, Vietnam, Singapore, Germany, Netherlands, United Arab Emirates입니다. Excel의 `Data Dictionary` 시트에 컬럼 설명이 있습니다.

- [기본 판매 데이터 CSV](data/demo_sales.csv)
- [기본 판매 데이터 Excel](data/demo_sales.xlsx)
- [오류 검증용 CSV](data/invalid_sales.csv)

## 로컬 실행

Python 3.12로 가상 환경을 만든 뒤 운영체제에 맞게 활성화합니다.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Windows 명령 프롬프트**

```batch
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
```

**macOS 또는 Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

Python 3.12가 기본 인터프리터라면 `python -m venv .venv`를 사용할 수 있습니다. PowerShell에서 활성화 스크립트 실행이 제한된 경우 `.\.venv\Scripts\python.exe`로 아래 명령을 실행할 수 있습니다.

```bash
python -m pip install -r requirements.txt
python scripts/generate_demo_data.py
python -m streamlit run app.py
```

기본 접속 주소는 `http://localhost:8501`입니다. 생성된 파일이 포함되어 있어 데이터 생성 단계는 재현 검증이나 갱신 시 실행하면 됩니다.

## OpenAI API 설정

1. OpenAI 플랫폼에서 프로젝트의 API 사용과 결제 상태를 확인한 뒤 프로젝트 키를 생성합니다. [프로젝트 API 키](https://platform.openai.com/api-keys) · [API 시작 가이드](https://developers.openai.com/api/docs/quickstart)
2. `.streamlit/secrets.toml.example`을 `.streamlit/secrets.toml`로 복사해 `OPENAI_API_KEY`에 키를 입력합니다. 이 파일은 Git에서 제외됩니다. 환경 변수를 이미 설정했다면 해당 값이 우선합니다.
3. 실행 중인 앱을 재시작하고 **AI Analyst**에서 질문을 입력합니다. 아래 점검 명령은 기본 판매 데이터를 사용해 OpenAI 응답과 도구 실행을 확인하며, 호출은 프로젝트 사용량에 반영됩니다.

```toml
OPENAI_API_KEY = ""
OPENAI_MODEL = "gpt-5.4-mini"
```

```bash
python -m scripts.check_openai
```

기본 모델은 `gpt-5.4-mini`입니다. `OPENAI_MODEL`에 Chat Completions와 함수 호출을 지원하는 프로젝트 모델을 지정할 수 있습니다. OpenAI를 호출하면 질문과 필요한 집계 자료가 전송됩니다. [OpenAI 모델 사양](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

결제 또는 할당량 관련 `429` 응답이 표시되면 API 결제 상태, 크레딧 잔액, 프로젝트 한도를 확인합니다. [API 결제 설정](https://platform.openai.com/settings/organization/billing/overview) · [API 사용 한도 안내](https://developers.openai.com/api/docs/guides/rate-limits)

### AI 영업 분석에서 웹 검색 사용

Cloud Secrets에 `OPENAI_MODEL = "gpt-5.4-mini"`를 입력한 뒤, AI 영업 분석에서 **외부 웹 검색 포함**을 선택합니다. 앱은 Responses API의 `web_search`로 공개 자료를 조회하고, 판매 집계와 함께 해석한 결과에 출처 링크를 표시합니다. 앱이 검색 호출에 전달하는 입력은 질문 문구입니다. 판매 파일과 집계 결과는 별도의 분석 호출에서 사용합니다. 웹 검색 호출은 OpenAI 사용량에 반영됩니다. [OpenAI 웹 검색 가이드](https://developers.openai.com/api/docs/guides/tools-web-search)

## 테스트와 CI

```bash
python -m ruff check .
python -m ruff format --check .
python -m pytest --cov --cov-report=term-missing --cov-fail-under=80
```

GitHub Actions는 Push와 Pull Request마다 Python 3.12에서 위 검사를 실행합니다. OpenAI API 응답과 오류는 Mock으로 검증하므로 테스트 실행에 API 키가 필요하지 않습니다.

## Streamlit Community Cloud 배포

1. GitHub에 저장소를 만들고 로그인합니다. 소스와 `data/` 파일을 올리고 `.streamlit/secrets.toml`과 가상 환경 폴더가 제외되었는지 확인합니다.
2. Community Cloud에 로그인하고 해당 GitHub 저장소에 접근 권한을 부여합니다. **Create app**에서 저장소, 브랜치, 진입 파일 `app.py`를 지정합니다.
3. **Advanced settings**에서 Python **3.12**를 선택합니다. OpenAI 기능을 시연할 경우에만 **Secrets**에 실제 설정 값을 입력합니다.
4. 배포가 완료되면 공개 범위를 확인하고 생성된 `streamlit.app` 주소를 아이패드 Safari에서 엽니다.

[Community Cloud 배포 안내](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [Secrets 설정 안내](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)

## 아이패드 시연

Safari에서 가로 모드로 대시보드와 필터를 함께 보고, 세로 모드에서는 사이드바를 접어 그래프를 위에서 아래로 탐색합니다. AI Analyst의 **빠른 분석**에서 자주 쓰는 분석을 실행할 수 있습니다. 보고서는 Safari 다운로드 목록 또는 파일 앱에서 엽니다.

| 시간 | 시연 |
| --- | --- |
| 0:00–0:40 | 합성 데이터 출처와 월별 판매 추이 소개. 2026년 필터로 YoY 확인 |
| 0:40–1:10 | Data Management에서 오류 검증용 CSV를 열어 오류와 적용 전 확인 절차 설명 |
| 1:10–2:05 | AI Analyst에서 인도 윤활유 질문 실행. 기간·인자·그래프 확인 |
| 2:05–2:45 | 보고서 생성 후 Word 다운로드. 생성 방식과 검토 가설 확인 |
| 2:45–3:00 | 아키텍처에서 계산 엔진, AI 해석, 품질 검증 설명 |

발표 문장과 기대 결과는 [3분 시연 시나리오](docs/demo_scenario.md)에 있습니다.

단계별 결과와 검증 범위는 [구현 및 검증 기록](docs/implementation_log.md)에 있습니다.

## 한계와 개선 방향

- 데이터에는 월 판매량만 있습니다. 판매단가, 비용, 재고, 주문 기록이 연결되면 수익성이나 원인 가설을 추가로 검증할 수 있습니다.
- IQR은 개별 이상값을 설명하기 쉽지만 구조적 성장과 계절 변화를 완전히 분리하지 못합니다. 실데이터 적용 시 계절성 조정과 계열별 탐지 기준을 비교할 수 있습니다.
- 업로드 자료는 해당 Streamlit 세션에서 사용합니다. 여러 담당자가 쓰는 버전은 계정별 접근 제어와 공유 데이터 저장소가 필요합니다.
- LLM 해석은 도구 결과를 근거로 사용합니다. 자연어 답변을 검토할 때 실행 결과에서 기간·필터·수치를 직접 대조할 수 있습니다.
