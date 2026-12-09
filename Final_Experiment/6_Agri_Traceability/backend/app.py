"""
6_Agri_Traceability - FastAPI Backend Server (7-Table lab225_v2 ERD SQL JOIN)
-----------------------------------------------------------------------------
Serves:
  - GET /                    : Unified Dashboard (frontend/dashboard.html)
  - GET /consumer            : QR-Scan Consumer Dashboard (frontend/consumer.html, no PIN)
  - GET /api/health          : Health & 7-table row counts
  - GET /api/lots            : 15 harvest lots list
  - GET /api/qr-items        : 45 sorted QR items (?representative_only=true -> 15 featured QR)
  - GET /api/trace/{item_id} : Full traceability payload via 7-table SQL JOIN
  - Static mounts            : /assets, /qr_images

Run locally:
    uvicorn app:app --host 0.0.0.0 --port 8081 --reload
"""

import base64
from datetime import datetime
import hashlib
import io
import os
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel
import pymysql
import qrcode

from catalog import (
    BOX_PHOTO_BY_FRUIT,
    CULTIVATION_KO,
    MASTER_LOT_SPECS,
    QR_ICON_BY_FRUIT_GRADE,
    SPEC_BY_LOT_ID,
    VARIETY_EN_TO_KO,
)
from db import DB_HOST, DB_NAME, get_connection, normalize_row, normalize_rows

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
FRONTEND_DIR = os.path.join(PROJECT_DIR, "frontend")
ASSETS_DIR = os.path.join(PROJECT_DIR, "assets")
QR_IMAGES_DIR = os.path.join(PROJECT_DIR, "qr_images")

app = FastAPI(
    title="Agri Traceability Platform API",
    version="2.1.0",
    description="Cold-Chain Agricultural Produce Traceability API (7-Table lab225_v2 ERD MariaDB)",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if os.path.isdir(ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")
if os.path.isdir(QR_IMAGES_DIR):
    app.mount("/qr_images", StaticFiles(directory=QR_IMAGES_DIR), name="qr_images")


def get_db() -> pymysql.connections.Connection:
    try:
        return get_connection()
    except pymysql.MySQLError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"MariaDB connection failed ({DB_HOST}/{DB_NAME}): {exc}",
        ) from exc


def _parse_item_id(item_id: str, grade: Optional[str]) -> tuple[str, Optional[str]]:
    clean = item_id.strip()
    if "-" in clean:
        parts = clean.rsplit("-", 1)
        if parts[1].upper() in ("A", "B", "C"):
            return parts[0], (grade.upper() if grade else parts[1].upper())
    return clean, (grade.upper() if grade else None)


def _format_duration(start_str: str, end_str: str) -> tuple[str, str]:
    try:
        dt1 = datetime.strptime(start_str[:19], "%Y-%m-%d %H:%M:%S")
        dt2 = datetime.strptime(end_str[:19], "%Y-%m-%d %H:%M:%S")
        mins = max(1, int(round((dt2 - dt1).total_seconds() / 60)))
        days, rem = divmod(mins, 1440)
        hours, m = divmod(rem, 60)
        if days > 0:
            ko = f"{days}일 {hours}시간" if m == 0 else f"{days}일 {hours}시간 {m}분"
            en = f"{days}d {hours}h" if m == 0 else f"{days}d {hours}h {m}m"
            return ko, en
        if hours > 0:
            ko = f"{hours}시간" if m == 0 else f"{hours}시간 {m}분"
            en = f"{hours}h" if m == 0 else f"{hours}h {m}m"
            return ko, en
        return f"{m}분", f"{m}m"
    except Exception:
        return "-", "-"


def _query_segment_stats(conn: pymysql.connections.Connection, lot_id: str, pkg_id: Optional[str], leg_no: int) -> dict:
    """JOIN shipments + transport_runs + sensor_telemetry to compute real temp/humi/duration stats."""
    with conn.cursor() as cur:
        if pkg_id is None:
            cur.execute(
                """
                SELECT
                    s.run_id, s.device_id, s.departed_at, s.arrived_at, s.status,
                    r.run_type, r.min_temp, r.max_temp, r.avg_temp, r.max_g_force, r.packet_cnt,
                    ROUND(AVG(t.temperature), 1) AS tel_avg_temp,
                    ROUND(MIN(t.temperature), 1) AS tel_min_temp,
                    ROUND(MAX(t.temperature), 1) AS tel_max_temp,
                    ROUND(AVG(t.humidity), 0)    AS tel_avg_humi,
                    ROUND(MIN(t.humidity), 0)    AS tel_min_humi,
                    ROUND(MAX(t.humidity), 0)    AS tel_max_humi
                FROM shipments s
                JOIN transport_runs r ON s.run_id = r.run_id
                JOIN sensor_telemetry t ON t.run_id = r.run_id
                WHERE s.lot_id = %s AND s.pkg_id IS NULL AND s.leg_no = %s
                GROUP BY
                    s.shipment_id, s.run_id, s.device_id, s.departed_at, s.arrived_at, s.status,
                    r.run_type, r.min_temp, r.max_temp, r.avg_temp, r.max_g_force, r.packet_cnt
                """,
                (lot_id, leg_no),
            )
        else:
            cur.execute(
                """
                SELECT
                    s.run_id, s.device_id, s.departed_at, s.arrived_at, s.status,
                    r.run_type, r.min_temp, r.max_temp, r.avg_temp, r.max_g_force, r.packet_cnt,
                    ROUND(AVG(t.temperature), 1) AS tel_avg_temp,
                    ROUND(MIN(t.temperature), 1) AS tel_min_temp,
                    ROUND(MAX(t.temperature), 1) AS tel_max_temp,
                    ROUND(AVG(t.humidity), 0)    AS tel_avg_humi,
                    ROUND(MIN(t.humidity), 0)    AS tel_min_humi,
                    ROUND(MAX(t.humidity), 0)    AS tel_max_humi
                FROM shipments s
                JOIN transport_runs r ON s.run_id = r.run_id
                JOIN sensor_telemetry t ON t.run_id = r.run_id
                WHERE s.lot_id = %s AND s.pkg_id = %s AND s.leg_no = %s
                GROUP BY
                    s.shipment_id, s.run_id, s.device_id, s.departed_at, s.arrived_at, s.status,
                    r.run_type, r.min_temp, r.max_temp, r.avg_temp, r.max_g_force, r.packet_cnt
                """,
                (lot_id, pkg_id, leg_no),
            )
        row = normalize_row(cur.fetchone())

    if not row:
        return {}
    d = row
    dur_ko, dur_en = _format_duration(d["departed_at"], d["arrived_at"])
    return {
        "run_id": d["run_id"],
        "device_id": d["device_id"],
        "run_type": d["run_type"],
        "status": d["status"],
        "avg_temp": d["tel_avg_temp"],
        "min_temp": d["tel_min_temp"],
        "max_temp": d["tel_max_temp"],
        "avg_humi": int(d["tel_avg_humi"]) if d["tel_avg_humi"] is not None else None,
        "min_humi": int(d["tel_min_humi"]) if d["tel_min_humi"] is not None else None,
        "max_humi": int(d["tel_max_humi"]) if d["tel_max_humi"] is not None else None,
        "max_g_force": d["max_g_force"],
        "packet_cnt": d["packet_cnt"],
        "duration_ko": dur_ko,
        "duration_en": dur_en,
    }


@app.get("/api/health")
def health_check():
    conn = get_db()
    try:
        tables = [
            "vehicles",
            "harvest_lots",
            "sorted_lots",
            "stage_events",
            "transport_runs",
            "sensor_telemetry",
            "shipments",
        ]
        counts = {}
        with conn.cursor() as cur:
            for t in tables:
                cur.execute(f"SELECT COUNT(*) AS cnt FROM {t}")
                counts[t] = cur.fetchone()["cnt"]
        return {"status": "ok", "engine": "mariadb", "db": DB_NAME, "host": DB_HOST, "tables": counts}
    finally:
        conn.close()


@app.get("/api/lots")
def list_lots(
    fruit_type: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
):
    conn = get_db()
    try:
        sql = "SELECT * FROM harvest_lots WHERE 1=1"
        params = []
        if fruit_type:
            sql += " AND fruit_type = %s"
            params.append(fruit_type)
        sql += " ORDER BY farmer_code ASC"

        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = normalize_rows(cur.fetchall())
            cur.execute("SELECT DISTINCT lot_id FROM sorted_lots WHERE is_shippable = 1")
            sorted_lot_ids = {r["lot_id"] for r in cur.fetchall()}
        items = []
        for r in rows:
            sp = SPEC_BY_LOT_ID.get(r["lot_id"], {})
            zmeta = ZIP_META.get(r["origin_zip"], {})
            fruit_key = sp.get(
                "fruit_key",
                "hwanggeumhyang" if "hwanggeumhyang" in (r["variety"] or "").lower() else FRUIT_TYPE_TO_KEY.get(r["fruit_type"], "apple"),
            )
            rep_grade = sp.get("rep_grade", "A")
            is_sorted = r["lot_id"] in sorted_lot_ids
            enriched = {
                **r,
                "fruit_key": fruit_key,
                "variety_ko": sp.get("variety_ko") or VARIETY_EN_TO_KO.get(r["variety"], r["variety"]),
                "variety_en": sp.get("variety_en", r["variety"]),
                "origin_ko": sp.get("origin_ko", zmeta.get("origin_ko", r["origin_zip"])),
                "origin_short_ko": sp.get("origin_short_ko", zmeta.get("origin_short_ko", r["origin_zip"])),
                "origin_en": sp.get("origin_en", zmeta.get("origin_en", r["origin_zip"])),
                "cultivation_ko": CULTIVATION_KO.get(r["cultivation"], r["cultivation"]),
                "cultivation_en": r["cultivation"],
                "opt_range": sp.get("opt_range", "0~4°C"),
                "box_photo": BOX_PHOTO_BY_FRUIT.get(fruit_key, ""),
                "default_grade": rep_grade,
                "is_sorted": is_sorted,
                "rep_pkg_id": f"{r['lot_id']}-{rep_grade}" if is_sorted else r["lot_id"],
                "rep_qr_icon": QR_ICON_BY_FRUIT_GRADE.get(fruit_key, {}).get(rep_grade, ""),
                "final_stage": "D01" if sp else ("B02" if is_sorted else r["current_stage"]),
            }
            if q:
                needle = q.strip().lower()
                haystack = " ".join([
                    enriched["lot_id"],
                    enriched["variety_ko"],
                    enriched["variety_en"],
                    enriched["origin_ko"],
                    enriched["origin_en"],
                ]).lower()
                if needle not in haystack:
                    continue
            items.append(enriched)
        return {"count": len(items), "items": items}
    finally:
        conn.close()


@app.get("/api/qr-items")
def list_qr_items(
    representative_only: bool = Query(default=False),
    fruit_type: Optional[str] = Query(default=None),
):
    conn = get_db()
    try:
        sql = """
            SELECT
                s.pkg_id, s.lot_id, s.grade_code, s.grade_label_ko, s.grade_qty,
                s.is_shippable, s.current_stage AS sorted_stage, s.sorted_at,
                h.farmer_code, h.origin_zip, h.crop_code, h.fruit_type, h.variety,
                h.cultivation, h.harvest_date
            FROM sorted_lots s
            JOIN harvest_lots h ON s.lot_id = h.lot_id
            WHERE s.is_shippable = 1
        """
        params = []
        if fruit_type:
            sql += " AND h.fruit_type = %s"
            params.append(fruit_type)
        sql += " ORDER BY h.farmer_code ASC, s.grade_code ASC"

        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = normalize_rows(cur.fetchall())
        items = []
        for r in rows:
            sp = SPEC_BY_LOT_ID.get(r["lot_id"], {})
            fruit_key = sp.get("fruit_key", "apple")
            is_rep = r["grade_code"] == sp.get("rep_grade", "A")
            if representative_only and not is_rep:
                continue
            items.append({
                **r,
                "fruit_key": fruit_key,
                "is_representative": 1 if is_rep else 0,
                "variety_ko": sp.get("variety_ko") or VARIETY_EN_TO_KO.get(r["variety"], r["variety"]),
                "variety_en": sp.get("variety_en", r["variety"]),
                "origin_ko": sp.get("origin_ko", r["origin_zip"]),
                "origin_short_ko": sp.get("origin_short_ko", r["origin_zip"]),
                "origin_en": sp.get("origin_en", r["origin_zip"]),
                "cultivation_ko": CULTIVATION_KO.get(r["cultivation"], r["cultivation"]),
                "cultivation_en": r["cultivation"],
                "qr_icon": QR_ICON_BY_FRUIT_GRADE.get(fruit_key, {}).get(r["grade_code"], ""),
                "box_photo": BOX_PHOTO_BY_FRUIT.get(fruit_key, ""),
                "final_stage": "D01",
            })
        return {"count": len(items), "items": items}
    finally:
        conn.close()


@app.get("/api/trace/{item_id}")
def get_trace_detail(
    item_id: str,
    grade: Optional[str] = Query(default=None, description="Grade code: A, B, or C"),
):
    lot_id, req_grade = _parse_item_id(item_id, grade)
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM harvest_lots WHERE lot_id = %s", (lot_id,))
            lot = normalize_row(cur.fetchone())
            if not lot:
                raise HTTPException(status_code=404, detail=f"Lot not found: {lot_id}")

            sp = SPEC_BY_LOT_ID.get(lot_id, {})
            zmeta = ZIP_META.get(lot["origin_zip"], {})
            fruit_key = sp.get(
                "fruit_key",
                "hwanggeumhyang"
                if "hwanggeumhyang" in (lot["variety"] or "").lower()
                else FRUIT_TYPE_TO_KEY.get(lot["fruit_type"], "apple"),
            )

            cur.execute(
                "SELECT * FROM sorted_lots WHERE lot_id = %s AND is_shippable = 1 ORDER BY grade_code ASC",
                (lot_id,),
            )
            grades_rows = normalize_rows(cur.fetchall())
            if not grades_rows:
                raise HTTPException(status_code=404, detail=f"Sorted grades not found for lot: {lot_id}")

            selected_grade = req_grade or sp.get("rep_grade", "A")
            grade_map = {g["grade_code"]: g for g in grades_rows}
            if selected_grade not in grade_map:
                raise HTTPException(status_code=400, detail=f"Invalid grade: {selected_grade}")
            pkg = grade_map[selected_grade]
            pkg_id = pkg["pkg_id"]

            # Combine shared pre-sorting events (A01~B02, pkg_id IS NULL) + grade-specific events (B03~D01, pkg_id = pkg_id)
            cur.execute(
                """
                SELECT stage_code, pkg_id, event_at, lat, lng, temp, humi, tx_hash
                FROM stage_events
                WHERE lot_id = %s AND (pkg_id IS NULL OR pkg_id = %s)
                ORDER BY event_at ASC
                """,
                (lot_id, pkg_id),
            )
            events_rows = normalize_rows(cur.fetchall())

        stage_events = {}
        origin_ko_val = sp.get("origin_ko") or zmeta.get("origin_ko") or lot["origin_zip"]
        origin_short_ko_val = sp.get("origin_short_ko") or zmeta.get("origin_short_ko") or lot["origin_zip"]
        origin_en_val = sp.get("origin_en") or zmeta.get("origin_en") or lot["origin_zip"]
        apc_ko_val = sp.get("apc_ko") or zmeta.get("apc_ko") or "APC"
        apc_en_val = sp.get("apc_en") or zmeta.get("apc_en") or "APC"

        for d in events_rows:
            if d.get("event_at"):
                d["event_at"] = d["event_at"][:16]
            code = d["stage_code"]
            if code == "A01":
                d["loc_ko"] = origin_ko_val
                d["loc_en"] = origin_en_val
            elif code == "B01":
                d["loc_ko"] = apc_ko_val
                d["loc_en"] = apc_en_val
            elif code == "B04":
                d["loc_ko"] = f"{apc_ko_val} 저온저장고"
                d["loc_en"] = f"{apc_en_val} Cold Storage"
            elif code == "D01":
                d["loc_ko"] = sp.get("retail_ko", "판매처")
                d["loc_en"] = sp.get("retail_en", "Retailer")
            stage_events[code] = d

        # Real 3-table SQL JOIN (shipments + transport_runs + sensor_telemetry)
        # leg_no: 0=FARM_STORAGE, 1=FARM_TO_APC(road), 2=APC_STORAGE, 3=FIELD_DRIVE(road)
        farm_st = _query_segment_stats(conn, lot_id, None, leg_no=0)
        leg1_st = _query_segment_stats(conn, lot_id, None, leg_no=1)
        apc_st = _query_segment_stats(conn, lot_id, pkg_id, leg_no=2)
        trans_st = _query_segment_stats(conn, lot_id, pkg_id, leg_no=3)

        def _fetch_gps_track(run_id: Optional[str]) -> list[dict]:
            if not run_id:
                return []
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT lat, lng, temperature, humidity, measured_at
                    FROM sensor_telemetry
                    WHERE run_id = %s AND lat IS NOT NULL AND lng IS NOT NULL
                    ORDER BY measured_at ASC
                    """,
                    (run_id,),
                )
                return normalize_rows(cur.fetchall())

        leg1_gps = _fetch_gps_track(leg1_st.get("run_id"))
        leg2_gps = _fetch_gps_track(trans_st.get("run_id"))

        stage_order = ["D01", "C02", "C01", "B06", "B05", "B04", "B03", "B02", "B01", "A04", "A03", "A02", "A01"]
        latest_stage = next((c for c in stage_order if c in stage_events), pkg.get("current_stage") or lot["current_stage"])

        def _mmdd(code: str) -> str:
            ev_at = stage_events.get(code, {}).get("event_at") or ""
            return ev_at[5:10].replace("-", ".") if len(ev_at) >= 10 else ""

        def _range_date(d1: str, d2: str) -> str:
            if d1 and d2:
                return d1 if d1 == d2 else f"{d1} ~ {d2}"
            return d1 or d2

        a01_date = _mmdd("A01")
        a04_date = _mmdd("A04")
        b01_date = _mmdd("B01")
        b02_date = _mmdd("B02")
        b06_date = _mmdd("B06")
        c01_date = _mmdd("C01")
        d01_dt = stage_events.get("D01", {}).get("event_at") or ""
        d01_short = d01_dt[5:16].replace("-", ".") if len(d01_dt) >= 16 else ""

        farm_done = "A01" in stage_events
        apc_done = "B01" in stage_events or "B02" in stage_events
        logistics_done = "C01" in stage_events
        retail_done = "D01" in stage_events

        if "A04" in stage_events:
            farm_ko = "수확 · 저온 보관 · 출하" if "A02" in stage_events else "수확 · 당일 출하"
            farm_en = "Harvest · Cold Storage · Shipped" if "A02" in stage_events else "Harvest · Direct Shipment"
        elif farm_done:
            farm_ko = "수확 완료"
            farm_en = "Harvested"
        else:
            farm_ko = "진행 전"
            farm_en = "Not Started"

        if "B06" in stage_events:
            apc_ko = "선별 · 저온 보관 · 출하" if "B04" in stage_events else "선별 · 당일 출하"
            apc_en = "Sorting · Cold Storage · Shipped" if "B04" in stage_events else "Sorting · Direct Shipment"
        elif "B02" in stage_events:
            apc_ko = "APC 선별 완료"
            apc_en = "Sorted at APC"
        elif "B01" in stage_events:
            apc_ko = "APC 입고 완료"
            apc_en = "Received at APC"
        else:
            apc_ko = "진행 전"
            apc_en = "Not Started"

        if "C02" in stage_events:
            log_ko, log_en = "저온 이송 완료", "Cold-Chain Transport Completed"
        elif "C01" in stage_events:
            log_ko, log_en = "판매처로 운송 중", "In Transit to Retailer"
        else:
            log_ko, log_en = "진행 전", "Not Started"

        has_trans_stats = logistics_done and trans_st.get("avg_temp") is not None
        log_meta_ko = f"평균 {trans_st.get('avg_temp')}°C · {trans_st.get('duration_ko')}" if has_trans_stats else None
        log_meta_en = f"Avg {trans_st.get('avg_temp')}°C · {trans_st.get('duration_en')}" if has_trans_stats else None

        return {
            "trace_id": pkg_id,
            "lot_id": lot_id,
            "grade": selected_grade,
            "grade_label_ko": pkg["grade_label_ko"],
            "status_code": latest_stage,
            "fruit_type": lot["fruit_type"],
            "fruit_key": fruit_key,
            "opt_range": sp.get("opt_range", "0~4°C"),
            "box_photo": BOX_PHOTO_BY_FRUIT.get(fruit_key, ""),
            "qr_icon": QR_ICON_BY_FRUIT_GRADE.get(fruit_key, {}).get(selected_grade, ""),
            "harvest_lots": {
                **lot,
                "origin_ko": origin_ko_val,
                "origin_short_ko": origin_short_ko_val,
                "origin_en": origin_en_val,
                "variety_ko": sp.get("variety_ko") or VARIETY_EN_TO_KO.get(lot["variety"], lot["variety"]),
                "variety_en": sp.get("variety_en", lot["variety"]),
                "cultivation_ko": CULTIVATION_KO.get(lot["cultivation"], lot["cultivation"]),
                "cultivation_en": lot["cultivation"],
            },
            "sorted_lots": {
                "pkg_id": pkg_id,
                "available_grades": [g["grade_code"] for g in grades_rows],
                "grades_detail": grades_rows,
                "default_grade": sp.get("rep_grade", "A"),
                "sorted_at": pkg["sorted_at"],
                "current_stage": pkg["current_stage"],
            },
            "stage_events": stage_events,
            "summary": {
                "farm_done": farm_done,
                "apc_done": apc_done,
                "logistics_done": logistics_done,
                "retail_done": retail_done,
                "farm_date": _range_date(a01_date, a04_date),
                "farm_ko": farm_ko,
                "farm_en": farm_en,
                "apc_date": _range_date(b01_date or b02_date, b06_date),
                "apc_ko": apc_ko,
                "apc_en": apc_en,
                "apc_meta_ko": "선별 등급 {G}" if "B02" in stage_events else None,
                "apc_meta_en": "Grade {G}" if "B02" in stage_events else None,
                "logistics_date": c01_date or b06_date if logistics_done else "",
                "logistics_ko": log_ko,
                "logistics_en": log_en,
                "logistics_meta_ko": log_meta_ko,
                "logistics_meta_en": log_meta_en,
                "retail_date": d01_short,
                "retail_ko": "판매처 입고 완료" if retail_done else "진행 전",
                "retail_en": "Received at Retailer" if retail_done else "Not Started",
            },
            "farm_storage": farm_st,
            "apc_storage": apc_st,
            "logistics": trans_st,
            "leg1_gps": leg1_gps,
            "leg2_gps": leg2_gps,
        }
    finally:
        conn.close()


COLORLESS_ICON_BY_FRUIT = {
    "apple": "apple.png",
    "chamoe": "koreanmelon.png",
    "tangerine": "tangerine.png",
    "hwanggeumhyang": "tangerine.png",
    "pear": "pear.png",
    "peach": "peach.png",
}

FRUIT_TYPE_TO_KEY = {
    "Apples": "apple",
    "Apple": "apple",
    "Korean Melon": "chamoe",
    "Melon": "chamoe",
    "Tangerines": "tangerine",
    "Tangerine": "tangerine",
    "Pears": "pear",
    "Pear": "pear",
    "Peaches": "peach",
    "Peach": "peach",
}

FRUIT_TYPE_TO_CROP = {
    "Apples": "411",
    "Korean Melon": "222",
    "Tangerines": "415",
    "Pears": "412",
    "Peaches": "413",
}

ZIP_META = {
    sp["zip"]: {
        "origin_ko": sp["origin_ko"],
        "origin_short_ko": sp["origin_short_ko"],
        "origin_en": sp["origin_en"],
        "apc_ko": sp["apc_ko"],
        "apc_en": sp["apc_en"],
        "farm_coords": sp["farm_coords"],
        "apc_coords": sp["apc_coords"],
    }
    for sp in MASTER_LOT_SPECS
}


def generate_qr_data_uri(payload: str, icon_filename: str) -> str:
    """Generate a real scannable QR PNG with centered fruit icon as a data URI."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=8,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#161c19", back_color="white").convert("RGBA")

    icon_path = os.path.join(ASSETS_DIR, "qr_icons", icon_filename)
    if os.path.exists(icon_path):
        icon = Image.open(icon_path).convert("RGBA")
        qr_w, qr_h = img.size
        icon_size = int(qr_w * 0.24)
        icon = icon.resize((icon_size, icon_size), Image.Resampling.LANCZOS)
        pad = 6
        bg = Image.new("RGBA", (icon_size + pad * 2, icon_size + pad * 2), (255, 255, 255, 255))
        bg.paste(icon, (pad, pad), icon)
        pos = ((qr_w - bg.size[0]) // 2, (qr_h - bg.size[1]) // 2)
        img.paste(bg, pos, bg)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


class FarmHarvestRequest(BaseModel):
    farmer_code: str
    origin_zip: str
    farmer_phone: str
    fruit_type: str
    variety_en: str
    variety_ko: Optional[str] = None
    cultivation: str = "Organic"
    total_qty: int = 300
    harvest_date: str


class ApcSortRequest(BaseModel):
    lot_id: str
    qty_a: int = 24
    qty_b: int = 20
    qty_c: int = 12
    qty_defect: int = 4
    base_url: Optional[str] = None


@app.post("/api/farm/harvest")
def create_farm_harvest(req: FarmHarvestRequest):
    fm = "".join(ch for ch in req.farmer_code if ch.isdigit()).zfill(3)[-3:]
    zip_code = "".join(ch for ch in req.origin_zip if ch.isdigit()).zfill(5)[:5]
    crop_code = FRUIT_TYPE_TO_CROP.get(req.fruit_type, "411")
    yymmdd = req.harvest_date.replace("-", "")[2:8]
    if len(yymmdd) != 6:
        raise HTTPException(status_code=400, detail="수확 날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).")

    lot_id = f"{fm}{zip_code}{crop_code}{yymmdd}"
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    now_sec = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    zmeta = ZIP_META.get(zip_code, {})
    farm_coords = zmeta.get("farm_coords", (35.6470, 127.5210))

    fruit_key = "hwanggeumhyang" if "hwanggeumhyang" in req.variety_en.lower() else FRUIT_TYPE_TO_KEY.get(req.fruit_type, "apple")
    icon_file = COLORLESS_ICON_BY_FRUIT.get(fruit_key, "apple.png")

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO harvest_lots (
                    lot_id, origin_zip, farmer_code, crop_code, fruit_type, variety,
                    farmer_phone, cultivation, harvest_no, total_qty,
                    harvest_date, storage_date, storage_out_date, deliver_date, ag_practice,
                    current_stage, protocol_ver, is_test, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 1, %s, %s, NULL, NULL, NULL, NULL, 'A01', 'v4', 0, %s)
                ON DUPLICATE KEY UPDATE
                    farmer_phone = VALUES(farmer_phone),
                    variety = VALUES(variety),
                    cultivation = VALUES(cultivation),
                    total_qty = VALUES(total_qty)
                """,
                (
                    lot_id, zip_code, fm, crop_code, req.fruit_type, req.variety_en,
                    req.farmer_phone.strip(), req.cultivation, req.total_qty,
                    req.harvest_date, now_sec,
                ),
            )
            tx_hash = hashlib.sha256(f"{lot_id}:A01:{now_str}".encode("utf-8")).hexdigest()
            cur.execute(
                "SELECT event_id FROM stage_events WHERE lot_id = %s AND pkg_id IS NULL AND stage_code = 'A01'",
                (lot_id,),
            )
            existing_a01 = cur.fetchone()
            if not existing_a01:
                cur.execute(
                    """
                    INSERT INTO stage_events (lot_id, pkg_id, stage_code, event_at, lat, lng, temp, humi, tx_hash)
                    VALUES (%s, NULL, 'A01', %s, %s, %s, NULL, NULL, %s)
                    """,
                    (lot_id, now_sec, farm_coords[0], farm_coords[1], tx_hash),
                )
        conn.commit()
    finally:
        conn.close()

    qr_data_uri = generate_qr_data_uri(lot_id, icon_file)
    return {
        "status": "ok",
        "lot_id": lot_id,
        "origin_ko": zmeta.get("origin_ko", zip_code),
        "variety": req.variety_en,
        "harvest_date": req.harvest_date,
        "qr_image": qr_data_uri,
        "icon_file": f"/assets/qr_icons/{icon_file}",
    }


@app.post("/api/apc/sort")
def create_apc_sorting(req: ApcSortRequest):
    lot_id = req.lot_id.strip()
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM harvest_lots WHERE lot_id = %s", (lot_id,))
            lot = normalize_row(cur.fetchone())
            if not lot:
                raise HTTPException(status_code=404, detail=f"등록된 원물 이력번호를 찾을 수 없습니다: {lot_id}")

            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            now_sec = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            zmeta = ZIP_META.get(lot["origin_zip"], {})
            apc_coords = zmeta.get("apc_coords", (35.6540, 127.5150))

            # Update harvest_lots current_stage to B01 (APC receiving completed)
            cur.execute("UPDATE harvest_lots SET current_stage = 'B01' WHERE lot_id = %s", (lot_id,))

            for code in ("B01", "B02"):
                cur.execute(
                    "SELECT event_id FROM stage_events WHERE lot_id = %s AND pkg_id IS NULL AND stage_code = %s",
                    (lot_id, code),
                )
                exists = cur.fetchone()
                if not exists:
                    tx_hash = hashlib.sha256(f"{lot_id}:{code}:{now_str}".encode("utf-8")).hexdigest()
                    cur.execute(
                        """
                        INSERT INTO stage_events (lot_id, pkg_id, stage_code, event_at, lat, lng, temp, humi, tx_hash)
                        VALUES (%s, NULL, %s, %s, %s, %s, NULL, NULL, %s)
                        """,
                        (lot_id, code, now_sec, apc_coords[0], apc_coords[1], tx_hash),
                    )

            sp = SPEC_BY_LOT_ID.get(lot_id, {})
            fruit_key = sp.get(
                "fruit_key",
                "hwanggeumhyang" if "hwanggeumhyang" in lot["variety"].lower() else FRUIT_TYPE_TO_KEY.get(lot["fruit_type"], "apple"),
            )
            base_url = (req.base_url or "").rstrip("/")

            # Save defect grade (is_shippable = 0, no consumer QR issued)
            cur.execute(
                """
                INSERT INTO sorted_lots (
                    pkg_id, lot_id, grade_code, grade_label_ko, grade_qty,
                    is_shippable, current_stage, sorted_at
                ) VALUES (%s, %s, 'DEFECT', '결점과', %s, 0, 'B02', %s)
                ON DUPLICATE KEY UPDATE
                    grade_qty = VALUES(grade_qty),
                    sorted_at = VALUES(sorted_at)
                """,
                (f"{lot_id}-DEF", lot_id, req.qty_defect, now_sec),
            )

            grade_defs = [
                ("A", "상", req.qty_a, "4"),
                ("B", "중", req.qty_b, "3"),
                ("C", "하", req.qty_c, "2"),
            ]
            results = []
            for g_code, g_label, g_qty, suffix in grade_defs:
                pkg_id = f"{lot_id}-{g_code}"
                cur.execute(
                    """
                    INSERT INTO sorted_lots (
                        pkg_id, lot_id, grade_code, grade_label_ko, grade_qty,
                        is_shippable, current_stage, sorted_at
                    ) VALUES (%s, %s, %s, %s, %s, 1, 'B02', %s)
                    ON DUPLICATE KEY UPDATE
                        grade_qty = VALUES(grade_qty),
                        sorted_at = VALUES(sorted_at)
                    """,
                    (pkg_id, lot_id, g_code, g_label, g_qty, now_sec),
                )
                icon_base = COLORLESS_ICON_BY_FRUIT.get(fruit_key, "apple.png").replace(".png", "")
                icon_file = f"{icon_base}{suffix}.png"
                qr_url = f"{base_url}/consumer?id={pkg_id}" if base_url else f"/consumer?id={pkg_id}"
                results.append({
                    "pkg_id": pkg_id,
                    "grade_code": g_code,
                    "grade_label_ko": g_label,
                    "grade_qty": g_qty,
                    "consumer_url": qr_url,
                    "qr_image": generate_qr_data_uri(qr_url, icon_file),
                    "qr_icon": f"/assets/qr_icons/{icon_file}",
                })
        conn.commit()
    finally:
        conn.close()

    return {
        "status": "ok",
        "lot_id": lot_id,
        "variety": lot["variety"],
        "sorted_at": now_str,
        "grades": results,
    }


@app.get("/", response_class=HTMLResponse)
def serve_dashboard():
    dashboard_path = os.path.join(FRONTEND_DIR, "dashboard.html")
    if os.path.exists(dashboard_path):
        return FileResponse(dashboard_path)
    return HTMLResponse(
        "<h2>6_Agri_Traceability Backend Ready (7-Table ERD MariaDB)</h2>"
        "<p>Step 4에서 <code>frontend/dashboard.html</code>이 연결됩니다.</p>"
        "<p>API 확인: <a href='/api/health'>/api/health</a> · <a href='/api/lots'>/api/lots</a> · <a href='/docs'>/docs</a></p>"
    )


@app.get("/consumer", response_class=HTMLResponse)
def serve_consumer():
    consumer_path = os.path.join(FRONTEND_DIR, "consumer.html")
    if os.path.exists(consumer_path):
        return FileResponse(consumer_path)
    return HTMLResponse(
        "<h2>Consumer Dashboard Placeholder</h2>"
        "<p>Step 4에서 <code>frontend/consumer.html</code>이 연결됩니다.</p>"
    )


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8081"))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=True)
