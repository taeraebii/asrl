"""
6_Agri_Traceability - 7-Table ERD Mock Database Seeder (MariaDB)
----------------------------------------------------------------
Populates MariaDB database (`DB_NAME`, default `agri_traceability`) strictly
following the 7-table `lab225_v2` ERD:
  1. vehicles         (4 FDT apple-pod sensor devices)
  2. harvest_lots     (15 lots, current_stage='B01', seasonal harvest dates, storage_out_date)
  3. sorted_lots      (45 grade packages: 15 lots x A/B/C, current_stage='B02')
  4. stage_events     (A01~B02 pkg_id=NULL, B03~D01 per pkg_id)
  5. transport_runs   (FDT sessions: farm storage, leg1 road, APC storage, leg2 road)
  6. sensor_telemetry (Real road GPS coordinates + time-series temp/humi/g-force)
  7. shipments        (Links harvest_lots/sorted_lots to transport_runs)

Run:
    python seed_mock_db.py
"""

from datetime import datetime, timedelta
import hashlib
import json
import os
import urllib.request

from catalog import MASTER_LOT_SPECS, build_lot_id
from db import DB_HOST, DB_NAME, get_connection

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(BASE_DIR, "schema_mariadb.sql")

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
    "014": "053-812",  # 경북 경산 (053)
    "015": "063-625",  # 전북 남원
}

# Realistic per-lot harvest & sorting quantities (boxes: A, B, C, DEFECT)
# Range: 38 ~ 76 boxes per harvest batch (matching 1-ton farm truck & fruit delicacy)
LOT_QTY_DISTRIBUTION = {
    "001": (22, 18, 10, 4),  # 54 boxes (홍로 사과)
    "002": (28, 22, 14, 4),  # 68 boxes (부사 사과)
    "003": (18, 16, 9, 3),   # 46 boxes (감홍 사과)
    "004": (26, 20, 12, 4),  # 62 boxes (오복꿀 참외)
    "005": (19, 17, 9, 3),   # 48 boxes (금싸라기은천 참외)
    "006": (20, 18, 11, 3),  # 52 boxes (알찬꿀 참외)
    "007": (32, 24, 15, 5),  # 76 boxes (궁천조생 감귤)
    "008": (25, 22, 13, 4),  # 64 boxes (흥진조생 감귤)
    "009": (18, 15, 8, 3),   # 44 boxes (황금향)
    "010": (24, 19, 11, 4),  # 58 boxes (신고 배)
    "011": (29, 24, 14, 5),  # 72 boxes (원황 배)
    "012": (20, 17, 10, 3),  # 50 boxes (신화 배)
    "013": (15, 13, 7, 3),   # 38 boxes (미백도 복숭아)
    "014": (18, 15, 9, 3),   # 45 boxes (천중도백도 복숭아)
    "015": (17, 14, 8, 3),   # 42 boxes (유명 복숭아)
}

# Storage skip patterns per lot: (skip_farm_storage, skip_apc_storage)
# Default (not listed): uses both farm & APC cold storage
STORAGE_SKIP_MAP = {
    "005": (True, False),   # 금싸라기은천 참외: 농가 저장소 스킵
    "006": (False, True),   # 알찬꿀 참외: APC 저장소 스킵
    "008": (True, False),   # 흥진조생 감귤: 농가 저장소 스킵
    "011": (False, True),   # 원황 배: APC 저장소 스킵
    "013": (True, True),    # 미백도 복숭아: 농가·APC 저장소 모두 스킵 (당일 직송)
    "014": (True, False),   # 천중도백도 복숭아: 농가 저장소 스킵
    "015": (True, True),    # 유명 복숭아: 농가·APC 저장소 모두 스킵 (당일 직송)
}

_ROUTE_CACHE: dict[tuple, list[tuple[float, float]]] = {}


def make_hash(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def fmt_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M")


def fmt_dt_sec(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def build_curved_coords(pt_a: tuple[float, float], pt_b: tuple[float, float], n_pts: int = 20, bend: float = -0.15) -> list[tuple[float, float]]:
    mid_lat = (pt_a[0] + pt_b[0]) / 2.0
    mid_lng = (pt_a[1] + pt_b[1]) / 2.0
    d_lat = pt_b[0] - pt_a[0]
    d_lng = pt_b[1] - pt_a[1]
    ctrl_lat = mid_lat - d_lng * bend
    ctrl_lng = mid_lng + d_lat * bend
    pts = []
    for i in range(n_pts):
        u = i / (n_pts - 1)
        lat = (1 - u) ** 2 * pt_a[0] + 2 * (1 - u) * u * ctrl_lat + u ** 2 * pt_b[0]
        lng = (1 - u) ** 2 * pt_a[1] + 2 * (1 - u) * u * ctrl_lng + u ** 2 * pt_b[1]
        pts.append((round(lat, 6), round(lng, 6)))
    return pts


def downsample_coords(coords: list[tuple[float, float]], target_n: int) -> list[tuple[float, float]]:
    if len(coords) <= target_n:
        return [(round(lat, 6), round(lng, 6)) for lat, lng in coords]
    out = []
    last_idx = len(coords) - 1
    for i in range(target_n):
        idx = int(round(i * last_idx / (target_n - 1)))
        lat, lng = coords[idx]
        out.append((round(lat, 6), round(lng, 6)))
    return out


def fetch_road_track_once(pt_a: tuple[float, float], pt_b: tuple[float, float], target_n: int = 24) -> list[tuple[float, float]]:
    """Fetch realistic Korean road coordinates ONCE during seeding and store them in sensor_telemetry."""
    cache_key = (pt_a, pt_b, target_n)
    if cache_key in _ROUTE_CACHE:
        return _ROUTE_CACHE[cache_key]

    crosses_sea = (pt_a[0] < 34.0) != (pt_b[0] < 34.0)
    if crosses_sea:
        pts = build_curved_coords(pt_a, pt_b, n_pts=target_n, bend=-0.15)
        _ROUTE_CACHE[cache_key] = pts
        return pts

    url = (
        f"https://router.project-osrm.org/route/v1/driving/"
        f"{pt_a[1]},{pt_a[0]};{pt_b[1]},{pt_b[0]}?overview=full&geometries=geojson"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AgriTraceabilitySeeder/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        raw = data["routes"][0]["geometry"]["coordinates"]
        latlngs = [(c[1], c[0]) for c in raw]
        pts = downsample_coords(latlngs, target_n)
    except Exception:
        pts = build_curved_coords(pt_a, pt_b, n_pts=target_n, bend=0.12)

    _ROUTE_CACHE[cache_key] = pts
    return pts


def build_series_values(avg_v: float, min_v: float, max_v: float, n: int) -> list[float]:
    """Generate n realistic values whose min, max, and mean match target stats."""
    lo_delta = avg_v - min_v
    hi_delta = max_v - avg_v
    base_wave = [-0.4, -1.0, -0.25, 0.25, 0.0, 0.45, 1.0, 0.0]
    vals = []
    for i in range(n):
        w = base_wave[i % len(base_wave)]
        if w < 0:
            v = avg_v + lo_delta * w
        else:
            v = avg_v + hi_delta * w
        vals.append(round(v, 2))
    # Guarantee exact min & max appear and mean is close to avg_v
    if n >= 3:
        vals[1] = round(min_v, 2)
        vals[n - 2] = round(max_v, 2)
    diff = round(avg_v * n - sum(vals), 2)
    vals[-1] = round(max(min_v, min(max_v, vals[-1] + diff)), 2)
    return vals


def insert_fdt_session(
    cur,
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
    track_coords: list[tuple[float, float]],
):
    n_pts = len(track_coords)
    temps = build_series_values(*temp_tuple, n=n_pts)
    humis = build_series_values(*humi_tuple, n=n_pts)
    is_transit = run_type in ("FIELD_DRIVE", "FARM_TO_APC")

    total_sec = max(60.0, (end_dt - start_dt).total_seconds())
    step_sec = total_sec / max(1, n_pts - 1)

    g_pattern = [1.01, 1.04, 1.12, 1.06, 1.22, 1.08, 1.15, 1.02]
    spd_pattern = [0.0, 46.5, 68.0, 79.4, 76.2, 65.5, 38.0, 0.0]
    g_forces = [g_pattern[i % len(g_pattern)] if is_transit else 1.00 for i in range(n_pts)]
    speeds = [0.0 if (not is_transit or i == 0 or i == n_pts - 1) else spd_pattern[i % len(spd_pattern)] for i in range(n_pts)]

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
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0)
        """,
        (
            run_id, device_id, run_type, fmt_dt_sec(start_dt), fmt_dt_sec(end_dt),
            n_pts, valid_gps, min_t, max_t, avg_t, max_g, max_spd,
        ),
    )

    telemetry_rows = []
    for i, (lat, lng) in enumerate(track_coords):
        m_dt = start_dt + timedelta(seconds=step_sec * i)
        telemetry_rows.append(
            (
                run_id,
                device_id,
                fmt_dt_sec(m_dt),
                temps[i],
                humis[i],
                45.0 if is_transit else 12.0,
                g_forces[i],
                speeds[i],
                lat,
                lng,
                "FIX" if is_transit else "INDOOR",
                "TRANSIT" if is_transit else "STORAGE",
                "OK",
            )
        )
    cur.executemany(
        """
        INSERT INTO sensor_telemetry (
            run_id, device_id, measured_at, temperature, humidity,
            lux, g_force, speed, lat, lng, gps_state, event_type, raw_status
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        telemetry_rows,
    )

    cur.execute(
        """
        INSERT INTO shipments (
            leg_no, lot_id, pkg_id, device_id, run_id,
            departed_at, arrived_at, status, gps_points_cnt, avg_temp, max_g_force
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, 'ARRIVED', %s, %s, %s)
        """,
        (
            leg_no, lot_id, pkg_id, device_id, run_id,
            fmt_dt_sec(start_dt), fmt_dt_sec(end_dt), valid_gps, avg_t, max_g,
        ),
    )


def _execute_sql_script(cur, sql_text: str) -> None:
    """Execute a multi-statement MariaDB SQL file statement-by-statement."""
    lines = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        lines.append(line)
    cleaned = "\n".join(lines)
    for stmt in cleaned.split(";"):
        stmt = stmt.strip()
        if stmt:
            cur.execute(stmt)


def seed_database():
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    conn = get_connection(use_database=True)
    try:
        with conn.cursor() as cur:
            _execute_sql_script(cur, schema_sql)

            # 1. vehicles (4 FDT sensor devices)
            for dev_id, truck_id, truck_name, topic, active in VEHICLES:
                cur.execute(
                    """
                    INSERT INTO vehicles (device_id, truck_id, truck_name, mqtt_topic, is_active, created_at)
                    VALUES (%s, %s, %s, %s, %s, '2026-01-10 09:00:00')
                    """,
                    (dev_id, truck_id, truck_name, topic, active),
                )

            print("[INFO] Fetching real road GPS tracks for 15 lots (saved directly into sensor_telemetry)...")

            # 2~7. 15 seasonal lots x 3 grades
            for idx, sp in enumerate(MASTER_LOT_SPECS, start=1):
                lot_id = build_lot_id(sp)
                base_day = datetime.strptime(sp["harvest_date"], "%Y-%m-%d")

                skip_farm, skip_apc = STORAGE_SKIP_MAP.get(sp["fm"], (False, False))

                # Farm timeline (A01 ~ A04)
                a01_dt = base_day.replace(hour=8, minute=30)
                if skip_farm:
                    a02_dt = None
                    a03_dt = None
                    a04_dt = a01_dt + timedelta(minutes=90)
                else:
                    a02_dt = base_day.replace(hour=11, minute=0)
                    a03_dt = a02_dt + timedelta(hours=sp["farm_hours"])
                    a04_dt = a03_dt + timedelta(minutes=35)

                # APC common stages (B01 ~ B02)
                b01_dt = a04_dt + timedelta(minutes=55)
                b02_dt = b01_dt + timedelta(minutes=70)

                # Real road tracks fetched once & stored in DB
                leg1_track = fetch_road_track_once(sp["farm_coords"], sp["apc_coords"], target_n=14)
                leg2_track = fetch_road_track_once(sp["apc_coords"], sp["retail_coords"], target_n=28)

                # 2. harvest_lots (raw colorless QR stage up to B01 APC receiving)
                qty_a, qty_b, qty_c, qty_def = LOT_QTY_DISTRIBUTION.get(sp["fm"], (24, 20, 12, 4))
                total_lot_qty = qty_a + qty_b + qty_c + qty_def
                grade_meta = [("A", "상", qty_a), ("B", "중", qty_b), ("C", "하", qty_c)]

                phone_prefix = AREA_PHONE_PREFIX.get(sp["fm"], "063-210")
                farmer_phone = f"{phone_prefix}-{1000 + idx:04d}"
                cur.execute(
                    """
                    INSERT INTO harvest_lots (
                        lot_id, origin_zip, farmer_code, crop_code, fruit_type, variety,
                        farmer_phone, cultivation, harvest_no, total_qty,
                        harvest_date, storage_date, storage_out_date, deliver_date, ag_practice,
                        current_stage, protocol_ver, is_test, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 1, %s, %s, %s, %s, %s, NULL, 'B01', 'v4', 0, %s)
                    """,
                    (
                        lot_id, sp["zip"], sp["fm"], sp["crop"], sp["fruit_type"], sp["variety_en"],
                        farmer_phone, sp["cultivation"], total_lot_qty,
                        sp["harvest_date"],
                        a02_dt.strftime("%Y-%m-%d") if a02_dt else None,
                        a03_dt.strftime("%Y-%m-%d") if a03_dt else None,
                        a04_dt.strftime("%Y-%m-%d"),
                        fmt_dt_sec(a01_dt),
                    ),
                )

                # 4a. stage_events for A01 ~ B02 (pkg_id = NULL, shared raw lot)
                common_events = [
                    ("A01", a01_dt, sp["farm_coords"][0], sp["farm_coords"][1], None, None),
                ]
                if not skip_farm:
                    common_events.extend([
                        ("A02", a02_dt, sp["farm_coords"][0], sp["farm_coords"][1], sp["farm_temp"][0], sp["farm_humi"][0]),
                        ("A03", a03_dt, sp["farm_coords"][0], sp["farm_coords"][1], sp["farm_temp"][0], sp["farm_humi"][0]),
                    ])
                common_events.extend([
                    ("A04", a04_dt, sp["farm_coords"][0], sp["farm_coords"][1], None, None),
                    ("B01", b01_dt, sp["apc_coords"][0], sp["apc_coords"][1], None, None),
                    ("B02", b02_dt, sp["apc_coords"][0], sp["apc_coords"][1], None, None),
                ])
                for code, dt_val, lat, lng, temp, humi in common_events:
                    cur.execute(
                        """
                        INSERT INTO stage_events (lot_id, pkg_id, stage_code, event_at, lat, lng, temp, humi, tx_hash)
                        VALUES (%s, NULL, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (lot_id, code, fmt_dt_sec(dt_val), lat, lng, temp, humi, make_hash(f"{lot_id}:LOT:{code}:{dt_val}")),
                    )

                # 5~7a. Farm Cold Storage Session (leg_no=0, pkg_id=NULL) — skipped when skip_farm=True
                if not skip_farm:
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
                        track_coords=[sp["farm_coords"]] * 8,
                    )

                # 5~7b. Leg 1 Road Transport: Farm -> APC (leg_no=1, pkg_id=NULL, real road GPS in sensor_telemetry)
                insert_fdt_session(
                    cur=cur,
                    run_id=f"RUN-{lot_id}-LEG1",
                    device_id=sp["device_id"],
                    run_type="FARM_TO_APC",
                    leg_no=1,
                    lot_id=lot_id,
                    pkg_id=None,
                    start_dt=a04_dt,
                    end_dt=b01_dt,
                    temp_tuple=sp["trans_temp"],
                    humi_tuple=sp["trans_humi"],
                    track_coords=leg1_track,
                )

                # 3a. sorted_lots defect row (is_shippable = 0, excluded from consumer QR)
                cur.execute(
                    """
                    INSERT INTO sorted_lots (
                        pkg_id, lot_id, grade_code, grade_label_ko, grade_qty,
                        is_shippable, current_stage, sorted_at
                    ) VALUES (%s, %s, 'DEFECT', '결점과', %s, 0, 'B02', %s)
                    """,
                    (f"{lot_id}-DEF", lot_id, qty_def, fmt_dt_sec(b02_dt)),
                )

                # 3b. sorted_lots (B02 split -> 3 colored QR packages) & Post-sorting events/sessions
                for g_idx, (g_code, g_label, g_qty) in enumerate(grade_meta):
                    pkg_id = f"{lot_id}-{g_code}"
                    cur.execute(
                        """
                        INSERT INTO sorted_lots (
                            pkg_id, lot_id, grade_code, grade_label_ko, grade_qty,
                            is_shippable, current_stage, sorted_at
                        ) VALUES (%s, %s, %s, %s, %s, 1, 'B02', %s)
                        """,
                        (pkg_id, lot_id, g_code, g_label, g_qty, fmt_dt_sec(b02_dt)),
                    )

                    offset_min = g_idx * 10
                    b03_dt = b02_dt + timedelta(minutes=55 + offset_min)
                    if skip_apc:
                        b04_dt = None
                        b05_dt = None
                        b06_dt = b03_dt + timedelta(minutes=35)
                    else:
                        b04_dt = b03_dt + timedelta(minutes=15)
                        b05_dt = b04_dt + timedelta(hours=sp["apc_hours"])
                        b06_dt = b05_dt + timedelta(minutes=40)
                    c01_dt = b06_dt + timedelta(minutes=20)
                    c02_dt = c01_dt + timedelta(hours=sp["trans_hours"])
                    d01_dt = c02_dt + timedelta(minutes=25)

                    pkg_events = [
                        ("B03", b03_dt, sp["apc_coords"][0], sp["apc_coords"][1], None, None),
                    ]
                    if not skip_apc:
                        pkg_events.extend([
                            ("B04", b04_dt, sp["apc_coords"][0], sp["apc_coords"][1], sp["apc_temp"][0], sp["apc_humi"][0]),
                            ("B05", b05_dt, sp["apc_coords"][0], sp["apc_coords"][1], sp["apc_temp"][0], sp["apc_humi"][0]),
                        ])
                    pkg_events.extend([
                        ("B06", b06_dt, sp["apc_coords"][0], sp["apc_coords"][1], None, None),
                        ("C01", c01_dt, sp["apc_coords"][0], sp["apc_coords"][1], sp["trans_temp"][0], sp["trans_humi"][0]),
                        ("C02", c02_dt, sp["retail_coords"][0], sp["retail_coords"][1], sp["trans_temp"][0], sp["trans_humi"][0]),
                        ("D01", d01_dt, sp["retail_coords"][0], sp["retail_coords"][1], None, None),
                    ])
                    for code, dt_val, lat, lng, temp, humi in pkg_events:
                        cur.execute(
                            """
                            INSERT INTO stage_events (lot_id, pkg_id, stage_code, event_at, lat, lng, temp, humi, tx_hash)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                            (lot_id, pkg_id, code, fmt_dt_sec(dt_val), lat, lng, temp, humi, make_hash(f"{pkg_id}:{code}:{dt_val}")),
                        )

                    # APC Internal Cold Storage Session (leg_no=2, per pkg_id) — skipped when skip_apc=True
                    if not skip_apc:
                        insert_fdt_session(
                            cur=cur,
                            run_id=f"RUN-{pkg_id}-APC",
                            device_id=sp["device_id"],
                            run_type="APC_STORAGE",
                            leg_no=2,
                            lot_id=lot_id,
                            pkg_id=pkg_id,
                            start_dt=b04_dt,
                            end_dt=b05_dt,
                            temp_tuple=sp["apc_temp"],
                            humi_tuple=sp["apc_humi"],
                            track_coords=[sp["apc_coords"]] * 8,
                        )

                    # Leg 2 Road Transport: APC -> Retail (leg_no=3, per pkg_id, real road GPS in sensor_telemetry)
                    insert_fdt_session(
                        cur=cur,
                        run_id=f"RUN-{pkg_id}-TRANS",
                        device_id=sp["device_id"],
                        run_type="FIELD_DRIVE",
                        leg_no=3,
                        lot_id=lot_id,
                        pkg_id=pkg_id,
                        start_dt=c01_dt,
                        end_dt=c02_dt,
                        temp_tuple=sp["trans_temp"],
                        humi_tuple=sp["trans_humi"],
                        track_coords=leg2_track,
                    )

            conn.commit()

            counts = {}
            for tbl in [
                "vehicles",
                "harvest_lots",
                "sorted_lots",
                "stage_events",
                "transport_runs",
                "sensor_telemetry",
                "shipments",
            ]:
                cur.execute(f"SELECT COUNT(*) AS cnt FROM {tbl}")
                counts[tbl] = cur.fetchone()["cnt"]
    finally:
        conn.close()

    print(f"[OK] 7-Table ERD MariaDB seeded with real road GPS tracks: {DB_HOST}/{DB_NAME}")
    for k, v in counts.items():
        print(f"     - {k:18s}: {v}")


if __name__ == "__main__":
    seed_database()
