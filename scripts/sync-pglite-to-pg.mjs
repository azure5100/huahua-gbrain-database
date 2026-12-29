// sync-pglite-to-pg.mjs — 把 PGLite 快照库的全部业务表数据同步进 PostgreSQL 目标库
// 与 migrate-pglite-to-pg.mjs 的区别：对 pages.compiled_truth 做逐行读取 + 容错
//   （2026-12-29 源库 WAL 损坏后 hub 页 compiled_truth 的 TOAST 坏掉：
//    批量 SELECT * FROM pages 会整体失败，按 slug 读报 unexpected chunk number；
//    这里改为先读其余列，再逐 id 试读 compiled_truth，读不到则填 '' 并列出待补页）
// 用法： node scripts/sync-pglite-to-pg.mjs [--snapshot <pglite-dir>] [--url <pg-url>] [--execute]
//        默认 dry-run；--execute 才写入。
import { PGlite } from 'file:///C:/Users/cosmo/gbrain/node_modules/@electric-sql/pglite/dist/index.js';
import { pg_trgm } from 'file:///C:/Users/cosmo/gbrain/node_modules/@electric-sql/pglite/dist/contrib/pg_trgm.cjs';
import { vector } from 'file:///C:/Users/cosmo/gbrain/node_modules/@electric-sql/pglite/dist/vector/index.js';
import postgres from 'file:///C:/Users/cosmo/gbrain/node_modules/postgres/src/index.js';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');

const args = process.argv.slice(2);
const getArg = (name, def) => { const i = args.indexOf(name); return i !== -1 ? args[i + 1] : def; };
const EXECUTE = args.includes('--execute');
const SNAP = getArg('--snapshot', path.join(ROOT, '_tmp', 'pglite-snapshot-20261229')).replace(/\\/g, '/');
const PG_URL = getArg('--url', 'postgresql://huahua_admin@127.0.0.1:5433/gbrain');

const SKIP_TABLES = new Set(['config', 'sources', 'file_migration_ledger']);

const pgl = await PGlite.create({ dataDir: SNAP, extensions: { vector, pg_trgm } });
const sql = postgres(PG_URL, { max: 1, connect_timeout: 15 });

const pglTables = (await pgl.query(`SELECT tablename t FROM pg_tables WHERE schemaname='public' ORDER BY 1`)).rows.map(r => r.t);
const pgTables = (await sql.unsafe(`SELECT tablename t FROM pg_tables WHERE schemaname='public' ORDER BY 1`)).map(r => r.t);
const both = pglTables.filter(t => pgTables.includes(t) && !SKIP_TABLES.has(t));
console.log('pgl tables:', pglTables.length, 'pg tables:', pgTables.length);
console.log('only pglite:', JSON.stringify(pglTables.filter(t => !pgTables.includes(t))));
console.log('only pg:', JSON.stringify(pgTables.filter(t => !pglTables.includes(t))));

const q = (s) => '"' + s.replace(/"/g, '""') + '"';
const colTypes = {};
for (const t of both) {
  const cols = (await pgl.query(
    `SELECT column_name c, udt_name u FROM information_schema.columns WHERE table_schema='public' AND table_name=$1 ORDER BY ordinal_position`, [t]
  )).rows;
  colTypes[t] = cols;
}

const TEXT_CAST = new Set(['vector', 'halfvec', 'sparsevec', 'tsvector']);
const readTable = async (t, cols) => {
  const sel = (cs) => cs.map(c => TEXT_CAST.has(c.u) ? `${q(c.c)}::text AS ${q(c.c)}` : q(c.c)).join(', ');
  if (t !== 'pages') return { rows: (await pgl.query(`SELECT ${sel(cols)} FROM ${q(t)}`)).rows, broken: [] };
  // pages: 先读除 compiled_truth 外的列（批量 OK），再逐 id 读 compiled_truth
  const noCt = cols.filter(c => c.c !== 'compiled_truth');
  const rows = (await pgl.query(`SELECT ${sel(noCt)} FROM ${q(t)}`)).rows;
  const broken = [];
  for (const r of rows) {
    let got = null;
    try {
      const rr = await pgl.query(`SELECT compiled_truth FROM "pages" WHERE id=$1`, [r.id]);
      if (rr.rows.length && rr.rows[0].compiled_truth !== null && rr.rows[0].compiled_truth !== undefined) got = rr.rows[0].compiled_truth;
    } catch { /* toast broken */ }
    if (got === null) { r.compiled_truth = ''; broken.push({ id: r.id, slug: r.slug }); }
    else r.compiled_truth = got;
  }
  if (broken.length) console.log('  ⚠ compiled_truth unreadable (placeholder ""):', broken.map(b => `${b.id}:${b.slug}`).join(', '));
  return { rows, broken };
};

let totalRows = 0;
const brokenPages = [];
for (const t of both) {
  const cols = colTypes[t];
  const n = (await pgl.query(`SELECT count(*)::int c FROM ${q(t)}`)).rows[0].c;
  if (!n) { console.log(`[skip empty] ${t}`); continue; }
  console.log(`${EXECUTE ? 'SYNC' : 'DRY'} ${t}: ${n} rows`);
  if (!EXECUTE) { totalRows += n; continue; }

  // 重复主键（历史脏数据）→ 放弃 id 列由 PG 重新分配
  let dups = [];
  try { dups = (await pgl.query(`SELECT id, count(*)::int c FROM ${q(t)} GROUP BY id HAVING count(*)>1`)).rows; } catch {}
  const skipId = dups.length > 0;
  if (skipId) console.warn(`  ⚠ ${t}: duplicate id(s): ${JSON.stringify(dups.slice(0, 5))} → id 重新分配`);

  const { rows, broken } = await readTable(t, cols);
  for (const b of broken) brokenPages.push(b);
  const useCols = cols.filter(c => !(skipId && c.c === 'id'));

  await sql.begin(async (tx) => {
    await tx.unsafe('SET LOCAL session_replication_role = replica');
    await tx.unsafe(`DELETE FROM ${q(t)}`);
    const colNames = useCols.map(c => c.c);
    const placeholders = colNames.map((_, i) => `$${i + 1}`).join(', ');
    const insertSql = `INSERT INTO ${q(t)} (${colNames.map(q).join(', ')}) VALUES (${placeholders}) ON CONFLICT DO NOTHING`;
    for (const r of rows) {
      const vals = colNames.map(c => {
        let v = r[c];
        if (v === null || v === undefined) return null;
        const u = colTypes[t].find(x => x.c === c).u;
        if (u === 'jsonb' || u === 'json') return typeof v === 'string' ? v : JSON.stringify(v);
        if (v instanceof Date) return v.toISOString();
        if (v && typeof v === 'object' && !(v instanceof Uint8Array) && !Array.isArray(v)) return JSON.stringify(v);
        return v;
      });
      await tx.unsafe(insertSql, vals);
    }
  });
  totalRows += n;
}

if (EXECUTE) {
  for (const t of both) {
    try {
      const seqs = await sql.unsafe(`
        SELECT a.attname AS col, pg_get_serial_sequence('${t}', a.attname) AS seq
        FROM pg_attribute a
        WHERE a.attrelid = '${t}'::regclass AND a.attnum > 0 AND NOT a.attisdropped
          AND pg_get_serial_sequence('${t}', a.attname) IS NOT NULL`);
      for (const s of seqs) {
        if (!s.seq) continue;
        await sql.unsafe(`SELECT setval('${s.seq}', COALESCE((SELECT MAX(${q(s.col)}) FROM ${q(t)}), 1))`);
      }
    } catch (e) { console.warn('seq reset fail', t, e.message); }
  }
}

console.log(`\n${EXECUTE ? 'DONE' : 'DRY-RUN'} — tables=${both.length} rows=${totalRows}`);
if (brokenPages.length) console.log('needs md re-put:', JSON.stringify(brokenPages));

if (EXECUTE) {
  console.log('\nVERIFY (pglite vs postgres):');
  let bad = 0;
  for (const t of both) {
    const a = (await pgl.query(`SELECT count(*)::int c FROM ${q(t)}`)).rows[0].c;
    const b = (await sql.unsafe(`SELECT count(*)::int c FROM ${q(t)}`))[0].c;
    const ok = a === b;
    if (!ok) bad++;
    console.log(`  ${ok ? 'OK ' : 'BAD'} ${t}: ${a} vs ${b}`);
  }
  console.log(bad === 0 ? '\nALL COUNTS MATCH ✓' : `\n${bad} TABLE(S) MISMATCH ✗`);
}

await pgl.close();
await sql.end();
process.exit(0);
