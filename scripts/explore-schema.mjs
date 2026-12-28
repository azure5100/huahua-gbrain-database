// explore-schema.mjs — compare PGLite snapshot schema vs PostgreSQL target schema
// Usage: node scripts/explore-schema.mjs
import { PGlite } from 'file:///C:/Users/cosmo/gbrain/node_modules/@electric-sql/pglite/dist/index.js';
import { pg_trgm } from 'file:///C:/Users/cosmo/gbrain/node_modules/@electric-sql/pglite/dist/contrib/pg_trgm.cjs';
import { vector } from 'file:///C:/Users/cosmo/gbrain/node_modules/@electric-sql/pglite/dist/vector/index.js';
import postgres from 'file:///C:/Users/cosmo/gbrain/node_modules/postgres/src/index.js';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const SNAP = path.join(ROOT, '_tmp', 'pglite-snapshot').replace(/\\/g, '/');
const PG_URL = 'postgresql://huahua_admin@127.0.0.1:5433/gbrain';

const pgl = await PGlite.create({ dataDir: SNAP, extensions: { vector, pg_trgm } });
const sql = postgres(PG_URL, { max: 1 });

async function tables(db, isPg) {
  const q = isPg
    ? `SELECT tablename t FROM pg_tables WHERE schemaname='public' ORDER BY 1`
    : `SELECT tablename t FROM pg_tables WHERE schemaname='public' ORDER BY 1`;
  if (isPg) return (await db.unsafe(q)).map(r => r.t);
  return (await db.query(q)).rows.map(r => r.t);
}

const pglTables = await tables(pgl, false);
const pgTables = await tables(sql, true);
console.log('PGLITE TABLES:', pglTables.length);
console.log('PG TABLES    :', pgTables.length);
console.log('ONLY PGLITE:', pglTables.filter(t => !pgTables.includes(t)));
console.log('ONLY PG    :', pgTables.filter(t => !pglTables.includes(t)));

for (const t of ['pages', 'content_chunks', 'links', 'tags', 'timeline_entries', 'sources', 'config', 'files', 'raw_data', 'takes', 'facts', 'page_versions', 'ingest_log']) {
  if (!pglTables.includes(t)) continue;
  const pc = (await pgl.query(`SELECT column_name c, data_type dt, udt_name u FROM information_schema.columns WHERE table_name=$1 ORDER BY ordinal_position`, [t])).rows;
  const gc = (await sql.unsafe(`SELECT column_name c, data_type dt, udt_name u FROM information_schema.columns WHERE table_name='${t}' ORDER BY ordinal_position`));
  const pn = pc.map(r => r.c), gn = gc.map(r => r.c);
  const onlyP = pn.filter(x => !gn.includes(x));
  const onlyG = gn.filter(x => !pn.includes(x));
  console.log(`\n[${t}] pgliteCols=${pn.length} pgCols=${gn.length} onlyPGL=${JSON.stringify(onlyP)} onlyPG=${JSON.stringify(onlyG)}`);
  const cnt = (await pgl.query(`SELECT count(*)::int c FROM ${t}`)).rows[0].c;
  let gcnt = 0; try { gcnt = (await sql.unsafe(`SELECT count(*)::int c FROM ${t}`))[0].c; } catch {}
  console.log(`   rows: pglite=${cnt} pg=${gcnt}`);
}

await pgl.close();
await sql.end();
process.exit(0);
