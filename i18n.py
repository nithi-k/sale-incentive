"""สองภาษา: ข้อความไทยในโค้ดเป็น key, คำแปลอังกฤษอยู่ใน EN (ไม่มีคำแปล = แสดงไทย)

แปลเฉพาะตอนแสดงผล — key ของตารางและไฟล์ data/company_settings/*.json ยังเป็นค่าเดิม
"""
import json
import os
from contextvars import ContextVar
from pathlib import Path

LANGS = {"th": "ไทย", "en": "English"}
_lang = ContextVar("lang", default="th")
PREF_FILE = Path(__file__).resolve().parent / "data" / "user_lang.json"

# ชื่อเต็มของประเภทยอดขาย (ใช้เหมือนกันทั้งสองภาษา)
TYPE_NAMES = {
    "NC": "New Customer (NC)",
    "OCNP": "Old Customer New Product (OCNP)",
    "OCOP": "Old Customer Old Product (OCOP)",
}


def set_lang(lang):
    _lang.set(lang if lang in LANGS else "th")


def get_lang():
    return _lang.get()


def t(text, **kw):
    s = EN.get(text, text) if _lang.get() == "en" else text
    return s.format(**kw) if kw else s


def show(v):
    """ค่าในตาราง: ชื่อเต็มของ Type หรือคำแปล (ถ้าไม่ใช่ข้อความ คืนค่าเดิม)"""
    return TYPE_NAMES.get(v) or t(v) if isinstance(v, str) else v


class Msg:
    """ข้อความที่แปลตอนแสดง (คำเตือนที่เก็บไว้กับผลคำนวณ เปลี่ยนภาษาทีหลังได้)"""

    def __init__(self, text, **kw):
        self.text, self.kw = text, kw

    def __str__(self):
        return t(self.text, **self.kw)


def load_pref(user):
    try:
        return json.loads(PREF_FILE.read_text(encoding="utf-8")).get(user, "th")
    except (OSError, ValueError, AttributeError):
        return "th"


def save_pref(user, lang):
    """จำภาษาของผู้ใช้ — บันทึกไม่ได้ก็ใช้งานต่อได้"""
    try:
        try:
            prefs = json.loads(PREF_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            prefs = {}
        prefs[user] = lang
        PREF_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = PREF_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(prefs, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, PREF_FILE)
    except OSError:
        pass


EN = {
    # ---- หน้าเว็บ
    "บริษัท": "Company",
    "วิธีคิด": "Calculation rules",
    "ผู้ใช้งาน": "User",
    "ออกจากระบบ": "Sign out",
    "โหมดนักพัฒนา": "Developer mode",
    "{code}: ยังไม่มีข้อกำหนดการคำนวณ": "{code}: no calculation rules yet",
    "บันทึกเป็นค่า default": "Save as default",
    "ใช้ค่าในตารางนี้เป็นค่าเริ่มต้นครั้งต่อไป": "Use the values in these tables as the starting values next time",
    "คืนค่าเริ่มต้น": "Reset to original",
    "ล้างค่าที่บันทึกไว้ กลับไปใช้ค่าเริ่มต้นของระบบ": "Clear the saved values and go back to the system defaults",
    "อัตรา Commission": "Commission rates",
    "แก้ค่าในตารางได้เลย — ใช้กับการคำนวณรอบนี้ · ค่า % กรอกเป็นตัวเลข เช่น 0.5 = 0.5%":
        "Edit the tables directly. Changes apply to this calculation · Enter % as a number, e.g. 0.5 = 0.5%",
    "ไฟล์ยอดขาย": "Sales file",
    "ไฟล์จากระบบ (.txt / .csv / .xlsx) — ระบบซ่อนต้นทุนและ Margin ในไฟล์ผลลัพธ์":
        "System export (.txt / .csv / .xlsx). Cost and margin are hidden in the result file",
    "คำนวณปีล่าสุดในไฟล์ · ใช้ข้อมูลปีก่อนหน้าเป็นประวัติอ้างอิง":
        "Calculates the latest year in the file · Earlier years are used as history",
    "คำนวณ Commission": "Calculate commission",
    "Saleman ที่มีสิทธิ์รับ Commission · {on}/{all} คน": "Salespeople eligible for commission · {on}/{all}",
    "เอาเครื่องหมายออกสำหรับคนที่ไม่มีสิทธิ์ · จำค่าไว้เมื่อกด 'บันทึกเป็นค่า default'":
        "Untick anyone who is not eligible · Remembered when you click 'Save as default'",
    " · ยังไม่มีคอลัมน์ชื่อ Saleman ในไฟล์ — แสดงเฉพาะรหัส": " · The file has no salesperson name column, so only codes are shown",
    "ชื่อ": "Name",
    "ชื่อ (จาก report)": "Name (from report)",
    "มีสิทธิ์": "Eligible",
    "บันทึกค่า default ของ {code} แล้ว": "Defaults saved for {code}",
    "กำลังคำนวณ...": "Calculating...",
    "กำลังสร้างไฟล์ Excel...": "Creating the Excel file...",
    "คำนวณไม่สำเร็จ: {e}": "Calculation failed: {e}",
    "Commission รวม ปี {y}": "Total commission {y}",
    "แถวที่คำนวณ": "Rows calculated",
    "แถวที่ได้ Commission": "Rows with commission",
    "ผลการคำนวณ": "Results",
    "ปี {y} · ตามเดือน Invoice": "{y} · by invoice month",
    "ดาวน์โหลด Excel": "Download Excel",
    "รายการ": "Transactions",
    "แถว": "Rows",
    "ทั้งหมด": "All",
    "วันที่": "Date",
    "ชื่อ Saleman": "Saleman name",
    "ลูกค้า": "Customer",
    "ยอดขาย": "Sales",
    "ประเภท": "Type",
    "แสดง 1,000 จาก {n} แถว — ดูทั้งหมดในไฟล์ Excel": "Showing 1,000 of {n} rows. See all rows in the Excel file",
    # ---- วิธีคิด (แถบซ้าย)
    "<b>ลำดับการคิด</b><br>1. USDB / ต้นทุน 0 → NO COMMISSION<br>2. Margin ต่ำกว่า LOW → BELOW LOW<br>"
    "3. Item ใน New Product → NEW PRODUCT<br>4. อื่น ๆ → Type × LOW / MID / HIGH":
        "<b>Order of checks</b><br>1. USDB / zero cost → NO COMMISSION<br>2. Margin below LOW → BELOW LOW<br>"
        "3. Item in New Product → NEW PRODUCT<br>4. Everything else → Type × LOW / MID / HIGH",
    "<b>กฎ</b><br>วัสดุ (P-class ≠ GTP) · เครื่องจักร GTP · เครื่องจักร GTP ขายให้ BU BDI":
        "<b>Rules</b><br>Materials (P-class ≠ GTP) · GTP machines · GTP machines sold to BU BDI",
    "<b>กฎ</b><br>วัสดุ: ยอด Saleman × P-line × เดือน ต้องถึง % ของ FSA<br>"
    "เครื่องจักร: ขั้นบันไดตามยอดต่อเดือน ใช้ % กับยอดทั้งก้อน<br>ต่ำกว่า MIN Price ต้องมี MD อนุมัติ":
        "<b>Rules</b><br>Materials: Saleman × P-line × month sales must reach the set % of FSA<br>"
        "Machines: tiers by monthly sales, the tier % applies to the whole amount<br>Below MIN Price needs MD approval",
    "<b>กฎ</b><br>Flat rate ทุกสินค้า": "<b>Rules</b><br>Flat rate for all products",
    # ---- companies.py: ตารางและคำอธิบาย
    "Flat rate: วัสดุ / เครื่องจักร / เครื่องจักร BDI": "Flat rate: materials / machines / BDI machines",
    "วัสดุ (ต้องถึง FSA) + เครื่องจักรขั้นบันไดรายเดือน": "Materials (must reach FSA) + monthly machine tiers",
    "Type (NC/OCNP/OCOP) × Margin Tier + New Product (กฎเดียวกับ CBG)":
        "Type (NC/OCNP/OCOP) × Margin Tier + New Product (same rules as CBG)",
    "Commission % ตาม Type × Tier": "Commission % by Type × Tier",
    "New Customer (NC) = ลูกค้าไม่มีบิลใน 2 ปีปฏิทินก่อนหน้า · "
    "Old Customer New Product (OCNP) = ลูกค้าเก่าซื้อ P-line ภายใน 2 ปีนับจากวันที่ซื้อ P-line นั้นครั้งแรก "
    "(ดูประวัติจากทั้งไฟล์ — ควรมีข้อมูลย้อนหลังยาวพอ) · Old Customer Old Product (OCOP) = ลูกค้าเก่าที่เหลือ":
        "New Customer (NC) = no bills in the previous 2 calendar years · "
        "Old Customer New Product (OCNP) = existing customer, within 2 years of first buying that P-line "
        "(history comes from the whole file, so it should go back far enough) · "
        "Old Customer Old Product (OCOP) = all other existing-customer sales",
    "MIN Margin ของแต่ละ Tier": "MIN margin of each tier",
    "Margin ≥ MIN ของ Tier ไหน ได้ Tier สูงสุดนั้น; ต่ำกว่า LOW = BELOW LOW":
        "A row gets the highest tier whose MIN it reaches; below LOW = BELOW LOW",
    "New Product (Flat rate ต่อ Item)": "New Product (flat rate per item)",
    "Item ที่อยู่ในตารางนี้ได้ % ตามตาราง (ยังต้องผ่าน MIN ของ LOW)":
        "Items in this table get the % shown (margin must still reach the LOW MIN)",
    "วัสดุ / เครื่องจักร (GTP) / เครื่องจักรขายให้ BDI": "Materials / machines (GTP) / machines sold to BDI",
    "วัสดุ / สิ้นเปลือง (P-line ที่ไม่ขึ้นต้นด้วย 5)": "Materials / consumables (P-line not starting with 5)",
    "ได้ % นี้เมื่อยอดขายของ Saleman × P-line × เดือน ถึง % ของ FSA ที่กำหนด":
        "This % is paid when Saleman × P-line × month sales reach the set % of FSA",
    "เป้าขาย FSA (บาท)": "FSA sales target (THB)",
    "หนึ่งแถว = Saleman × P-line × เดือน — วางจาก Excel ได้": "One row = Saleman × P-line × month. You can paste from Excel",
    "เครื่องจักร Standard (P-line 5XXXX01)": "Standard machines (P-line 5XXXX01)",
    "ขั้นบันไดตามยอดขายเครื่องจักร Standard ต่อ Saleman ต่อเดือน; % ของขั้นที่ถึงใช้กับยอดทั้งก้อน":
        "Tiers by Standard machine sales per Saleman per month; the % of the tier reached applies to the whole amount",
    "เครื่องจักร Project (P-line 5XXXX02)": "Project machines (P-line 5XXXX02)",
    "ขั้นบันไดตามยอดขายเครื่องจักร Project ต่อ Saleman ต่อเดือน; % ของขั้นที่ถึงใช้กับยอดทั้งก้อน":
        "Tiers by Project machine sales per Saleman per month; the % of the tier reached applies to the whole amount",
    "Flat rate ทุกสินค้า": "Flat rate for all products",
    "กลุ่ม": "Group",
    "เงื่อนไข": "Condition",
    "Product Class ≠ GTP (ทุก BU)": "Product Class ≠ GTP (all BU)",
    "ต้องถึง % ของ FSA": "Must reach % of FSA",
    "ยอดขาย/เดือน ตั้งแต่ (บาท)": "Monthly sales from (THB)",
    "เดือน (1-12)": "Month (1-12)",
    "FSA (บาท)": "FSA (THB)",
    "Saleman ที่มีสิทธิ์รับ Commission": "Salespeople eligible for commission",
    "รอชำระ": "Awaiting payment",
    "รอข้อมูลชำระ": "Payment data needed",
    # ---- ข้อความเตือน / ผิดพลาด
    "❌ ยังไม่ได้กรอก: {what}": "❌ Not filled in: {what}",
    "❌ ค่าไม่ใช่ตัวเลข: {what} = {v}": "❌ Not a number: {what} = {v}",
    "{label} แถว {i} ยอดขาย": "{label} row {i} sales",
    "{label} แถว {i} Commission %": "{label} row {i} Commission %",
    "❌ {label}: มียอดขั้นต่ำซ้ำกัน": "❌ {label}: duplicate minimum sales",
    "❌ ยังไม่มีกฎการคำนวณของ {code}": "❌ No calculation rules for {code}",
    "MIN ของ {name}": "MIN of {name}",
    "❌ MIN Margin ของแต่ละ Tier ต้องไม่ซ้ำกัน": "❌ Each tier needs a different MIN margin",
    "❌ New Product แถว {i}: มี % แต่ไม่มี Item No.": "❌ New Product row {i}: has a % but no Item No.",
    "❌ New Product: Item {item} ซ้ำ": "❌ New Product: duplicate item {item}",
    "❌ ไม่มียอดขายในไฟล์": "❌ No sales in the file",
    "❌ ไม่มียอดขายของปี {year} ในไฟล์": "❌ No {year} sales in the file",
    "ยังไม่มีคอลัมน์วันที่รับชำระในไฟล์ — คิดจากยอด Invoice ทั้งหมด (เครื่องจักรแสดงรอบจ่ายเป็น 'รอข้อมูลชำระ')":
        "The file has no paid-date column, so all invoices are counted (machine payout month shows 'Payment data needed')",
    "❌ ไม่พบคอลัมน์ Product Class (P-class) ในไฟล์": "❌ The file has no Product Class (P-class) column",
    "CM วัสดุ Commission %": "CM materials Commission %",
    "CM % ของ FSA": "CM % of FSA",
    "เครื่องจักร Standard": "Standard machines",
    "เครื่องจักร Project": "Project machines",
    "FSA แถว {i} เดือน": "FSA row {i} month",
    "FSA แถว {i} เป้า": "FSA row {i} target",
    "ไม่มีเป้า FSA {n} รายการ (Saleman × P-line × เดือน) — วัสดุในรายการเหล่านี้ได้ 0 (NO FSA)":
        "{n} Saleman × P-line × month combinations have no FSA target. Their materials get 0 (NO FSA)",
    "ไม่พบคอลัมน์การอนุมัติของ MD — เครื่องจักรที่ขายต่ำกว่า MIN Price ได้ 0 ทั้งหมด":
        "No MD approval column found. All machines sold below MIN Price get 0",
    "มี {n} แถวที่ P-line ขึ้นต้นด้วย 5 แต่ไม่ลงท้าย 01/02 — ได้ 0 (UNMAPPED)":
        "{n} rows have a P-line that starts with 5 but does not end in 01/02. They get 0 (UNMAPPED)",
    "{code} — Commission ปี {year} (ตามเดือน Invoice)": "{code}: commission {year} (by invoice month)",
    "Commission ปี {year} (เช็คลูกค้า/สินค้าย้อนหลังปี {a}-{b})": "Commission {year} (customer/product history checked {a}-{b})",
    "อ่านวันที่ไม่ได้: {s}": "Cannot read the date: {s}",
    "มี {n} แถวที่ไม่มีรหัส Saleman (ยอดขาย ฿{amt}) — ไม่ได้ Commission (Tier = NO SALEMAN)":
        "{n} rows have no Saleman code (sales ฿{amt}). They get no commission (Tier = NO SALEMAN)",
    "ไม่มียอดขายให้คำนวณ (หลังตัด P-line ที่ยกเว้น)": "No sales to calculate (after removing excluded P-lines)",
    "ไม่มีข้อมูลปี {missing} ในไฟล์ — ลูกค้าอาจถูกนับเป็น NC เกินจริง":
        "The file has no data for {missing}. Too many customers may be counted as New Customer (NC)",
    "ข้อมูลในไฟล์เริ่ม {start} — สินค้าที่ลูกค้าซื้อมาก่อนวันนั้นจะดูเหมือนซื้อครั้งแรกในไฟล์ "
    "จึงอาจถูกนับเป็น OCNP เกินจริง (ควรมีข้อมูลตั้งแต่ 1 ม.ค. {y} หรือก่อนหน้า)":
        "The file starts on {start}. Products bought before that look like first purchases, so too many rows may be "
        "counted as OCNP (data should start on 1 Jan {y} or earlier)",
    "❌ ไม่พบคอลัมน์ Margin '{c}' ในไฟล์ยอดขาย": "❌ The sales file has no margin column '{c}'",
    "❌ ไม่พบคอลัมน์ต้นทุน '{c}' ในไฟล์ยอดขาย": "❌ The sales file has no cost column '{c}'",
    "{date} ลูกค้า {cust} P-line {pline}: ไม่มีค่า Margin": "{date} customer {cust} P-line {pline}: no margin value",
    "❌ มี {n} แถวที่หาอัตราไม่ได้ (ตัวอย่าง):": "❌ No rate found for {n} rows (examples):",
}
