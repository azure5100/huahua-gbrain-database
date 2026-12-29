"""Hermes 深色科技风（沿用 A 股复盘管理工具同款视觉）— Streamlit CSS + HTML 小组件."""

CSS = """
<style>
:root { --bg:#0f172a; --card:#1e293b; --line:#334155; --txt:#f8fafc; --muted:#94a3b8; --indigo:#6366f1; --violet:#8b5cf6; --green:#34d399; --orange:#f59e0b; --red:#f87171; }
.stApp { background: linear-gradient(135deg,#0f172a 0%,#1e1b4b 50%,#0f172a 100%) !important; color:#f8fafc !important; }
section[data-testid="stSidebar"] { background: #111827 !important; border-right:1px solid #1e293b; }
section[data-testid="stSidebar"] * { color:#e2e8f0; }
h1,h2,h3 { color:#f8fafc !important; }
.stCaption, .stApp caption, [data-testid="stCaptionContainer"] { color:#94a3b8 !important; }
.brand { text-align:center; padding:.6rem 0 .2rem; }
.brand .t { font-size:1.55rem; font-weight:800; background:linear-gradient(135deg,#6366f1 0%,#8b5cf6 100%); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
.brand .s { font-size:.78rem; color:#64748b; margin-top:2px; }
.pill { display:inline-block; padding:4px 12px; border-radius:999px; font-size:.8rem; border:1px solid #334155; margin:2px 0 6px; }
.pill.ok { color:#34d399; border-color:#065f46; background:#052e2b; }
.pill.bad { color:#f87171; border-color:#7f1d1d; background:#2a1215; }
.h-card { background:rgba(30,41,59,.72); border:1px solid #334155; border-radius:12px; padding:13px 16px; height:100%; }
.h-card .k { font-size:.78rem; color:#94a3b8; letter-spacing:.02em; }
.h-card .v { font-size:1.6rem; font-weight:800; color:#f8fafc; margin-top:2px; }
.h-card .s { font-size:.72rem; color:#64748b; margin-top:2px; }
.h-card .v.ok { color:#34d399; } .h-card .v.warn { color:#f59e0b; } .h-card .v.bad { color:#f87171; }
.hero { text-align:center; padding:1.6rem 1rem .6rem; }
.hero h1 { font-size:2.1rem; margin:0 0 .2rem; }
.hero p { color:#94a3b8; margin:0; }
.sec { margin:1.2rem 0 .4rem; font-size:.85rem; font-weight:700; color:#94a3b8; letter-spacing:.05em; text-transform:uppercase; }
div[data-testid="stMetricValue"] { color:#f8fafc; }
.stButton>button { background:#1e293b; color:#e2e8f0; border:1px solid #334155; border-radius:8px; }
.stButton>button:hover { border-color:#6366f1; color:#fff; }
div[data-testid="stExpander"] { background:rgba(30,41,59,.5); border:1px solid #334155; border-radius:10px; }
pre { background:#0b1220 !important; border:1px solid #1e293b; border-radius:8px; }
code { color:#c4b5fd; }
</style>
"""


def inject():
    import streamlit as st
    st.markdown(CSS, unsafe_allow_html=True)


def metric(label, value, sub="", cls=""):
    return (f'<div class="h-card"><div class="k">{label}</div>'
            f'<div class="v {cls}">{value}</div><div class="s">{sub}</div></div>')


def cards(items, cols=None):
    """items: list of dict(label,value,sub,cls) or tuple(label,value,sub,cls)"""
    import streamlit as st
    if cols is None:
        cols = len(items)
    cs = st.columns(cols)
    for i, it in enumerate(items):
        if isinstance(it, dict):
            html = metric(it.get("label"), it.get("value"), it.get("sub", ""), it.get("cls", ""))
        else:
            t = list(it) + [""] * 4
            html = metric(t[0], t[1], t[2] or "", t[3] or "")
        with cs[i % cols]:
            st.markdown(html, unsafe_allow_html=True)
