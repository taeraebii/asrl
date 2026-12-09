-- ============================================================================
-- 6_Agri_Traceability - MariaDB Schema (100% Compatible with lab225_v2 7-Table ERD)
-- Database: agri_traceability (default, overridable via DB_NAME env var)
-- Trace ID Rule: FarmerID(3) + AreaCode(5) + CropCode(3) + HarvestDate(6) - Grade(1)
-- ============================================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS sensor_telemetry;
DROP TABLE IF EXISTS shipments;
DROP TABLE IF EXISTS transport_runs;
DROP TABLE IF EXISTS stage_events;
DROP TABLE IF EXISTS sorted_lots;
DROP TABLE IF EXISTS harvest_lots;
DROP TABLE IF EXISTS vehicles;

SET FOREIGN_KEY_CHECKS = 1;

-- ----------------------------------------------------------------------------
-- 1. 운송 차량 / FDT 센서 단말기 정보 (vehicles)
-- ----------------------------------------------------------------------------
CREATE TABLE vehicles (
    device_id   VARCHAR(50)  NOT NULL COMMENT '센서 단말기 ID (carrier-c6-01 ~ 04)',
    truck_id    VARCHAR(30)  NOT NULL COMMENT '차량/FDT 식별 코드 (truck01 ~ 04)',
    truck_name  VARCHAR(100) NOT NULL COMMENT '표시명',
    mqtt_topic  VARCHAR(120) NOT NULL COMMENT '구독 MQTT 토픽',
    is_active   TINYINT(1)   NOT NULL DEFAULT 1 COMMENT '활성 여부',
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (device_id),
    UNIQUE KEY uq_vehicles_truck_id (truck_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 2. 농가 수확 정보 (harvest_lots) - 농가 GUI 입력 완료 시 등록
--    무색 QR 원물 기준 진행 단계: A01(수확) ~ B01(APC 입고)
-- ----------------------------------------------------------------------------
CREATE TABLE harvest_lots (
    lot_id           VARCHAR(50)  NOT NULL COMMENT '17자리: 농가ID(3)+지역(5)+품목(3)+수확날짜(6)',
    origin_zip       VARCHAR(20)  NOT NULL COMMENT '산지 우편번호 (5자리)',
    farmer_code      VARCHAR(10)  NULL     COMMENT '농가 코드 (3자리: 001~999)',
    crop_code        VARCHAR(10)  NULL     COMMENT 'aT KAMIS 3자리 작물 코드 (411, 222, 415, 412, 413)',
    fruit_type       VARCHAR(50)  NOT NULL COMMENT '품목 (Apples, Korean Melon, Tangerines, Pears, Peaches)',
    variety          VARCHAR(80)  NOT NULL COMMENT '품종 (Hongro Apple, Obok-kkul Korean Melon 등)',
    farmer_phone     VARCHAR(30)  NULL     COMMENT '농가 지역번호 연락처 (예: 063-351-1001)',
    cultivation      VARCHAR(50)  NULL     COMMENT '재배 방식 (Organic / Conventional)',
    harvest_no       INT          NOT NULL DEFAULT 1 COMMENT '수확 회차',
    total_qty        INT          NOT NULL DEFAULT 0 COMMENT '총 수확 수량',
    harvest_date     DATE         NULL     COMMENT '수확일 (A01, YYYY-MM-DD)',
    storage_date     DATE         NULL     COMMENT '저장고 입고일 (A02, YYYY-MM-DD)',
    storage_out_date DATE         NULL     COMMENT '저장고 출고일 (A03, YYYY-MM-DD)',
    deliver_date     DATE         NULL     COMMENT '농가 출하일 (A04, YYYY-MM-DD)',
    ag_practice      VARCHAR(100) NULL     COMMENT '농법 정보 (레거시 호환, NULL)',
    current_stage    VARCHAR(10)  NOT NULL DEFAULT 'A01' COMMENT '원물 현재 공정 단계 (A01~B01)',
    protocol_ver     VARCHAR(10)  NOT NULL DEFAULT 'v4'  COMMENT '프로토콜 버전',
    is_test          TINYINT(1)   NOT NULL DEFAULT 0     COMMENT '테스트 여부',
    created_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '농가 GUI 등록 일시 (A01)',
    PRIMARY KEY (lot_id),
    KEY idx_harvest_fruit (fruit_type),
    KEY idx_harvest_farmer (farmer_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 3. APC 선별 정보 (sorted_lots) - B02 단계에서 무색 QR -> 유색 QR 3개 분기
--    current_stage: B02 고정 (선별 테이블)
-- ----------------------------------------------------------------------------
CREATE TABLE sorted_lots (
    pkg_id         VARCHAR(60) NOT NULL COMMENT '선별 로트 ID ({lot_id}-A / -B / -C / -DEF)',
    lot_id         VARCHAR(50) NOT NULL COMMENT '부모 수확 로트 ID',
    grade_code     VARCHAR(15) NOT NULL COMMENT '등급 코드: A / B / C / DEFECT',
    grade_label_ko VARCHAR(20) NOT NULL COMMENT '한글 등급명: 상 / 중 / 하 / 결점과',
    grade_qty      INT         NOT NULL DEFAULT 0 COMMENT '등급별 수량',
    is_shippable   TINYINT(1)  NOT NULL DEFAULT 1 COMMENT '출하 가능 여부 (1: 정품, 0: 결점과)',
    current_stage  VARCHAR(15) NOT NULL DEFAULT 'B02' COMMENT '선별 공정 단계 (B02)',
    sorted_at      DATETIME    NOT NULL COMMENT 'B02 선별 일시',
    PRIMARY KEY (pkg_id),
    UNIQUE KEY uq_sorted_lot_grade (lot_id, grade_code),
    KEY idx_sorted_lot (lot_id),
    CONSTRAINT fk_sorted_lots_lot FOREIGN KEY (lot_id)
        REFERENCES harvest_lots (lot_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 4. 단계별 공정이력 (stage_events)
--    A01~B02: pkg_id IS NULL (원물 공통)
--    B03~D01: 등급별 pkg_id (-A, -B, -C) 각각 기록
-- ----------------------------------------------------------------------------
CREATE TABLE stage_events (
    event_id   BIGINT       NOT NULL AUTO_INCREMENT,
    lot_id     VARCHAR(50)  NOT NULL,
    pkg_id     VARCHAR(60)  NULL     COMMENT 'A01~B02는 NULL, B03~D01은 {lot_id}-A/B/C',
    stage_code VARCHAR(10)  NOT NULL COMMENT 'A01~A04, B01~B06, C01~C02, D01',
    event_at   DATETIME     NOT NULL COMMENT '공정 발생 일시',
    lat        DOUBLE       NULL     COMMENT '위도',
    lng        DOUBLE       NULL     COMMENT '경도',
    temp       DOUBLE       NULL     COMMENT '현장 온도',
    humi       DOUBLE       NULL     COMMENT '현장 습도',
    tx_hash    VARCHAR(64)  NULL     COMMENT '검증 SHA-256 해시',
    PRIMARY KEY (event_id),
    KEY idx_events_lot_pkg (lot_id, pkg_id, stage_code),
    CONSTRAINT fk_stage_events_lot FOREIGN KEY (lot_id)
        REFERENCES harvest_lots (lot_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_stage_events_pkg FOREIGN KEY (pkg_id)
        REFERENCES sorted_lots (pkg_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 5. 차량 / FDT 운행·보관 세션 집계 (transport_runs)
--    sensor_telemetry 실시간 데이터를 세션별로 가공/집계
-- ----------------------------------------------------------------------------
CREATE TABLE transport_runs (
    run_id        VARCHAR(80) NOT NULL COMMENT '운행/보관 세션 ID',
    device_id     VARCHAR(50) NOT NULL COMMENT 'FDT 센서 단말기 ID',
    run_type      VARCHAR(30) NOT NULL DEFAULT 'FIELD_DRIVE' COMMENT 'FARM_STORAGE / FARM_TO_APC / APC_STORAGE / FIELD_DRIVE',
    started_at    DATETIME    NULL     COMMENT '세션 시작 일시',
    ended_at      DATETIME    NULL     COMMENT '세션 종료 일시',
    packet_cnt    INT         NOT NULL DEFAULT 0 COMMENT '수신 패킷 수',
    valid_gps_cnt INT         NOT NULL DEFAULT 0 COMMENT '유효 GPS 수',
    min_temp      DOUBLE      NULL     COMMENT '최저 온도',
    max_temp      DOUBLE      NULL     COMMENT '최고 온도',
    avg_temp      DOUBLE      NULL     COMMENT '평균 온도',
    max_g_force   DOUBLE      NULL     COMMENT '최대 충격 가속도 (G)',
    max_speed     DOUBLE      NULL     COMMENT '최고 속도 (km/h)',
    shock_cnt     INT         NOT NULL DEFAULT 0 COMMENT '충격 발생 횟수',
    PRIMARY KEY (run_id),
    KEY idx_runs_device (device_id),
    CONSTRAINT fk_transport_runs_device FOREIGN KEY (device_id)
        REFERENCES vehicles (device_id) ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 6. 실시간 센서 측정 이력 (sensor_telemetry)
--    FDT 사과 모형 센서의 개별 시계열 측정 데이터
-- ----------------------------------------------------------------------------
CREATE TABLE sensor_telemetry (
    telemetry_id BIGINT      NOT NULL AUTO_INCREMENT,
    run_id       VARCHAR(80) NOT NULL COMMENT '소속 운행/보관 세션 ID',
    device_id    VARCHAR(50) NOT NULL COMMENT '센서 단말기 ID',
    measured_at  DATETIME    NOT NULL COMMENT '측정 일시',
    temperature  DOUBLE      NULL     COMMENT '온도 (°C)',
    humidity     DOUBLE      NULL     COMMENT '습도 (%)',
    lux          DOUBLE      NULL     COMMENT '조도 (lx)',
    g_force      DOUBLE      NULL     COMMENT '충격 가속도 (G)',
    speed        DOUBLE      NULL     COMMENT '속도 (km/h)',
    lat          DOUBLE      NULL     COMMENT '위도',
    lng          DOUBLE      NULL     COMMENT '경도',
    gps_state    VARCHAR(20) NULL     COMMENT 'GPS 수신 상태 (FIX / INDOOR)',
    event_type   VARCHAR(20) NULL     COMMENT '이벤트 유형 (NORMAL / STORAGE / TRANSIT)',
    raw_status   VARCHAR(50) NULL     COMMENT '원본 상태 정보',
    PRIMARY KEY (telemetry_id),
    KEY idx_telemetry_run (run_id),
    KEY idx_telemetry_device (device_id),
    CONSTRAINT fk_telemetry_run FOREIGN KEY (run_id)
        REFERENCES transport_runs (run_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_telemetry_device FOREIGN KEY (device_id)
        REFERENCES vehicles (device_id) ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 7. 농산물 구간별 운송/보관 이력 연결 (shipments)
--    leg_no=0: 농가 저장고 (A02~A03, pkg_id NULL)
--    leg_no=1: 농가 -> APC 운송 (A04~B01, pkg_id NULL)
--    leg_no=2: APC 저장고 (B04~B05, 등급별 pkg_id)
--    leg_no=3: APC -> 판매처 이송 (C01~C02, 등급별 pkg_id)
-- ----------------------------------------------------------------------------
CREATE TABLE shipments (
    shipment_id    BIGINT      NOT NULL AUTO_INCREMENT,
    leg_no         INT         NOT NULL COMMENT '0: 농가저장, 1: 농가->APC, 2: APC저장, 3: 판매처 이송',
    lot_id         VARCHAR(50) NOT NULL,
    pkg_id         VARCHAR(60) NULL     COMMENT '농가저장(0)/농가->APC(1)은 NULL, APC저장(2)/이송(3)은 등급별 pkg_id',
    device_id      VARCHAR(50) NULL     COMMENT 'FDT 센서 단말기 ID',
    run_id         VARCHAR(80) NULL     COMMENT '매칭된 transport_runs.run_id',
    departed_at    DATETIME    NOT NULL COMMENT '구간 시작 시각',
    arrived_at     DATETIME    NULL     COMMENT '구간 종료 시각',
    status         VARCHAR(20) NOT NULL DEFAULT 'ARRIVED',
    gps_points_cnt INT         NOT NULL DEFAULT 0,
    avg_temp       DOUBLE      NULL,
    max_g_force    DOUBLE      NULL,
    PRIMARY KEY (shipment_id),
    KEY idx_shipments_lot_pkg (lot_id, pkg_id, leg_no),
    CONSTRAINT fk_shipments_lot FOREIGN KEY (lot_id)
        REFERENCES harvest_lots (lot_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_shipments_pkg FOREIGN KEY (pkg_id)
        REFERENCES sorted_lots (pkg_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_shipments_device FOREIGN KEY (device_id)
        REFERENCES vehicles (device_id) ON UPDATE CASCADE,
    CONSTRAINT fk_shipments_run FOREIGN KEY (run_id)
        REFERENCES transport_runs (run_id) ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
