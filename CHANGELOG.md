# Changelog

## 1.0.0 — 2026-12-29

首个正式版本：**gbrain 存储从 PGLite 迁移到 PostgreSQL 16**（huahua-gbrain-database）。

### Added

- **便携 PostgreSQL 16 运行时**（`pg\`，`pgvector 1.0.0`，扩展 `vector` / `pg_trgm` / `pgcrypto`）+ gbrain schema（46 migrations）
- **数据迁移 / 同步脚本**：`scripts/migrate-pglite-to-pg.mjs`、`scripts/sync-pglite-to-pg.mjs`（含 pages.compiled_truth 逐行容错）、`scripts/restore-pg-to-pglite.mjs`
- **生命周期 CLI**：`tools/gbrain-ctl.mjs` —— `status / start / stop / restart / backup / health / logs / dash / dash-start / dash-stop / dash-status / autostart-status`
- **可视化面板（Node，8787）**：`tools/gbrain-dash.mjs` + `tools/dashboard.html`（手动刷新，无自动轮询）
- **Streamlit 管理台（8520）**：`manage-tool/`（主页面 + 数据库监控 / 数据浏览 / 备份与日志 / 运维工具 / 知识图谱 共 6 页，Hermes 深色主题）
- **备份与体检**：`scripts/backup-pg.ps1`（pg_dump -Fc，保留 14 份，每日 21:30）；`scripts/healthcheck.ps1`（每日 09:10）
- **开机自启**：`huahua-gbrain-pg-start.cmd`（PG）、`huahua-gbrain-dash-start.cmd`（Node 面板）
- **报告**：`MIGRATION_REPORT.md`、`reports/SYNC_REPORT_20261229.md`
- **gbrain 命令习惯保留**：`bin/gbrain.cmd`（同一套 `gbrain <cmd>`，USERPROFILE 隔离到 `home\`）

### Security / Privacy

- 本仓库**只含程序代码、运维脚本与通用文档**；**不含任何本地数据库内容**（页面正文、chunks/embedding、链接/标签数据、备份 dump、home 配置、日志）。
- 上述个人数据在 `.gitignore` 中被排除：`pg/data/`、`home/`、`backups/`、`logs/`、`_tmp/`、`*.dump`、`*.log`；Release 也不附带任何数据文件。

### Known notes

- `pg/`（bin/lib/share/data）为机器本地运行时目录，不随仓库分发；换机可用 `scripts/bootstrap-runtime.ps1` 重建运行时 + pgvector。
- trust 认证仅限 `127.0.0.1`；便携 PG 不是 Windows 服务，登录时由 Startup cmd 启动。
