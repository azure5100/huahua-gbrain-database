# huahua-gbrain 管理工机具

参照 `C:\Users\cosmo\Desktop\股票账户监管\数据库项目`（A 股复盘 DB 管理工具）的形态做的 **huahua-gbrain-database（PostgreSQL 16 @ 127.0.0.1:5433）管理台**。
Hermes 深色科技风 · Streamlit 多页面 · 全部只读查询 + 通过 `gbrain-ctl` 做启停/备份/体检。

## 快速开始

双击 **`启动管理工具.bat`** → 自动确保 PG 已启动 → 打开 **http://127.0.0.1:8520**

- 若 8520 已在运行，不会重复启动，直接打开浏览器
- 其它 bat：
  - `停止数据库.bat` — `gbrain-ctl stop`
  - `重启数据库.bat` — `gbrain-ctl restart`
  - `备份数据库.bat` — `gbrain-ctl backup`（pg_dump -Fc）

## 页面

| 页面 | 内容 |
|---|---|
| 主页面 `app/Main.py` | 侧边栏启停/备份/体检按钮；Pages·Chunks·Embedded·Links·Tags·Timeline 指标卡；Uptime/缓存/最新备份；类型分布 & 表大小 Top8；最近更新页；页面导航 |
| 📊 数据库监控 | 服务信息（PG 版本/端口/Uptime/连接/缓存命中/DB 大小）；指标卡；页面类型分布；Top 标签；链接类型；表大小 Top10；最近 20 更新页 |
| 🔍 数据浏览 | 关键词搜索（slug/标题/正文）或最近 50 条 → 选页查看：正文 markdown、标签、链接（出/入）、分块（前 12 个，含 embedding 状态） |
| 💾 备份与日志 | pg_dump 备份列表（大小/时间/年龄）；立即备份按钮；恢复指引；pg.log / backup.log / healthcheck.log 尾部 |
| 🛠 运维工具 | 启动/停止/重启/备份/体检按钮 + 输出；当前状态；Startup 自启与计划任务；命令手册 |
| 🕸 知识图谱 | 以某页为中心的多跳链接网络（Plotly 交互图）：节点按类型着色/大小按链接度、悬停看 slug/title、链接明细表、Top15 高度数主干节点；输入 slug 或从 Top15 选中心 |

## 目录

```
huahua-gbrain管理工机具\
├─ 启动管理工具.bat / 停止数据库.bat / 重启数据库.bat / 备份数据库.bat
├─ app\
│  ├─ Main.py
│  ├─ pages\01_数据库监控.py / 02_数据浏览.py / 03_备份与日志.py / 04_运维工具.py
│  └─ utils\ db.py · actions.py · styles.py
└─ README.md
```

## 依赖（本机已具备）

- Streamlit 1.58 · psycopg2 2.9 · pandas 3 · Python 3.12（`C:\Users\cosmo\AppData\Local\Programs\Python\Python312`）
- 运维后端：`E:\huahua-gbrain-database\tools\gbrain-ctl.mjs`（node）+ `E:\huahua-gbrain-database\pg\bin\*`
- 数据库：huahua-gbrain-database（PostgreSQL 16，127.0.0.1:5433，库 `gbrain`，用户 `huahua_admin`，本地 trust）
- 另有实时自动刷新面板（Node）：http://127.0.0.1:8787 （`E:\huahua-gbrain-database\tools\gbrain-dash.mjs`）

## 备注

- 本工具**不直接写库**（只读 SQL）；所有变更动作（启停/备份/体检）都通过 `gbrain-ctl` 完成
- **无自动刷新**：Streamlit 页面只在交互时 rerun；Node 面板（8787）已改为手动刷新（刷新按钮）
- 主题：`.streamlit/config.toml` + CLI `--theme.*`（dark，Hermes 风格），数据表/图表/输入框统一深色底板
- 端口：Streamlit 8520（避开 A 股 8501 与 Node 面板 8787）
- 日志：`E:\huahua-gbrain-database\logs\streamlit-8520.*.log`
