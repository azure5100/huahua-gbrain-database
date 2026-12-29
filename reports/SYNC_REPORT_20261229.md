# 资料同步报告 · 2026-12-29

**任务**：把 gbrain 现有资料（PGLite `C:\Users\cosmo\.gbrain\brain.pglite`，12-29 故障抢救后状态）同步到 `E:\huahua-gbrain-database`（PostgreSQL 16 @ 127.0.0.1:5433 / db gbrain）。

## 输入快照

- 源：`C:\Users\cosmo\.gbrain\brain.pglite`（142MB，单进程 PGLite）
- 快照：`E:\huahua-gbrain-database\_tmp\pglite-snapshot-20261229`（冷拷贝，不直接打开源库）
- 源状态：`gbrain stats` → Pages 529 / Chunks 2380 / Embedded 2380 / Links 106 / Tags 349 / Timeline 5
- 源已知损坏：`on-device-local-llm-hub` 的 `compiled_truth` TOAST 缺块（`gbrain get` 报 unexpected chunk number 2 ... pg_toast_16806），无法读取

## 同步脚本

`scripts/sync-pglite-to-pg.mjs`（在 migrate 脚本基础上加 pages 容错）：

- `pages` 表先批量读除 `compiled_truth` 外的列（535 行），再逐 id 读 `compiled_truth`；
  读不到的（本次 1 行：id 891 `on-device-local-llm-hub`）填占位 `''` 并列出待补页。
- 其余表批量读；`session_replication_role=replica` 绕过外键触发器整表重灌；`ON CONFLICT DO NOTHING`；
  源库重复主键（tags）放弃 id 重新分配。
- 目标库同步前先 `pg_dump` 备份：`backups/gbrain-20261229-220013.dump`（22.4MB / 393 TOC entries）。

## 同步结果（pglite vs postgres）

全部 33 张业务表行数一致，除 `tags`：608 → 593（源有 15 条重复 `(page_id,tag)`，PG 唯一约束去重，符合预期）。

| 表 | PGLite | PG |
|---|---:|---:|
| pages | 535 | 535 |
| content_chunks | 2380 | 2380 |
| links | 106 | 106 |
| tags | 608 | 593（去重 15） |
| page_versions | 55 | 55 |
| ingest_log | 78 | 78 |
| timeline_entries | 5 | 5 |
| minion_jobs | 1 | 1 |
| 其它 25 表 | 0 | 0 |
| **合计** | **3768** | — |

同步后 `bin\gbrain.cmd stats`：Pages 529 / Chunks 2380 / Embedded 2380（100%）/ Links 106 / Tags 349 / Timeline 5（与源 stats 一致）。

## 补录（源库 12-29 故障丢失的页，用本地 md 重新 put）

以下 5 页在源快照中缺失/损坏，已从 `D:/TaroBird/iqoo工作区/*.md` 重灌入 PG：

| Slug | 来源文件 | 说明 |
|---|---|---|
| `on-device-local-llm-hub` | `hub-current.md`（26.6KB） | 源 compiled_truth TOAST 损坏 → 用 38 节点版重灌（4 chunks） |
| `chips-abliteration-research-20261229` | 同名 md | 源快照缺失 |
| `glimmer15-vs-qwen4-qwen38-32gb-local-coding-20261223` | 同名 md | 源快照缺失 |
| `muse-glimmer15-30b-release-20261222` | 同名 md | 源快照缺失 |
| `handoff-on-device-llm-kb` | 同名 md | 源快照缺失 |

补录后最终 `gbrain.cmd stats`：**Pages 533 / Chunks 2403 / Embedded 2403（100%）/ Links 106 / Tags 359 / Timeline 5**，health 6/10（embed 100%）。

## 验收抽查

| 页 | 结果 |
|---|---|
| `on-device-local-llm-hub` | ✅ 26.6KB 完整（38 节点版，含 chips/uncensored 等新节点） |
| `loyal-puli15-ternary-glimmer-30b-20261225` | ✅ |
| `muse-glimmer15-mistral5nano-qwen4-agent-20261228` | ✅ |
| `qwen4-opencode-adapted-lora-20261226` | ✅ |
| `chips-abliteration-research-20261229` | ✅ |
| `handoff-on-device-llm-kb` | ✅ |
| `gbrain query "CHiPS abliteration"` | ✅ 0.8818 命中 chips 页 |

## 缺口 / 注意

- 源 PGLite 仍处于损坏状态（hub TOAST 缺块），本次只读快照、未改源库；agent 接口仍是它 → 建议尽快切换或用本地 md 修复源 hub。
- 快照中没有「chips-abliteration-technique-20261229」这个 slug（本地只有 research 这一篇）；若确实存在过该页且无本地 md，则已不可恢复。
- 其它可能的 12-29 丢失页无完整「崩溃前清单」可比对，只能以本地 md 为补录依据。
- `tags` 去重 15 条（PG 唯一约束所致）。
