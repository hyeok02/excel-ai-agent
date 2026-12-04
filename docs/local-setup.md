# 로컬 실행 가이드

[README](../README.md)의 빠른 시작을 단계별로 풀어 쓴 문서입니다.

## 필요한 환경

- Java 21
- Node.js 20.19 이상 (CI는 22 사용)
- Python 3.12 이상, 3.15 미만
- Oracle Database 21c
- OpenAI API Key

## 1. 저장소 복제

```bash
git clone https://github.com/hyeok02/excel-ai-agent.git
cd excel-ai-agent
```

## 2. Python AI Service 실행

```bash
cd AI
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp .env.example .env
```

`AI/.env`에 OpenAI API Key를 설정합니다.

```text
OPENAI_API_KEY=your-openai-api-key
```

AI Service를 실행합니다.

```bash
uvicorn app.main:app --reload --port 8000
```

- API 주소: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/health`

## 3. Oracle 계정 생성

Backend는 시작 시 Flyway로 스키마를 생성하고 매핑을 검증하므로, 전용 계정을 먼저 만들어야 합니다. 테이블은 Flyway가 자동으로 생성합니다.

```sql
CREATE USER EXCEL_AI_AGENT IDENTIFIED BY your-password;
GRANT CONNECT, RESOURCE TO EXCEL_AI_AGENT;
ALTER USER EXCEL_AI_AGENT QUOTA UNLIMITED ON USERS;
```

## 4. Backend 실행

새 터미널에서 실행합니다.

```bash
cd BE
cp .env.example .env
```

`BE/.env`에 Oracle 접속 정보를 설정합니다.

```text
DB_URL=jdbc:oracle:thin:@//localhost:1521/XEPDB1
DB_USERNAME=EXCEL_AI_AGENT
DB_PASSWORD=your-password
AI_SERVICE_BASE_URL=http://localhost:8000
```

Backend를 실행합니다.

```bash
./gradlew bootRun
```

- API 주소: `http://localhost:8080`
- Health Check: `http://localhost:8080/api/v1/health`
- AI Service 연결 확인: `http://localhost:8080/api/v1/health/ai-service`

## 5. Frontend 실행

새 터미널에서 실행합니다.

```bash
cd FE
npm install
cp .env.example .env
npm run dev
```

브라우저에서 `http://localhost:5173`에 접속합니다.

## 개발용 관리자 계정

최초 실행 시 개발용 관리자 계정이 생성됩니다.

```text
아이디: admin
비밀번호: admin1234
```

운영 환경에서는 반드시 `BOOTSTRAP_ADMIN_PASSWORD`를 변경해야 합니다. 설정 값 전체는 [환경 변수](configuration.md)를 참고합니다.

## 테스트

```bash
# Frontend
cd FE
npm test
npm run typecheck
npm run lint
npm run format:check
npm run build

# Backend
cd BE
./gradlew test

# AI Service
cd AI
source .venv/bin/activate
pip install -e '.[dev]'   # 병렬 실행용 pytest-xdist 포함
pytest                    # CPU 수만큼 병렬, 직렬은 pytest -n0
```

AI 단위 테스트는 수집 단계부터 외부 네트워크 연결을 차단하므로 로컬 API 키가 있어도 유료 AI를 호출하지 않습니다.

### 도메인 교차 회귀 테스트

검증 로직이 특정 업무 도메인에 맞춰 튜닝되는 것을 막기 위해, 서로 다른 도메인의 워크북 5종을 fixture로 두고 회귀 테스트를 실행합니다. LLM 호출 없이 검증기의 판정(주체 식별, 수치 변화 추출, 근거 없는 문장 폐기, 질문 구체성 판단)만 비교하므로 결정론적으로 재현됩니다.

```bash
cd AI && python tests/run_analysis_regression.py
```
