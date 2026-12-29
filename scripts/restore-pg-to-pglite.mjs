// restore-pg-to-pglite.mjs — 用 PG(huahua-gbrain-database) 的健康数据重建一个全新的 PGLite 库
// 用途：修复 2026-12-29 损坏的源 PGLite（hub TOAST 缺块 / 丢页）——建一个 brain.pglite.new，灌入 PG 全量数据。
// 用法： node scripts/restore-pg-to-pglite.mjs [--url <pg-url>] [--target <pglite-dir>]
import { PGlite } from 'file:///C:/Users/cosmo/gbrain/node_modules/@electric-sql/pglite/dist/index.js';
import { pg_trgm } from 'file:///C:/Users/cosmo/gbrain/node_modules/@electric-sql/pglite/dist/contrib/pg_trgm.cjs';
import { vector } from 'file:///C:/Users/cosmo/gbrain/node_modules/@electric-sql/pglite/dist/vector/index.js';
import postgres from 'file:///C:/Users/cosmo/gbrain/node_modules/postgres/src/index.js';

const args = process.argv.slice(2);
const getArg = (n, d) => { const i = args.indexOf(n); return i !== -1 ? args[i + 1] : d; };
const PG_URL = getArg('--url', 'postgresql://huahua_admin@127.0.0.1:5433/gbrain');
const TARGET = getArg('--target', 'C:/Users/cosmo/.gbrain/brain.pglite.new').replace(/\\/g, '/');
const SKIP = new Set(['config', 'sources']); // 目标 PGlite 自己 init 的 config/sources 保留（engine=pglite、default source）

const q = (s) => '"' + s.replace(/"/g, '""') + '"';
const sql = postgres(PG_URL, { max: 1, connect_timeout: 15 });
const pgl = await PGlite.create({ dataDir: TARGET, extensions: { vector, pg_trgm } });

const pgTables = (await sql.unsafe(`SELECT tablename t FROM pg_tables WHERE schemaname='public' ORDER BY 1`)).map(r => r.t);
const pglTables = (await pgl.query(`SELECT tablename t FROM pg_tables WHERE schemaname='public' ORDER BY 1`)).rows.map(r => r.t);
const tables = pglTables.filter(t => pgTables.includes(t) && !SKIP.has(t));

try { await pgl.query('SET session_replication_role = replica'); console.log('replication_role replica OK'); }
catch (e) { console.log('replication_role not supported:', String(e.message).slice(0, 80)); }

let total = 0;
for (const t of tables) {
  const cols = (await sql.unsafe(`SELECT column_name c, udt_name u FROM information_schema.columns WHERE table_schema='public' AND table_name='${t}' ORDER BY ordinal_position`));
  const rows = await sql.unsafe(`SELECT * FROM ${q(t)}`);
  if (!rows.length) { console.log('skip empty', t); continue; }
  const colNames = cols.map(c => c.c);
  const selectSql = `INSERT INTO ${q(t)} (${colNames.map(q).join(', ')}) VALUES (${colNames.map((_, i) => `$${i + 1}`).join(', ')})`;
  let done = 0, failed = 0;
  for (const r of rows) {
    const vals = cols.map(c => {
      let v = r[c.c];
      if (v === null || v === undefined) return null;
      if (v instanceof Date) return v.toISOString();
      if (typeof v === 'object' && !Array.isArray(v) && !(v instanceof Uint8Array)) return JSON.stringify(v);
      return v;
    });
    try { await pgl.query(selectSql, vals); done++; }
    catch (e) { failed++; if (failed <= 3) console.log('  insert ERR', t, String(e.message).slice(0, 120)); }
  }
  console.log('copied', t, done, '/', rows.length, failed ? `(FAILED ${failed})` : '');
  total += done;
}

// 重置序列
for (const t of tables) {
  try {
    const seqs = (await pgl.query(`
      SELECT a.attname AS col, pg_get_serial_sequence('${t}', a.attname) AS seq
      FROM pg_attribute a
      WHERE a.attrelid = '${t}'::regclass AND a.attnum > 0 AND NOT a.attisdropped
        AND pg_get_serial_sequence('${t}', a.attname) IS NOT NULL`)).rows;
    for (const s of seqs) {
      if (!s.seq) continue;
      await pgl.query(`SELECT setval('${s.seq}', COALESCE((SELECT MAX(${q(s.col)}) FROM ${q(t)}), 1))`);
    }
  } catch (e) { console.log('seq reset fail', t, String(e.message).slice(0, 80)); }
}

// 校验（对 PG 行数比较）
console.log('\nVERIFY counts pg -> pglite:');
let bad = 0;
for (const t of tables) {
  const a = Number((await sql.unsafe(`SELECT count(*)::int c FROM ${q(t)}`))[0].c);
  const b = Number((await pgl.query(`SELECT count(*)::int c FROM ${q(t)}`)).rows[0].c);
  const ok = a === b;
  if (!ok) bad++;
  if (a || b) console.log(`  ${ok ? 'OK ' : 'BAD'} ${t}: ${a} vs ${b}`);
}
console.log(bad ? `\n${bad} MISMATCH` : '\nALL MATCH ✓');
console.log('total inserted:', total);

await pgl.close();
await sql.end();
process.exit(0);
