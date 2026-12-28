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
