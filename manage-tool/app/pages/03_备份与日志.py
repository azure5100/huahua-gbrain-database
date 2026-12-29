import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
"""备份与日志：备份列表 / 立即备份 / 日志尾部。"""
import time
from pathlib import Path
import streamlit as st
from utils.db import connected
from utils.styles import inject
from utils.actions import ctl

st.set_page_config(page_title="备份与日志 · huahua-gbrain", page_icon="💾", layout="wide")
inject()

st.markdown('<div class="hero"><h1>💾 备份与日志</h1><p>pg_dump 备份列表 · 日志尾部 · 恢复指引</p></div>', unsafe_allow_html=True)

ROOT = Path(r"E:\huahua-gbrain-database")
BAK = ROOT / "backups"
LOGS = ROOT / "logs"

st.markdown('<div class="sec">备份</div>', unsafe_allow_html=True)
dumps = sorted(BAK.glob("gbrain-*.dump"), key=lambda p: p.stat().st_mtime, reverse=True) if BAK.exists() else []
c1, c2 = st.columns([1, 3])
with c1:
    if st.button("💾 立即备份", use_container_width=True):
        with st.spinner("pg_dump 中..."):
            ok, out = ctl("backup")
        (st.success if ok else st.error)(out.strip().splitlines()[-1] if out.strip() else ("备份成功" if ok else "备份失败"))
        st.rerun()
with c2:
    st.caption("备份目录: E:\\huahua-gbrain-database\\backups  (自动保留最近 14 份，每日 21:30 计划任务)")

if dumps:
    now = time.time()
    rows = []
    for p in dumps[:15]:
        stt = p.stat()
        rows.append({
            "文件名": p.name,
            "大小": f"{stt.st_size/1048576:.1f} MB",
            "时间": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stt.st_mtime)),
            "年龄(h)": round((now - stt.st_mtime) / 3600, 1),
        })
    st.dataframe(rows, use_container_width=True, hide_index=True)
else:
    st.info("还没有备份文件")

st.markdown('<div class="sec">恢复指引</div>', unsafe_allow_html=True)
st.code(r'''# 停数据库
node E:\huahua-gbrain-database\tools\gbrain-ctl.mjs stop
# 恢复（先确认备份文件）
E:\huahua-gbrain-database\pg\bin\pg_restore.exe -h 127.0.0.1 -p 5433 -U huahua_admin -d gbrain --clean --if-exists E:\huahua-gbrain-database\backups\<file>.dump
# 启动 + 验证
node E:\huahua-gbrain-database\tools\gbrain-ctl.mjs start
node E:\huahua-gbrain-database\tools\gbrain-ctl.mjs status''', language="bat")

st.markdown('<div class="sec">日志</div>', unsafe_allow_html=True)


def tail(name, n=40):
    p = LOGS / name
    if not p.exists():
        return []
    try:
        return p.read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
    except Exception as e:
        return [f"读取失败: {e}"]


for name in ["pg.log", "backup.log", "healthcheck.log"]:
    with st.expander(f"📄 logs/{name}", expanded=(name != "pg.log")):
        lines = tail(name, 40)
        st.code("\n".join(lines) if lines else "(空)")
