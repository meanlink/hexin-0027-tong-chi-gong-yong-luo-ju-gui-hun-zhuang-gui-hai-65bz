CASES = (
    ("GC-MIX", "铜尺三槽盒", "刨床一班使用，归还时保留纸袋编号"),
    ("GC-SHORT", "短距对照盒", "第二槽的校准券待管理员补录"),
)
SLOTS = (
    ("GC-MIX", "B-125", "TS-4K1", 1250), ("GC-MIX", "B-130", "TS-4K2", 1300),
    ("GC-MIX", "B-150", "TS-4K3", 1500), ("GC-SHORT", "S-075", "TS-7A1", 750),
    ("GC-SHORT", "S-100", "TS-7A2", 1000),
)
OFFSETS = (-16, -12, -8, -4, 0, 4, 8, 12, 16)


def seed(conn):
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO gauge_cases(code,label,inspection_note) VALUES (%s,%s,%s) "
            "ON CONFLICT (code) DO NOTHING", CASES,
        )
        cursor.executemany(
            "INSERT INTO gauge_slots(case_code,slot_code,engraved_stamp,pitch_um) VALUES (%s,%s,%s,%s) "
            "ON CONFLICT (case_code,slot_code) DO NOTHING", SLOTS,
        )
        cursor.executemany(
            "INSERT INTO reference_readings(case_code,slot_code,coupon,reading_um) VALUES (%s,%s,%s,%s) "
            "ON CONFLICT (case_code,slot_code,coupon) DO NOTHING",
            [(case, slot, f"REF-{n:02}", pitch + offset)
             for case, slot, _stamp, pitch in SLOTS if slot != "S-100"
             for n, offset in enumerate(OFFSETS, 1)],
        )
