# huahua-gbrain-database

> **v1.0.0**（2026-12-29） · [CHANGELOG](CHANGELOG.md)

把个人知识库 **gbrain** 的存储后端从 **PGLite（单进程 WASM）** 迁移到 **PostgreSQL 16** 的新项目。
目标：根治 PGLite 并发写/强杀/备份断档导致的反复损坏（第 4 次：7/6 → 8/10 → 8/30 → 12/25），
同时**完全保留 gbrain 的命令习惯**（`get / put / query / link / embed / stats ...` 原样可用）。

> 观察期：**默认 `gbrain`（`~/.gbrain` → PGLite）仍是 agent 接口**，本项目的新库是并行实例（端口 5433）。
> 验证完毕后再把 agent 入口切过来（见文末切换步骤）。

## 目录

```
E:\huahua-gbrain-database\
├─ bin\gbrain.cmd              # 同一套命令的 wrapper → 指向本项目 home + PostgreSQL 5433
├─ home\.gbrain\config.json    # 本项目独立配置（engine: postgres, database_url, embedding 配置）
├─ scripts\
│   ├─ start-pg.ps1            # 启动便携 PostgreSQL 16 实例（端口 5433）
│   ├─ stop-pg.ps1             # 优雅停止
│   ├─ status-pg.ps1           # pg_isready 状态
│   ├─ backup-pg.ps1           # 每日 pg_dump -Fc 备份（保留 14 份 + pg_restore -l 校验）
│   ├─ healthcheck.ps1         # 每日体检（PG 存活 / gbrain 可读 / 页数 / 备份新鲜度）
│   ├─ migrate-pglite-to-pg.mjs# 数据迁移脚本（PGLite 快照 → PostgreSQL）
│   ├─ explore-schema.mjs      # 两端 schema 对照工具
│   └─ bootstrap-runtime.ps1   # 换机时重建 pg\ 运行时 + pgvector
├─ pg\                         # 便携 PostgreSQL 16 运行时（bin/lib/share/data，均不入 git）
├─ backups\                    # gbrain-YYYYMMDD-HHMMSS.dump（pg_dump 产物）
├─ logs\                       # pg.log / backup.log / healthcheck.log
├─ reports\                    # 迁移报告等
└─ MIGRATION_REPORT.md         # 本次迁移报告
```

## 端口与连接

| 项 | 值 |
|---|---|
| 主机/端口 | `127.0.0.1:5433`（避开系统自带 PostgreSQL 服务 5432） |
| 库 / 用户 | `gbrain` / `huahua_admin`（本地 trust 认证，仅监听 127.0.0.1） |
| 认证方式 | `initdb -A trust` → 本机免密；**不监听外网** |
| gbrain URL | `postgresql://huahua_admin@127.0.0.1:5433/gbrain` |

## 常用命令

```powershell
# 启动 / 停止 PostgreSQL 实例
powershell -ExecutionPolicy Bypass -File scripts\start-pg.ps1
powershell -ExecutionPolicy Bypass -File scripts\stop-pg.ps1
powershell -ExecutionPolicy Bypass -File scripts\status-pg.ps1

# 用 gbrain 的命令（习惯不变）操作新库：
E:\huahua-gbrain-database\bin\gbrain.cmd stats
E:\huahua-gbrain-database\bin\gbrain.cmd get on-device-local-llm-hub
E:\huahua-gbrain-database\bin\gbrain.cmd query "GDRCopy BAR1 写合并映射"

# 备份 / 体检
powershell -ExecutionPolicy Bypass -File scripts\backup-pg.ps1
powershell -ExecutionPolicy Bypass -File scripts\healthcheck.ps1
```

> wrapper 原理：只设置 `USERPROFILE=E:\huahua-gbrain-database\home` 再调原 `gbrain.exe`
> （因为 gbrain 的 `GBRAIN_HOME` 在 Windows 上有 `startsWith('/')` 的 bug，改用 USERPROFILE 覆盖 homedir）。
> 注意：**不要**在当前 PowerShell 会话里全局改 `$env:USERPROFILE`，会影响其它程序；wrapper 内部已隔离。

## 观察期后：切换 agent 接口的步骤

1. 确认旧库无新写入（停/冻结 agent 写入）
2. 重新跑迁移拿最新快照：`node scripts\migrate-pglite-to-pg.mjs --execute`
   （先 `cp -r ~/.gbrain/brain.pglite E:\huahua-gbrain-database\_tmp\pglite-snapshot`，脚本会整表重灌）
3. 验证：`bin\gbrain.cmd stats`（页数/嵌入覆盖率与旧库对齐）、`query`、`get`、`put` 各测一遍
4. 把 agent 的 gbrain 入口换成 wrapper（PATH 前置 `E:\huahua-gbrain-database\bin`，或直接调用 `bin\gbrain.cmd`）
5. 旧 `~/.gbrain\brain.pglite` 保留只读 ≥2 周；同时停用/改写旧的夜间 maintenance 脚本（`claude-maintain.ps1`）

## 故障恢复（PostgreSQL 版）

```powershell
# 1) 看状态
scripts\status-pg.ps1
# 2) 起不来 → 看日志 logs\pg.log / 数据目录 pg\data\postmaster.pid
# 3) 恢复最近备份（先停服务）
scripts\stop-pg.ps1
.\pg\bin\pg_restore.exe -h 127.0.0.1 -p 5433 -U huahua_admin -d gbrain --clean --if-exists backups\<file>.dump
scripts\start-pg.ps1
```

## 已知限制

- `pg\` 运行时是从本机 `C:\Program Files\PostgreSQL\16` 拷的便携副本（非服务，需 `start-pg.ps1` 启动）。
- pgvector 用的是社区 Windows 构建 `vector.v1.0.0-pg16.zip`（andreiramani/pgvector_pgsql_windows）。
- 认证为本地 trust（仅 127.0.0.1），适合个人机器；若暴露网络需改 `pg_hba.conf` + 密码。
- 迁移时源 PGLite 快照有历史脏数据（`ingest_log` 重复 id 1 条、`tags` 重复 15 条），已去重/重分配 id（详见 `MIGRATION_REPORT.md`）。

*详细报告见 [MIGRATION_REPORT.md](MIGRATION_REPORT.md)*


## 生命周期管理工具 + 可视化面板（2026-12-29）

### `tools/gbrain-ctl.mjs`（零依赖 Node CLI）

```bash
node tools/gbrain-ctl.mjs status          # 服务状态 + gbrain 指标 + 最新备份
node tools/gbrain-ctl.mjs start|stop|restart
node tools/gbrain-ctl.mjs backup          # 调 scripts\backup-pg.ps1
node tools/gbrain-ctl.mjs health          # 调 scripts\healthcheck.ps1
node tools/gbrain-ctl.mjs logs [pg|backup|health|dash] [N]
node tools/gbrain-ctl.mjs dash            # 前台运行面板
node tools/gbrain-ctl.mjs dash-start [--port 8787]   # 后台运行面板（写 logs\dash.pid）
node tools/gbrain-ctl.mjs dash-stop|dash-status
node tools/gbrain-ctl.mjs autostart-status          # 查看自启/计划任务
```

### `tools/gbrain-dash.mjs` + `tools/dashboard.html`（可视化面板）

```bash
node tools/gbrain-ctl.mjs dash-start   # → http://127.0.0.1:8787/
```

- 仅监听 `127.0.0.1`；自动刷新 3s（页面可勾选关闭）；无外部 CDN 依赖，离线可用
- 展示：运行状态/启动时间/Uptime、端口、DB 大小、连接数、缓存命中；Pages/Chunks/Embedded 覆盖率/Links/Tags/Timeline；页面类型分布；最近更新页面；表大小 Top8；备份列表（>26h 告警）；pg/backup/healthcheck 日志尾部；趋势 sparkline（pages/chunks/links 最近采样）
- 按钮：启动 / 停止 / 重启 / 备份 / 体检（POST `/api/action`，内部调 gbrain-ctl）
- API：`GET /api/status`（单次 psql 查询 ~1s）、`POST /api/action`
- 自启：Startup 文件夹 `huahua-gbrain-dash-start.cmd` → dash-start（登录时起面板）
- 安全：只绑 127.0.0.1，无认证（本机用即可，别暴露外网）

> 桌面版 Streamlit 管理工具（`C:\Users\cosmo\Desktop\huahua-gbrain管理工机具`）的源码在仓库 `manage-tool/` 中同步一份。

## 隐私声明

本仓库**只包含程序代码、运维脚本与通用文档**，**不包含任何本地数据库内容**（页面正文、chunks/embedding、链接/标签数据、备份 dump、home 配置、日志）。
这些属于个人信息，已被 `.gitignore` 排除（`pg/data/`、`home/`、`backups/`、`logs/`、`_tmp/`、`*.dump`、`*.log`）；Release 也不附带数据。
