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

from datetime import datetime
import os
import sqlite3
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from catalog import (
    BOX_PHOTO_BY_FRUIT,
    CULTIVATION_KO,
    QR_ICON_BY_FRUIT_GRADE,
    SPEC_BY_LOT_ID,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
DB_PATH = os.path.join(BASE_DIR, "agri_traceability.db")
FRONTEND_DIR = os.path.join(PROJECT_DIR, "frontend")
ASSETS_DIR = os.path.join(PROJECT_DIR, "assets")
QR_IMAGES_DIR = os.path.join(PROJECT_DIR, "qr_images")

app = FastAPI(
    title="Agri Traceability Platform API",
    version="2.0.0",
    description="Cold-Chain Agricultural Produce Traceability API (7-Table lab225_v2 ERD SQLite)",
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


def get_db() -> sqlite3.Connection:
    if not os.path.exists(DB_PATH):
        raise HTTPException(
            status_code=500,
            detail="Database file not found. Run `python backend/seed_mock_db.py` first.",
        )
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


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


def _query_segment_stats(conn: sqlite3.Connection, lot_id: str, pkg_id: Optional[str], leg_no: int) -> dict:
    """JOIN shipments + transport_runs + sensor_telemetry to compute real temp/humi/duration stats."""
    if pkg_id is None:
        row = conn.execute(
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
            WHERE s.lot_id = ? AND s.pkg_id IS NULL AND s.leg_no = ?
            GROUP BY s.shipment_id
            """,
            (lot_id, leg_no),
        ).fetchone()
    else:
        row = conn.execute(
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
            WHERE s.lot_id = ? AND s.pkg_id = ? AND s.leg_no = ?
            GROUP BY s.shipment_id
            """,
            (lot_id, pkg_id, leg_no),
        ).fetchone()

    if not row:
        return {}
    d = dict(row)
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
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
        return {"status": "ok", "db": "agri_traceability.db", "tables": counts}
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
            sql += " AND fruit_type = ?"
            params.append(fruit_type)
        sql += " ORDER BY farmer_code ASC"

        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
        items = []
        for r in rows:
            sp = SPEC_BY_LOT_ID.get(r["lot_id"], {})
            fruit_key = sp.get("fruit_key", "apple")
            rep_grade = sp.get("rep_grade", "A")
            enriched = {
                **r,
                "fruit_key": fruit_key,
                "variety_ko": sp.get("variety_ko", r["variety"]),
                "variety_en": sp.get("variety_en", r["variety"]),
                "origin_ko": sp.get("origin_ko", r["origin_zip"]),
                "origin_short_ko": sp.get("origin_short_ko", r["origin_zip"]),
                "origin_en": sp.get("origin_en", r["origin_zip"]),
                "cultivation_ko": CULTIVATION_KO.get(r["cultivation"], r["cultivation"]),
                "cultivation_en": r["cultivation"],
                "opt_range": sp.get("opt_range", "0~4°C"),
                "box_photo": BOX_PHOTO_BY_FRUIT.get(fruit_key, ""),
                "default_grade": rep_grade,
                "rep_pkg_id": f"{r['lot_id']}-{rep_grade}",
                "rep_qr_icon": QR_ICON_BY_FRUIT_GRADE.get(fruit_key, {}).get(rep_grade, ""),
                "final_stage": "D01",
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
            sql += " AND h.fruit_type = ?"
            params.append(fruit_type)
        sql += " ORDER BY h.farmer_code ASC, s.grade_code ASC"

        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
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
                "variety_ko": sp.get("variety_ko", r["variety"]),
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
        lot_row = conn.execute("SELECT * FROM harvest_lots WHERE lot_id = ?", (lot_id,)).fetchone()
        if not lot_row:
            raise HTTPException(status_code=404, detail=f"Lot not found: {lot_id}")
        lot = dict(lot_row)
        sp = SPEC_BY_LOT_ID.get(lot_id, {})
        fruit_key = sp.get("fruit_key", "apple")

        grades_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM sorted_lots WHERE lot_id = ? AND is_shippable = 1 ORDER BY grade_code ASC",
                (lot_id,),
            ).fetchall()
        ]
        if not grades_rows:
            raise HTTPException(status_code=404, detail=f"Sorted grades not found for lot: {lot_id}")

        selected_grade = req_grade or sp.get("rep_grade", "A")
        grade_map = {g["grade_code"]: g for g in grades_rows}
        if selected_grade not in grade_map:
            raise HTTPException(status_code=400, detail=f"Invalid grade: {selected_grade}")
        pkg = grade_map[selected_grade]
        pkg_id = pkg["pkg_id"]

        # Combine shared pre-sorting events (A01~B02, pkg_id IS NULL) + grade-specific events (B03~D01, pkg_id = pkg_id)
        events_rows = conn.execute(
            """
            SELECT stage_code, pkg_id, event_at, lat, lng, temp, humi, tx_hash
            FROM stage_events
            WHERE lot_id = ? AND (pkg_id IS NULL OR pkg_id = ?)
            ORDER BY event_at ASC
            """,
            (lot_id, pkg_id),
        ).fetchall()

        stage_events = {}
        for r in events_rows:
            d = dict(r)
            code = d["stage_code"]
            if code == "A01":
                d["loc_ko"] = sp.get("origin_ko", lot["origin_zip"])
                d["loc_en"] = sp.get("origin_en", lot["origin_zip"])
            elif code == "B01":
                d["loc_ko"] = sp.get("apc_ko", "APC")
                d["loc_en"] = sp.get("apc_en", "APC")
            elif code == "B04":
                d["loc_ko"] = f"{sp.get('apc_ko', 'APC')} 저온저장고"
                d["loc_en"] = f"{sp.get('apc_en', 'APC')} Cold Storage"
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
            rows = conn.execute(
                """
                SELECT lat, lng, temperature, humidity, measured_at
                FROM sensor_telemetry
                WHERE run_id = ? AND lat IS NOT NULL AND lng IS NOT NULL
                ORDER BY measured_at ASC
                """,
                (run_id,),
            ).fetchall()
            return [dict(r) for r in rows]

        leg1_gps = _fetch_gps_track(leg1_st.get("run_id"))
        leg2_gps = _fetch_gps_track(trans_st.get("run_id"))

        latest_stage = "D01" if "D01" in stage_events else lot["current_stage"]

        a01_date = (stage_events.get("A01", {}).get("event_at") or "")[5:10].replace("-", ".")
        a04_date = (stage_events.get("A04", {}).get("event_at") or "")[5:10].replace("-", ".")
        b06_date = (stage_events.get("B06", {}).get("event_at") or "")[5:10].replace("-", ".")
        d01_dt = stage_events.get("D01", {}).get("event_at") or ""
        d01_short = d01_dt[5:16].replace("-", ".") if len(d01_dt) >= 16 else b06_date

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
                "origin_ko": sp.get("origin_ko", lot["origin_zip"]),
                "origin_short_ko": sp.get("origin_short_ko", lot["origin_zip"]),
                "origin_en": sp.get("origin_en", lot["origin_zip"]),
                "variety_ko": sp.get("variety_ko", lot["variety"]),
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
                "farm_date": f"{a01_date} ~ {a04_date}",
                "farm_ko": "수확 · 저온 보관 · 출하",
                "farm_en": "Harvest · Cold Storage · Shipped",
                "apc_date": f"{a04_date} ~ {b06_date}",
                "apc_ko": "선별 · 저온 보관 · 출하",
                "apc_en": "Sorting · Cold Storage · Shipped",
                "apc_meta_ko": "선별 등급 {G}",
                "apc_meta_en": "Grade {G}",
                "logistics_date": b06_date,
                "logistics_ko": "저온 이송 완료",
                "logistics_en": "Cold-Chain Transport Completed",
                "logistics_meta_ko": f"평균 {trans_st.get('avg_temp')}°C · {trans_st.get('duration_ko')}",
                "logistics_meta_en": f"Avg {trans_st.get('avg_temp')}°C · {trans_st.get('duration_en')}",
                "retail_date": d01_short,
                "retail_ko": "판매처 입고 완료",
                "retail_en": "Received at Retailer",
            },
            "farm_storage": farm_st,
            "apc_storage": apc_st,
            "logistics": trans_st,
            "leg1_gps": leg1_gps,
            "leg2_gps": leg2_gps,
        }
    finally:
        conn.close()


@app.get("/", response_class=HTMLResponse)
def serve_dashboard():
    dashboard_path = os.path.join(FRONTEND_DIR, "dashboard.html")
    if os.path.exists(dashboard_path):
        return FileResponse(dashboard_path)
    return HTMLResponse(
        "<h2>6_Agri_Traceability Backend Ready (7-Table ERD SQLite)</h2>"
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
