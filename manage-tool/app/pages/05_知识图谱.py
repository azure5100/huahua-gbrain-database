"""知识图谱：gbrain 页面之间的 typed 链接网络可视化。"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import math
import streamlit as st
import plotly.graph_objects as go
import networkx as nx
from utils.db import connected, query
from utils.styles import inject

st.set_page_config(page_title="知识图谱 · huahua-gbrain", page_icon="🕸", layout="wide")
inject()

st.markdown('<div class="hero"><h1>🕸 知识图谱</h1><p>gbrain 页面之间的 typed 链接网络 —— 按中心节点查看多跳链路</p></div>', unsafe_allow_html=True)

if not connected():
    st.error("数据库未运行（127.0.0.1:5433）——请回主页面点「▶ 启动」")
    st.stop()


@st.cache_data(ttl=60)
def load_data():
    nodes = query("SELECT id, slug, type, title FROM pages WHERE deleted_at IS NULL")
    links = query("""SELECT l.from_page_id AS src, l.to_page_id AS dst, l.link_type, COALESCE(l.context,'') AS context
                     FROM links l JOIN pages a ON a.id=l.from_page_id JOIN pages b ON b.id=l.to_page_id
                     WHERE a.deleted_at IS NULL AND b.deleted_at IS NULL""")
    return nodes, links


nodes, links = load_data()
id2node = {n["id"]: n for n in nodes}
slug2id = {n["slug"]: n["id"] for n in nodes}

G = nx.DiGraph()
for n in nodes:
    G.add_node(n["id"], slug=n["slug"], type=n["type"] or "?", title=n["title"] or "")
# 合并重复 (src,dst) 的 link_type
edge_map = {}
for l in links:
    if l["src"] == l["dst"]:
        pass
    k = (l["src"], l["dst"])
    e = edge_map.setdefault(k, {"types": [], "context": []})
    if l["link_type"] not in e["types"]:
        e["types"].append(l["link_type"])
    if l["context"] and len(e["context"]) < 3:
        e["context"].append(l["context"])
for (a, b), e in edge_map.items():
    G.add_edge(a, b, link_types=e["types"], context=" | ".join(e["context"]))

# 统计
und = G.to_undirected()
deg = dict(und.degree())
top_nodes = sorted(deg.items(), key=lambda kv: -kv[1])[:15]

c1, c2, c3, c4 = st.columns(4)
c1.metric("页面节点", G.number_of_nodes())
c2.metric("有链接节点", sum(1 for v in deg.values() if v > 0))
c3.metric("链接边数", G.number_of_edges())
c4.metric("连通分量", nx.number_connected_components(und) if G.number_of_nodes() else 0)

st.markdown('<div class="sec">选择中心节点</div>', unsafe_allow_html=True)
default_slug = "on-device-local-llm-hub" if "on-device-local-llm-hub" in slug2id else (top_nodes[0][0] and id2node[top_nodes[0][0]]["slug"])
top_slugs = [id2node[i]["slug"] for i, _ in top_nodes]
options = ["（输入 slug）"] + top_slugs
pick = st.selectbox("快速选择（按链接度 Top 15）", options, index=0)
center = st.text_input("中心页面 slug", value=(default_slug if pick == options[0] else pick))
c1, c2, c3 = st.columns([1, 1, 2])
with c1:
    hops = st.selectbox("跳数 (hops)", [1, 2, 3], index=1)
with c2:
    show_text = st.checkbox("显示节点名", value=True)
with c3:
    st.write("")
    if st.button("🔄 刷新数据", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

center = (center or "").strip()
if center not in slug2id:
    st.warning(f"找不到页面 `{center}`。请从上面的 Top 15 里选，或输入存在的 slug。")
    st.stop()
cid = slug2id[center]

# BFS 子图（无向）
tree = nx.bfs_tree(und, cid, depth_limit=hops)
sub_ids = set(tree.nodes())
sub_nodes = [i for i in sub_ids]
sub_edges = [(a, b) for (a, b) in G.edges() if a in sub_ids and b in sub_ids]
sub = G.subgraph(sub_ids).copy()
st.caption(f"中心: **{center}** · {hops} 跳内 {len(sub_nodes)} 个节点 / {len(sub_edges)} 条链接" + (" ⚠ 节点较多，建议降低跳数" if len(sub_nodes) > 120 else ""))

# 布局
if len(sub_nodes) == 1:
    pos = {sub_nodes[0]: (0.0, 0.0)}
else:
    pos = nx.spring_layout(sub.to_undirected(), seed=42, k=1.6 / math.sqrt(len(sub_nodes)), iterations=80)

TYPE_COLORS = {"concept": "#60a5fa", "report": "#34d399", "research": "#a78bfa", "note": "#fbbf24", "guide": "#f97316", "incident-report": "#f87171", "": "#94a3b8"}
TYPE_COLORS.setdefault("other", "#38bdf8")
LINK_COLORS = {"related": "#64748b", "family": "#a78bfa", "indexes": "#60a5fa", "documents": "#34d399", "fixed_by": "#f87171", "root_cause_of": "#f97316", "same_project_fix": "#fbbf24", "deployed_by": "#22d3ee"}

fig = go.Figure()

# 边
edge_x, edge_y, edge_txt = [], [], []
for (a, b) in sub_edges:
    x0, y0 = pos[a]; x1, y1 = pos[b]
    edge_x += [x0, x1, None]; edge_y += [y0, y1, None]
    lt = ",".join(G.edges[a, b].get("link_types", []))
    edge_txt.append(f"{id2node[a]['slug']} → {id2node[b]['slug']} [{lt}]")
fig.add_trace(go.Scatter(
    x=edge_x, y=edge_y, mode="lines",
    line=dict(width=1.5, color="rgba(148,163,184,0.55)"),
    hoverinfo="text", text=edge_txt,
    name="links",
))

# 节点
nx_, ny_, texts, hovers, sizes, colors = [], [], [], [], [], []
for i in sub_nodes:
    x, y = pos[i]
    n = id2node[i]
    nx_.append(x); ny_.append(y)
    texts.append(n["slug"][:36] if show_text else "")
    hovers.append(f"<b>{n['slug']}</b><br>type: {n['type']}<br>{n['title'] or ''}<br>链接度: {deg.get(i, 0)}")
    sizes.append(10 + min(18, deg.get(i, 0) * 1.5))
    colors.append(TYPE_COLORS.get(n["type"] or "", TYPE_COLORS["other"]))
fig.add_trace(go.Scatter(
    x=nx_, y=ny_, mode="markers+text", text=texts, textposition="top center",
    textfont=dict(size=9, color="#cbd5e1"),
    hovertext=hovers, hoverinfo="text",
    marker=dict(size=sizes, color=colors, line=dict(width=1, color="#0f172a")),
    name="pages",
))
fig.update_layout(
    template="plotly_dark",
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    showlegend=False, height=680,
    margin=dict(l=10, r=10, t=10, b=10),
    xaxis=dict(visible=False), yaxis=dict(visible=False),
    hovermode="closest",
)
st.plotly_chart(fig, use_container_width=True)

# 图例
leg = " ".join(f'<span style="display:inline-block;margin-right:12px;font-size:12px"><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:{c};margin-right:4px"></span>{t}</span>' for t, c in TYPE_COLORS.items() if t not in ("", "other"))
st.markdown(leg, unsafe_allow_html=True)

st.markdown('<div class="sec">链接明细（当前子图）</div>', unsafe_allow_html=True)
rows = []
for (a, b) in sub_edges:
    e = G.edges[a, b]
    rows.append({
        "from": id2node[a]["slug"],
        "→": "→",
        "to": id2node[b]["slug"],
        "type": ",".join(e.get("link_types", [])),
        "context": (e.get("context") or "")[:160],
    })
if rows:
    st.dataframe(rows, use_container_width=True, hide_index=True, height=min(420, 40 + 28 * len(rows)))
else:
    st.info("该子图没有链接边")

st.markdown('<div class="sec">高度数节点 Top 15（图谱主干）</div>', unsafe_allow_html=True)
top_rows = [{"slug": id2node[i]["slug"], "type": id2node[i]["type"], "链接度": d} for i, d in top_nodes]
st.dataframe(top_rows, use_container_width=True, hide_index=True)
