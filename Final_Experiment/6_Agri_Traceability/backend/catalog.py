"""
6_Agri_Traceability - Master Display & Seasonal Reference Catalog
-----------------------------------------------------------------
Keeps the 7-table SQLite ERD 100% identical to `lab225_v2` without adding extra
UI-only columns, while providing localized labels, RDA optimal cold-chain ranges,
farm crate photos, and grade-colored QR center icons.
"""

QR_ICON_BY_FRUIT_GRADE = {
    "apple":          {"A": "/assets/qr_icons/apple4.png",       "B": "/assets/qr_icons/apple3.png",       "C": "/assets/qr_icons/apple2.png"},
    "chamoe":         {"A": "/assets/qr_icons/koreanmelon4.png", "B": "/assets/qr_icons/koreanmelon3.png", "C": "/assets/qr_icons/koreanmelon2.png"},
    "tangerine":      {"A": "/assets/qr_icons/tangerine4.png",   "B": "/assets/qr_icons/tangerine3.png",   "C": "/assets/qr_icons/tangerine2.png"},
    "hwanggeumhyang": {"A": "/assets/qr_icons/tangerine4.png",   "B": "/assets/qr_icons/tangerine3.png",   "C": "/assets/qr_icons/tangerine2.png"},
    "pear":           {"A": "/assets/qr_icons/pear4.png",        "B": "/assets/qr_icons/pear3.png",        "C": "/assets/qr_icons/pear2.png"},
    "peach":          {"A": "/assets/qr_icons/peach4.png",       "B": "/assets/qr_icons/peach3.png",       "C": "/assets/qr_icons/peach2.png"},
}

BOX_PHOTO_BY_FRUIT = {
    "apple":          "/assets/farm_boxes/apple_box.jpg",
    "chamoe":         "/assets/farm_boxes/chamoe_box.jpg",
    "tangerine":      "/assets/farm_boxes/tangerine_box.jpg",
    "hwanggeumhyang": "/assets/farm_boxes/hwanggeumhyang_box.jpg",
    "pear":           "/assets/farm_boxes/pear_box.jpg",
    "peach":          "/assets/farm_boxes/peach_box.jpg",
}

CULTIVATION_KO = {
    "Organic": "유기농",
    "Conventional": "관행재배",
}

# 15 finalized lots (5 fruits x 3 origins & cultivars, RDA seasonal harvest dates & optimal temps)
MASTER_LOT_SPECS = [
    # 1) 사과 (411) — RDA 적정 저장온도 0~2°C, 습도 85~90%
    dict(
        fm="001", zip="55630", crop="411", fruit_type="Apples", fruit_key="apple",
        variety_en="Hongro Apple", variety_ko="홍로 사과", cultivation="Organic",
        harvest_date="2026-09-10", rep_grade="A", device_id="carrier-c6-01",
        origin_ko="전북 장수군 장수읍", origin_short_ko="전북 장수", origin_en="Jangsu, Jeonbuk",
        apc_ko="전북 장수군 산지유통센터(APC)", apc_en="Jangsu-gun APC, Jeonbuk",
        retail_ko="전북 전주시 덕진구 판매처", retail_en="Jeonju Retail Store, Jeonbuk",
        farm_coords=(35.7070, 127.4810), apc_coords=(35.6470, 127.5520), retail_coords=(35.8468, 127.1293),
        opt_range="0~2°C",
        farm_temp=(1.1, 0.6, 1.6), farm_humi=(88, 86, 90), farm_hours=20.5,
        apc_temp=(0.9, 0.5, 1.4),  apc_humi=(89, 87, 91),  apc_hours=22.7,
        trans_temp=(1.4, 0.8, 2.0), trans_humi=(87, 84, 89), trans_hours=2.25,
    ),
    dict(
        fm="002", zip="55518", crop="411", fruit_type="Apples", fruit_key="apple",
        variety_en="Fuji Apple", variety_ko="부사 사과", cultivation="Conventional",
        harvest_date="2026-11-02", rep_grade="B", device_id="carrier-c6-02",
        origin_ko="전북 무주군 무주읍", origin_short_ko="전북 무주", origin_en="Muju, Jeonbuk",
        apc_ko="전북 무주군 산지유통센터(APC)", apc_en="Muju-gun APC, Jeonbuk",
        retail_ko="대전 유성구 판매처", retail_en="Daejeon Retail Store",
        farm_coords=(35.9560, 127.8100), apc_coords=(36.0068, 127.6608), retail_coords=(36.3622, 127.3561),
        opt_range="0~2°C",
        farm_temp=(1.2, 0.7, 1.7), farm_humi=(87, 85, 89), farm_hours=19.3,
        apc_temp=(1.0, 0.6, 1.5),  apc_humi=(88, 86, 90),  apc_hours=42.0,
        trans_temp=(1.5, 0.9, 2.0), trans_humi=(86, 83, 88), trans_hours=1.75,
    ),
    dict(
        fm="003", zip="37426", crop="411", fruit_type="Apples", fruit_key="apple",
        variety_en="Gamhong Apple", variety_ko="감홍 사과", cultivation="Organic",
        harvest_date="2026-10-15", rep_grade="C", device_id="carrier-c6-03",
        origin_ko="경북 청송군 청송읍", origin_short_ko="경북 청송", origin_en="Cheongsong, Gyeongbuk",
        apc_ko="경북 청송군 산지유통센터(APC)", apc_en="Cheongsong-gun APC, Gyeongbuk",
        retail_ko="대구 수성구 판매처", retail_en="Daegu Retail Store",
        farm_coords=(36.3800, 129.1450), apc_coords=(36.4363, 129.0150), retail_coords=(35.8581, 128.6306),
        opt_range="0~2°C",
        farm_temp=(1.0, 0.5, 1.5), farm_humi=(88, 86, 90), farm_hours=21.2,
        apc_temp=(0.8, 0.4, 1.3),  apc_humi=(89, 87, 91),  apc_hours=36.0,
        trans_temp=(1.3, 0.8, 1.9), trans_humi=(86, 84, 89), trans_hours=1.9,
    ),

    # 2) 참외 (222) — RDA 적정 저장온도 5~7°C, 습도 85~90% (저온장해 주의)
    dict(
        fm="004", zip="40035", crop="222", fruit_type="Korean Melon", fruit_key="chamoe",
        variety_en="Obok-kkul Korean Melon", variety_ko="오복꿀 참외", cultivation="Organic",
        harvest_date="2026-05-14", rep_grade="A", device_id="carrier-c6-04",
        origin_ko="경북 성주군 성주읍", origin_short_ko="경북 성주", origin_en="Seongju, Gyeongbuk",
        apc_ko="경북 성주군 산지유통센터(APC)", apc_en="Seongju-gun APC, Gyeongbuk",
        retail_ko="서울 송파구 판매처", retail_en="Seoul Songpa Retail Store",
        farm_coords=(35.8750, 128.1850), apc_coords=(35.9320, 128.3150), retail_coords=(37.5145, 127.1059),
        opt_range="5~7°C",
        farm_temp=(5.9, 5.3, 6.5), farm_humi=(88, 86, 90), farm_hours=14.5,
        apc_temp=(5.6, 5.1, 6.2),  apc_humi=(89, 87, 90),  apc_hours=18.3,
        trans_temp=(6.1, 5.4, 6.8), trans_humi=(87, 85, 89), trans_hours=3.15,
    ),
    dict(
        fm="005", zip="39890", crop="222", fruit_type="Korean Melon", fruit_key="chamoe",
        variety_en="Geumssaragi Euncheon Korean Melon", variety_ko="금싸라기은천 참외", cultivation="Conventional",
        harvest_date="2026-05-25", rep_grade="B", device_id="carrier-c6-01",
        origin_ko="경북 칠곡군 왜관읍", origin_short_ko="경북 칠곡", origin_en="Chilgok, Gyeongbuk",
        apc_ko="경북 칠곡군 산지유통센터(APC)", apc_en="Chilgok-gun APC, Gyeongbuk",
        retail_ko="부산 해운대구 판매처", retail_en="Busan Retail Store",
        farm_coords=(36.0450, 128.3200), apc_coords=(35.9850, 128.4350), retail_coords=(35.1631, 129.1635),
        opt_range="5~7°C",
        farm_temp=(6.0, 5.4, 6.6), farm_humi=(87, 85, 89), farm_hours=15.2,
        apc_temp=(5.7, 5.2, 6.3),  apc_humi=(88, 86, 90),  apc_hours=16.7,
        trans_temp=(6.2, 5.5, 6.9), trans_humi=(86, 84, 88), trans_hours=2.1,
    ),
    dict(
        fm="006", zip="39511", crop="222", fruit_type="Korean Melon", fruit_key="chamoe",
        variety_en="Alchan-kkul Korean Melon", variety_ko="알찬꿀 참외", cultivation="Conventional",
        harvest_date="2026-06-05", rep_grade="C", device_id="carrier-c6-02",
        origin_ko="경북 김천시 아포읍", origin_short_ko="경북 김천", origin_en="Gimcheon, Gyeongbuk",
        apc_ko="경북 김천시 산지유통센터(APC)", apc_en="Gimcheon APC, Gyeongbuk",
        retail_ko="대전 서구 판매처", retail_en="Daejeon Seo-gu Retail Store",
        farm_coords=(36.1100, 128.2100), apc_coords=(36.1550, 128.0850), retail_coords=(36.3554, 127.3838),
        opt_range="5~7°C",
        farm_temp=(5.8, 5.2, 6.4), farm_humi=(88, 86, 90), farm_hours=16.0,
        apc_temp=(5.5, 5.0, 6.1),  apc_humi=(88, 86, 90),  apc_hours=19.25,
        trans_temp=(6.0, 5.3, 6.7), trans_humi=(86, 84, 89), trans_hours=1.6,
    ),

    # 3) 감귤 (415) — RDA 적정 저장온도 3~5°C, 습도 85~90%
    dict(
        fm="007", zip="63584", crop="415", fruit_type="Tangerines", fruit_key="tangerine",
        variety_en="Miyagawa Wase Tangerine", variety_ko="궁천조생 감귤", cultivation="Organic",
        harvest_date="2026-11-12", rep_grade="A", device_id="carrier-c6-03",
        origin_ko="제주 서귀포시 중문동", origin_short_ko="제주 서귀포", origin_en="Jungmun, Seogwipo, Jeju",
        apc_ko="제주 서귀포 산지유통센터(APC)", apc_en="Seogwipo APC, Jeju",
        retail_ko="서울 강남구 판매처", retail_en="Seoul Gangnam Retail Store",
        farm_coords=(33.2450, 126.3650), apc_coords=(33.2950, 126.5350), retail_coords=(37.5172, 127.0473),
        opt_range="3~5°C",
        farm_temp=(4.0, 3.4, 4.6), farm_humi=(87, 85, 89), farm_hours=18.3,
        apc_temp=(3.8, 3.3, 4.4),  apc_humi=(88, 86, 90),  apc_hours=21.5,
        trans_temp=(4.3, 3.6, 4.9), trans_humi=(86, 84, 88), trans_hours=4.3,
    ),
    dict(
        fm="008", zip="63140", crop="415", fruit_type="Tangerines", fruit_key="tangerine",
        variety_en="Okitsu Wase Tangerine", variety_ko="흥진조생 감귤", cultivation="Conventional",
        harvest_date="2026-11-22", rep_grade="B", device_id="carrier-c6-04",
        origin_ko="제주 제주시 애월읍", origin_short_ko="제주 제주시", origin_en="Aewol, Jeju-si, Jeju",
        apc_ko="제주 제주시 산지유통센터(APC)", apc_en="Jeju-si APC, Jeju",
        retail_ko="경기 성남시 분당구 판매처", retail_en="Seongnam Retail Store",
        farm_coords=(33.4100, 126.2700), apc_coords=(33.5050, 126.5150), retail_coords=(37.3827, 127.1189),
        opt_range="3~5°C",
        farm_temp=(4.1, 3.5, 4.7), farm_humi=(86, 84, 89), farm_hours=17.75,
        apc_temp=(3.9, 3.4, 4.5),  apc_humi=(87, 85, 89),  apc_hours=20.2,
        trans_temp=(4.4, 3.7, 5.0), trans_humi=(85, 83, 88), trans_hours=4.6,
    ),
    dict(
        fm="009", zip="63616", crop="415", fruit_type="Tangerines", fruit_key="hwanggeumhyang",
        variety_en="Hwanggeumhyang", variety_ko="황금향", cultivation="Conventional",
        harvest_date="2026-12-01", rep_grade="C", device_id="carrier-c6-01",
        origin_ko="제주 서귀포시 남원읍", origin_short_ko="제주 서귀포시 남원읍", origin_en="Namwon, Seogwipo, Jeju",
        apc_ko="제주 남원 산지유통센터(APC)", apc_en="Namwon APC, Jeju",
        retail_ko="광주 서구 판매처", retail_en="Gwangju Retail Store",
        farm_coords=(33.2750, 126.7650), apc_coords=(33.3450, 126.5850), retail_coords=(35.1520, 126.8895),
        opt_range="3~5°C",
        farm_temp=(3.9, 3.3, 4.5), farm_humi=(87, 85, 89), farm_hours=19.0,
        apc_temp=(3.7, 3.2, 4.3),  apc_humi=(88, 86, 90),  apc_hours=22.0,
        trans_temp=(4.2, 3.5, 4.8), trans_humi=(86, 84, 88), trans_hours=3.85,
    ),

    # 4) 배 (412) — RDA 적정 저장온도 0~2°C, 습도 85~90%
    dict(
        fm="010", zip="58215", crop="412", fruit_type="Pears", fruit_key="pear",
        variety_en="Shingo Pear", variety_ko="신고 배", cultivation="Organic",
        harvest_date="2026-10-18", rep_grade="A", device_id="carrier-c6-02",
        origin_ko="전남 나주시 금천면", origin_short_ko="전남 나주", origin_en="Naju, Jeonnam",
        apc_ko="전남 나주시 산지유통센터(APC)", apc_en="Naju APC, Jeonnam",
        retail_ko="서울 서초구 판매처", retail_en="Seoul Seocho Retail Store",
        farm_coords=(34.9750, 126.7200), apc_coords=(35.0650, 126.8200), retail_coords=(37.4837, 127.0324),
        opt_range="0~2°C",
        farm_temp=(1.0, 0.5, 1.5), farm_humi=(88, 86, 90), farm_hours=22.25,
        apc_temp=(0.8, 0.4, 1.3),  apc_humi=(89, 87, 90),  apc_hours=38.0,
        trans_temp=(1.3, 0.7, 1.9), trans_humi=(87, 85, 89), trans_hours=3.65,
    ),
    dict(
        fm="011", zip="31020", crop="412", fruit_type="Pears", fruit_key="pear",
        variety_en="Wonhwang Pear", variety_ko="원황 배", cultivation="Conventional",
        harvest_date="2026-09-02", rep_grade="B", device_id="carrier-c6-03",
        origin_ko="충남 천안시 성환읍", origin_short_ko="충남 천안", origin_en="Cheonan, Chungnam",
        apc_ko="충남 천안시 산지유통센터(APC)", apc_en="Cheonan APC, Chungnam",
        retail_ko="경기 수원시 영통구 판매처", retail_en="Suwon Retail Store",
        farm_coords=(36.8650, 127.2150), apc_coords=(36.9350, 127.1050), retail_coords=(37.2596, 127.0465),
        opt_range="0~2°C",
        farm_temp=(1.2, 0.7, 1.7), farm_humi=(87, 85, 89), farm_hours=20.8,
        apc_temp=(0.9, 0.5, 1.4),  apc_humi=(88, 86, 90),  apc_hours=34.0,
        trans_temp=(1.5, 0.9, 2.0), trans_humi=(86, 84, 88), trans_hours=1.35,
    ),
    dict(
        fm="012", zip="17548", crop="412", fruit_type="Pears", fruit_key="pear",
        variety_en="Sinhwa Pear", variety_ko="신화 배", cultivation="Conventional",
        harvest_date="2026-09-18", rep_grade="C", device_id="carrier-c6-04",
        origin_ko="경기 안성시 대덕면", origin_short_ko="경기 안성", origin_en="Anseong, Gyeonggi",
        apc_ko="경기 안성시 산지유통센터(APC)", apc_en="Anseong APC, Gyeonggi",
        retail_ko="인천 연수구 판매처", retail_en="Incheon Retail Store",
        farm_coords=(36.9650, 127.3300), apc_coords=(37.0280, 127.2150), retail_coords=(37.4102, 126.6783),
        opt_range="0~2°C",
        farm_temp=(1.1, 0.6, 1.6), farm_humi=(88, 86, 90), farm_hours=19.5,
        apc_temp=(0.9, 0.5, 1.4),  apc_humi=(89, 87, 90),  apc_hours=23.25,
        trans_temp=(1.4, 0.8, 2.0), trans_humi=(87, 85, 89), trans_hours=1.5,
    ),

    # 5) 복숭아 (413) — RDA 적정 저장온도 0~2°C (이송 1~3°C), 습도 90~95%
    dict(
        fm="013", zip="29140", crop="413", fruit_type="Peaches", fruit_key="peach",
        variety_en="Mibaekdo Peach", variety_ko="미백도 복숭아", cultivation="Organic",
        harvest_date="2026-07-24", rep_grade="A", device_id="carrier-c6-01",
        origin_ko="충북 영동군 영동읍", origin_short_ko="충북 영동", origin_en="Yeongdong, Chungbuk",
        apc_ko="충북 영동군 산지유통센터(APC)", apc_en="Yeongdong-gun APC, Chungbuk",
        retail_ko="서울 마포구 판매처", retail_en="Seoul Mapo Retail Store",
        farm_coords=(36.1300, 127.8650), apc_coords=(36.1950, 127.7450), retail_coords=(37.5663, 126.9019),
        opt_range="0~2°C",
        farm_temp=(1.3, 0.8, 1.8), farm_humi=(92, 90, 94), farm_hours=12.7,
        apc_temp=(1.1, 0.6, 1.6),  apc_humi=(93, 91, 95),  apc_hours=15.3,
        trans_temp=(1.9, 1.2, 2.6), trans_humi=(91, 89, 93), trans_hours=2.75,
    ),
    dict(
        fm="014", zip="38430", crop="413", fruit_type="Peaches", fruit_key="peach",
        variety_en="Cheonjungdo Baekdo Peach", variety_ko="천중도백도 복숭아", cultivation="Conventional",
        harvest_date="2026-08-08", rep_grade="B", device_id="carrier-c6-02",
        origin_ko="경북 경산시 하양읍", origin_short_ko="경북 경산", origin_en="Gyeongsan, Gyeongbuk",
        apc_ko="경북 경산시 산지유통센터(APC)", apc_en="Gyeongsan APC, Gyeongbuk",
        retail_ko="울산 남구 판매처", retail_en="Ulsan Retail Store",
        farm_coords=(35.8650, 128.7550), apc_coords=(35.9450, 128.8650), retail_coords=(35.5446, 129.3301),
        opt_range="0~2°C",
        farm_temp=(1.4, 0.9, 1.9), farm_humi=(91, 90, 93), farm_hours=13.25,
        apc_temp=(1.2, 0.7, 1.7),  apc_humi=(92, 90, 94),  apc_hours=14.8,
        trans_temp=(2.0, 1.3, 2.7), trans_humi=(90, 88, 92), trans_hours=1.4,
    ),
    dict(
        fm="015", zip="55780", crop="413", fruit_type="Peaches", fruit_key="peach",
        variety_en="Yumyeong Peach", variety_ko="유명 복숭아", cultivation="Organic",
        harvest_date="2026-08-18", rep_grade="C", device_id="carrier-c6-03",
        origin_ko="전북 남원시 금지면", origin_short_ko="전북 남원", origin_en="Namwon, Jeonbuk",
        apc_ko="전북 남원시 산지유통센터(APC)", apc_en="Namwon APC, Jeonbuk",
        retail_ko="전북 전주시 완산구 판매처", retail_en="Jeonju Wansan Retail Store",
        farm_coords=(35.3350, 127.3650), apc_coords=(35.4150, 127.2550), retail_coords=(35.8123, 127.1197),
        opt_range="0~2°C",
        farm_temp=(1.2, 0.7, 1.7), farm_humi=(92, 90, 94), farm_hours=14.0,
        apc_temp=(1.0, 0.5, 1.5),  apc_humi=(93, 91, 95),  apc_hours=16.5,
        trans_temp=(1.8, 1.1, 2.5), trans_humi=(91, 89, 93), trans_hours=1.15,
    ),
]


def build_lot_id(spec: dict) -> str:
    """농가ID(3) + 지역번호(5) + 품목번호(3) + 수확날짜(6, YYMMDD)"""
    yymmdd = spec["harvest_date"].replace("-", "")[2:]
    return f"{spec['fm']}{spec['zip']}{spec['crop']}{yymmdd}"


SPEC_BY_LOT_ID = {build_lot_id(sp): sp for sp in MASTER_LOT_SPECS}
SPEC_BY_FARMER_CODE = {sp["fm"]: sp for sp in MASTER_LOT_SPECS}
VARIETY_EN_TO_KO = {sp["variety_en"]: sp["variety_ko"] for sp in MASTER_LOT_SPECS}
