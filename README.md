# AX

대구가톨릭대학교 AX 프로젝트 실전 수업에서 제작한 AI 회의록 비서, 학습 도우미 및 고객 리뷰 분석 프로그램입니다.

## 포함된 프로그램

| 프로그램 | 실행 파일 | 기본 주소 |
| --- | --- | --- |
| 회의록 비서 및 학습 도우미 | `app.py` | http://127.0.0.1:7860 |
| 학습 카드 및 회의록 비서 | `app_cards.py` | http://127.0.0.1:7861 |
| 네이버플레이스 AI 고객 리뷰 분석기 | `review_app.py` | http://127.0.0.1:7862 |

회의록 프로그램은 자료 첨부, 로컬 한국어 음성 변환, 회의 요약, 결정 사항, 할 일 표 및 WAV 저장을 지원합니다. 고객 리뷰 분석기는 긍정·중립·부정 분류, 개선 과제, 브랜딩, 채널별 마케팅 전략 및 출처가 연결된 벤치마킹 사례를 제공합니다.

## 설치 및 실행 (Windows PowerShell)

Python 3.12 환경을 권장합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

`.env`에 발급받은 학교 LLM API 키를 입력하고 연결을 확인합니다.

```powershell
.\.venv\Scripts\python.exe check.py
```

회의 음성 변환 기능을 사용하려면 공개 Whisper base 모델을 내려받습니다.

```powershell
.\.venv\Scripts\python.exe -c "from faster_whisper.utils import download_model; download_model('base', output_dir='speech_model')"
```

원하는 실행 파일을 실행하면 브라우저가 열립니다.

```powershell
.\.venv\Scripts\python.exe app.py
# 또는
.\.venv\Scripts\python.exe app_cards.py
# 또는
.\.venv\Scripts\python.exe review_app.py
```

## 네이버플레이스 연동

기본 리뷰 직접 입력 및 파일 첨부 기능은 외부 검색 API 없이 사용할 수 있습니다. 공식 매장 검색에는 NAVER API HUB 인증 정보가 필요합니다. 자동 리뷰 수집은 외부 데이터 공급사의 인증 정보와 원본 데이터 이용 권한을 확인한 경우에 이용할 수 있습니다. 현재 자동 수집 연동은 모의 응답으로 검증했으며 실데이터 호출은 별도 인증 및 검증이 필요합니다.

`.env`에 선택적으로 아래 변수들을 설정할 수 있습니다.

- `NAVER_API_HUB_CLIENT_ID`
- `NAVER_API_HUB_CLIENT_SECRET`
- `APIFY_API_TOKEN`

학교 LLM API 키와 외부 인증 정보는 `.env` 파일에만 저장하고 GitHub에 커밋하지 않습니다. 녹음 파일, 음성 모델, 가상환경과 개인 업무 데이터도 Git에서 제외됩니다.

## 참고 자료

- 수업용 스타터 키트 및 `llm.py`: [AX2027 수업 자료](https://github.com/soobinjeon/AX2027)
- [NAVER API HUB 지역 검색](https://api.ncloud-docs.com/docs/naver-api-hub-search-local)
- [Apify 리뷰 데이터 API](https://apify.com/delicious_zebu/naver-place-reviews-scraper)
