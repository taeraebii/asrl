-- ============================================================================
-- 6_Agri_Traceability - SQLite Schema (100% Identical to lab225_v2 7-Table ERD)
-- DB File: backend/agri_traceability.db
-- Trace ID Rule: FarmerID(3) + AreaCode(5) + CropCode(3) + HarvestDate(6) - Grade(1)
-- ============================================================================

PRAGMA foreign_keys = OFF;

DROP TABLE IF EXISTS sensor_telemetry;
DROP TABLE IF EXISTS shipments;
DROP TABLE IF EXISTS transport_runs;
DROP TABLE IF EXISTS stage_events;
DROP TABLE IF EXISTS sorted_lots;
DROP TABLE IF EXISTS harvest_lots;
DROP TABLE IF EXISTS vehicles;

PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------------------------
-- 1. 운송 차량 / FDT 센서 단말기 정보 (vehicles)
-- ----------------------------------------------------------------------------
CREATE TABLE vehicles (
    device_id   TEXT PRIMARY KEY,              -- 센서 단말기 ID (carrier-c6-01 ~ 04)
    truck_id    TEXT NOT NULL UNIQUE,          -- 차량/FDT 식별 코드 (truck01 ~ 04)
    truck_name  TEXT NOT NULL,                 -- 표시명
    mqtt_topic  TEXT NOT NULL,                 -- 구독 MQTT 토픽
    is_active   INTEGER NOT NULL DEFAULT 1,    -- 활성 여부
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ----------------------------------------------------------------------------
-- 2. 농가 수확 정보 (harvest_lots) - 15개 배치, 농가 GUI 입력 완료 시 등록
--    무색 QR 원물 기준 진행 단계: A01(수확) ~ B01(APC 입고)
-- ----------------------------------------------------------------------------
CREATE TABLE harvest_lots (
    lot_id           TEXT PRIMARY KEY,         -- 17자리: 농가ID(3)+지역(5)+품목(3)+수확날짜(6)
    origin_zip       TEXT NOT NULL,            -- 산지 우편번호 (5자리)
    farmer_code      TEXT,                     -- 농가 코드 (3자리: 001~015)
    crop_code        TEXT,                     -- aT KAMIS 3자리 작물 코드 (411, 222, 415, 412, 413)
    fruit_type       TEXT NOT NULL,            -- 품목 (Apples, Korean Melon, Tangerines, Pears, Peaches)
    variety          TEXT NOT NULL,            -- 품종 (Hongro Apple, Obok-kkul Korean Melon 등)
    farmer_phone     TEXT,                     -- 농가 지역번호 연락처 (예: 063-351-1001)
    cultivation      TEXT,                     -- 재배 방식 (Organic / Conventional)
    harvest_no       INTEGER NOT NULL DEFAULT 1, -- 수확 회차
    total_qty        INTEGER NOT NULL DEFAULT 0, -- 총 수확 수량
    harvest_date     TEXT,                     -- 수확일 (A01, YYYY-MM-DD)
    storage_date     TEXT,                     -- 저장고 입고일 (A02, YYYY-MM-DD)
    storage_out_date TEXT,                     -- 저장고 출고일 (A03, YYYY-MM-DD)
    deliver_date     TEXT,                     -- 농가 출하일 (A04, YYYY-MM-DD)
    ag_practice      TEXT,                     -- 농법 정보 (레거시 호환, NULL)
    current_stage    TEXT NOT NULL DEFAULT 'A01', -- 원물 현재 공정 단계 (A01~B01, 최종 APC 입고 B01)
    protocol_ver     TEXT NOT NULL DEFAULT 'v4',  -- 프로토콜 버전
    is_test          INTEGER NOT NULL DEFAULT 0,  -- 테스트 여부
    created_at       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP -- 농가 GUI 등록 일시 (A01)
);

-- ----------------------------------------------------------------------------
-- 3. APC 선별 정보 (sorted_lots) - B02 단계에서 무색 QR -> 유색 QR 3개 분기
--    current_stage: B02 고정 (선별 테이블)
-- ----------------------------------------------------------------------------
CREATE TABLE sorted_lots (
    pkg_id         TEXT PRIMARY KEY,           -- 선별 로트 ID ({lot_id}-A / -B / -C)
    lot_id         TEXT NOT NULL,              -- 부모 수확 로트 ID
    grade_code     TEXT NOT NULL,              -- 등급 코드: A / B / C / DEFECT
    grade_label_ko TEXT NOT NULL,              -- 한글 등급명: 상 / 중 / 하 / 결점과
    grade_qty      INTEGER NOT NULL DEFAULT 0, -- 등급별 수량
    is_shippable   INTEGER NOT NULL DEFAULT 1, -- 출하 가능 여부 (1: 정품)
    current_stage  TEXT NOT NULL DEFAULT 'B02',-- 선별 공정 단계 (B02)
    sorted_at      TEXT NOT NULL,              -- B02 선별 일시
    UNIQUE (lot_id, grade_code),
    FOREIGN KEY (lot_id) REFERENCES harvest_lots(lot_id) ON DELETE CASCADE ON UPDATE CASCADE
);

-- ----------------------------------------------------------------------------
-- 4. 단계별 공정이력 (stage_events)
--    A01~B02: pkg_id IS NULL (원물 공통)
--    B03~D01: 등급별 pkg_id (-A, -B, -C) 각각 기록
-- ----------------------------------------------------------------------------
CREATE TABLE stage_events (
    event_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id     TEXT NOT NULL,
    pkg_id     TEXT,                           -- A01~B02는 NULL, B03~D01은 {lot_id}-A/B/C
    stage_code TEXT NOT NULL,                  -- A01~A04, B01~B06, C01~C02, D01
    event_at   TEXT NOT NULL,                  -- 공정 발생 일시 (YYYY-MM-DD HH:MM)
    lat        REAL,                           -- 위도
    lng        REAL,                           -- 경도
    temp       REAL,                           -- 현장 온도
    humi       REAL,                           -- 현장 습도
    tx_hash    TEXT,                           -- 검증 SHA-256 해시
    FOREIGN KEY (lot_id) REFERENCES harvest_lots(lot_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (pkg_id) REFERENCES sorted_lots(pkg_id) ON DELETE CASCADE ON UPDATE CASCADE
);

-- ----------------------------------------------------------------------------
-- 5. 차량 / FDT 운행·보관 세션 집계 (transport_runs)
--    sensor_telemetry 실시간 데이터를 세션별로 가공/집계
-- ----------------------------------------------------------------------------
CREATE TABLE transport_runs (
    run_id        TEXT PRIMARY KEY,            -- 운행/보관 세션 ID
    device_id     TEXT NOT NULL,               -- FDT 센서 단말기 ID
    run_type      TEXT NOT NULL DEFAULT 'FIELD_DRIVE', -- FARM_STORAGE / APC_STORAGE / FIELD_DRIVE
    started_at    TEXT,                        -- 세션 시작 일시
    ended_at      TEXT,                        -- 세션 종료 일시
    packet_cnt    INTEGER NOT NULL DEFAULT 0,  -- 수신 패킷 수
    valid_gps_cnt INTEGER NOT NULL DEFAULT 0,  -- 유효 GPS 수
    min_temp      REAL,                        -- 최저 온도
    max_temp      REAL,                        -- 최고 온도
    avg_temp      REAL,                        -- 평균 온도
    max_g_force   REAL,                        -- 최대 충격 가속도 (G)
    max_speed     REAL,                        -- 최고 속도 (km/h)
    shock_cnt     INTEGER NOT NULL DEFAULT 0,  -- 충격 발생 횟수
    FOREIGN KEY (device_id) REFERENCES vehicles(device_id) ON UPDATE CASCADE
);

-- ----------------------------------------------------------------------------
-- 6. 실시간 센서 측정 이력 (sensor_telemetry)
--    FDT 사과 모형 센서의 개별 시계열 측정 데이터
-- ----------------------------------------------------------------------------
CREATE TABLE sensor_telemetry (
    telemetry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id       TEXT NOT NULL,                -- 소속 운행/보관 세션 ID
    device_id    TEXT NOT NULL,                -- 센서 단말기 ID
    measured_at  TEXT NOT NULL,                -- 측정 일시
    temperature  REAL,                         -- 온도 (°C)
    humidity     REAL,                         -- 습도 (%)
    lux          REAL,                         -- 조도 (lx)
    g_force      REAL,                         -- 충격 가속도 (G)
    speed        REAL,                         -- 속도 (km/h)
    lat          REAL,                         -- 위도
    lng          REAL,                         -- 경도
    gps_state    TEXT,                         -- GPS 수신 상태 (FIX / INDOOR)
    event_type   TEXT,                         -- 이벤트 유형 (NORMAL / STORAGE / TRANSIT)
    raw_status   TEXT,                         -- 원본 상태 정보
    FOREIGN KEY (run_id) REFERENCES transport_runs(run_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (device_id) REFERENCES vehicles(device_id) ON UPDATE CASCADE
);

-- ----------------------------------------------------------------------------
-- 7. 농산물 구간별 운송/보관 이력 연결 (shipments)
--    leg_no=0: 농가 저장고 (A02~A03, pkg_id NULL)
--    leg_no=1: APC 저장고 (B04~B05, 등급별 pkg_id)
--    leg_no=2: APC -> 판매처 이송 (C01~C02, 등급별 pkg_id)
-- ----------------------------------------------------------------------------
CREATE TABLE shipments (
    shipment_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    leg_no         INTEGER NOT NULL,           -- 0: 농가저장, 1: APC저장, 2: 판매처 이송
    lot_id         TEXT NOT NULL,
    pkg_id         TEXT,                       -- 농가저장(0)은 NULL, APC저장(1)/이송(2)은 등급별 pkg_id
    device_id      TEXT,                       -- FDT 센서 단말기 ID
    run_id         TEXT,                       -- 매칭된 transport_runs.run_id
    departed_at    TEXT NOT NULL,              -- 구간 시작 시각
    arrived_at     TEXT,                       -- 구간 종료 시각
    status         TEXT NOT NULL DEFAULT 'ARRIVED',
    gps_points_cnt INTEGER NOT NULL DEFAULT 0,
    avg_temp       REAL,
    max_g_force    REAL,
    FOREIGN KEY (lot_id) REFERENCES harvest_lots(lot_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (pkg_id) REFERENCES sorted_lots(pkg_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (device_id) REFERENCES vehicles(device_id) ON UPDATE CASCADE,
    FOREIGN KEY (run_id) REFERENCES transport_runs(run_id) ON UPDATE CASCADE
);

CREATE INDEX idx_harvest_fruit ON harvest_lots(fruit_type);
CREATE INDEX idx_sorted_lot ON sorted_lots(lot_id);
CREATE INDEX idx_events_lot_pkg ON stage_events(lot_id, pkg_id, stage_code);
CREATE INDEX idx_shipments_lot_pkg ON shipments(lot_id, pkg_id, leg_no);
CREATE INDEX idx_telemetry_run ON sensor_telemetry(run_id);
