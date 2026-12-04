# 환경 변수

각 서비스의 `.env` 파일(로컬) 또는 `deploy/*.env` 파일(서버 배포)에 설정합니다. 예시 값은 각 폴더의 `.env.example`에 있습니다.

## AI Service

| 환경 변수 | 설명 |
| --- | --- |
| `OPENAI_API_KEY` | OpenAI API Key |
| `OPENAI_FAST_MODEL` | 빠른 분석 깊이에서 사용할 모델 |
| `OPENAI_STANDARD_MODEL` | 자동 분석 깊이에서 사용할 모델 |
| `OPENAI_PRECISE_MODEL` | 정밀 분석 깊이에서 사용할 모델 |
| `OPENAI_QA_MODEL` | Excel 질의응답 모델 |
| `OPENAI_INTENT_MODEL` | 질문 범위·원본 표/열·집계 연산을 고르는 모델. 미설정 시 `OPENAI_QA_MODEL` 사용 |
| `OPENAI_INTENT_TIMEOUT_SECONDS` | 질문 실행 계획의 요청 제한 시간(기본 30초) |
| `OPENAI_WRITEBACK_MODEL` | Excel 수정안 생성 모델 |
| `OPENAI_TIMEOUT_SECONDS` | OpenAI 요청 제한 시간 |
| `OPENAI_MAX_COMPLETION_TOKENS` | 최대 응답 토큰 수 |

## Backend

| 환경 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `SERVER_PORT` | `8080` | Backend 실행 포트 |
| `SESSION_TIMEOUT` | `8h` | 로그인 세션 유지 시간 |
| `AI_SERVICE_BASE_URL` | `http://localhost:8000` | Python AI Service 주소 |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173` | 요청을 허용할 Frontend 주소 |
| `UPLOAD_DIR` | `./uploads` | 원본 파일 저장 경로 |
| `UPLOAD_RETENTION` | `7d` | 원본 파일 보관기간 |
| `MAX_FILE_SIZE` | `50MB` | 업로드 가능한 단일 파일 크기 |
| `AUTH_SECURITY_ENABLED` | `true` | 로그인 및 접근 제어 활성화 |
| `TELEGRAM_ENABLED` | `false` | 분석 결과 텔레그램 공유 활성화 |
| `TELEGRAM_BOT_TOKEN` | 빈 값 | 서버에서만 사용하는 봇 토큰 |
| `TELEGRAM_CHAT_ID` | 빈 값 | 기존 단일 수신처를 유지할 때 사용하는 기본 채팅방 ID(선택) |
| `TELEGRAM_WEBHOOK_SECRET` | 빈 값 | Telegram webhook 요청 검증용 비밀 문자열 |
| `TELEGRAM_WEBHOOK_URL` | 빈 값 | 공개 HTTPS Telegram webhook URL |
| `TELEGRAM_INVITATION_TTL` | `24h` | 일회용 수신자 초대 링크 유효 시간 |
| `EMAIL_ENABLED` | `false` | 분석 결과 이메일 공유 활성화 |
| `EMAIL_FROM_ADDRESS` | 빈 값 | 검증된 발신 이메일 주소 |
| `SMTP_HOST` | `localhost` | SMTP 서버 호스트 |
| `SMTP_PORT` | `587` | STARTTLS SMTP 포트 |
| `SMTP_USERNAME` | 빈 값 | SMTP 인증 사용자 이름 |
| `SMTP_PASSWORD` | 빈 값 | SMTP 비밀번호 또는 앱 비밀번호 |
| `SMTP_STARTTLS_REQUIRED` | `true` | TLS 협상 실패 시 평문 전송 차단 |
| `ANALYSIS_PUBLIC_SHARE_TTL` | `7d` | 수신자용 읽기 전용 분석 링크 유효 시간 |
| `BOOTSTRAP_ADMIN_USERNAME` | `admin` | 최초 관리자 아이디 |
| `BOOTSTRAP_ADMIN_PASSWORD` | `admin1234` | 최초 관리자 비밀번호 |

운영 환경에서는 `BOOTSTRAP_ADMIN_PASSWORD`를 반드시 강한 값으로 바꿉니다. 설정하지 않으면 개발용 비밀번호(`admin1234`)로 관리자 계정이 만들어집니다.
