# 6_Agri_Traceability 작업 체크리스트 & 설계 기준

> 기존 인수인계 코드(`1~5` 폴더 및 기존 운영 DB)는 전혀 수정하지 않고, 시연·배포용으로 완전히 독립 구축하는 프로젝트입니다.

---

## 1. 핵심 설계 기준 (교수님 피드백 반영)

- **소비자 대시보드 4탭 구성** (기존 `consumer_traceability_prototype.html` 구성 그대로 유지 + 아래 수정사항 반영)
  1. **전체 이력 (Overview)**: 단계별 이력 요약 카드(`농가 → APC → 이송 → 판매처`) + 이동 경로 지도
  2. **농가 (Farm)**: 농가 공정(수확·저장·출하) + **노란 플라스틱 수확상자 과일 실물 사진 추가**
  3. **APC**: APC 공정(입고·선별·저장·출하) — **APC 저장소는 APC 내부에 있는 구조로 반영** (외부 저장고 이동 제외)
  4. **이송 (구 '유통' → '이송'으로 명칭 수정)**: APC 출하 → 판매처 운송·도착·입고 이력 및 콜드체인 상태
- **이력번호(Trace ID) 구성 규칙**
  - `농가ID(3자리) + 지역번호(5자리) + 품목번호(3자리) + 생성날짜(6자리, YYMMDD) - 등급(1자리)`
  - 예: `00155630411261118-A` (`001` 농가 + `55630` 장수읍 + `411` 사과 + `261118` 날짜 + `-A` 상등급)
- **목업 데이터 원칙**
  - 기존 운영 DB 대신 **독립 SQLite 목업 DB** 사용
  - 모든 배치 데이터는 **최종 단계(`D01 판매처 입고 완료`)까지 완료된 건으로만** 구성
- **화면 구성 원칙**
  - **QR 스캔 소비자 대시보드** (`frontend/consumer.html`): PIN 로그인 없이 소비자 대시보드(4탭)만 즉시 표시
  - **통합 대시보드** (`frontend/dashboard.html`): 1번 `Consumer Traceability`에서 **목록을 선택**하면 QR 스캔 시와 동일한 소비자 대시보드 내용을 표시 (참고: `http://16.179.28.173:8080/`)
- **기술 스택**
  - Backend: Python + FastAPI
  - Database: SQLite (`backend/agri_traceability.db`, `lab225_v2` 호환 정규화 구조)
  - Frontend: HTML + Tailwind CSS + Vanilla JS (+ Leaflet 지도, Chart.js 차트)
  - QR 생성: Python `qrcode` + `Pillow` (중앙 과일 아이콘 합성 + 등급별 유색 QR)

---

## 2. 시연용 15개 배치 마스터 기준표 (품목·산지·품종·QR)

- 5품목 × 3산지 = **15개 배치** × 선별 등급(상·중·하) = **총 45개 QR** 생성·지원
- 교수님 시연 시에는 각 배치별 대표 등급 1개씩(품목당 상·중·하 1개씩 배정) **총 15개 대표 QR** 제시

| 품목 (aT 코드) | 농가 1 · 품종 (대표: 상/빨강) | 농가 2 · 품종 (대표: 중/주황) | 농가 3 · 품종 (대표: 하/초록) | 농가 실물 사진 |
| :--- | :--- | :--- | :--- | :--- |
| **사과 (411)** | 전북 장수 · 홍로 (`Hongro`) | 전북 무주 · 부사 (`Fuji`) | 경북 청송 · 감홍 (`Gamhong`) | `apple_box.jpg` |
| **참외 (222)** | 경북 성주 · 오복꿀 (`Obok-kkul`) | 경북 칠곡 · 금싸라기은천 (`Geumssaragi Euncheon`) | 경북 김천 · 알찬꿀 (`Alchan-kkul`) | `chamoe_box.jpg` |
| **감귤 (415)** | 제주 서귀포시 중문동 · 궁천조생 (`Miyagawa Wase`) | 제주 제주시 애월읍 · 흥진조생 (`Okitsu Wase`) | 제주 서귀포시 남원읍 · 황금향 (`Hwanggeumhyang`) | `tangerine_box.jpg`, `hwanggeumhyang_box.jpg` |
| **배 (412)** | 전남 나주 · 신고 (`Shingo`) | 충남 천안 · 원황 (`Wonhwang`) | 경기 안성 · 신화 (`Sinhwa`) | `pear_box.jpg` |
| **복숭아 (413)** | 충북 영동 · 미백도 (`Mibaekdo`) | 경북 경산 · 천중도백도 (`Cheonjungdo Baekdo`) | 전북 남원 · 유명 (`Yumyeong`) | `peach_box.jpg` |

---

## 3. 단계별 작업 체크리스트

### Step 1. 프로젝트 폴더 및 이미지 리소스 준비
- [✅] `Final_Experiment/6_Agri_Traceability/` 및 하위 폴더(`prototype`, `frontend`, `backend`, `qr_images`, `assets`) 생성
- [✅] 빈 폴더 Git 추적용 `.gitkeep` 추가
- [✅] `1_PC_QR_Generators`에서 QR 중앙 과일 아이콘 PNG 20개 → `assets/qr_icons/` 복사
- [✅] 농가 탭용 노란 플라스틱 수확상자 과일 실물 사진 5장 생성 → `assets/farm_boxes/` 저장
- [✅] `TODO.md` 작업 체크리스트 작성
- [✅] **1차 커밋 & GitHub 푸시 (직접 진행)**

### Step 2. HTML 프로토타입 제작 (`prototype/`)
- [✅] 참고 파일 확인 (`C:\Users\user\.gemini\antigravity\brain\12339883-6f64-44f2-8327-fe0f04ead372\consumer_traceability_prototype.html`)
- [✅] 요구사항(소비자 4탭: 전체 이력·농가·APC[내부저장]·이송[구 유통], 노란 상자 사진, 15개 산지 D01 최종완료 데이터)을 반영한 새 프로토타입 HTML 제작 (`prototype/consumer_traceability.html`)
- [✅] 브라우저에서 UI/UX 확인 및 피드백 반영
- [✅] hwanggeumhyang_box.jpg 생성

### Step 3. 백엔드 + 목업 전용 SQLite DB 구축 (`backend/`)
- [✅] `lab225_v2` 호환 SQLite 스키마(`backend/agri_traceability.db`) 설계 및 15개 배치 × 3등급(45건) 최종완료 목업 데이터 시드 스크립트 작성
- [✅] FastAPI API 서버 구현 (목록 조회, 단건 이력 조회, 페이지 서빙) 및 API 전체 검증 완료

### Step 4. 실제 프론트엔드 연동 (`frontend/`)
- [✅] `frontend/consumer.html` — QR 스캔 시 PIN·목록 없이 바로 열리는 반응형 소비자 전용 대시보드 (실제 OpenStreetMap + DB `sensor_telemetry` GPS 경로 + 트럭 좌우반전 + 충격 배지)
- [✅] `frontend/dashboard.html` — 통합 대시보드 (개발자 용어 제거, Agri-Trust 통일 디자인, PIN 없음: 1. 소비자 이력조회 드롭다운 2개 + 2. 농가 수확 등록 & 무색 QR + 3. APC 등급 선별 & 유색 QR 3종 DB 연동)
- [✅] 로컬 환경 전체 동작 테스트 완료

### Step 5. 45개(대표 15개) QR코드 생성 (`qr_images/`)
- [✅] 배포 URL 기준으로 중앙 과일 아이콘 + 등급별 색상 적용 QR 생성 스크립트 작성
- [✅] `qr_images/all_45/` (전체 45개) 및 `qr_images/representative_15/` (교수님 시연용 대표 15개) 출력
- [✅] 시연용 QR 시트(인쇄/화면 확인용) 정리

### Step 6. 외부 서버 배포 & 스마트폰 QR 스캔 시연 검증
- [✅] 외부 접속 가능한 서버(AWS EC2 `16.179.28.173:8081`, `agri-traceability.service`)에 `6_Agri_Traceability` 독립 배포
- [✅] 스마트폰 카메라로 대표 15개 QR 실제 스캔 테스트 (PIN 없이 소비자 대시보드 정상 오픈 확인)
- [✅] 통합 대시보드 목록 조회, 농가/APC 저장소 스킵(`미경유`) 케이스 및 사진 경량화 최종 점검
