"""
6_Agri_Traceability - Batch Colored QR Image & Printable Sheet Generator
------------------------------------------------------------------------
Reads the 45 shippable grade packages (15 lots x A/B/C) from `agri_traceability.db`
and generates:
  1. `qr_images/all_45/{pkg_id}.png`                    (45 colored QRs for web & packaging)
  2. `qr_images/representative_15/{idx}_{name}.png`     (15 representative QRs for demo)
  3. `qr_images/representative_15_sheet.html`           (Printable / on-screen scan sheet)

Usage:
  # Local test
  python generate_qrs.py

  # Production / deployed URL (Step 6)
  python generate_qrs.py --base-url https://your-deployed-domain.com
"""

import argparse
import html
import os
import shutil

from PIL import Image, ImageDraw
import qrcode

from catalog import (
    MASTER_LOT_SPECS,
    QR_ICON_BY_FRUIT_GRADE,
    SPEC_BY_LOT_ID,
    VARIETY_EN_TO_KO,
)
from db import get_connection

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
ASSETS_ICON_DIR = os.path.join(PROJECT_DIR, "assets", "qr_icons")
QR_ROOT_DIR = os.path.join(PROJECT_DIR, "qr_images")
ALL_45_DIR = os.path.join(QR_ROOT_DIR, "all_45")
REP_15_DIR = os.path.join(QR_ROOT_DIR, "representative_15")
COLORLESS_15_DIR = os.path.join(QR_ROOT_DIR, "farm_colorless_15")
SHEET_HTML_PATH = os.path.join(QR_ROOT_DIR, "representative_15_sheet.html")

COLORLESS_ICON_BY_FRUIT = {
    "apple": "apple.png",
    "chamoe": "koreanmelon.png",
    "tangerine": "tangerine.png",
    "hwanggeumhyang": "tangerine.png",
    "pear": "pear.png",
    "peach": "peach.png",
}

FRUIT_TYPE_TO_KEY = {
    "Apple": "apple",
    "Melon": "chamoe",
    "Tangerine": "tangerine",
    "Pear": "pear",
    "Peach": "peach",
}

GRADE_STYLE = {
    "A": {"ko": "상", "en": "Grade A", "bg": "#fef2f2", "border": "#fecaca", "text": "#b91c1c"},
    "B": {"ko": "중", "en": "Grade B", "bg": "#fff7ed", "border": "#fed7aa", "text": "#c2410c"},
    "C": {"ko": "하", "en": "Grade C", "bg": "#f0fdf4", "border": "#bbf7d0", "text": "#15803d"},
}


def build_colored_qr_image(payload: str, icon_filename: str) -> Image.Image:
    """Create a high-contrast scannable QR PNG with centered colored fruit icon."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=3,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#161c19", back_color="white").convert("RGBA")

    icon_path = os.path.join(ASSETS_ICON_DIR, os.path.basename(icon_filename))
    if os.path.exists(icon_path):
        icon = Image.open(icon_path).convert("RGBA")
        qr_w, qr_h = img.size
        icon_size = int(qr_w * 0.24)
        icon = icon.resize((icon_size, icon_size), Image.Resampling.LANCZOS)

        pad = max(6, int(icon_size * 0.1))
        box_size = icon_size + pad * 2
        bg = Image.new("RGBA", (box_size, box_size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(bg)
        draw.rounded_rectangle(
            [(0, 0), (box_size - 1, box_size - 1)],
            radius=max(8, int(box_size * 0.16)),
            fill=(255, 255, 255, 255),
        )
        bg.paste(icon, (pad, pad), icon)
        pos = ((qr_w - box_size) // 2, (qr_h - box_size) // 2)
        img.paste(bg, pos, bg)

    return img.convert("RGB")


def clean_pngs(folder: str) -> None:
    os.makedirs(folder, exist_ok=True)
    for fn in os.listdir(folder):
        if fn.lower().endswith(".png"):
            os.remove(os.path.join(folder, fn))


def render_printable_sheet(rep_cards: list[dict], base_url: str) -> str:
    cards_html = []
    for c in rep_cards:
        gs = GRADE_STYLE[c["grade_code"]]
        cards_html.append(
            f"""
            <div class="card">
              <div class="card-head">
                <span class="idx">#{c['idx']:02d}</span>
                <span class="grade-pill" style="background:{gs['bg']};border-color:{gs['border']};color:{gs['text']};">
                  {gs['ko']} · {gs['en']}
                </span>
              </div>
              <div class="qr-box">
                <img src="representative_15/{html.escape(c['rep_filename'])}" alt="{html.escape(c['pkg_id'])}" />
              </div>
              <div class="title-ko">{html.escape(c['variety_ko'])}</div>
              <div class="meta">{html.escape(c['origin_short_ko'])} · {html.escape(c['variety_en'])}</div>
              <div class="pkg-id">{html.escape(c['pkg_id'])}</div>
              <a class="open-link" href="{html.escape(c['url'])}" target="_blank" rel="noopener">소비자 화면 열기 ↗</a>
            </div>
            """
        )

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>농산물 이력추적 대표 15종 QR 시트</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 24px 20px 40px;
      font-family: "Pretendard", "Malgun Gothic", -apple-system, BlinkMacSystemFont, sans-serif;
      background: #f5f7f5;
      color: #161c19;
    }}
    .wrap {{ max-width: 1060px; margin: 0 auto; }}
    .topbar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      background: #ffffff;
      border: 1px solid #e2e7e4;
      border-radius: 16px;
      padding: 16px 20px;
      margin-bottom: 20px;
    }}
    .topbar h1 {{ margin: 0; font-size: 18px; font-weight: 800; letter-spacing: -0.02em; }}
    .topbar p {{ margin: 4px 0 0; font-size: 12.5px; color: #5c6862; }}
    .url-chip {{
      display: inline-block;
      margin-top: 6px;
      padding: 3px 9px;
      border-radius: 7px;
      background: #f2f5f3;
      border: 1px solid #dfe5e1;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11.5px;
      color: #2f3b35;
    }}
    .btn-print {{
      padding: 10px 16px;
      border: none;
      border-radius: 10px;
      background: #156947;
      color: #ffffff;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
    }}
    .btn-print:hover {{ background: #0f5438; }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 16px;
    }}
    .card {{
      background: #ffffff;
      border: 1px solid #e2e7e4;
      border-radius: 16px;
      padding: 14px;
      text-align: center;
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    .card-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 8px;
    }}
    .idx {{
      font-size: 12px;
      font-weight: 800;
      color: #64706a;
      font-variant-numeric: tabular-nums;
    }}
    .grade-pill {{
      font-size: 11px;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 999px;
      border: 1px solid;
    }}
    .qr-box {{
      width: 184px;
      height: 184px;
      margin: 4px auto 10px;
      padding: 6px;
      border-radius: 12px;
      border: 1px solid #edf0ee;
      background: #ffffff;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .qr-box img {{ width: 100%; height: 100%; object-fit: contain; display: block; }}
    .title-ko {{ font-size: 14.5px; font-weight: 800; color: #161c19; }}
    .meta {{ font-size: 11.5px; color: #5c6862; margin-top: 2px; }}
    .pkg-id {{
      margin-top: 8px;
      padding: 4px 8px;
      border-radius: 7px;
      background: #f6f8f6;
      border: 1px solid #e6eae7;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11px;
      font-weight: 700;
      color: #36413b;
      word-break: break-all;
    }}
    .open-link {{
      display: inline-block;
      margin-top: 8px;
      font-size: 11.5px;
      font-weight: 600;
      color: #156947;
      text-decoration: none;
    }}
    .open-link:hover {{ text-decoration: underline; }}

    @media (max-width: 780px) {{
      .grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    }}
    @media (max-width: 520px) {{
      .grid {{ grid-template-columns: 1fr; }}
    }}
    @media print {{
      body {{ background: #ffffff; padding: 0; }}
      .topbar {{ border: none; padding: 0 0 12px; margin-bottom: 12px; border-bottom: 1px solid #d5dcd8; border-radius: 0; }}
      .btn-print, .open-link {{ display: none !important; }}
      .grid {{ grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }}
      .card {{ padding: 10px; border-radius: 10px; }}
      .qr-box {{ width: 148px; height: 148px; margin: 2px auto 6px; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="topbar">
      <div>
        <h1>농산물 이력추적 시연용 대표 15종 QR 시트</h1>
        <p>5개 품목 × 3개 품종·산지 (과일별 상·중·하 등급 균형 배분) · 스마트폰 카메라로 스캔하면 소비자 이력 화면이 바로 열립니다.</p>
        <span class="url-chip">Base URL: {html.escape(base_url)}</span>
      </div>
      <button class="btn-print" onclick="window.print()">인쇄 / PDF 저장</button>
    </div>
    <div class="grid">
      {''.join(cards_html)}
    </div>
  </div>
</body>
</html>
"""


def generate_all_qrs(base_url: str) -> None:
    base_url = base_url.rstrip("/")
    clean_pngs(ALL_45_DIR)
    clean_pngs(REP_15_DIR)
    clean_pngs(COLORLESS_15_DIR)

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT lot_id, farmer_code, fruit_type, variety, origin_zip
                FROM harvest_lots
                ORDER BY farmer_code ASC
                """
            )
            lot_rows = cur.fetchall()
            cur.execute(
                """
                SELECT
                    s.pkg_id, s.lot_id, s.grade_code, s.grade_label_ko, s.grade_qty,
                    h.farmer_code, h.fruit_type, h.variety, h.origin_zip
                FROM sorted_lots s
                JOIN harvest_lots h ON h.lot_id = s.lot_id
                WHERE s.is_shippable = 1
                ORDER BY h.farmer_code ASC, s.grade_code ASC
                """
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    rep_cards = []
    idx_by_lot = {sp["fm"]: i for i, sp in enumerate(MASTER_LOT_SPECS, start=1)}

    # Generate 15 pre-sorting colorless QRs (17-digit base lot_id)
    colorless_cnt = 0
    for lr in lot_rows:
        lot_id = lr["lot_id"]
        sp = SPEC_BY_LOT_ID.get(lot_id, {})
        if not sp:
            continue
        fruit_key = sp.get("fruit_key", "apple")
        c_icon = COLORLESS_ICON_BY_FRUIT.get(fruit_key, "apple.png")
        idx = idx_by_lot.get(lr["farmer_code"], colorless_cnt + 1)
        variety_ko = sp.get("variety_ko") or VARIETY_EN_TO_KO.get(lr["variety"], lr["variety"])
        safe_ko = variety_ko.replace(" ", "")
        c_img = build_colored_qr_image(lot_id, c_icon)
        c_img.save(os.path.join(COLORLESS_15_DIR, f"{idx:02d}_{safe_ko}_무색_{lot_id}.png"), format="PNG")
        colorless_cnt += 1

    for r in rows:
        lot_id = r["lot_id"]
        pkg_id = r["pkg_id"]
        grade_code = r["grade_code"]
        sp = SPEC_BY_LOT_ID.get(lot_id, {})

        fruit_key = sp.get(
            "fruit_key",
            "hwanggeumhyang"
            if "hwanggeumhyang" in (r["variety"] or "").lower()
            else FRUIT_TYPE_TO_KEY.get(r["fruit_type"], "apple"),
        )
        icon_file = QR_ICON_BY_FRUIT_GRADE.get(fruit_key, {}).get(grade_code, "apple4.png")
        qr_url = f"{base_url}/consumer?id={pkg_id}"

        img = build_colored_qr_image(qr_url, icon_file)
        out_all_path = os.path.join(ALL_45_DIR, f"{pkg_id}.png")
        img.save(out_all_path, format="PNG")

        if sp and sp.get("rep_grade") == grade_code:
            idx = idx_by_lot.get(r["farmer_code"], len(rep_cards) + 1)
            variety_ko = sp.get("variety_ko") or VARIETY_EN_TO_KO.get(r["variety"], r["variety"])
            safe_ko = variety_ko.replace(" ", "")
            grade_ko = GRADE_STYLE[grade_code]["ko"]
            rep_filename = f"{idx:02d}_{safe_ko}_{grade_ko}_{pkg_id}.png"
            shutil.copyfile(out_all_path, os.path.join(REP_15_DIR, rep_filename))
            rep_cards.append(
                {
                    "idx": idx,
                    "pkg_id": pkg_id,
                    "grade_code": grade_code,
                    "variety_ko": variety_ko,
                    "variety_en": sp.get("variety_en", r["variety"]),
                    "origin_short_ko": sp.get("origin_short_ko", r["origin_zip"]),
                    "rep_filename": rep_filename,
                    "url": qr_url,
                }
            )

    rep_cards.sort(key=lambda c: c["idx"])
    sheet_html = render_printable_sheet(rep_cards, base_url)
    with open(SHEET_HTML_PATH, "w", encoding="utf-8") as f:
        f.write(sheet_html)

    print(f"[OK] Base URL : {base_url}")
    print(f"[OK] Farm QRs : {colorless_cnt} files -> {COLORLESS_15_DIR}")
    print(f"[OK] All QRs  : {len(rows)} files -> {ALL_45_DIR}")
    print(f"[OK] Rep QRs  : {len(rep_cards)} files -> {REP_15_DIR}")
    print(f"[OK] QR Sheet : {SHEET_HTML_PATH}")


def main():
    parser = argparse.ArgumentParser(description="Generate 45 colored QR PNGs + 15 representative QRs + printable sheet.")
    parser.add_argument(
        "--base-url",
        default="http://localhost:8081",
        help="Base URL embedded into each QR (default: http://localhost:8081)",
    )
    args = parser.parse_args()
    generate_all_qrs(args.base_url)


if __name__ == "__main__":
    main()
