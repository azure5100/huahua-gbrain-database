import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
"""数据浏览：搜索 / 阅读 gbrain 页面。"""
import streamlit as st
from utils.db import connected, query, query_one
from utils.styles import inject

st.set_page_config(page_title="数据浏览 · huahua-gbrain", page_icon="🔍", layout="wide")
inject()

st.markdown('<div class="hero"><h1>🔍 数据浏览</h1><p>搜索 gbrain 页面，查看正文 / 标签 / 链接 / 分块</p></div>', unsafe_allow_html=True)

if not connected():
    st.error("数据库未运行（127.0.0.1:5433）——请回主页面点「▶ 启动」")
    st.stop()

kw = st.text_input("搜索（slug / 标题 / 正文关键字，留空看最近）", placeholder="例如: GDRCopy / LOON / 投机解码")
if kw and kw.strip():
    k = "%" + kw.strip() + "%"
    rows = query("""SELECT id, slug, type, title, to_char(updated_at,'MM-DD HH24:MI') AS updated
                    FROM pages WHERE deleted_at IS NULL
                      AND (slug ILIKE %s OR title ILIKE %s OR compiled_truth ILIKE %s)
                    ORDER BY updated_at DESC LIMIT 50""", (k, k, k))
else:
    rows = query("""SELECT id, slug, type, title, to_char(updated_at,'MM-DD HH24:MI') AS updated
                    FROM pages WHERE deleted_at IS NULL ORDER BY updated_at DESC LIMIT 50""")

st.caption(f"共 {len(rows)} 条（最多显示 50 条）")
if not rows:
    st.info("没有匹配的页面")
    st.stop()

st.dataframe(rows, use_container_width=True, hide_index=True)

options = [r["slug"] for r in rows]
col1, col2 = st.columns([3, 1])
with col1:
    slug = st.selectbox("选择页面查看", options)
with col2:
    st.write("")
    st.write("")
    show = st.button("📖 打开")

if slug:
    pg = query_one("""SELECT id, slug, type, title, compiled_truth, timeline, frontmatter,
                             to_char(created_at,'YYYY-MM-DD HH24:MI') AS created,
                             to_char(updated_at,'YYYY-MM-DD HH24:MI') AS updated
                      FROM pages WHERE slug=%s AND deleted_at IS NULL""", (slug,))
    if not pg:
        st.warning("页面不存在或已删除")
        st.stop()
    st.markdown("---")
    st.markdown(f"### {pg.get('title') or slug}")
    c1, c2, c3, c4 = st.columns(4)
    c1.caption(f"slug: `{pg['slug']}`")
    c2.caption(f"type: `{pg.get('type')}`")
    c3.caption(f"created: {pg.get('created')}")
    c4.caption(f"updated: {pg.get('updated')}")

    body = pg.get("compiled_truth") or ""
    st.caption(f"正文 {len(body):,} 字符" + ("（仅显示前 20000 字符）" if len(body) > 20000 else ""))
    st.markdown(body[:20000])

    tags = query("SELECT tag FROM tags WHERE page_id=%s ORDER BY tag", (pg["id"],))
    links = query("""SELECT '→ ' || p2.slug AS rel, l.link_type FROM links l JOIN pages p2 ON p2.id=l.to_page_id WHERE l.from_page_id=%s
                     UNION ALL SELECT '← ' || p1.slug, l.link_type FROM links l JOIN pages p1 ON p1.id=l.from_page_id WHERE l.to_page_id=%s LIMIT 30""",
                  (pg["id"], pg["id"]))
    chunks = query("""SELECT chunk_index, length(chunk_text) AS len, chunk_source,
                             CASE WHEN embedding IS NULL THEN 'no' ELSE 'yes' END AS embedded
                      FROM content_chunks WHERE page_id=%s ORDER BY chunk_index LIMIT 12""", (pg["id"],))
    c1, c2 = st.columns(2)
    with c1:
        st.caption(f"标签（{len(tags)}）")
        st.markdown(" · ".join(f"`{t['tag']}`" for t in tags) or "（无）")
        st.caption(f"链接（{len(links)}）")
        st.dataframe(links, use_container_width=True, hide_index=True) if links else st.caption("（无）")
    with c2:
        st.caption(f"分块（前 12 个）")
        st.dataframe(chunks, use_container_width=True, hide_index=True) if chunks else st.caption("（无分块）")
