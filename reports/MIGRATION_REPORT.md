# 迁移报告 · huahua-gbrain-database

**日期**：2026-12-28 · **项目**：`E:\huahua-gbrain-database`
**目标**：执行《gbrain 持续运行保障方案》主方案 —— gbrain 存储后端从 PGLite 迁移到 PostgreSQL 16，保留 gbrain 原有命令与习惯，观察期 agent 接口仍用原 gbrain（PGLite）。

---

## 1. 背景

- 2026 年 gbrain 发生 **4 次同类故障**（PGLite WASM `Aborted()` / WAL 损坏）：7/6 → 8/10 → 8/30 → 12/25。
- 12/25 事故复盘（`handoff-on-device-llm-kb`）：
  - 夜间维护脚本 `claude-maintain.ps1` 在备份前检查 MCP serve 占用 → 12-10~12-24 共 30 天 SKIP → 备份停在 12-19；
  - gbrain MCP serve（常驻）与 CLI 并发写同一 PGLite 数据目录 → 损坏；
  - 8/30 遗留的强杀窗口未解决。
- 结论：PGLite 单进程嵌入式架构与「常驻 MCP + 随时 CLI」用法不兼容 → 迁移 PostgreSQL 根治。

## 2. 目标架构

| | 旧（观察期仍为 agent 接口） | 新（本项目） |
|---|---|---|
| 存储 | PGLite（WASM，单进程） | PostgreSQL 16.13（多连接、WAL crash-safe） |
| 位置 | `C:\Users\cosmo\.gbrain\brain.pglite` | `E:\huahua-gbrain-database\pg\data`（便携实例） |
| 端口 | 本地文件 | `127.0.0.1:5433` |
| gbrain 配置 | `~/.gbrain/config.json`（未动） | `home\.gbrain\config.json`（engine: postgres） |
| 备份 | 依赖夜间维护（经常 SKIP） | `pg_dump -Fc` 每日独立任务 |
| 入口 | `gbrain`（原命令） | `bin\gbrain.cmd`（同一套命令，wrapper） |

> 观察期：**不改** `~/.gbrain/config.json`，agent 继续用原 gbrain（PGLite）。新库作为并行副本验证。

## 3. 环境与安装

| 项 | 值 |
|---|---|
| PostgreSQL | 16.13（Visual C++ build 1944, 64-bit），运行时从本机 `C:\Program Files\PostgreSQL\16` 拷贝到 `E:\huahua-gbrain-database\pg\`（bin/lib/share，共 ~130MB） |
| 端口 | `5433`（避开系统 5432；系统 PG 服务未动，也未使用） |
| 集群 | `initdb -D pg\data -U huahua_admin -E UTF8 --locale=C -A trust` |
| pgvector | **1.0.0**（Windows 社区构建 `vector.v1.0.0-pg16.zip`，来自 `andreiramani/pgvector_pgsql_windows` GitHub release，182KB）→ `pg\lib\vector.dll` + `pg\share\extension\vector*` |
| 扩展 | `vector`、`pg_trgm`、`pgcrypto`（均已在 gbrain 库启用） |
| 数据库 | `gbrain`（owner `huahua_admin`）；`postgresql.conf`: `port=5433`, `listen_addresses='127.0.0.1'` |
| 认证 | trust（仅 127.0.0.1，本机免密） |

**踩坑记录**：
- 最初用 55432 端口 → `could not bind IPv4 address 127.0.0.1: Permission denied`，原因是 Windows **excluded port range** 55350–55449；改 5433 成功。
- 从 bash 里 `pg_ctl start | tail` 会因管道 EOF 等待挂起（180s 超时后工具杀进程树，把 postgres 一起杀了）→ 改为重定向到文件（`> logs/pgctl.out 2>&1 < /dev/null`）或 PowerShell 启动，进程正常常驻。
- `powerShell` 脚本含中文需 **UTF-8 BOM**（PS 5.1），否则解析报错。

## 4. Schema 初始化

- 命令：`USERPROFILE=E:\huahua-gbrain-database\home gbrain init --url postgresql://huahua_admin@127.0.0.1:5433/gbrain --embedding-model dashscope:text-embedding-v3 --embedding-dimensions 1024 --non-interactive --json`
- 结果：**46 个 migration 应用**，pgvector 自动确认，`{"status":"success","engine":"postgres","pages":0}`
- `home\.gbrain\config.json`：

```json
{
  "engine": "postgres",
  "database_url": "postgresql://huahua_admin@127.0.0.1:5433/gbrain",
  "embedding_model": "dashscope:text-embedding-v3",
  "embedding_dimensions": 1024,
  "provider_base_urls": {
    "dashscope": "https://ws-i7v1fy9mt7mh9hxb.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
  }
}
```

- 发现：gbrain 的 `GBRAIN_HOME` 在 Windows 上要求 `startsWith('/')`（Linux 假设），Windows 绝对路径 `E:/...` 会被拒；改用覆盖 `USERPROFILE`（gbrain 用 `os.homedir()` 取配置目录）→ wrapper 即用此法。
- 对照旧 config 补齐了 `provider_base_urls.dashscope`；API key 仍走环境变量 `DASHSCOPE_API_KEY`，不写入 config。

## 5. 数据迁移（PGLite → PostgreSQL）

**脚本**：`scripts\migrate-pglite-to-pg.mjs`（dry-run 默认；`--execute` 才写）
**源**：`_tmp\pglite-snapshot`（从 `~/.gbrain/brain.pglite` 冷拷贝的 203MB 快照，复制时 2026-12-28 22:15）
**方法**：PGlite 直连读取 + postgres.js 写入；事务内 `SET LOCAL session_replication_role=replica` 关闭外键触发器；`ON CONFLICT DO NOTHING`；迁移后重置 serial/identity 序列。

### 5.1 Schema 对照

| | PGLite | PostgreSQL |
|---|---|---|
| public 表数量 | 35 | 36（多 `file_migration_ledger` —— gbrain PG 端独有，空表） |
| 列差异 | 无（35 张表列名完全一致） |

### 5.2 行级迁移结果

| 表 | 源(PGLite) | 目标(PG) | 备注 |
|---|---:|---:|---|
| `content_chunks` | 2368 | 2368 | 含 1024 维 embedding（vector 类型文本化搬运，零重算） |
| `pages` | 532 | 532 | 其中 active 526 |
| `links` | 131 | 131 | typed links |
| `tags` | 576 | 561 | ⚠ 源有重复 `(page_id, tag)`（如 id 350/349/351 各×3）→ PG 唯一约束冲突，按 unique 去重 15 行 |
| `timeline_entries` | 5 | 5 | |
| `page_versions` | 54 | 54 | |
| `ingest_log` | 78 | 78 | ⚠ 源有重复 id=52 两行 → 放弃 id 列由 PG 重新分配 |
| `minion_jobs` | 1 | 1 | |
| 其余 24 张表 | 0 | 0 | `takes`/`facts`/`files`/`raw_data`/`oauth_*`/`code_edges_*`/... 空 |
| **合计** | **3745 行** | | |

- **跳过**：`config`（PG init 已建等价配置：embedding_model / embedding_dimensions / chunk_strategy / version=50；不搬 `engine=pglite` 那条）、`sources`（PG 已有 `default` 行）。
- 发现：PGLite 源库存在历史脏数据（重复 id/重复 tag），说明旧库缺唯一约束或已被损坏影响——进一步支持迁 PG。

## 6. 迁移后验证

`bin\gbrain.cmd`（新库）：

| 检查 | 结果 |
|---|---|
| `gbrain stats` | **Pages 526 / Chunks 2368 / Embedded 2368 (100%) / Links 131 / Tags 331 / Timeline 5** |
| `gbrain get on-device-local-llm-hub` | ✅ 正常返回 |
| `gbrain query "GDRCopy BAR1 写合并映射"` | ✅ 命中 `gdrcopy-bar1-cpu-gpu-vram-20261224`（score 1.0024） |
| `gbrain put` + `get` + `delete` | ✅ 写入回读一致，soft delete 正常 |
| `gbrain health` | 6/10（100% embed coverage；与迁移前 PGLite 一致） |
| `pg_dump -Fc` | ✅ 22.4MB，393 TOC entries，`pg_restore -l` 可读 |
| `backup-pg.ps1` / `healthcheck.ps1` | ✅ 均通过（HEALTHCHECK PASS） |
| 旧 gbrain（PGLite） | ✅ 未受影响，`~/.gbrain/config.json` 仍为 pglite，`gbrain stats` 正常 |

> 说明：迁移后 Chunks 2369 中包含一次写入测试（put+delete 留下的 chunk）——正常现象。

## 7. 交付物

- 本报告 + `README.md` + `.gitignore`
- `bin\gbrain.cmd` — 命令习惯保留（同一套 gbrain CLI）
- `scripts\` — `start-pg.ps1` / `stop-pg.ps1` / `status-pg.ps1` / `backup-pg.ps1` / `healthcheck.ps1` / `bootstrap-runtime.ps1` / `migrate-pglite-to-pg.mjs` / `explore-schema.mjs`
- `home\.gbrain\config.json` — 新实例配置（engine: postgres）
- `backups\gbrain-20261228-221757.dump` — 首份 pg_dump 备份
- `pg\` — 便携 PostgreSQL 16 运行时（bin/lib/share/data，已 gitignore）

## 8. 未完成 / 后续（观察期及切换）

- [ ] **观察期**：agent 接口仍用原 gbrain（PGLite）—— 按用户要求保留；新库此时是 12-28 22:15 快照，之后旧库新增需在切换前重跑迁移补齐
- [ ] 注册计划任务：登录启动 PG（start-pg.ps1）+ 每日 21:30 backup + 每日 09:10 healthcheck
- [ ] 切换（待用户决定）：冻结旧库写入 → `migrate-pglite-to-pg.mjs --execute` 重灌 → 验证 → agent PATH 切 `bin\gbrain.cmd` → 旧 PGLite 只读保留 2 周
- [ ] 旧夜间维护脚本 `claude-maintain.ps1` 停用/改造（迁 PG 后不再需要 PGLite 维护门）
- [ ] `~/.gbrain/config.json` 防改监控（8/30 根因 2）
- [ ] 发布 GitHub 仓库

## 9. 风险/限制

- pgvector 使用社区 Windows 构建 zip（非官方 release），已核对文件：`vector.dll` (295,936 B) + 45 个 `vector*` SQL/control。
- 便携 PG 非 Windows 服务：重启后需 `start-pg.ps1`（计划任务待加）。
- trust 认证仅限 127.0.0.1；如需远程须改 `pg_hba.conf` 加密码/SSL。
- 迁移脚本会整表 DELETE 后重灌——只对目标库执行，务必确认 `--url` 指向新库（默认已是 5433）。


## 10. 补充（2026-12-29）：数据同步 / 双入口 / 常驻说明 / 旧 PGLite 修复 / 单进程

### 10.1 12-29 数据同步（从抢救后的 PGLite → PG）

- 源快照：`_tmp/pglite-snapshot-20261229`（12-29 20:28 WAL 损坏、pg_resetwal 抢救后的源库：pages 535 / chunks 2380 / links 106 / tags 608；hub 的 `compiled_truth` TOAST 缺块）
- 脚本：`scripts/sync-pglite-to-pg.mjs` —— 对 `pages.compiled_truth` 做逐行读 + 占位容错（批量 SELECT 整体失败），其余表整表重灌；`tags` 608→593（去重 15 条重复 `(page_id,tag)`）
- 从本地 md 补 5 页：`on-device-local-llm-hub`（`hub-current.md`，26.6KB，38 节点版）、`chips-abliteration-research-20261229`、`glimmer15-vs-qwen4-qwen38-32gb-local-coding-20261223`、`muse-glimmer15-30b-release-20261222`、`handoff-on-device-llm-kb`
- 同步后：**Pages 533 / Chunks 2403 / Embedded 2403（100%）/ Links 106 / Tags 359 / Timeline 5**；之后又录入 `gbrain-pi-interface-switch-20261229` → 534 pages / 2405 chunks
- 详见 `reports/SYNC_REPORT_20261229.md`

### 10.2 gbrain 的两个入口：CLI 与 MCP stdio（同一份代码、同一份 config）

| 入口 | 形态 | 谁在用 | 读配置 |
|---|---|---|---|
| **CLI** | `gbrain <cmd>`（`~/.bun/bin/gbrain.exe` 或 `bun run src/cli.ts <cmd>`） | **pi**（bash 里直接调） | `~/.gbrain/config.json` |
| **MCP stdio** | `gbrain serve`（stdio JSON-RPC 长驻子进程） | Claude Code（`~/.claude/settings.json` → `mcpServers.gbrain`）、DSH（`D:\DSH\dsh-home\gbrain-mcp\serve-gbrain.cmd`） | 同一个 `~/.gbrain/config.json` |

- pi 没有配 gbrain MCP（`pi mcp list` → No MCP servers configured；`~/.pi/agent/mcp.json` 不存在）；本 pi 会话的 gbrain 调用全部是 bash 调 `gbrain` CLI
- **12-29 变更**：`~/.pi/agent/settings.json` 加
  `"shellCommandPrefix": "export GBRAIN_DATABASE_URL='postgresql://huahua_admin@127.0.0.1:5433/gbrain'"`
  （备份 `~/.pi/agent/settings.json.bak-20261229`）→ pi 的每条 bash 命令都带该变量，gbrain 自动走 PG 5433；**只影响 pi**，不动 config.json 和其它入口。新会话 / `/reload` 生效；回滚 = 恢复备份或 `unset GBRAIN_DATABASE_URL`
- 观察期现状：**pi CLI → PG（534 页）；Claude Code / DSH MCP → 旧 PGLite（533 页）**。两者此刻内容基本一致，但之后各自写入会分叉。试用结束统一方案：把 `~/.gbrain/config.json` 改成 `engine: postgres` + `database_url`，再撤掉 pi 的 shellCommandPrefix

### 10.3 MCP 需要常驻进程吗？—— 不需要

- stdio MCP 是**客户端按需 spawn 的子进程**：Claude Code / DSH 启动时拉起 `bun run src/cli.ts serve`，客户端退出它也退出；不开客户端时没有 serve 进程（当前实测 0 个）
- 也正是它「客户端开着就一直在」的特性，过去配合 PGLite 单进程会长期占锁 → 是历次写坏的诱因之一
- 如果确实想要常驻 MCP 服务，可用 `gbrain serve --http`（HTTP 模式），当前未配置
- **需要常驻的是数据库**：huahua-gbrain-database 的便携 PostgreSQL 16（127.0.0.1:5433，**不是 Windows 服务**）
  - 登录自启：`Start Menu\Startup\huahua-gbrain-pg-start.cmd` → `scripts\start-pg.ps1`
  - 计划任务：`HuahuaGBrainPGBackup`（每日 21:30）/ `HuahuaGBrainPGHealth`（每日 09:10）
  - 关掉影响：所有指向 5433 的客户端（pi 的 gbrain CLI、`bin\gbrain.cmd`、体检）连不上；旧 PGLite 的 MCP 不受影响
  - 启停/状态：`scripts\start-pg.ps1` / `stop-pg.ps1` / `status-pg.ps1`

### 10.4 旧 PGLite 修复（12-29 23:xx，重建）

- 问题：12-29 20:28 WAL 损坏后 hub 的 `compiled_truth` TOAST 缺块（`unexpected chunk number 2 ... pg_toast_16806`），且丢了 4 页
- 修法：用 PG 的健康数据重建全新 PGLite —— `gbrain init --pglite --path brain.pglite.new` → `scripts/restore-pg-to-pglite.mjs` 全表拷贝 3812 行 → 换入 `~/.gbrain/brain.pglite`（config.json 从备份还原）
- 结果：旧 PGLite `gbrain stats` = 533 pages / 2403 chunks / 106 links；`get on-device-local-llm-hub` 正常、`query "CHiPS abliteration"` 命中、丢失 4 页补回；与 PG 一致
- 留存：`~/.gbrain/brain.pglite.broken-20261229-hub-toast`、`~/.gbrain/backups/brain.pglite.before-repair-20261229-2230`、`~/.gbrain/config.json.bak-20261229-repair`
- 新增脚本：`scripts/restore-pg-to-pglite.mjs`

### 10.5 「只能单进程」是 PGLite 的限制，不是 gbrain 的

| | PGLite 后端（默认） | PostgreSQL 后端（huahua-gbrain-database） |
|---|---|---|
| 进程/并发 | 单进程、单连接；靠 `.gbrain-lock` 互斥 | 多连接并发 |
| 部署 | 零依赖，数据是文件 `~/.gbrain/brain.pglite` | 需常驻 PostgreSQL（便携版 5433） |
| 崩溃安全 | WASM + 文件系统模拟 WAL，强杀易损（2026 年 4 次同类故障） | 原生 WAL/checkpoint，崩溃可恢复 |
| 备份 | 需停进程冷拷贝 | `pg_dump` 在线备份 |

gbrain 的核心优势（local-first、CLI+MCP 双入口、typed link 图、hybrid 检索、embedding、time line、audit、多 agent 共用）与存储后端解耦，换 PG 后不变。**以后避免 PGLite 并发写；等 pi 试用结束统一到 PG，旧 PGLite 归档。**
