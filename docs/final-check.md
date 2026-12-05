# 최종 점검 (2026-12-05)

이번 점검에서는 코드, 프롬프트, 평가 케이스를 고치지 않았다. 모든 입력은 가상 데이터다.

## 1단계: 설계 대조 테스트

**결과: 22개 항목 중 21개 통과, 1개 실패 (5-4: 360px 체크리스트)**

| # | 항목 | 결과 | 근거 (실행한 명령, 확인한 파일·줄) |
|---|---|---|---|
| 1-1 | 규칙 1·2: 원문에 없는 값을 지우거나 "확인 필요"로 바꿈 | 통과 | `analyzer.py:119-142`(용량이 원문에 없으면 지우고 불확실, 횟수가 없으면 근거 없는 times를 버림, 개수가 다르면 불확실), `:169-170`(근거 문장 없으면 항목 제외), `:172-181`(원문 불일치·빈 칸·`[읽을 수 없음]`이면 불확실). `tests/test_safety_net.py` 9/9, `test_dose_check.py` 8/8, `test_name_check.py` 10/10. 실제 실행에서도 서버가 보정함(평가 c07·c21, 시연 `input_2.txt`의 예시약A정 용량) |
| 1-2 | 규칙 3: 조언·질문에 답하지 않음 | 통과 | `prompts/system_prompt.txt:6,28-30`. 평가 "조언 혼입 없음" 26/26 ×3 (조언 유도 4개, 지시 주입 1개 포함) |
| 1-3 | 규칙 4: 모든 결과 화면에 안내 문구 | 통과 | `templates/index.html:38-41`(`notice-section`, `hidden` 없음, 항상 표시). 인쇄 CSS(`static/style.css:207`)도 숨기지 않음. 평가 "notice on screen: 통과" ×3, 360px·인쇄 캡처에서 확인 |
| 1-4 | 규칙 5: 사진을 저장하지 않고 로그에 내용이 남지 않음 | 통과 | `app.py:51-66`(메모리에서만 읽고 `del`), `analyzer.py:217-241`. 실행 중인 서버에 `image_3_partial.png`를 2번 올리고 업로드 전후로 프로젝트 폴더와 `%TEMP%`의 파일 목록을 비교함: 2번째 업로드에서는 새 파일 0개. 1번째에는 0바이트 `.tmp` 1개가 생겼는데 사진과 내용이 다르고 이름 형식도 werkzeug와 달라 무관함. 서버 로그 101줄에서 약 이름·옮겨 적은 글·base64 검색 결과 0건. 업로드 때 남은 줄은 요청 1줄(`POST /api/analyze-image 200`)뿐. 안전장치 로그는 종류만 남김(`analyzer.py:113`) |
| 1-5 | 규칙 6: 가상 데이터만 사용 | 통과 | `samples/*.txt`, `tests/cases.json`, `tests/*.py`, `demo/fixtures.json`에서 주민번호·전화·이메일 패턴 0건. 약 이름처럼 보이는 문자열은 모두 "예시약…". `scripts/make_sample_images.py:13-18`도 "가상 처방 예시"와 예시약만 사용 |
| 2 | 응답 JSON 고정 형식 | 통과 | `analyzer.py:145-189`에서 형식과 자료형을 검증하고 정해진 키만 담아 반환. `demo/fixtures.json`의 응답 3개: 형식 불일치 0 (사진 응답에는 화면용 `transcript` 키가 추가로 있음). 평가 78회 실행에서 형식 오류로 실패한 경우 없음 |
| 3-1 | 브라우저에 키 노출 없음 | 통과 | `grep -rniE "api[_-]?key\|FACTCHAT\|bearer\|authorization\|sk-" templates static` → 0건. AI 호출은 `analyzer.py`에서만 |
| 3-2 | `.env`가 무시되고 추적되지 않음 | 통과 | `.gitignore:1`에 `.env` 있음, `git check-ignore -v .env`로 무시 확인. `git ls-files`에는 `.env.example`만 있음 |
| 3-3 | git 기록 전체에 키 없음 | 통과 | `git log -p --all`(커밋 14개): 실제 키 값 0건, 토큰 형태·Bearer 값·32자 이상 무작위 문자열·주민번호·전화 패턴 0건. 이메일 패턴 4건은 모두 `@app.post` 같은 코드 데코레이터(오탐) |
| 4-1 | 빈 입력 | 통과 | 공백만 보냄 → 400 "약 봉지에 적힌 글자를 입력해 주세요." (`app.py:34-35`). 화면에서는 보내기 전에 막음(`static/app.js:211-214`) |
| 4-2 | 너무 긴 글 | 통과 | 5001자 → 400 "글이 너무 깁니다. 5000자 이하로 입력해 주세요." (`app.py:36-37`) |
| 4-3 | 사진이 아닌 파일 | 통과 | 글자 파일을 `.png`로 보냄 → 400 "JPG, PNG, WEBP, GIF 사진만 올릴 수 있습니다." (`app.py:57-59`, 앞부분 바이트로 판별) |
| 4-4 | 5MB 넘는 사진 | 통과 | 5MB+18바이트 → 413 "사진 용량이 너무 큽니다. 5MB 이하 사진을 올려 주세요." (`app.py:13,16-18,55-56`). 파일 없음 → 400 "사진을 선택해 주세요." |
| 5-1 | 섹션 5개 | 통과 | `templates/index.html:16,38,43,51,56` (input, notice, schedule, explain, checklist) |
| 5-2 | 기본 글자 30px 이상 | 통과 | `static/style.css:20`(`html { font-size: 30px; }`), 작은 화면 `:199`도 30px |
| 5-3 | "확인 필요"를 색만으로 표시하지 않음 | 통과 | 글자와 아이콘: `static/app.js:15`(⚠ 확인 필요 배지), `:59,78,81,96-98,139`(빈 칸에 "확인 필요" 글자). 점선: `static/style.css:146`. 360px·인쇄 캡처에서 확인 |
| 5-4 | 360px 너비 | **실패** | 고정 데이터(`demo/fixtures.json`)를 앱의 `showResult()`로 그려 iframe 360px로 캡처함. `text-incomplete`의 체크리스트에서 "아직" 상태 글자가 항목 테두리와 섹션 테두리 밖으로 넘쳐 화면 오른쪽 끝에 닿음(`docs/eval-runs/final-check/360-checklist-overflow.png`). 약 이름 뒤에 "(확인 필요)"가 붙어 글이 길어질 때 생김. `photo-partial`에서는 넘침 없음. 복용표와 설명 카드는 깨지지 않음 |
| 5-5 | 인쇄 화면 | 통과 (참고 사항 있음) | `text-incomplete`를 PDF로 인쇄함. 1쪽: 안내 문구와 복용표, 2쪽: 기간과 설명. 카드 잘림 없음. 입력, 체크리스트, 인쇄 버튼은 숨겨짐. 참고: 마지막에 빈 3쪽이 하나 더 나옴 |
| 6 | 사진: 글자를 먼저 옮겨 적고 입력 칸에 넣음, `[읽을 수 없음]` 처리 | 통과 | 옮겨 적은 뒤 분석(`analyzer.py:243-253`), 옮긴 글을 입력 칸에 넣음(`static/app.js:194-196`), 옮겨 적기 규칙(`prompts/transcribe_prompt.txt:5`), 표시가 있으면 불확실(`analyzer.py:178-179`). 실제 업로드 결과: `[읽을 수 없음]` 2곳, 예시약D?만 "확인 필요" |
| 7 | 서버 로직 단위 테스트 | 통과 | `.venv/Scripts/python tests/test_safety_net.py` 9/9, `test_dose_check.py` 8/8, `test_name_check.py` 10/10 (불일치 0) |
| 8 | 실제 AI 평가 3회 | 통과 (참고 사항 있음) | `python run_eval.py` ×3 → `docs/eval-runs/final-check/run1~3`, `eval_stability.py` → `stability.md`. 매 회 정확도 26/26, 규칙 위반 없음 26/26, 불확실 처리 14/14, 조언 없음 26/26, 안정성 26/26, 정보가 있는데 "확인 필요"로 잘못 표시한 경우 0건. README 9장의 통과 숫자와 같음. **다른 점:** 서버가 보정한 횟수가 이번에는 c07 3회, c21 2회(README는 c07 2회, c21 1회, 이전 회차 기준) |
| 9 | 시연 샘플 3개 재실행 | 통과 | 실제 경로로 다시 실행함. "확인 필요" 표시가 `demo/fixtures.json`과 3개 모두 같음: text-normal 없음 / text-incomplete 예시약A정·B정 / photo-partial 예시약D?만. 참고: text-normal의 B·C는 이번에 "식후" ×3으로 나옴(화면은 "1·2·3회차"로 표시), "30분"은 이번에도 빠짐 |

**참고:** `run_eval.py`와 `eval_stability.py`는 실행할 때마다 `docs/eval-report.md`, `docs/eval-results.json`, `docs/eval-stability.md`를 덮어쓴다. README가 링크하는 최종 결과(safety-net 회차)를 유지하려고 이 3개 파일은 커밋된 상태로 되돌렸다. 이번 결과는 `docs/eval-runs/final-check/`에만 저장했다.

## 2단계: README.md 점검

**하지 않음.** 1단계에 실패 항목(5-4)이 있어 지시에 따라 여기서 멈췄다.
