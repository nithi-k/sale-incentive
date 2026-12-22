"""เข้าระบบด้วย CBG ID (Keycloak realm cbg-staff ผ่าน OIDC ของ Streamlit)

ตั้งค่าใน .streamlit/secrets.toml (ดู .streamlit/secrets.example.toml) — ไม่มีไฟล์นี้ = เข้าไม่ได้
ต้องมี role `sale-incentive-user` ใน CBG ID จึงจะใช้งานได้
"""
import base64
import json
import os
import time

import streamlit as st

import theme
from i18n import t

ROLE = "sale-incentive-user"
LOGIN = "เข้าสู่ระบบด้วย CBG ID · Sign in"
MAX_AGE = 10 * 3600  # วินาที: ต้องเข้าระบบใหม่ทุก 10 ชม. (เท่ากับ session ของ CBG ID; cookie ของ Streamlit เองอยู่ 30 วัน)


def token_roles(token):
    """role ใน access token (token มาจาก cookie ที่ server เซ็นไว้ จึงอ่าน payload ได้เลย)"""
    try:
        part = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return set(claims["realm_access"]["roles"])
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        return set()


def is_fresh(claims, now=None):
    try:
        return (now or time.time()) - float(claims["iat"]) < MAX_AGE
    except (KeyError, TypeError, ValueError):
        return False


def _configured():
    try:
        a = st.secrets["auth"]
        return all(a.get(k) for k in ("client_id", "client_secret", "cookie_secret", "redirect_uri",
                                      "server_metadata_url")) and "access" in a.get("expose_tokens", [])
    except (KeyError, FileNotFoundError):
        return False


def _dev_mode():
    """ข้าม login ได้เฉพาะเครื่องนักพัฒนา: ต้องตั้ง env และเปิดแอปที่ localhost เท่านั้น"""
    return (os.environ.get("SALE_INCENTIVE_DEV") == "1"
            and st.get_option("server.address") in ("localhost", "127.0.0.1"))


def _gate(message=None, button=None, action=None, error=False):
    """หน้าก่อนเข้าระบบ แล้วหยุดสคริปต์"""
    st.markdown("<style>section[data-testid='stSidebar'],[data-testid='collapsedControl']{display:none}</style>",
                unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 1.1, 1])
    with mid:
        st.write("")
        st.write("")
        with st.container(border=False, key="card_login"):
            theme.login_head("Sales Commission", "ระบบคำนวณค่าคอมมิชชั่นพนักงานขาย · Sales commission calculator")
            if message:
                (st.error if error else st.info)(message)
            if button:
                st.button(button, type="primary", use_container_width=True, on_click=action)
        theme.footer()
    st.stop()


def require_login():
    """ผ่านเมื่อเข้าด้วย CBG ID และมีสิทธิ์ — คืน (ชื่อผู้ใช้, รหัสผู้ใช้)
    หน้าก่อนเข้าระบบแสดงสองภาษาพร้อมกัน เพราะยังไม่รู้ว่าผู้ใช้เลือกภาษาไหน"""
    if _dev_mode():
        return "โหมดนักพัฒนา", "dev"
    if not hasattr(st, "login") or not _configured():
        _gate("ระบบยังไม่ได้ตั้งค่า CBG ID กรุณาติดต่อผู้ดูแลระบบ\n\nCBG ID is not set up. Please contact the administrator.", error=True)
    if not st.user.is_logged_in:
        _gate(button=LOGIN, action=st.login)
    user = st.user.to_dict()
    if not is_fresh(user):
        _gate("หมดเวลาการใช้งาน กรุณาเข้าสู่ระบบอีกครั้ง\n\nYour session has expired. Please sign in again.", LOGIN, st.login)
    name = user.get("name") or user.get("preferred_username") or user.get("email") or "-"
    if ROLE not in token_roles((user.get("tokens") or {}).get("access")):
        who = user.get("preferred_username") or user.get("email") or name
        _gate(f"บัญชี {who} ยังไม่มีสิทธิ์ใช้ระบบนี้ กรุณาติดต่อผู้ดูแลระบบ "
              "ถ้าเพิ่งได้รับสิทธิ์ ให้ออกจากระบบแล้วเข้าใหม่\n\n"
              f"{who} does not have access yet. Please contact the administrator. "
              "If you were just approved, sign out and sign in again.", "ออกจากระบบ · Sign out", st.logout, error=True)
    return name, user.get("preferred_username") or user.get("sub") or name


def sidebar_user(name):
    theme.side_label(t("ผู้ใช้งาน"))
    st.sidebar.text(t(name))
    if not _dev_mode():
        st.sidebar.button(t("ออกจากระบบ"), use_container_width=True, on_click=st.logout)
