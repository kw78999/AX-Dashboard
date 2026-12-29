# 구현 및 검증 기록

| 단계 | 구현과 변경 파일 | 설계와 검증 |
| --- | --- | --- |
| 1. 초기화 | `requirements.txt`, `pyproject.toml`, `.gitignore`, `.streamlit/config.toml` | 기존 의존성 구성을 바탕으로 Python 3.12 가상 환경을 만들었습니다. 설치 단계에서 제한된 다운로드 연결은 승인된 실행으로 해결했습니다. |
| 2. 데이터 생성 | `scripts/generate_demo_data.py`, `data/` | 고정 시드와 국가·제품별 성장·감소 및 계절성으로 1,200행을 생성했습니다. Excel 설명 시트와 오류 CSV를 포함했고, 재생성 결과와 CSV·XLSX의 분석 데이터가 일치합니다. |
| 3. 로딩과 분석 | `src/data_loader.py`, `src/data_validator.py`, `src/analytics.py` | 검증 오류와 통계적 이상치를 구분하고 사용자가 확인한 행만 적용합니다. 판매량 오류가 섞인 중복 키도 전체를 탐지하도록 보완했습니다. 비교 월 누락과 기준 판매량 0을 테스트했습니다. |
| 4. 대시보드 | `app.py`, `views/dashboard.py`, `views/data_management.py`, `views/style.css`, `src/visualization.py` | 공통 필터를 세션에 유지합니다. 국가별 YoY 차트는 선택된 마지막 연도의 월을 전년과 비교합니다. 데모 화면에 KPI 8개와 그래프 9개가 표시되고 연도 필터에 따라 갱신됩니다. |
| 5. AI Analyst | `src/agent.py`, `src/tools.py`, `src/llm_client.py`, `views/ai_analyst.py` | 9개 도구의 허용 목록, 인자 검증, 계산 결과, 호출 한도를 구현했습니다. Mock으로 함수 호출과 API 오류를 검증하고, 화면에서는 키 없이 시연 질문과 차트를 실행할 수 있습니다. |
| 6. 보고서 | `src/report.py`, `views/report_generator.py` | 언어별 보고서 구조에 같은 집계 수치를 적용합니다. API 결과가 없거나 잘못되면 템플릿을 표시합니다. 한국어·영어의 Markdown·Word에 같은 수치를 담는지 검증했습니다. |
| 7. 테스트 | `tests/`, `pyproject.toml` | 스키마, 계산 경계값, 도구 인자, 보고서 수치를 검사하고 Streamlit AppTest로 화면 상태도 확인했습니다. Python 3.12.13에서 35개 테스트가 통과했고 전체 커버리지는 95.63%였습니다. |
| 8. CI와 문서 | `.github/workflows/ci.yml`, `README.md`, `docs/`, `.streamlit/secrets.toml.example` | Push 및 Pull Request마다 Ruff와 Pytest, 80% 커버리지 기준을 적용합니다. 로컬에서 같은 검사 명령을 실행했습니다. GitHub와 Cloud 인증 및 배포 절차는 README에 있습니다. |
| 9. 실행 및 화면 검증 | `app.py`, `views/` | Chrome의 1,180×820과 820×1,180 뷰포트에서 실행했습니다. 페이지 이동 후 필터 유지, 세로 화면의 터치 사이드바, Excel 시트 변경, 오류 CSV 확인·적용·복원, AI 시연 그래프, Markdown·Word 다운로드와 수치 일치, 아키텍처 렌더링을 확인했습니다. |
| 10. 오류 수정 및 시연 준비 | `docs/demo_scenario.md`, `tests/test_app.py`, `README.md` | AppTest에서 실행 파일 경로를 수정하고 정상 파일의 IQR 경고를 허용하는 검증 규칙을 반영했습니다. 합성 데이터, 오류 업로드, 시연 질문, 보고서 출력의 3분 발표 흐름을 정리했습니다. |

## 외부 환경 확인

OpenAI 실서버 호출은 프로젝트 키가 필요하고, GitHub Actions와 Streamlit Community Cloud 실배포는 연결된 저장소와 계정 인증이 필요합니다. 아이패드 Safari 실기기 확인은 배포 주소가 준비된 뒤 할 수 있습니다.

## 브랜드 개편 및 API 연결 검증

- SK엔무브 국문 로고와 공식 레드·오렌지 색상을 적용했습니다. 화면에서는 데이터 배너와 모드 표기를 제거하고 정형 질의를 **빠른 분석**으로 정리했습니다. 데이터 생성 방식은 README에서 확인할 수 있습니다. [SK엔무브 공식 CI](https://www.skenmove.com/company/ci)
- Chrome의 태블릿 가로·세로 화면에서 로고, 대시보드, 터치 내비게이션, 빠른 분석과 보고서 생성을 확인했습니다. Ruff를 통과했고, 자동 테스트 38개가 통과했으며 커버리지는 94.84%였습니다.
- 로컬 Secrets의 API 키를 읽어 자연어 입력을 활성화했습니다. 실서버 요청은 결제·사용량 관련 HTTP `429` 응답을 반환했습니다. 해당 오류가 발생하면 결제 상태·크레딧 잔액·프로젝트 한도 확인을 안내합니다. [OpenAI 오류 코드](https://developers.openai.com/api/docs/guides/error-codes)
