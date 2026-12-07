"""
6_Agri_Traceability - 7-Table ERD Mock Database Seeder (SQLite)
---------------------------------------------------------------
Populates `backend/agri_traceability.db` strictly following the 7-table `lab225_v2` ERD:
  1. vehicles         (4 FDT apple-pod sensor devices)
  2. harvest_lots     (15 lots, current_stage='A04', seasonal harvest dates)
  3. sorted_lots      (45 grade packages: 15 lots x A/B/C, current_stage='B02')
  4. stage_events     (405 rows: A01~B02 pkg_id=NULL [90], B03~D01 per pkg_id [315])
  5. transport_runs   (105 aggregated FDT sessions: farm storage, APC storage, transport)
  6. sensor_telemetry (840 raw time-series sensor rows linked to transport_runs)
  7. shipments        (105 shipment/storage link rows joining lots/pkgs to FDT runs)

Run:
    python seed_mock_db.py
"""

from datetime import datetime, timedelta
import hashlib
import os
import sqlite3

from catalog import MASTER_LOT_SPECS, build_lot_id

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "agri_traceability.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema_sqlite.sql")

VEHICLES = [
    ("carrier-c6-01", "truck01", "FDT 1호 (carrier-c6-01)", "coldchain/truck01/sensor", 1),
    ("carrier-c6-02", "truck02", "FDT 2호 (carrier-c6-02)", "coldchain/truck02/sensor", 1),
    ("carrier-c6-03", "truck03", "FDT 3호 (carrier-c6-03)", "coldchain/truck03/sensor", 1),
    ("carrier-c6-04", "truck04", "FDT 4호 (carrier-c6-04)", "coldchain/truck04/sensor", 1),
]

AREA_PHONE_PREFIX = {
    "001": "063-351",  # 전북 장수
    "002": "063-322",  # 전북 무주
    "003": "054-873",  # 경북 청송
    "004": "054-931",  # 경북 성주
    "005": "054-972",  # 경북 칠곡
    "006": "054-432",  # 경북 김천
    "007": "064-738",  # 제주 서귀포시 중문동
    "008": "064-799",  # 제주 제주시 애월읍
    "009": "064-764",  # 제주 서귀포시 남원읍
    "010": "061-334",  # 전남 나주
    "011": "041-581",  # 충남 천안
    "012": "031-675",  # 경기 안성
    "013": "043-742",  # 충북 영동
    "014": "053-812",  # 경북 경산 (대구·경산 053)
    "015": "063-625",  # 전북 남원
}

GRADE_META = [
    ("A", "상", 120),
    ("B", "중", 110),
    ("C", "하", 70),
]


def make_hash(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def fmt_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M")


def fmt_dt_sec(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def build_series_values(avg_v: float, min_v: float, max_v: float, n: int = 8) -> list[float]:
    """Generate n realistic values whose min, max, and average match the target stats."""
    # Symmetric offsets around avg so mean == avg_v, min == min_v, max == max_v
    lo_delta = avg_v - min_v
    hi_delta = max_v - avg_v
    pattern = [
        avg_v - lo_delta * 0.4,
        min_v,
        avg_v - lo_delta * 0.2,
        avg_v + hi_delta * 0.2,
        avg_v,
        avg_v + hi_delta * 0.4,
        max_v,
        avg_v,
    ]
    # Adjust last point slightly so arithmetic mean hits avg_v accurately
    current_sum = sum(pattern[: n - 1])
    last_val = round(avg_v * n - current_sum, 2)
    last_val = max(min_v, min(max_v, last_val))
    pattern[n - 1] = last_val
    return [round(v, 2) for v in pattern[:n]]


def insert_fdt_session(
    cur: sqlite3.Cursor,
    run_id: str,
    device_id: str,
    run_type: str,
    leg_no: int,
    lot_id: str,
    pkg_id: str | None,
    start_dt: datetime,
    end_dt: datetime,
    temp_tuple: tuple[float, float, float],
    humi_tuple: tuple[float, float, float],
    start_coords: tuple[float, float],
    end_coords: tuple[float, float],
):
    n_pts = 8
    temps = build_series_values(*temp_tuple, n=n_pts)
    humis = build_series_values(*humi_tuple, n=n_pts)
    is_transit = run_type == "FIELD_DRIVE"

    total_sec = max(60.0, (end_dt - start_dt).total_seconds())
    step_sec = total_sec / (n_pts - 1)

    g_forces = [1.01, 1.04, 1.12, 1.06, 1.24, 1.08, 1.15, 1.02] if is_transit else [1.00] * n_pts
    speeds = [0.0, 48.5, 72.0, 81.4, 78.2, 69.5, 42.0, 0.0] if is_transit else [0.0] * n_pts

    min_t = round(min(temps), 2)
    max_t = round(max(temps), 2)
    avg_t = round(sum(temps) / len(temps), 2)
    max_g = round(max(g_forces), 2)
    max_spd = round(max(speeds), 1)
    valid_gps = n_pts if is_transit else 0

    cur.execute(
        """
        INSERT INTO transport_runs (
            run_id, device_id, run_type, started_at, ended_at,
            packet_cnt, valid_gps_cnt, min_temp, max_temp, avg_temp,
            max_g_force, max_speed, shock_cnt
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
        """,
        (
            run_id, device_id, run_type, fmt_dt_sec(start_dt), fmt_dt_sec(end_dt),
            n_pts, valid_gps, min_t, max_t, avg_t, max_g, max_spd,
        ),
    )

    for i in range(n_pts):
        ratio = i / (n_pts - 1)
        m_dt = start_dt + timedelta(seconds=step_sec * i)
        lat = round(start_coords[0] + (end_coords[0] - start_coords[0]) * ratio, 6)
        lng = round(start_coords[1] + (end_coords[1] - start_coords[1]) * ratio, 6)
        cur.execute(
            """
            INSERT INTO sensor_telemetry (
                run_id, device_id, measured_at, temperature, humidity,
                lux, g_force, speed, lat, lng, gps_state, event_type, raw_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                device_id,
                fmt_dt_sec(m_dt),
                temps[i],
                humis[i],
                12.0 if not is_transit else 45.0,
                g_forces[i],
                speeds[i],
                lat,
                lng,
                "FIX" if is_transit else "INDOOR",
                "TRANSIT" if is_transit else "STORAGE",
                "OK",
            ),
        )

    cur.execute(
        """
        INSERT INTO shipments (
            leg_no, lot_id, pkg_id, device_id, run_id,
            departed_at, arrived_at, status, gps_points_cnt, avg_temp, max_g_force
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'ARRIVED', ?, ?, ?)
        """,
        (
            leg_no, lot_id, pkg_id, device_id, run_id,
            fmt_dt_sec(start_dt), fmt_dt_sec(end_dt), valid_gps, avg_t, max_g,
        ),
    )


def seed_database():
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(schema_sql)
    cur = conn.cursor()

    # 1. vehicles (4 FDT sensor devices)
    for dev_id, truck_id, truck_name, topic, active in VEHICLES:
        cur.execute(
            """
            INSERT INTO vehicles (device_id, truck_id, truck_name, mqtt_topic, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, '2026-01-10 09:00:00')
            """,
            (dev_id, truck_id, truck_name, topic, active),
        )

    # 2~7. 15 seasonal lots x 3 grades
    for idx, sp in enumerate(MASTER_LOT_SPECS, start=1):
        lot_id = build_lot_id(sp)
        base_day = datetime.strptime(sp["harvest_date"], "%Y-%m-%d")

        # Farm timeline (A01 ~ A04)
        a01_dt = base_day.replace(hour=8, minute=30)
        a02_dt = base_day.replace(hour=11, minute=0)
        a03_dt = a02_dt + timedelta(hours=sp["farm_hours"])
        a04_dt = a03_dt + timedelta(minutes=35)

        # APC common stages (B01 ~ B02)
        b01_dt = a04_dt + timedelta(minutes=55)
        b02_dt = b01_dt + timedelta(minutes=70)

        # 2. harvest_lots (raw colorless QR stage up to B01 APC receiving)
        phone_prefix = AREA_PHONE_PREFIX.get(sp["fm"], "063-210")
        farmer_phone = f"{phone_prefix}-{1000 + idx:04d}"
        cur.execute(
            """
            INSERT INTO harvest_lots (
                lot_id, origin_zip, farmer_code, crop_code, fruit_type, variety,
                farmer_phone, cultivation, harvest_no, total_qty,
                harvest_date, storage_date, storage_out_date, deliver_date, ag_practice,
                current_stage, protocol_ver, is_test, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 300, ?, ?, ?, ?, NULL, 'B01', 'v4', 0, ?)
            """,
            (
                lot_id, sp["zip"], sp["fm"], sp["crop"], sp["fruit_type"], sp["variety_en"],
                farmer_phone, sp["cultivation"],
                sp["harvest_date"], a02_dt.strftime("%Y-%m-%d"), a03_dt.strftime("%Y-%m-%d"), a04_dt.strftime("%Y-%m-%d"),
                fmt_dt_sec(a01_dt),
            ),
        )

        # 4a. stage_events for A01 ~ B02 (pkg_id = NULL, shared raw lot)
        common_events = [
            ("A01", a01_dt, sp["farm_coords"][0], sp["farm_coords"][1], None, None),
            ("A02", a02_dt, sp["farm_coords"][0], sp["farm_coords"][1], sp["farm_temp"][0], sp["farm_humi"][0]),
            ("A03", a03_dt, sp["farm_coords"][0], sp["farm_coords"][1], sp["farm_temp"][0], sp["farm_humi"][0]),
            ("A04", a04_dt, sp["farm_coords"][0], sp["farm_coords"][1], None, None),
            ("B01", b01_dt, sp["apc_coords"][0], sp["apc_coords"][1], None, None),
            ("B02", b02_dt, sp["apc_coords"][0], sp["apc_coords"][1], None, None),
        ]
        for code, dt_val, lat, lng, temp, humi in common_events:
            cur.execute(
                """
                INSERT INTO stage_events (lot_id, pkg_id, stage_code, event_at, lat, lng, temp, humi, tx_hash)
                VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?)
                """,
                (lot_id, code, fmt_dt(dt_val), lat, lng, temp, humi, make_hash(f"{lot_id}:LOT:{code}:{dt_val}")),
            )

        # 5~7a. Farm Cold Storage FDT Session (leg_no=0, pkg_id=NULL)
        insert_fdt_session(
            cur=cur,
            run_id=f"RUN-{lot_id}-FARM",
            device_id=sp["device_id"],
            run_type="FARM_STORAGE",
            leg_no=0,
            lot_id=lot_id,
            pkg_id=None,
            start_dt=a02_dt,
            end_dt=a03_dt,
            temp_tuple=sp["farm_temp"],
            humi_tuple=sp["farm_humi"],
            start_coords=sp["farm_coords"],
            end_coords=sp["farm_coords"],
        )

        # 3. sorted_lots (B02 split -> 3 colored QR packages: A/B/C, current_stage='B02')
        # 4b & 5~7b. Post-sorting events (B03~D01) & APC Storage / Transport sessions per pkg_id
        for g_idx, (g_code, g_label, g_qty) in enumerate(GRADE_META):
            pkg_id = f"{lot_id}-{g_code}"
            cur.execute(
                """
                INSERT INTO sorted_lots (
                    pkg_id, lot_id, grade_code, grade_label_ko, grade_qty,
                    is_shippable, current_stage, sorted_at
                ) VALUES (?, ?, ?, ?, ?, 1, 'B02', ?)
                """,
                (pkg_id, lot_id, g_code, g_label, g_qty, fmt_dt_sec(b02_dt)),
            )

            # Slight realistic minute offset per grade after sorting
            offset_min = g_idx * 10
            b03_dt = b02_dt + timedelta(minutes=55 + offset_min)
            b04_dt = b03_dt + timedelta(minutes=15)
            b05_dt = b04_dt + timedelta(hours=sp["apc_hours"])
            b06_dt = b05_dt + timedelta(minutes=40)
            c01_dt = b06_dt + timedelta(minutes=20)
            c02_dt = c01_dt + timedelta(hours=sp["trans_hours"])
            d01_dt = c02_dt + timedelta(minutes=25)

            pkg_events = [
                ("B03", b03_dt, sp["apc_coords"][0], sp["apc_coords"][1], None, None),
                ("B04", b04_dt, sp["apc_coords"][0], sp["apc_coords"][1], sp["apc_temp"][0], sp["apc_humi"][0]),
                ("B05", b05_dt, sp["apc_coords"][0], sp["apc_coords"][1], sp["apc_temp"][0], sp["apc_humi"][0]),
                ("B06", b06_dt, sp["apc_coords"][0], sp["apc_coords"][1], None, None),
                ("C01", c01_dt, sp["apc_coords"][0], sp["apc_coords"][1], sp["trans_temp"][0], sp["trans_humi"][0]),
                ("C02", c02_dt, sp["retail_coords"][0], sp["retail_coords"][1], sp["trans_temp"][0], sp["trans_humi"][0]),
                ("D01", d01_dt, sp["retail_coords"][0], sp["retail_coords"][1], None, None),
            ]
            for code, dt_val, lat, lng, temp, humi in pkg_events:
                cur.execute(
                    """
                    INSERT INTO stage_events (lot_id, pkg_id, stage_code, event_at, lat, lng, temp, humi, tx_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (lot_id, pkg_id, code, fmt_dt(dt_val), lat, lng, temp, humi, make_hash(f"{pkg_id}:{code}:{dt_val}")),
                )

            # APC Internal Cold Storage FDT Session (leg_no=1, per pkg_id)
            insert_fdt_session(
                cur=cur,
                run_id=f"RUN-{pkg_id}-APC",
                device_id=sp["device_id"],
                run_type="APC_STORAGE",
                leg_no=1,
                lot_id=lot_id,
                pkg_id=pkg_id,
                start_dt=b04_dt,
                end_dt=b05_dt,
                temp_tuple=sp["apc_temp"],
                humi_tuple=sp["apc_humi"],
                start_coords=sp["apc_coords"],
                end_coords=sp["apc_coords"],
            )

            # APC -> Retail Transport FDT Session (leg_no=2, per pkg_id)
            insert_fdt_session(
                cur=cur,
                run_id=f"RUN-{pkg_id}-TRANS",
                device_id=sp["device_id"],
                run_type="FIELD_DRIVE",
                leg_no=2,
                lot_id=lot_id,
                pkg_id=pkg_id,
                start_dt=c01_dt,
                end_dt=c02_dt,
                temp_tuple=sp["trans_temp"],
                humi_tuple=sp["trans_humi"],
                start_coords=sp["apc_coords"],
                end_coords=sp["retail_coords"],
            )

    conn.commit()

    counts = {
        tbl: cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        for tbl in [
            "vehicles",
            "harvest_lots",
            "sorted_lots",
            "stage_events",
            "transport_runs",
            "sensor_telemetry",
            "shipments",
        ]
    }
    conn.close()

    print(f"[OK] 7-Table ERD SQLite DB seeded: {DB_PATH}")
    for k, v in counts.items():
        print(f"     - {k:18s}: {v}")


if __name__ == "__main__":
    seed_database()
