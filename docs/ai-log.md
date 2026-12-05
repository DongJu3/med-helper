# AI 작업 기록

## 2026-12-05 · 1단계: 뼈대 만들기
- **요청 요약:** AI 호출·사진 기능 없이 Flask 뼈대 구성. 섹션 5개(input/schedule/explain/checklist/notice)에 고유 id, [분석하기] 버튼은 `samples/sample_result.json` 가상 데이터 표시, 큰 글씨·높은 대비·큰 버튼, README에 실행 방법 3줄
- **결과:** `app.py`, `templates/index.html`, `static/style.css`, `static/app.js`, `samples/sample_result.json`, `README.md`, `requirements.txt`, `.gitignore` 생성. `/api/analyze`(POST)는 입력을 무시하고 예시 데이터를 반환. 예시약B는 `uncertain=true`로 넣어 "확인 필요" 표시를 확인할 수 있게 함. 서버 실행 후 페이지·CSS·JS·API 모두 200 응답 확인
- **문제:** 시스템 Python에 Flask가 없음
- **수정:** 프로젝트 안에 `.venv` 가상환경을 만들어 Flask 3.1.3 설치. `.venv`는 `.gitignore`에 추가

## 2026-12-05 · 2단계-1: 설정 파일과 연결 테스트 준비
- **요청 요약:** `.env.example` 작성, `.gitignore`에 `.env` 확인, `test_connection.py`로 게이트웨이 연결 테스트(Bearer 인증, max_tokens 1024)
- **결과:** `.env.example`, `test_connection.py` 작성. `.gitignore`에 `.env` 있음 확인. `requirements.txt`에 requests, python-dotenv 추가 후 설치. 엔드포인트는 OpenAI 호환 형식(`{FACTCHAT_BASE_URL}/chat/completions`)으로 가정
- **문제:** `.env` 파일이 아직 없어 테스트가 "FACTCHAT_BASE_URL, FACTCHAT_API_KEY, MODEL 값 없음"으로 중단됨 (예상된 결과)
- **수정:** 사용자가 `.env`에 실제 값을 넣은 뒤 다시 실행 예정. 연결 확인 전이라 3~6단계(/api/analyze, 프롬프트, 화면 연결, 샘플 실행)는 진행하지 않음

## 2026-12-05 · 2단계-2: Anthropic 메시지 형식으로 연결 테스트
- **요청 요약:** `test_connection.py`를 Anthropic 메시지 형식(`{BASE_URL}/v1/messages`, Bearer 인증, `anthropic-version: 2023-06-01`, max_tokens 1024)으로 고쳐 테스트
- **결과:** 실패. `POST https://factchat-cloud.mindlogic.ai/v1/gateway/claude/v1/messages` → HTTP 401, `{"detail":{"code":401,"message":"authentication_error - Invalid API key"}}`
- **문제:** 게이트웨이가 API 키를 유효하지 않다고 판단. 키 형식 점검(값 출력 없이): 길이 43, 앞뒤·중간 공백 없음, 따옴표 없음, "Bearer" 접두어 없음, 비ASCII 문자 없음 → 입력 실수 흔적 없음
- **수정:** 지시에 따라 다른 형식은 시도하지 않고 사용자에게 확인 요청

## 2026-12-05 · 2단계-3: 같은 형식으로 재테스트, CLAUDE.md 갱신
- **요청 요약:** Anthropic 메시지 형식으로 연결 테스트(이미 2단계-2에서 같은 형식으로 수정됨), CLAUDE.md Tech Stack에 AI 호출 형식 한 줄 추가
- **결과:** CLAUDE.md에 한 줄 추가. 재테스트도 실패: 같은 주소 → HTTP 401, "authentication_error - Invalid API key"
- **문제:** 요청 형식이 아니라 키 인증 단계에서 거절됨
- **수정:** 다른 형식은 시도하지 않고 사용자에게 키 확인 요청

## 2026-12-05 · 2단계-4: 연결 테스트 성공
- **요청 요약:** 사용자가 `.env`의 키(와 BASE_URL)를 바꾼 뒤 재테스트
- **결과:** 성공. `POST https://api.baze.co/v1/gateway/claude/v1/messages` → HTTP 200, `content[0].text = 안녕`
- **문제:** 이전 실패 원인은 `.env`의 키·주소. 중간에 파일이 저장되지 않아 같은 키로 재시도된 일이 있었음 (수정 시각으로 확인)
- **수정:** 코드 변경 없음. 다음은 3단계(/api/analyze)

## 2026-12-05 · 2-c: 텍스트 AI 분석 기능
- **요청 요약:** `prompts/system_prompt.txt`(안전 규칙 1~6 반영) 작성, POST `/api/analyze` 구현(JSON 파싱·스키마 검증, 실패 시 1회 재시도, 타임아웃 30초, 키·본문·응답 원문 미기록), [분석하기] 버튼 연결(로딩·오류 표시), 가상 샘플 3개 실행
- **결과:**
  - `analyzer.py` 추가(게이트웨이 호출·검증), `app.py`는 입력 검사(빈 입력, 5000자 제한) 후 호출. 예시 데이터(`sample_result.json`) 반환은 제거
  - 서버 측 안전장치: `source_text` 빈 항목 제거, 원문에 없는 `source_text`는 uncertain 처리, 용량·먹는 때·일수 중 하나라도 비면 uncertain, uncertain이면 note에 "확인 필요" 보장
  - input_1(정상, 약 3종 하루 3번 식후): 3종 모두 정상 정리, uncertain 없음
  - input_2(용량·일수 누락): 예시약A "확인 필요: 용량 없음", 예시약B "확인 필요: 일수 없음", 빈칸은 추측 없이 비워 둠
  - input_3(약과 무관): medicines 빈 배열, unreadable=true, 안내 문구 표시
  - 빈 입력은 HTTP 400과 안내 문구. 재시도는 한 번도 발생하지 않음. 서버 로그에는 요청 경로·상태 코드만 남음
- **문제:** "1일 3회 매 식후"를 AI가 "아침·점심·저녁 식후"로 풀어 씀. 원문에 끼니 이름은 없으므로 규칙 1에 비춰 허용할지 판단 필요
- **수정:** 이번 단계에서는 그대로 둠 (사용자 판단 대기)
