"""
MuleRadar - Streamlit Frontend
Standard Bank-aligned design | HCI principles applied throughout
"""

import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime
import json
import time

# ─────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────
API_BASE = "http://localhost:8000/api"

st.set_page_config(
    page_title="MuleRadar",
    page_icon="assets/favicon.png" if False else None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────
# DESIGN TOKENS  (Standard Bank palette)
# ─────────────────────────────────────────────────────────────────
SB_BLUE       = "#003B70"   # Standard Bank primary navy
SB_LIGHT_BLUE = "#0067B9"   # Standard Bank secondary blue
SB_ACCENT     = "#00AEEF"   # Standard Bank light blue
SB_WHITE      = "#FFFFFF"
SB_OFFWHITE   = "#F5F7FA"
SB_GREY_LIGHT = "#E8EDF3"
SB_GREY       = "#8696A7"
SB_DARK       = "#1A2B3C"
SB_RED        = "#C0392B"
SB_GREEN      = "#1A7F4B"
SB_AMBER      = "#E67E22"

RISK_COLORS = {
    "LOW":    SB_GREEN,
    "MEDIUM": SB_AMBER,
    "HIGH":   SB_RED,
}

# ─────────────────────────────────────────────────────────────────
# GLOBAL CSS
# HCI principles:
#   - Consistent visual hierarchy (H1 > H2 > body)
#   - High contrast (WCAG AA minimum)
#   - Clear affordances (buttons styled distinctly)
#   - Feedback on every action (success/error messages)
#   - Minimal clutter — one task per section
# ─────────────────────────────────────────────────────────────────
st.markdown(f"""
<style>
/* ── Base ── */
html, body, [class*="css"] {{
    font-family: 'Inter', 'Segoe UI', Arial, sans-serif;
    background-color: {SB_OFFWHITE};
    color: {SB_DARK};
}}

/* ── Sidebar ── */
[data-testid="stSidebar"] {{
    background-color: {SB_BLUE};
    border-right: none;
}}
[data-testid="stSidebar"] * {{
    color: {SB_WHITE} !important;
}}
[data-testid="stSidebar"] .stRadio label {{
    color: {SB_WHITE} !important;
    font-size: 14px;
    padding: 6px 0;
}}
[data-testid="stSidebar"] .stRadio > div {{
    gap: 4px;
}}

/* ── Top bar ── */
.topbar {{
    background: linear-gradient(90deg, {SB_BLUE} 0%, {SB_LIGHT_BLUE} 100%);
    padding: 18px 28px 14px 28px;
    border-radius: 8px;
    margin-bottom: 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}}
.topbar-title {{
    font-size: 26px;
    font-weight: 700;
    color: {SB_WHITE};
    letter-spacing: -0.3px;
    margin: 0;
}}
.topbar-sub {{
    font-size: 13px;
    color: rgba(255,255,255,0.75);
    margin: 3px 0 0 0;
}}
.topbar-badge {{
    background: rgba(255,255,255,0.15);
    color: {SB_WHITE};
    font-size: 11px;
    font-weight: 600;
    padding: 5px 12px;
    border-radius: 20px;
    letter-spacing: 0.5px;
    text-transform: uppercase;
}}

/* ── Metric cards ── */
.metric-row {{
    display: flex;
    gap: 16px;
    margin-bottom: 24px;
}}
.metric-card {{
    background: {SB_WHITE};
    border: 1px solid {SB_GREY_LIGHT};
    border-radius: 10px;
    padding: 20px 24px;
    flex: 1;
    box-shadow: 0 1px 4px rgba(0,0,0,0.06);
}}
.metric-label {{
    font-size: 12px;
    font-weight: 600;
    color: {SB_GREY};
    text-transform: uppercase;
    letter-spacing: 0.6px;
    margin-bottom: 8px;
}}
.metric-value {{
    font-size: 32px;
    font-weight: 700;
    color: {SB_BLUE};
    line-height: 1;
}}
.metric-sub {{
    font-size: 12px;
    color: {SB_GREY};
    margin-top: 4px;
}}

/* ── Section card ── */
.section-card {{
    background: {SB_WHITE};
    border: 1px solid {SB_GREY_LIGHT};
    border-radius: 10px;
    padding: 24px 28px;
    margin-bottom: 20px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.06);
}}
.section-title {{
    font-size: 16px;
    font-weight: 700;
    color: {SB_BLUE};
    margin-bottom: 16px;
    padding-bottom: 10px;
    border-bottom: 2px solid {SB_GREY_LIGHT};
}}

/* ── Risk badge ── */
.risk-badge {{
    display: inline-block;
    padding: 4px 12px;
    border-radius: 20px;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.4px;
    text-transform: uppercase;
}}
.risk-HIGH   {{ background: #FDECEA; color: {SB_RED};   }}
.risk-MEDIUM {{ background: #FEF3E2; color: {SB_AMBER}; }}
.risk-LOW    {{ background: #E9F7EF; color: {SB_GREEN}; }}

/* ── Alert banner ── */
.alert-danger {{
    background: #FDECEA;
    border-left: 4px solid {SB_RED};
    padding: 12px 16px;
    border-radius: 0 8px 8px 0;
    font-size: 14px;
    color: #7B241C;
    margin: 8px 0;
}}
.alert-success {{
    background: #E9F7EF;
    border-left: 4px solid {SB_GREEN};
    padding: 12px 16px;
    border-radius: 0 8px 8px 0;
    font-size: 14px;
    color: #145A32;
    margin: 8px 0;
}}
.alert-info {{
    background: #EBF5FB;
    border-left: 4px solid {SB_ACCENT};
    padding: 12px 16px;
    border-radius: 0 8px 8px 0;
    font-size: 14px;
    color: #1A5276;
    margin: 8px 0;
}}

/* ── Data table ── */
.stDataFrame {{
    border: 1px solid {SB_GREY_LIGHT} !important;
    border-radius: 8px !important;
}}

/* ── Buttons ── */
.stButton > button {{
    background-color: {SB_BLUE};
    color: {SB_WHITE};
    border: none;
    border-radius: 6px;
    font-weight: 600;
    font-size: 14px;
    padding: 10px 22px;
    transition: background 0.2s;
    width: 100%;
}}
.stButton > button:hover {{
    background-color: {SB_LIGHT_BLUE};
    color: {SB_WHITE};
}}

/* ── Input fields ── */
.stTextInput > div > div > input,
.stNumberInput > div > div > input,
.stSelectbox > div > div {{
    border: 1px solid {SB_GREY_LIGHT};
    border-radius: 6px;
    font-size: 14px;
    color: {SB_DARK};
}}
.stTextInput > div > div > input:focus,
.stNumberInput > div > div > input:focus {{
    border-color: {SB_LIGHT_BLUE};
    box-shadow: 0 0 0 2px rgba(0,103,185,0.15);
}}

/* ── Divider ── */
hr {{
    border: none;
    border-top: 1px solid {SB_GREY_LIGHT};
    margin: 20px 0;
}}

/* ── Step indicator ── */
.step-row {{
    display: flex;
    gap: 0;
    margin-bottom: 20px;
    align-items: stretch;
}}
.step-item {{
    flex: 1;
    text-align: center;
    padding: 12px 8px;
    background: {SB_GREY_LIGHT};
    position: relative;
    font-size: 13px;
    font-weight: 600;
    color: {SB_GREY};
}}
.step-item.active {{
    background: {SB_BLUE};
    color: {SB_WHITE};
}}
.step-item:not(:last-child)::after {{
    content: '';
    position: absolute;
    right: -10px;
    top: 0;
    border-left: 10px solid {SB_GREY_LIGHT};
    border-top: 22px solid transparent;
    border-bottom: 22px solid transparent;
    z-index: 1;
}}
.step-item.active:not(:last-child)::after {{
    border-left-color: {SB_BLUE};
}}

/* ── Chain node visualization ── */
.chain-node {{
    display: inline-block;
    background: {SB_RED};
    color: white;
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
    margin: 4px;
}}
.chain-arrow {{
    color: {SB_GREY};
    font-size: 18px;
    margin: 0 4px;
    vertical-align: middle;
}}

/* ── Sidebar section headers ── */
.sidebar-section {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
    text-transform: uppercase;
    color: rgba(255,255,255,0.5) !important;
    margin: 20px 0 8px 0;
    padding-bottom: 4px;
    border-bottom: 1px solid rgba(255,255,255,0.15);
}}

/* Hide Streamlit default elements */
#MainMenu, footer, header {{ visibility: hidden; }}
.block-container {{ padding-top: 1.5rem; }}
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────
def api_get(path: str) -> dict | None:
    try:
        r = requests.get(f"{API_BASE}{path}", timeout=8)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"API error: {e}")
        return None


def api_post(path: str, payload: dict) -> dict | None:
    try:
        r = requests.post(f"{API_BASE}{path}", json=payload, timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.HTTPException as e:
        try:
            detail = e.response.json().get("detail", str(e))
        except Exception:
            detail = str(e)
        st.error(f"Error: {detail}")
        return None
    except Exception as e:
        st.error(f"API error: {e}")
        return None


def risk_badge(level: str) -> str:
    return f'<span class="risk-badge risk-{level}">{level}</span>'


def format_rand(amount: float) -> str:
    return f"R {amount:,.2f}"


def risk_gauge(score: float, level: str) -> go.Figure:
    color = RISK_COLORS.get(level, SB_GREY)
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        domain={"x": [0, 1], "y": [0, 1]},
        number={"font": {"size": 36, "color": color, "family": "Inter"}, "suffix": "/100"},
        gauge={
            "axis": {"range": [0, 100], "tickcolor": SB_GREY, "tickfont": {"size": 11}},
            "bar":  {"color": color, "thickness": 0.3},
            "bgcolor": SB_GREY_LIGHT,
            "steps": [
                {"range": [0,  40], "color": "#E9F7EF"},
                {"range": [40, 70], "color": "#FEF3E2"},
                {"range": [70, 100], "color": "#FDECEA"},
            ],
            "threshold": {
                "line": {"color": SB_DARK, "width": 3},
                "thickness": 0.85,
                "value": score,
            },
        },
    ))
    fig.update_layout(
        height=220,
        margin=dict(l=20, r=20, t=20, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter"},
    )
    return fig


# ─────────────────────────────────────────────────────────────────
# TOP BAR
# ─────────────────────────────────────────────────────────────────
st.markdown(f"""
<div class="topbar">
  <div>
    <p class="topbar-title">MuleRadar</p>
    <p class="topbar-sub">Real-Time Mule Account Detection System</p>
  </div>
  <div class="topbar-badge">Enhancing Security</div>
</div>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
# SIDEBAR NAVIGATION
# ─────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(f"""
    <div style="text-align:center; padding: 12px 0 20px 0;">
        <div style="font-size:28px; font-weight:800; color:white; letter-spacing:-1px;">
            MuleRadar
        </div>
        <div style="font-size:11px; color:rgba(255,255,255,0.6); margin-top:2px;">
            Beat the Banker 2026
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<p class="sidebar-section">Main</p>', unsafe_allow_html=True)
    page = st.radio(
        "",
        options=[
            "Dashboard",
            "Accounts",
            "Send Money",
            "Report Fraud",
            "Risk Analysis",
            "ML Predictor",
            "Admin Panel",
        ],
        label_visibility="collapsed",
    )

    st.markdown('<p class="sidebar-section">System</p>', unsafe_allow_html=True)
    ml_status = api_get("/ml/status")
    if ml_status:
        status_color = "#2ECC71" if ml_status.get("model_trained") else "#E74C3C"
        st.markdown(f"""
        <div style="background:rgba(255,255,255,0.1); border-radius:8px; padding:12px 14px;">
            <div style="font-size:11px; color:rgba(255,255,255,0.6); margin-bottom:6px;">
                NEURAL NETWORK
            </div>
            <div style="display:flex; align-items:center; gap:8px;">
                <div style="width:8px;height:8px;border-radius:50%;background:{status_color};"></div>
                <span style="font-size:13px; color:white; font-weight:600;">
                    {"Active" if ml_status.get("model_trained") else "Fallback Mode"}
                </span>
            </div>
            <div style="font-size:11px; color:rgba(255,255,255,0.5); margin-top:4px;">
                {ml_status.get("feature_count", 0)} features | {ml_status.get("source", "unknown")}
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(f"""
    <div style="font-size:10px; color:rgba(255,255,255,0.35); text-align:center; line-height:1.6;">
        POPIA Compliant<br>
        Standard Bank | BBD | ITSA<br>
        UFS Hackathon 2026
    </div>
    """, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
# PAGE: DASHBOARD
# ─────────────────────────────────────────────────────────────────
if page == "Dashboard":

    # Summary metrics
    accounts_data = api_get("/admin/frozen/all")
    frozen_list   = accounts_data.get("frozen_funds", []) if accounts_data else []

    all_accts = api_get("/accounts/summary") if False else None

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">Total Frozen</div>
            <div class="metric-value">{format_rand(sum(f.get('frozen_amount', 0) for f in frozen_list))}</div>
            <div class="metric-sub">Across {len(frozen_list)} freeze records</div>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        high_risk_count = sum(1 for f in frozen_list if f.get("frozen_amount", 0) > 5000)
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">Active Freezes</div>
            <div class="metric-value" style="color:{SB_RED}">{len(frozen_list)}</div>
            <div class="metric-sub">Pending admin review</div>
        </div>
        """, unsafe_allow_html=True)

    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">ML Model</div>
            <div class="metric-value" style="color:{SB_GREEN}; font-size:20px;">Active</div>
            <div class="metric-sub">Neural network + heuristics</div>
        </div>
        """, unsafe_allow_html=True)

    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">Detection Threshold</div>
            <div class="metric-value">70</div>
            <div class="metric-sub">Score out of 100</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    col_left, col_right = st.columns([3, 2])

    with col_left:
        st.markdown('<div class="section-card"><div class="section-title">Recent Frozen Funds</div>', unsafe_allow_html=True)
        if frozen_list:
            df_frozen = pd.DataFrame(frozen_list)
            cols_show = [c for c in ["account_number", "account_holder", "frozen_amount", "status", "created_at"] if c in df_frozen.columns]
            df_display = df_frozen[cols_show].copy()
            df_display.columns = [c.replace("_", " ").title() for c in cols_show]
            if "Frozen Amount" in df_display.columns:
                df_display["Frozen Amount"] = df_display["Frozen Amount"].apply(lambda x: f"R {x:,.2f}")
            st.dataframe(df_display, use_container_width=True, hide_index=True)
        else:
            st.markdown('<div class="alert-info">No frozen funds at this time. The system is monitoring all accounts.</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    with col_right:
        st.markdown('<div class="section-card"><div class="section-title">How The System Works</div>', unsafe_allow_html=True)
        steps = [
            ("1", "Transaction occurs", SB_BLUE),
            ("2", "Risk score calculated", SB_LIGHT_BLUE),
            ("3", "ML model analyses", SB_ACCENT),
            ("4", "Score > 70: alert fired", SB_AMBER),
            ("5", "Fraud flagged: chain frozen", SB_RED),
            ("6", "Admin reviews and releases", SB_GREEN),
        ]
        for num, label, color in steps:
            st.markdown(f"""
            <div style="display:flex; align-items:center; gap:10px; margin-bottom:8px;">
                <div style="min-width:28px; height:28px; background:{color}; border-radius:50%;
                    display:flex; align-items:center; justify-content:center;
                    font-size:12px; font-weight:700; color:white;">{num}</div>
                <div style="font-size:13px; color:{SB_DARK};">{label}</div>
            </div>
            """, unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
# PAGE: ACCOUNTS
# ─────────────────────────────────────────────────────────────────
elif page == "Accounts":

    st.markdown('<div class="section-card"><div class="section-title">Create New Account</div>', unsafe_allow_html=True)

    with st.form("create_account_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            holder = st.text_input("Account Holder Name", placeholder="e.g. Thabo Nkosi")
            phone  = st.text_input("Phone Number", placeholder="e.g. 0821234567")
        with col2:
            id_num  = st.text_input("ID Number", placeholder="13-digit SA ID number")
            balance = st.number_input("Opening Balance (R)", min_value=0.0, value=1000.0, step=100.0)

        st.markdown("""
        <div style="font-size:12px; color:#8696A7; margin-top:4px; margin-bottom:8px;">
            By creating this account you consent to fraud monitoring under POPIA
            for the protection of your funds.
        </div>
        """, unsafe_allow_html=True)

        submitted = st.form_submit_button("Create Account")
        if submitted:
            if not holder or not id_num or not phone:
                st.markdown('<div class="alert-danger">All fields are required.</div>', unsafe_allow_html=True)
            else:
                result = api_post("/accounts/create", {
                    "account_holder": holder,
                    "id_number": id_num,
                    "phone_number": phone,
                    "initial_balance": balance,
                })
                if result:
                    st.markdown(f"""
                    <div class="alert-success">
                        Account created successfully.<br>
                        <strong>Account Number: {result.get("account_number", "")}</strong><br>
                        Keep this number safe. You will need it for all transactions.
                    </div>
                    """, unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<div class="section-card"><div class="section-title">Look Up Account</div>', unsafe_allow_html=True)
    lookup = st.text_input("Enter Account Number", placeholder="ACC20260523...", key="account_lookup")
    if lookup:
        acct = api_get(f"/accounts/{lookup}")
        if acct:
            col1, col2, col3 = st.columns(3)
            risk_level = "HIGH" if acct.get("risk_score", 0) > 70 else "MEDIUM" if acct.get("risk_score", 0) > 40 else "LOW"
            with col1:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-label">Account Holder</div>
                    <div style="font-size:18px; font-weight:700; color:{SB_BLUE};">{acct.get("account_holder","")}</div>
                    <div class="metric-sub">{acct.get("account_number","")}</div>
                </div>""", unsafe_allow_html=True)
            with col2:
                frozen_text = "FROZEN" if acct.get("is_frozen") else "Active"
                frozen_color = SB_RED if acct.get("is_frozen") else SB_GREEN
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-label">Balance / Status</div>
                    <div style="font-size:20px; font-weight:700; color:{SB_BLUE};">{format_rand(acct.get("balance", 0))}</div>
                    <div style="font-size:12px; color:{frozen_color}; font-weight:600;">{frozen_text}</div>
                </div>""", unsafe_allow_html=True)
            with col3:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-label">Risk Score</div>
                    <div style="font-size:28px; font-weight:700; color:{RISK_COLORS.get(risk_level, SB_GREY)};">
                        {acct.get("risk_score", 0):.1f}
                    </div>
                    {risk_badge(risk_level)}
                </div>""", unsafe_allow_html=True)

            # Transaction history
            txns = api_get(f"/transactions/{lookup}")
            if txns and txns.get("transactions"):
                st.markdown("<hr>", unsafe_allow_html=True)
                st.markdown('<div style="font-size:14px; font-weight:700; color:{SB_BLUE}; margin-bottom:10px;">Transaction History</div>'.format(SB_BLUE=SB_BLUE), unsafe_allow_html=True)
                df_txns = pd.DataFrame(txns["transactions"])
                cols = [c for c in ["transaction_ref","from_account","to_account","amount","status","timestamp","is_flagged"] if c in df_txns.columns]
                df_show = df_txns[cols].copy()
                if "amount" in df_show.columns:
                    df_show["amount"] = df_show["amount"].apply(lambda x: f"R {x:,.2f}")
                df_show.columns = [c.replace("_", " ").title() for c in cols]
                st.dataframe(df_show, use_container_width=True, hide_index=True)

    st.markdown('</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
# PAGE: SEND MONEY
# ─────────────────────────────────────────────────────────────────
elif page == "Send Money":

    st.markdown('<div class="section-card"><div class="section-title">Send Money</div>', unsafe_allow_html=True)
    st.markdown('<div class="alert-info">Transactions are monitored in real time. Suspicious activity is automatically detected and flagged.</div>', unsafe_allow_html=True)

    with st.form("send_money_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            from_acc = st.text_input("Your Account Number", placeholder="ACC...")
            amount   = st.number_input("Amount (R)", min_value=1.0, value=500.0, step=50.0)
        with col2:
            to_acc  = st.text_input("Recipient Account Number", placeholder="ACC...")
            desc    = st.text_input("Description (optional)", placeholder="e.g. Rent payment")

        confirm = st.checkbox("I confirm this transaction is legitimate")
        submitted = st.form_submit_button("Send Money")

        if submitted:
            if not from_acc or not to_acc:
                st.markdown('<div class="alert-danger">Both account numbers are required.</div>', unsafe_allow_html=True)
            elif not confirm:
                st.markdown('<div class="alert-danger">Please confirm the transaction before proceeding.</div>', unsafe_allow_html=True)
            else:
                result = api_post("/transactions/send", {
                    "from_account": from_acc,
                    "to_account": to_acc,
                    "amount": amount,
                    "description": desc or "Transfer",
                })
                if result:
                    st.markdown(f"""
                    <div class="alert-success">
                        Transfer successful.<br>
                        <strong>Reference: {result.get("transaction_ref", "")}</strong><br>
                        Amount: {format_rand(amount)} to {to_acc}
                    </div>
                    """, unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
# PAGE: REPORT FRAUD
# ─────────────────────────────────────────────────────────────────
elif page == "Report Fraud":

    st.markdown("""
    <div class="alert-info">
        When you report a fraudulent transaction, MuleRadar traces every account
        that received the money and freezes them all immediately. This helps recover
        your funds and stops the fraud network.
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Step indicator
    st.markdown("""
    <div class="step-row">
        <div class="step-item active">1 - Report Transaction</div>
        <div class="step-item">2 - System Traces Chain</div>
        <div class="step-item">3 - Accounts Frozen</div>
        <div class="step-item">4 - Admin Reviews</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="section-card"><div class="section-title">Report a Fraudulent Transaction</div>', unsafe_allow_html=True)

    with st.form("fraud_flag_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            txn_ref  = st.text_input("Transaction Reference", placeholder="TXN20260523...")
        with col2:
            user_acc = st.text_input("Your Account Number", placeholder="ACC...")

        reason = st.text_area(
            "Describe what happened (optional)",
            placeholder="e.g. I received a call saying I had won a prize. I was asked to transfer money. I now believe it was a scam.",
            height=90,
        )

        submitted = st.form_submit_button("Report Fraud and Freeze Chain")

        if submitted:
            if not txn_ref or not user_acc:
                st.markdown('<div class="alert-danger">Transaction reference and your account number are required.</div>', unsafe_allow_html=True)
            else:
                with st.spinner("Tracing the money chain. This may take a few seconds..."):
                    result = api_post("/fraud/flag", {
                        "transaction_ref": txn_ref,
                        "user_account": user_acc,
                        "reason": reason or "",
                    })
                if result:
                    freeze = result.get("freeze", {})
                    trace  = result.get("trace", {})
                    frozen_accounts = freeze.get("frozen_accounts", [])
                    total_frozen    = freeze.get("total_frozen", 0)

                    st.markdown(f"""
                    <div class="alert-success">
                        Fraud report processed successfully.<br>
                        <strong>{format_rand(total_frozen)} frozen across {len(frozen_accounts)} account(s).</strong>
                    </div>
                    """, unsafe_allow_html=True)

                    if frozen_accounts:
                        st.markdown('<br><div style="font-size:14px; font-weight:700; color:{c}; margin-bottom:8px;">Frozen Account Chain</div>'.format(c=SB_BLUE), unsafe_allow_html=True)
                        chain_html = '<div style="padding:12px; background:#FFF5F5; border-radius:8px; border:1px solid #FDECEA;">'
                        for i, acct in enumerate(frozen_accounts):
                            chain_html += f'<span class="chain-node">{acct.get("account","")}<br><small>R {acct.get("frozen_amount",0):,.2f}</small></span>'
                            if i < len(frozen_accounts) - 1:
                                chain_html += '<span class="chain-arrow">&#8594;</span>'
                        chain_html += '</div>'
                        st.markdown(chain_html, unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
# PAGE: RISK ANALYSIS
# ─────────────────────────────────────────────────────────────────
elif page == "Risk Analysis":

    st.markdown('<div class="section-card"><div class="section-title">Account Risk Scoring</div>', unsafe_allow_html=True)
    st.markdown("""
    <div style="font-size:13px; color:{g}; margin-bottom:16px;">
        Enter an account number to get a real-time risk score. The score combines
        five behavioural heuristics with the neural network prediction (0-100 scale).
    </div>
    """.format(g=SB_GREY), unsafe_allow_html=True)

    acct_input = st.text_input("Account Number to Analyse", placeholder="ACC...", key="risk_acct")

    if st.button("Run Risk Analysis"):
        if not acct_input:
            st.markdown('<div class="alert-danger">Please enter an account number.</div>', unsafe_allow_html=True)
        else:
            with st.spinner("Calculating risk score..."):
                result = api_get(f"/fraud/risk/{acct_input}")
            if result:
                score = result.get("risk_score", 0)
                level = result.get("risk_level", "LOW")
                factors = result.get("factors", [])
                nn = result.get("nn", {})

                col1, col2 = st.columns([1, 2])

                with col1:
                    st.plotly_chart(risk_gauge(score, level), use_container_width=True)
                    st.markdown(f'<div style="text-align:center;">{risk_badge(level)}</div>', unsafe_allow_html=True)

                with col2:
                    st.markdown(f"""
                    <div style="margin-top:16px;">
                        <div style="font-size:13px; font-weight:700; color:{SB_BLUE}; margin-bottom:10px;">
                            Risk Factors Detected
                        </div>
                    """, unsafe_allow_html=True)

                    if factors:
                        for factor in factors:
                            st.markdown(f"""
                            <div style="display:flex; gap:8px; align-items:flex-start;
                                padding:8px 12px; background:{SB_OFFWHITE};
                                border-radius:6px; margin-bottom:6px; font-size:13px;">
                                <div style="color:{SB_RED}; font-weight:700; min-width:16px;">!</div>
                                <div style="color:{SB_DARK};">{factor}</div>
                            </div>
                            """, unsafe_allow_html=True)
                    else:
                        st.markdown(f'<div class="alert-success">No risk factors detected in the last 60 minutes.</div>', unsafe_allow_html=True)

                    if nn:
                        st.markdown(f"""
                        <div style="margin-top:16px; padding:12px 16px; background:#EBF5FB;
                            border-radius:8px; border:1px solid #D6EAF8;">
                            <div style="font-size:12px; font-weight:700; color:{SB_BLUE}; margin-bottom:6px;">
                                NEURAL NETWORK RESULT
                            </div>
                            <div style="font-size:13px; color:{SB_DARK};">
                                Status: <strong>{"MULE DETECTED" if nn.get("nn_is_mule") else "Normal"}</strong>
                                &nbsp;|&nbsp; Confidence: <strong>{nn.get("nn_confidence", 0):.0%}</strong>
                                &nbsp;|&nbsp; Source: <strong>{nn.get("nn_source","")}</strong>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)

                    st.markdown("</div>", unsafe_allow_html=True)

                # Score breakdown bar chart
                heuristic_score = min(score - (nn.get("nn_contribution", 0) if nn else 0), 60)
                nn_score = nn.get("nn_contribution", 0) if nn else 0

                if heuristic_score > 0 or nn_score > 0:
                    fig = go.Figure()
                    fig.add_trace(go.Bar(
                        name="Heuristic Rules",
                        x=[heuristic_score],
                        y=["Score Breakdown"],
                        orientation="h",
                        marker_color=SB_LIGHT_BLUE,
                    ))
                    fig.add_trace(go.Bar(
                        name="Neural Network",
                        x=[nn_score],
                        y=["Score Breakdown"],
                        orientation="h",
                        marker_color=SB_ACCENT,
                    ))
                    fig.update_layout(
                        barmode="stack",
                        height=100,
                        margin=dict(l=0, r=0, t=10, b=0),
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                        showlegend=True,
                        legend=dict(orientation="h", y=-0.5, font=dict(size=11)),
                        xaxis=dict(range=[0, 100], showgrid=False),
                        yaxis=dict(showgrid=False),
                    )
                    st.plotly_chart(fig, use_container_width=True)

    st.markdown('</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
# PAGE: ML PREDICTOR
# ─────────────────────────────────────────────────────────────────
elif page == "ML Predictor":

    st.markdown('<div class="section-card"><div class="section-title">Neural Network Transaction Predictor</div>', unsafe_allow_html=True)
    st.markdown(f"""
    <div style="font-size:13px; color:{SB_GREY}; margin-bottom:20px;">
        This tool uses the neural network directly to predict whether a single transaction's
        characteristics match the behaviour of a money mule operation. It analyses
        transaction amount, speed, chain depth, repetition, and circular patterns.
    </div>
    """, unsafe_allow_html=True)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown(f'<div style="font-size:13px; font-weight:700; color:{SB_BLUE}; margin-bottom:12px;">Transaction Details</div>', unsafe_allow_html=True)
        amount_received = st.number_input(
            "Amount Received (R)",
            min_value=0.0, value=15000.0, step=500.0,
            help="How much money came into this account in the transaction",
        )
        amount_sent = st.number_input(
            "Amount Sent Out (R)",
            min_value=0.0, value=14800.0, step=500.0,
            help="How much was sent out shortly after receiving. High value = suspicious.",
        )
        time_gap = st.number_input(
            "Time Gap Between Receive and Send (minutes)",
            min_value=0.0, value=3.0, step=1.0,
            help="Lower = more suspicious. Mule accounts move money within minutes.",
        )

    with col2:
        st.markdown(f'<div style="font-size:13px; font-weight:700; color:{SB_BLUE}; margin-bottom:12px;">Behavioural Flags</div>', unsafe_allow_html=True)
        path_step = st.slider(
            "Chain Depth (how many accounts has this money passed through)",
            min_value=1, max_value=10, value=3,
            help="Deeper chains are more suspicious.",
        )
        repeated_tx = st.slider(
            "Number of Repeated Similar Transactions",
            min_value=0, max_value=10, value=2,
            help="Repeated same-amount transactions are a major red flag.",
        )
        circular = st.selectbox(
            "Circular Pattern Detected",
            options=[0, 1],
            format_func=lambda x: "Yes - money returned to a known account" if x == 1 else "No circular pattern",
            help="Money returning to an account it came from is a strong indicator of mule activity.",
        )

    if st.button("Run Neural Network Prediction"):
        with st.spinner("Analysing transaction..."):
            result = api_post("/ml/predict", {
                "amount_received": amount_received,
                "time_gap_mins": time_gap,
                "path_step": path_step,
                "repeated_tx": repeated_tx,
                "circular_detected": circular,
                "amount_sent": amount_sent,
            })
        if result:
            is_mule = result.get("is_mule", False)
            confidence = result.get("confidence", 0)
            probability = result.get("probability", 0)
            source = result.get("source", "")

            if is_mule:
                st.markdown(f"""
                <div style="background:#FDECEA; border:2px solid {SB_RED}; border-radius:10px;
                    padding:20px 24px; margin-top:16px;">
                    <div style="font-size:20px; font-weight:800; color:{SB_RED}; margin-bottom:6px;">
                        FRAUD DETECTED
                    </div>
                    <div style="font-size:14px; color:#7B241C;">
                        This transaction shows strong mule account characteristics.
                        Probability: <strong>{probability:.0%}</strong> |
                        Confidence: <strong>{confidence:.0%}</strong>
                    </div>
                    <div style="font-size:12px; color:#922B21; margin-top:8px;">
                        Recommendation: Flag this transaction immediately and run a full chain trace
                        via the Report Fraud page.
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown(f"""
                <div style="background:#E9F7EF; border:2px solid {SB_GREEN}; border-radius:10px;
                    padding:20px 24px; margin-top:16px;">
                    <div style="font-size:20px; font-weight:800; color:{SB_GREEN}; margin-bottom:6px;">
                        NORMAL
                    </div>
                    <div style="font-size:14px; color:#145A32;">
                        This transaction does not show significant mule account characteristics.
                        Probability: <strong>{probability:.0%}</strong> |
                        Confidence: <strong>{confidence:.0%}</strong>
                    </div>
                </div>
                """, unsafe_allow_html=True)

            # Probability bar
            fig = go.Figure(go.Bar(
                x=[probability * 100],
                y=["Mule Probability"],
                orientation="h",
                marker_color=SB_RED if is_mule else SB_GREEN,
            ))
            fig.add_vline(x=50, line_dash="dash", line_color=SB_GREY, line_width=2)
            fig.update_layout(
                height=90,
                margin=dict(l=0, r=0, t=8, b=0),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(range=[0, 100], ticksuffix="%", showgrid=True, gridcolor=SB_GREY_LIGHT),
                yaxis=dict(showgrid=False),
            )
            st.plotly_chart(fig, use_container_width=True)
            st.caption(f"Model source: {source}")

    st.markdown('</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
# PAGE: ADMIN PANEL
# ─────────────────────────────────────────────────────────────────
elif page == "Admin Panel":

    st.markdown(f"""
    <div class="alert-info">
        Admin actions are logged for POPIA compliance. All fund releases require
        a valid admin ID and reason.
    </div>
    """, unsafe_allow_html=True)

    tab1, tab2, tab3 = st.tabs(["Frozen Funds", "Release Funds", "Auto-Flag Scan"])

    with tab1:
        st.markdown('<div class="section-card"><div class="section-title">All Frozen Funds</div>', unsafe_allow_html=True)
        data = api_get("/admin/frozen/all")
        if data and data.get("frozen_funds"):
            df = pd.DataFrame(data["frozen_funds"])
            show_cols = [c for c in ["account_number","account_holder","phone_number","frozen_amount","status","created_at"] if c in df.columns]
            df_show = df[show_cols].copy()
            if "frozen_amount" in df_show.columns:
                df_show["frozen_amount"] = df_show["frozen_amount"].apply(lambda x: f"R {x:,.2f}")
            df_show.columns = [c.replace("_", " ").title() for c in show_cols]
            st.dataframe(df_show, use_container_width=True, hide_index=True)

            # Chart
            if "frozen_amount" in df.columns:
                fig = px.bar(
                    df.head(10),
                    x="account_number",
                    y="frozen_amount",
                    color_discrete_sequence=[SB_BLUE],
                    labels={"account_number": "Account", "frozen_amount": "Frozen Amount (R)"},
                )
                fig.update_layout(
                    height=280,
                    margin=dict(l=0, r=0, t=10, b=0),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    xaxis=dict(showgrid=False),
                    yaxis=dict(gridcolor=SB_GREY_LIGHT),
                )
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.markdown('<div class="alert-info">No frozen funds currently recorded.</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    with tab2:
        st.markdown('<div class="section-card"><div class="section-title">Release Frozen Funds</div>', unsafe_allow_html=True)
        with st.form("release_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                rel_txn  = st.text_input("Original Transaction Reference", placeholder="TXN...")
                rel_acct = st.text_input("Account Number", placeholder="ACC...")
            with col2:
                rel_admin = st.text_input("Admin ID", placeholder="Your admin identifier")
                rel_approved = st.checkbox("I have reviewed this case and approve the release")

            submitted = st.form_submit_button("Release Funds")
            if submitted:
                if not rel_txn or not rel_acct or not rel_admin:
                    st.markdown('<div class="alert-danger">All fields are required for audit purposes.</div>', unsafe_allow_html=True)
                elif not rel_approved:
                    st.markdown('<div class="alert-danger">You must confirm approval before releasing funds.</div>', unsafe_allow_html=True)
                else:
                    result = api_post("/fraud/release", {
                        "transaction_ref": rel_txn,
                        "account_number": rel_acct,
                        "admin_approved": True,
                        "admin_id": rel_admin,
                    })
                    if result:
                        if result.get("status") == "released":
                            st.markdown(f'<div class="alert-success">Funds released: {format_rand(result.get("released_amount", 0))}</div>', unsafe_allow_html=True)
                        else:
                            st.markdown(f'<div class="alert-info">{result.get("message","Pending review.")}</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    with tab3:
        st.markdown('<div class="section-card"><div class="section-title">Automated Suspicious Account Scan</div>', unsafe_allow_html=True)
        st.markdown(f"""
        <div style="font-size:13px; color:{SB_GREY}; margin-bottom:16px;">
            Run the risk scoring engine across all accounts. Accounts scoring above 70
            will be automatically flagged for investigation.
        </div>
        """, unsafe_allow_html=True)

        if st.button("Run Full Account Scan"):
            with st.spinner("Scanning all accounts. This may take a moment..."):
                result = api_post("/admin/auto-flag", {})
            if result is not None:
                flagged = result.get("auto_flagged_accounts", [])
                if flagged:
                    st.markdown(f'<div class="alert-danger">{len(flagged)} high-risk account(s) flagged.</div>', unsafe_allow_html=True)
                    df_flagged = pd.DataFrame(flagged)
                    st.dataframe(df_flagged, use_container_width=True, hide_index=True)
                else:
                    st.markdown('<div class="alert-success">Scan complete. No high-risk accounts detected at this time.</div>', unsafe_allow_html=True)

        st.markdown('</div>', unsafe_allow_html=True)
