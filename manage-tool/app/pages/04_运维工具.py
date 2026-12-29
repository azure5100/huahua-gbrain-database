import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
"""运维工具：启停控制 / 自启状态 / 命令手册。"""
import os
import subprocess
import streamlit as st
from utils.db import connected
from utils.styles import inject
from utils.actions import ctl, CTL

st.set_page_config(page_title="运维工具 · huahua-gbrain", page_icon="🛠", layout="wide")
inject()

st.markdown('<div class="hero"><h1>🛠 运维工具</h1><p>启动 / 停止 / 重启 / 备份 / 体检 / 自启状态</p></div>', unsafe_allow_html=True)

st.markdown('<div class="sec">数据库控制</div>', unsafe_allow_html=True)
c1, c2, c3, c4, c5 = st.columns(5)
actions = [("▶ 启动", "start"), ("■ 停止", "stop"), ("⟳ 重启", "restart"), ("💾 备份", "backup"), ("🩺 体检", "health")]
for col, (label, act) in zip([c1, c2, c3, c4, c5], actions):
    if col.button(label, use_container_width=True):
        with st.spinner(f"执行 {act} ..."):
            ok, out = ctl(act)
        st.session_state["opout"] = (act, ok, out)
        st.rerun()

if "opout" in st.session_state:
    act, ok, out = st.session_state["opout"]
    st.code(out or ("(无输出)" if ok else f"{act} 失败"), language="bash")

st.markdown('<div class="sec">当前状态</div>', unsafe_allow_html=True)
up = connected()
st.markdown(
    f'<span class="pill {"ok" if up else "bad"}">{"● 数据库运行中 (127.0.0.1:5433)" if up else "○ 数据库已停止"}</span>',
    unsafe_allow_html=True,
)

st.caption("开机自启与计划任务")
try:
    ps = r"""Get-ScheduledTask | Where-Object { $_.TaskName -like 'HuahuaGBrain*' } | ForEach-Object { '{0}  [{1}]' -f $_.TaskName, $_.State }"""
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    tasks = (r.stdout or "").strip() or "(无计划任务)"
    startup = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")
    cmds = [f for f in os.listdir(startup) if "huahua" in f.lower()] if os.path.isdir(startup) else []
    st.code("Startup: " + (", ".join(cmds) if cmds else "(无)") + "\n" + tasks)
except Exception as e:
    st.caption(f"读取失败: {e}")

st.markdown('<div class="sec">命令手册</div>', unsafe_allow_html=True)
st.code(r'''# 生命周期 CLI（也可以在桌面用 .bat）
node E:\huahua-gbrain-database\tools\gbrain-ctl.mjs status          # 状态
node E:\huahua-gbrain-database\tools\gbrain-ctl.mjs start|stop|restart
node E:\huahua-gbrain-database\tools\gbrain-ctl.mjs backup          # 每日 21:30 自动
node E:\huahua-gbrain-database\tools\gbrain-ctl.mjs health
node E:\huahua-gbrain-database\tools\gbrain-ctl.mjs logs pg 30
node E:\huahua-gbrain-database\tools\gbrain-ctl.mjs dash-status     # Node 实时面板 8787

# gbrain 命令（习惯不变）
E:\huahua-gbrain-database\bin\gbrain.cmd stats
E:\huahua-gbrain-database\bin\gbrain.cmd get on-device-local-llm-hub
E:\huahua-gbrain-database\bin\gbrain.cmd query "关键词"''', language="bash")

st.markdown('<div class="sec">其它</div>', unsafe_allow_html=True)
st.markdown("- 实时状态面板（自动刷新）: http://127.0.0.1:8787\n- 迁移报告: `E:\\huahua-gbrain-database\\MIGRATION_REPORT.md`\n- 同步报告: `E:\\huahua-gbrain-database\\reports\\SYNC_REPORT_20261229.md`")
