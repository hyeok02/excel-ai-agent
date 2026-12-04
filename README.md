# Excel AI Agent

**Excel 파일을 올리면 구조를 분석하고, 질문에 답하고, 요청대로 고쳐 주는 AI 분석 도구입니다.**
모든 숫자는 원본 셀로 다시 계산하거나 대조한 뒤에만 보여주고, 그 근거 셀을 함께 표시합니다.

<p align="center">
  <img src="docs/images/qa-demo.gif" width="760" alt="질문을 입력하면 원본 전체 행으로 다시 계산한 답과 근거 셀이 표시되는 화면">
</p>

## 왜 만들었나

| 문제 | 이 프로젝트의 해결 |
| --- | --- |
| LLM에 Excel을 넘기면 그럴듯하지만 틀린 숫자를 말하고, 어디서 나온 값인지 알 수 없습니다. | LLM은 **계산 방법만** 정하고, 숫자는 코드가 원본 셀로 계산합니다. 답마다 근거 셀 위치를 보여줍니다. |
| 수식이 얽힌 큰 워크북은 어디가 입력이고 어디가 결과인지 파악하기 어렵습니다. | 시트 역할, 수식 참조 흐름, 계산 군집, 순환 참조를 자동으로 정리합니다. |
| AI에게 Excel 수정을 맡기면 무엇이 바뀌었는지 확인하기 어렵고 원본이 망가질 수 있습니다. | 바뀔 셀의 전·후 값을 먼저 보여주고, **승인한 셀만** 복사본에 반영한 뒤 결과를 다시 검증합니다. |

## 핵심 기능

### 1. 구조·수식 분석

`.xlsx`, `.xlsm` 파일을 올리면 시트별 역할(입력·계산·출력), 표와 헤더 구조, 수식 참조 흐름, 계산 군집, 순환 참조와 위험 수식을 정리합니다. 6월·7월·8월처럼 기간별로 나뉜 같은 구조의 시트는 하나의 기록으로 함께 읽습니다. LLM을 쓰지 않는 규칙 기반 분석이라 빠르고 비용이 들지 않습니다.

### 2. AI 인사이트

워크북의 핵심 현황과 변화를 요약합니다. 문장에 쓰인 수치는 근거 셀과 대조해 통과한 것만 표시하고, 각 인사이트에서 근거 셀을 바로 펼쳐 볼 수 있습니다.

<img src="docs/images/insight.png" width="760" alt="핵심 인사이트와 원본 근거 확인 표시">

### 3. 원본 근거 기반 질의응답

"지역별 판매금액 합계 순위", "전월 대비 가장 많이 늘어난 달", "2023년 3월 Cookies 매출" 같은 질문에 답합니다. 답에는 계산에 실제로 쓴 원본 셀이 함께 표시되고, 질문을 어떻게 해석했는지도 적어 줍니다. 대화는 분석별로 저장돼 다시 열어도 이어집니다.

<img src="docs/images/qa.png" width="760" alt="질문에 대한 답과 근거 셀 목록">

### 4. 승인 기반 Excel 수정

"Bran 제품 주문의 단가를 10% 올려줘"처럼 말하면 조건에 맞는 셀을 모두 찾아 전·후 값과 계산 과정을 보여줍니다. 셀 주소 지정, 빈 셀 입력, 다른 열 값 복사, 일부 셀만 골라 승인하기를 지원합니다. 요청의 이름·조건·수치가 해석에서 빠지면 변경안을 만들지 않고 이유를 안내합니다.

<img src="docs/images/writeback.png" width="760" alt="27개 셀 변경안과 승인 화면">

이 밖에 사용자별 분석 이력, 원본 보관 기간 관리(기본 7일), 텔레그램·이메일 공유와 읽기 전용 링크, 관리자 계정 관리, 회사 SSO 로그인을 지원합니다.

## 동작 방식

질문 하나가 처리되는 흐름입니다. GPT가 고른 계산 방법이 질문과 어긋나면(합계를 물었는데 평균, 전월 대비를 물었는데 한 달 합계 등) 코드가 바로잡거나 다시 계획하게 합니다.

```mermaid
flowchart LR
    Q[질문] --> D{정해진 분석 도구로<br/>답할 수 있나}
    D -- 예 --> T[도구가 원본을 계산]
    D -- 아니오 --> P[GPT가 계산 계획 작성<br/>표·열·조건·집계]
    P --> C{계획을 질문과 대조<br/>합계·평균·기간·범위·연도}
    C -- 어긋남 --> P
    C -- 일치 --> X[코드가 원본 전체 행으로 계산]
    T --> A[답변 + 근거 셀 + 해석 설명]
    X --> A
```

### 설계 원칙

- **생성과 검증의 분리:** LLM이 만든 문장이나 숫자를 그대로 내보내지 않습니다. 근거 셀과 맞지 않는 인사이트 문장은 버리고, 계산으로 답하지 못해 GPT 문장을 쓸 때도 모든 숫자를 원본과 대조하고 '제한적' 표시를 붙입니다.
- **도메인에 기대지 않는 규칙:** 검증 규칙은 특정 업무 용어가 아니라 표의 구조(라벨 유무, 셀 배열, 값 유형)로 판단합니다.
- **원본 보존:** 수정은 승인한 셀만 복사본에 반영합니다. 반영 직전에 업로드 시점의 워크북 지문(수식, 병합 범위, 서식 ID, ZIP 구성, VBA 해시)을 다시 대조하고, 하나라도 어긋나면 쓰기를 중단합니다.

## 검증 결과

기능을 고칠 때마다 아래 회귀 세트를 다시 돌려, 기존에 되던 답이 막히거나 바뀌지 않았는지 확인했습니다.

| 영역 | 회귀 세트 | 결과 |
| --- | --- | --- |
| 질의응답 | 공개 샘플 11개 파일 159문항 (변경 감지용) | 수정마다 바뀐 답 확인 |
| 질의응답 | 정답을 매긴 추가 세트 236문항 | 229문항 정답 (약 97%) |
| AI 인사이트 | 워크북 72개 파일의 인사이트 결과 | 수정마다 바뀐 결과 확인 |
| Excel 수정 | 수정 요청 276건 | 새 요청 첫 실행 통과율 85~90%, 보완 후 276건 모두 통과 |
| 자동 테스트 | AI 5,786개, Frontend 189개, Backend JUnit | GitHub Actions에서 PR마다 실행 |

질의응답 수치는 GPT 응답을 녹화해 재생한 결과이며, 개발 과정에서 사용한 파일 기준입니다. 처음 보는 양식의 파일에서는 정확도가 이보다 낮을 수 있습니다.

## 시스템 구성

```mermaid
flowchart LR
    USER[사용자] --> FE[React Frontend]
    FE --> BE[Spring Boot Backend]
    BE --> DB[(Oracle Database)]
    BE --> STORAGE[원본 파일 저장소]
    BE --> AI[Python AI Service]
    AI --> OPENAI[OpenAI API]
```

| 영역 | 역할 | 기술 |
| --- | --- | --- |
| Frontend | 화면, 업로드, 결과·질문·수정 승인 UI | React 19, TypeScript, Vite, Tailwind CSS, TanStack Query |
| Backend | 인증, 분석 작업, 이력, 파일 보관, 수정 승인, 공유 | Java 21, Spring Boot, Spring Security, Spring Data JPA |
| AI Service | 구조·수식 분석, 인사이트, 질의응답, 수정안 생성·적용 | Python, FastAPI, OpenPyXL, LangChain OpenAI (GPT-4.1 계열) |
| Database | 사용자, 분석 결과, 질문 기록, 변경 이력 | Oracle Database 21c, Flyway |
| 배포 | 단일 서버 컨테이너 배포, HTTPS | Docker Compose, Caddy |

```text
excel-ai-agent/
├── FE/          # React 사용자 화면
├── BE/          # Spring Boot API와 데이터 관리
├── AI/          # Python Excel 분석·AI Agent (evals/: 회귀 배터리)
├── contracts/   # 서비스 간 데이터 계약
├── deploy/      # Docker Compose 배포 구성
└── docs/        # 실행·설정 문서와 README 이미지
```

## 빠른 시작

필요한 환경: Java 21, Node.js 20.19 이상, Python 3.12 이상 3.15 미만, Oracle Database 21c, OpenAI API Key

```bash
git clone https://github.com/hyeok02/excel-ai-agent.git
cd excel-ai-agent

# 1) AI Service (AI/.env에 OPENAI_API_KEY 설정)
cd AI && python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]" && cp .env.example .env
uvicorn app.main:app --reload --port 8000

# 2) Backend (새 터미널에서 저장소 루트 기준, BE/.env에 Oracle 접속 정보 설정)
cd BE && cp .env.example .env && ./gradlew bootRun

# 3) Frontend (새 터미널에서 저장소 루트 기준)
cd FE && npm install && cp .env.example .env && npm run dev
```

`http://localhost:5173`에 접속해 개발용 관리자 계정(`admin` / `admin1234`)으로 로그인합니다. Oracle 계정 생성과 단계별 설명은 [로컬 실행 가이드](docs/local-setup.md)를 참고합니다.

서버 배포는 `deploy/`의 Docker Compose 구성 하나로 Frontend, Backend, AI Service, Oracle, HTTPS까지 올라갑니다. 절차는 [배포 가이드](deploy/README.md)를 참고합니다. 운영 환경에서는 `BOOTSTRAP_ADMIN_PASSWORD`를 반드시 바꿔야 합니다.

## 테스트

```bash
# 각 줄은 저장소 루트에서 실행합니다
cd AI && pytest                       # AI 단위 테스트 (외부 네트워크 차단, 유료 API 호출 없음)
cd BE && ./gradlew test               # Backend 테스트
cd FE && npm test && npm run lint     # Frontend 테스트·lint (CI는 typecheck·format·build도 실행)
cd AI && python tests/run_analysis_regression.py   # 도메인 교차 회귀 (LLM 호출 없음)
```

질의응답 회귀 배터리(녹화·재생, 비용 없음)는 [AI/evals/regression/README.md](AI/evals/regression/README.md)를 참고합니다.

## 문서

| 문서 | 내용 |
| --- | --- |
| [docs/local-setup.md](docs/local-setup.md) | 로컬 실행 단계별 가이드 (Oracle 계정 생성 포함) |
| [docs/configuration.md](docs/configuration.md) | AI Service·Backend 환경 변수 전체 목록 |
| [deploy/README.md](deploy/README.md) | Docker Compose 서버 배포, 텔레그램·이메일 공유 설정 |
| [AI/evals/regression/README.md](AI/evals/regression/README.md) | 질의응답 회귀 배터리 녹화·재생 방법 |

## 데이터 보호와 한계

- 분석 기록은 사용자 계정별로 분리되며, 다른 사용자의 분석과 수정 내역에 접근할 수 없습니다.
- 원본 Excel은 보관 기간(기본 7일)이 지나면 삭제되고, 이후에도 분석 결과와 대화 기록은 볼 수 있습니다.
- AI 정밀 분석, 질의응답, 수정안 생성 시 워크북 내용의 일부가 OpenAI API로 전송됩니다. 외부 전송이 제한된 데이터는 수식 관계 분석만 쓰고 질의응답·수정은 쓰지 않거나, 회사 정책을 먼저 확인합니다.
- 처음 보는 양식의 파일에서는 해석이 어긋날 수 있으므로, 중요한 수치는 표시된 근거 셀로 확인합니다.
- 동시 편집 같은 다중 사용자 협업은 고려하지 않은 단일 사용자 중심 구조입니다.
