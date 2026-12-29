import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
"""数据库监控：服务信息 / 指标 / 分布 / 链接 / 标签。"""
import streamlit as st
from utils.db import connected, query, metrics, server_info
from utils.styles import inject, cards

st.set_page_config(page_title="数据库监控 · huahua-gbrain", page_icon="📊", layout="wide")
inject()

st.markdown('<div class="hero"><h1>📊 数据库监控</h1><p>PostgreSQL 16 实时状态与 gbrain 指标</p></div>', unsafe_allow_html=True)

if not connected():
    st.error("数据库未运行（127.0.0.1:5433）——请回主页面点「▶ 启动」")
    st.stop()

m, s = metrics(), server_info()
up_s = int(s.get("uptime_s") or 0)
cards([
    {"label": "运行时长", "value": f"{up_s//86400}d {(up_s%86400)//3600}h {(up_s%3600)//60}m", "sub": f"启动于 {s.get('started_at')}"},
    {"label": "DB 大小", "value": s.get("db_size"), "sub": f"PG {s.get('version')} · 端口 {s.get('port')}"},
    {"label": "连接数", "value": f"{s.get('conns')} / {s.get('max_conns')}", "sub": "当前库会话"},
    {"label": "缓存命中", "value": f"{s.get('cache_hit')}%", "sub": "shared buffers"},
], cols=4)

st.markdown('<div class="sec">gbrain 指标</div>', unsafe_allow_html=True)
pct = round(100 * (m.get("embedded") or 0) / (m.get("chunks") or 1))
cards([
    {"label": "Pages", "value": m.get("pages", 0), "sub": f"含软删共 {m.get('pages_total', 0)}"},
    {"label": "Chunks", "value": m.get("chunks", 0), "sub": f"Embedded {m.get('embedded', 0)}"},
    {"label": "嵌入覆盖率", "value": f"{pct}%", "cls": "ok" if pct >= 99 else "warn"},
    {"label": "Links", "value": m.get("links", 0)},
    {"label": "Tags", "value": m.get("tags", 0)},
    {"label": "Timeline", "value": m.get("timeline", 0)},
], cols=6)

st.markdown('<div class="sec">分布</div>', unsafe_allow_html=True)
c1, c2 = st.columns(2)
with c1:
    st.caption("页面类型分布")
    rows = query("SELECT type, count(*)::int AS count FROM pages WHERE deleted_at IS NULL GROUP BY type ORDER BY count DESC")
    if rows:
        st.bar_chart(data={r["type"]: r["count"] for r in rows}, height=280, use_container_width=True)
    else:
        st.info("无数据")
with c2:
    st.caption("Top 标签（出现次数）")
    rows = query("SELECT tag, count(*)::int AS count FROM tags GROUP BY tag ORDER BY count DESC LIMIT 12")
    if rows:
        st.bar_chart(data={r["tag"]: r["count"] for r in rows}, height=280, use_container_width=True)
    else:
        st.info("无数据")

c1, c2 = st.columns(2)
with c1:
    st.caption("链接类型")
    rows = query("SELECT link_type, count(*)::int AS count FROM links GROUP BY link_type ORDER BY count DESC")
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.info("无数据")
with c2:
    st.caption("表大小 Top 10")
    rows = query("""SELECT relname, pg_size_pretty(pg_total_relation_size(oid)) AS size,
                           pg_total_relation_size(oid)::bigint AS bytes
                    FROM pg_class WHERE relkind='r' AND relnamespace='public'::regnamespace
                    ORDER BY bytes DESC LIMIT 10""")
    st.dataframe([{"表": r["relname"], "大小": r["size"]} for r in rows], use_container_width=True, hide_index=True)

st.markdown('<div class="sec">最近更新页面</div>', unsafe_allow_html=True)
recent = query("""SELECT slug, type, title, to_char(updated_at,'YYYY-MM-DD HH24:MI') AS updated
                  FROM pages WHERE deleted_at IS NULL ORDER BY updated_at DESC LIMIT 20""")
st.dataframe(recent, use_container_width=True, hide_index=True)
st.caption("数据目录: " + str(s.get("data_dir")))
