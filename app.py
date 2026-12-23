"""หน้าเว็บคำนวณ Sales Commission (หลายบริษัท)

รัน:  streamlit run app.py
เข้าระบบด้วย CBG ID: ตั้งค่าใน .streamlit/secrets.toml (ดู auth.py)
"""
import hashlib
import io
import math
import tempfile
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st

import auth
import companies
import i18n
import incentive as core
import theme
from i18n import t

APP_DIR = Path(__file__).resolve().parent
st.set_page_config(page_title="Sales Commission | Chaiyaboon", page_icon=str(APP_DIR / "assets" / "cbg-favicon.png") if (APP_DIR / "assets" / "cbg-favicon.png").exists() else "🔴", layout="wide",
                   initial_sidebar_state="expanded")
theme.apply()

# รูปแบบตัวเลขในตาราง: "localized" (มีคอมม่า) ใช้ได้ตั้งแต่ Streamlit 1.43 — รุ่นเก่า (เช่น 1.40 บน Python 3.8) ใช้ printf
try:
    _ST_VER = tuple(int(x) for x in st.__version__.split(".")[:2])
except ValueError:
    _ST_VER = (0, 0)
MONEY_FMT = "localized" if _ST_VER >= (1, 43) else "%.2f"

def money_table(rows, money_cols, pct_cols=()):
    """ตารางแสดงผล: ตัวเลขมีคอมม่าคั่นหลักพัน (ใช้ pandas Styler — รองรับ Streamlit ทุกรุ่น และยังเรียงตามตัวเลขได้)"""
    df = pd.DataFrame(rows)
    fmt = {c: "{:,.2f}" for c in money_cols if c in df.columns}
    fmt.update({c: "{:.3f}" for c in pct_cols if c in df.columns})
    return df.style.format(fmt, na_rep="")


# คอลัมน์ของตารางที่อาจว่างตั้งแต่แรก
EMPTY_COLUMNS = {
    "new_product": ["Item No.", "Commission (%)"],
    "fsa": ["Saleman", "P-line", "เดือน (1-12)", "FSA (บาท)"],
    "machine_std": ["ยอดขาย/เดือน ตั้งแต่ (บาท)", "Commission (%)"],
    "machine_proj": ["ยอดขาย/เดือน ตั้งแต่ (บาท)", "Commission (%)"],
}
# Tier ที่ไม่ได้ Commission (แสดงจุดสีเทา)
ZERO_TIERS = {"BELOW LOW", "NO COMMISSION", "NOT ELIGIBLE", "NO SALEMAN", "UNPAID", "NO FSA", "BELOW FSA",
              "BELOW TIER", "BELOW MIN PRICE", "UNMAPPED"}
RULE_HELP = {
    "CBG": "<b>ลำดับการคิด</b><br>1. USDB / ต้นทุน 0 → NO COMMISSION<br>2. Margin ต่ำกว่า LOW → BELOW LOW<br>"
           "3. Item ใน New Product → NEW PRODUCT<br>4. อื่น ๆ → Type × LOW / MID / HIGH",
    "SAS": "<b>กฎ</b><br>วัสดุ (P-class ≠ GTP) · เครื่องจักร GTP · เครื่องจักร GTP ขายให้ BU BDI",
    "CM": "<b>กฎ</b><br>วัสดุ: ยอด Saleman × P-line × เดือน ต้องถึง % ของ FSA<br>"
          "เครื่องจักร: ขั้นบันไดตามยอดต่อเดือน ใช้ % กับยอดทั้งก้อน<br>ต่ำกว่า MIN Price ต้องมี MD อนุมัติ",
    "DAP UV": "<b>กฎ</b><br>Flat rate ทุกสินค้า",
}
RULE_HELP["SC"] = RULE_HELP["CBG"]  # Silkcut ใช้กฎเดียวกับ CBG


def clean(records):
    """DataFrame records -> list ของ dict (NaN -> None, ตัด whitespace)"""
    out = []
    for r in records:
        row = {}
        for k, v in r.items():
            if isinstance(v, float) and math.isnan(v):
                v = None
            elif isinstance(v, str):
                v = v.strip() or None
            row[k] = v
        if any(v is not None for v in row.values()):
            out.append(row)
    return out


@st.cache_data(show_spinner=False, max_entries=4)
def salesmen_in_file(data: bytes, name: str, delimiter: str, sales_col: str, name_col: str):
    """รหัส Saleman ในไฟล์ + ชื่อ (จากคอลัมน์ชื่อใน report ถ้ามี) -> (ids, {id: ชื่อ}, ชื่อคอลัมน์ที่ใช้)"""
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / name
        p.write_bytes(data)
        header, rows = core.read_table(p, delimiter)
    if sales_col not in header:
        return [], {}, None
    ncol = companies.find_name_column(header, name_col)
    names = {}
    if ncol:
        seen = {}
        for r in rows:
            sid, nm = core.cell_str(r.get(sales_col)), core.cell_str(r.get(ncol))
            if sid and nm:
                seen.setdefault(sid, Counter())[nm] += 1
        names = {sid: c.most_common(1)[0][0] for sid, c in seen.items()}
    return sorted({core.cell_str(r.get(sales_col)) for r in rows} - {""}), names, ncol


def tier_label(name):
    return f"{'○' if name in ZERO_TIERS else '●'} {name}"


user_name, user_id = auth.require_login()

# ---------------------------------------------------------------- ภาษา
if "lang" not in st.session_state:
    st.session_state["lang"] = st.session_state["last_lang"] = i18n.load_pref(user_id)


def on_lang():
    """เปลี่ยนภาษา: จำไว้กับผู้ใช้ และย้ายค่าที่แก้ค้างในตารางไปด้วย"""
    new = st.session_state["lang"]
    if new is None:  # กดซ้ำที่ภาษาเดิม
        st.session_state["lang"] = st.session_state["last_lang"]
        return
    st.session_state["last_lang"] = new
    i18n.save_pref(user_id, new)
    if "live" in st.session_state:
        c, live_tables, live_eligible = st.session_state["live"]
        st.session_state[f"settings_{c}"] = (live_tables, live_eligible)


lang = st.session_state["lang"] or st.session_state["last_lang"]
i18n.set_lang(lang)

cfg = core.load_config(APP_DIR / "config.yaml")

# ---------------------------------------------------------------- sidebar
theme.sidebar_logo()
st.sidebar.segmented_control("Language", list(i18n.LANGS), format_func=i18n.LANGS.get, key="lang",
                             on_change=on_lang, label_visibility="collapsed")
theme.side_label(t("บริษัท"))
theme.company_nav_css(list(companies.COMPANIES))
code = st.sidebar.radio("Company", list(companies.COMPANIES), label_visibility="collapsed",
                        format_func=lambda c: companies.COMPANY_NAMES.get(c, c))
theme.side_label(t("วิธีคิด"))
theme.side_help(t(RULE_HELP.get(code, "")))
auth.sidebar_user(user_name)

# ---------------------------------------------------------------- page head
head_l, head_r = st.columns([3, 2], vertical_alignment="bottom")
with head_l:
    theme.page_head(["Sales Commission", code], f"{companies.COMPANY_NAMES.get(code, code)}",
                    [f"{code} Commission", t(companies.COMPANIES[code])], code=code)
specs = companies.table_specs(code)
if not specs:
    st.info(t("{code}: ยังไม่มีข้อกำหนดการคำนวณ", code=code))
    theme.footer()
    st.stop()
with head_r:
    a1, a2 = st.columns(2)
    save_clicked = a1.button(t("บันทึกเป็นค่า default"), use_container_width=True,
                             help=t("ใช้ค่าในตารางนี้เป็นค่าเริ่มต้นครั้งต่อไป"))
    reset_clicked = a2.button(t("คืนค่าเริ่มต้น"), use_container_width=True,
                              help=t("ล้างค่าที่บันทึกไว้ กลับไปใช้ค่าเริ่มต้นของระบบ"))

skey = f"settings_{code}"
if reset_clicked:
    companies.reset_settings(code)
    st.session_state.pop(skey, None)
    for k in [k for k in st.session_state if k.startswith(f"ed_{code}_")]:
        st.session_state.pop(k)
    st.rerun()
if skey not in st.session_state:
    st.session_state[skey] = companies.load_settings(code)
saleman_names = {}  # ชื่อ Saleman มาจาก report (คอลัมน์ columns.salesperson_name ใน config.yaml)
tables, saved_eligible = st.session_state[skey]

# ---------------------------------------------------------------- อัตรา
edited = {}
with st.container(border=False, key="card_rates"):
    theme.card_head(t("อัตรา Commission"),
                    t("แก้ค่าในตารางได้เลย — ใช้กับการคำนวณรอบนี้ · ค่า % กรอกเป็นตัวเลข เช่น 0.5 = 0.5%"))
    tabs = st.tabs([t(sp[1]) for sp in specs])
    for tab, (key, title, help_text, fixed, locked) in zip(tabs, specs):
        with tab:
            st.caption(t(help_text))
            rows = tables.get(key) or []
            df = pd.DataFrame(rows) if rows else pd.DataFrame(columns=EMPTY_COLUMNS.get(key, []))
            for c in locked:  # คอลัมน์ที่แก้ไม่ได้: แสดงชื่อเต็ม/คำแปล แล้วคืนค่าเดิมหลังแก้ตาราง
                df[c] = [i18n.show(v) for v in df[c]]
            colcfg = {}
            for c in df.columns:
                if "(%)" in c or "% ของ" in c:
                    colcfg[c] = st.column_config.NumberColumn(t(c), format="%.3f", min_value=0.0)
                elif "(บาท)" in c:
                    colcfg[c] = st.column_config.NumberColumn(t(c), format=MONEY_FMT, min_value=0.0)
                elif c == "เดือน (1-12)":
                    colcfg[c] = st.column_config.NumberColumn(t(c), min_value=1, max_value=12, step=1)
                else:
                    colcfg[c] = st.column_config.TextColumn(t(c))
            res_df = st.data_editor(df, key=f"ed_{code}_{key}_{lang}", hide_index=True, use_container_width=True,
                                    num_rows="fixed" if fixed else "dynamic", disabled=locked, column_config=colcfg)
            records = res_df.to_dict("records")
            for orig, r in zip(rows, records):
                r.update({c: orig[c] for c in locked})
            edited[key] = clean(records)

# ---------------------------------------------------------------- ไฟล์ยอดขาย
eligible_rows = []
with st.container(border=False, key="card_upload"):
    theme.card_head(t("ไฟล์ยอดขาย"), t("ไฟล์จากระบบ (.txt / .csv / .xlsx) — ระบบซ่อนต้นทุนและ Margin ในไฟล์ผลลัพธ์"))
    up_col, opt_col = st.columns([3, 1.2])
    with up_col:
        sales_file = st.file_uploader("Sales file", type=["txt", "csv", "xlsx"], label_visibility="collapsed", key="sales_file")
    with opt_col:
        st.caption(t("คำนวณปีล่าสุดในไฟล์ · ใช้ข้อมูลปีก่อนหน้าเป็นประวัติอ้างอิง"))
        run = st.button(t("คำนวณ Commission"), type="primary", disabled=sales_file is None, use_container_width=True)
    if sales_file is not None:
        found, saleman_names, name_col = salesmen_in_file(
            sales_file.getvalue(), Path(sales_file.name).name, cfg.get("delimiter"),
            cfg["columns"]["salesperson"], cfg["columns"].get("salesperson_name", "Saleman Name"))
        n_off = sum(1 for s in found if not saved_eligible.get(s, True))
        with st.expander(t("Saleman ที่มีสิทธิ์รับ Commission · {on}/{all} คน", on=len(found) - n_off, all=len(found))):
            st.caption(t("เอาเครื่องหมายออกสำหรับคนที่ไม่มีสิทธิ์ · จำค่าไว้เมื่อกด 'บันทึกเป็นค่า default'")
                       + ("" if name_col else t(" · ยังไม่มีคอลัมน์ชื่อ Saleman ในไฟล์ — แสดงเฉพาะรหัส")))
            el_df = pd.DataFrame([{"Saleman": s, "ชื่อ": saleman_names.get(s, ""),
                                   "มีสิทธิ์": bool(saved_eligible.get(s, True))} for s in found])
            el_df = st.data_editor(el_df, key=f"el_{code}_{hashlib.md5(sales_file.getvalue()[:4096]).hexdigest()}_{lang}",
                                   hide_index=True, use_container_width=True, num_rows="fixed",
                                   disabled=["Saleman", "ชื่อ"],
                                   column_config={"ชื่อ": st.column_config.TextColumn(t("ชื่อ (จาก report)"), width="large"),
                                                  "มีสิทธิ์": st.column_config.CheckboxColumn(t("มีสิทธิ์"), width="small")})
            eligible_rows = el_df.to_dict("records")

elig_map = dict(saved_eligible)
elig_map.update({r["Saleman"]: bool(r["มีสิทธิ์"]) for r in eligible_rows})
st.session_state["live"] = (code, edited, elig_map)  # ค่าล่าสุดบนหน้าจอ ใช้ตอนเปลี่ยนภาษา
if save_clicked:
    companies.save_settings(code, edited, elig_map)
    st.session_state[skey] = companies.load_settings(code)
    st.toast(t("บันทึกค่า default ของ {code} แล้ว", code=code), icon="✅")

# ---------------------------------------------------------------- คำนวณ
if run:
    eligible = {r["Saleman"] for r in eligible_rows if r["มีสิทธิ์"]} if eligible_rows else None
    with tempfile.TemporaryDirectory() as tmp, st.spinner(t("กำลังคำนวณ...")):
        sp = Path(tmp) / Path(sales_file.name).name
        sp.write_bytes(sales_file.getvalue())
        try:
            res = companies.compute(code, sp, cfg, edited, None, eligible)  # ปีล่าสุดในไฟล์เสมอ
            companies.attach_saleman_names(res, saleman_names, cfg["columns"]["salesperson"])
            buf = io.BytesIO()
            core.save_excel(res, buf)
        except SystemExit as e:
            st.error(str(e))
            st.stop()
        except Exception as e:  # ไฟล์ผิดรูปแบบ ฯลฯ
            st.error(t("คำนวณไม่สำเร็จ: {e}", e=e))
            st.stop()
    st.session_state["result"] = (code, res, buf.getvalue(), lang)

# ---------------------------------------------------------------- ผลลัพธ์
if st.session_state.get("result") and st.session_state["result"][0] == code:
    _, res, xlsx, xlsx_lang = st.session_state["result"]
    if xlsx_lang != lang:  # เปลี่ยนภาษาหลังคำนวณ: สร้างไฟล์ Excel ใหม่ให้ตรงภาษา
        with st.spinner(t("กำลังสร้างไฟล์ Excel...")):
            buf = io.BytesIO()
            core.save_excel(res, buf)
        xlsx = buf.getvalue()
        st.session_state["result"] = (code, res, xlsx, lang)
    y = res["year"]
    detail = res["detail"]
    total = sum(res["col_total"])
    earned = sum(1 for d in detail if d["incentive"] != 0)

    st.write("")
    theme.kpis([
        (t("Commission รวม ปี {y}", y=y), f"฿{total:,.2f}", True),
        ("Saleman", f"{len(res['names']):,}", False),
        (t("แถวที่คำนวณ"), f"{len(detail):,}", False),
        (t("แถวที่ได้ Commission"), f"{earned:,} ({earned / max(len(detail), 1):.0%})", False),
    ])
    for w in res["warnings"]:
        st.warning(str(w), icon="⚠️")

    with st.container(border=False, key="card_result"):
        h1, h2 = st.columns([3, 1.3], vertical_alignment="center")
        with h1:
            theme.card_head(t("ผลการคำนวณ"), t("ปี {y} · ตามเดือน Invoice", y=y))
        with h2:
            fname = f"incentive_{code.replace(' ', '_')}_{y}.xlsx"
            st.download_button(t("ดาวน์โหลด Excel"), xlsx, fname, type="primary", use_container_width=True,
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        t1, t2, t3 = st.tabs(["Sale Summary", "Commission Tier", t("รายการ")])
        with t1:
            nm = res.get("saleman_names") or saleman_names
            table = [{"Saleman": n, t("ชื่อ"): nm.get(n, ""),
                      **{m: round(v, 2) for m, v in zip(core.MONTH_NAMES, res["monthly"][n])},
                      "Total": round(sum(res["monthly"][n]), 2)} for n in res["names"]]
            table.append({"Saleman": "Total", t("ชื่อ"): "",
                          **{m: round(v, 2) for m, v in zip(core.MONTH_NAMES, res["col_total"])},
                          "Total": round(total, 2)})
            st.dataframe(money_table(table, core.MONTH_NAMES + ["Total"]), hide_index=True, use_container_width=True,
                         column_config={t("ชื่อ"): st.column_config.TextColumn(width="medium")})
        cnt, amt = Counter(), Counter()
        for d in detail:
            cnt[d["tier"]] += 1
            amt[d["tier"]] += d["incentive"]
        with t2:
            st.dataframe(money_table([{"Commission Tier": tier_label(k), t("แถว"): f"{v:,}", "Commission (THB)": round(amt[k], 2)}
                                      for k, v in cnt.most_common()], ["Commission (THB)"]),
                         hide_index=True, use_container_width=True)
        with t3:
            opts = ["ALL"] + [k for k, _ in cnt.most_common()]
            pick = st.radio("Filter", opts, horizontal=True, label_visibility="collapsed",
                            format_func=lambda o: f"{t('ทั้งหมด') if o == 'ALL' else o} · {len(detail) if o == 'ALL' else cnt[o]:,}")
            rows = [d for d in detail if pick == "ALL" or d["tier"] == pick]
            raw = lambda d, c: core.cell_str(d["raw"].get(c))
            nm = res.get("saleman_names") or saleman_names
            st.dataframe(money_table([{
                t("วันที่"): d["date"].strftime("%Y-%m-%d"), "Invoice": raw(d, "Invoice No."),
                "Saleman": d["salesperson"], t("ชื่อ Saleman"): nm.get(d["salesperson"], ""),
                t("ลูกค้า"): raw(d, "Customer Name") or d["customer"],
                "P-line": d["pline"], t("ยอดขาย"): round(d["amount"], 2),
                t("ประเภท"): i18n.show(d["out"].get("Type") or d["out"].get("Product Group")),
                "Tier": tier_label(d["tier"]), "%": round(d["rate"] * 100, 3), "Commission": d["incentive"],
            } for d in rows[:1000]], [t("ยอดขาย"), "Commission"], ["%"]),
                hide_index=True, use_container_width=True, height=420,
                column_config={t("ชื่อ Saleman"): st.column_config.TextColumn(width="medium")})
            if len(rows) > 1000:
                st.caption(t("แสดง 1,000 จาก {n} แถว — ดูทั้งหมดในไฟล์ Excel", n=f"{len(rows):,}"))

theme.footer()
