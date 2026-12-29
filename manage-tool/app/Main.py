import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
"""huahua-gbrain 知识库管理台 — Streamlit 主入口（Hermes 深色科技风）"""
from pathlib import Path
import streamlit as st
from utils.db import connected, query, metrics, server_info
from utils.styles import inject, cards
from utils.actions import ctl

st.set_page_config(page_title="huahua-gbrain 管理台", page_icon="🐘", layout="wide", initial_sidebar_state="expanded")
inject()


def run_action(act: str):
    with st.spinner(f"执行 {act} ..."):
        ok, out = ctl(act)
    tail = (out.strip().splitlines() or [""])[-1]
    st.session_state["flash"] = ("ok" if ok else "err", f"{act}: {tail or ('成功' if ok else '失败')}")
    st.rerun()


with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="t">🐘 huahua-gbrain</div>'
        '<div class="s">PostgreSQL 16 · 5433 · gbrain 库</div></div>',
        unsafe_allow_html=True,
    )
    up = connected()
    st.markdown(
        f'<div style="text-align:center"><span class="pill {"ok" if up else "bad"}">'
        f'{"● 运行中" if up else "○ 已停止"}</span></div>',
        unsafe_allow_html=True,
    )
    c1, c2 = st.columns(2)
    if c1.button("▶ 启动", use_container_width=True):
        run_action("start")
    if c2.button("■ 停止", use_container_width=True):
        run_action("stop")
    c1, c2 = st.columns(2)
    if c1.button("⟳ 重启", use_container_width=True):
        run_action("restart")
    if c2.button("💾 备份", use_container_width=True):
        run_action("backup")
    if st.button("🩺 体检", use_container_width=True):
        run_action("health")
    st.caption("实时状态面板: http://127.0.0.1:8787")

flash = st.session_state.pop("flash", None)
if flash:
    (st.success if flash[0] == "ok" else st.error)(flash[1])

st.markdown(
    '<div class="hero"><h1>huahua-gbrain 管理台</h1>'
    '<p>PostgreSQL 16 · gbrain 知识库 · 生命周期管理 · 数据浏览 · 备份日志</p></div>',
    unsafe_allow_html=True,
)

if not up:
    st.error("数据库未运行（127.0.0.1:5433 连不上）。点左侧「▶ 启动」，或用下方运维工具页启动。")
    st.stop()

m = metrics()
s = server_info()
BACKUPS = Path(r"E:\huahua-gbrain-database\backups")
dumps = sorted(BACKUPS.glob("gbrain-*.dump"), key=lambda p: p.stat().st_mtime, reverse=True) if BACKUPS.exists() else []
latest = dumps[0] if dumps else None
age_h = ((latest.stat().st_mtime and (__import__("time").time() - latest.stat().st_mtime) / 3600) if latest else None)

cards([
    {"label": "Pages", "value": m.get("pages", 0), "sub": f"含软删共 {m.get('pages_total', 0)}"},
    {"label": "Chunks", "value": m.get("chunks", 0), "sub": f"嵌入 {m.get('embedded', 0)} ({round(100*m.get('embedded',0)/(m.get('chunks') or 1))}%)"},
    {"label": "Links", "value": m.get("links", 0), "sub": "typed links"},
    {"label": "Tags", "value": m.get("tags", 0), "sub": "distinct"},
    {"label": "Timeline", "value": m.get("timeline", 0), "sub": "entries"},
    {"label": "DB 大小", "value": s.get("db_size", "?"), "sub": f"连接 {s.get('conns')}/{s.get('max_conns')}"},
], cols=6)

st.markdown('<div class="sec">服务状态</div>', unsafe_allow_html=True)
up_s = int(s.get("uptime_s") or 0)
uptime = f"{up_s//86400}d {(up_s%86400)//3600}h {(up_s%3600)//60}m"
cards([
    {"label": "Uptime", "value": uptime, "sub": f"PG {s.get('version')} · 端口 {s.get('port')}"},
    {"label": "缓存命中", "value": f"{s.get('cache_hit')}%", "sub": "shared buffers hit"},
    {"label": "最新备份", "value": (latest.name if latest else "无"), "sub": (f"{age_h:.1f}h ago · {latest.stat().st_size/1048576:.1f} MB" if latest else "尚无备份")},
    {"label": "数据目录", "value": "–", "sub": str(s.get("data_dir", ""))},
], cols=4)

st.markdown('<div class="sec">知识库概览</div>', unsafe_allow_html=True)
types = query("SELECT type, count(*)::int AS count FROM pages WHERE deleted_at IS NULL GROUP BY type ORDER BY count DESC")
tables = query("""SELECT relname, pg_size_pretty(pg_total_relation_size(oid)) AS size,
                         pg_total_relation_size(oid)::bigint AS bytes
                  FROM pg_class WHERE relkind='r' AND relnamespace='public'::regnamespace
                  ORDER BY bytes DESC LIMIT 8""")
recent = query("""SELECT slug, type, to_char(updated_at,'MM-DD HH24:MI') AS updated
                  FROM pages WHERE deleted_at IS NULL ORDER BY updated_at DESC LIMIT 10""")

col1, col2 = st.columns(2)
with col1:
    st.caption("页面类型分布")
    if types:
        st.bar_chart(data={r["type"]: r["count"] for r in types}, height=260, use_container_width=True)
with col2:
    st.caption("表大小 Top 8")
    if tables:
        st.bar_chart(data={r["relname"]: r["bytes"] for r in tables}, height=260, use_container_width=True)

st.caption("最近更新页面")
st.dataframe(recent, use_container_width=True, hide_index=True)

st.markdown('<div class="sec">页面导航</div>', unsafe_allow_html=True)
nav = [
    ("pages/01_数据库监控.py", "📊 数据库监控", "服务状态、分布、标签、链接"),
    ("pages/02_数据浏览.py", "🔍 数据浏览", "搜索 / 阅读 gbrain 页面"),
    ("pages/03_备份与日志.py", "💾 备份与日志", "备份列表、日志尾部"),
    ("pages/04_运维工具.py", "🛠 运维工具", "启停 / 体检 / 自启 / 命令手册"),
    ("pages/05_知识图谱.py", "🕸 知识图谱", "页面链接网络 / 多跳链路"),
]
cols = st.columns(5)
for i, (page, label, help) in enumerate(nav):
    with cols[i % 5]:
        st.page_link(page, label=label, help=help, use_container_width=True)
