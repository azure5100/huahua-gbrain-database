#!/usr/bin/env node
// gbrain-dash.mjs — huahua-gbrain-database 可视化面板服务器（零依赖，仅本机 127.0.0.1）
// 用法：node tools/gbrain-dash.mjs [--port 8787]
//   GET  /              面板页面（tools/dashboard.html）
//   GET  /api/status    实时状态 JSON
//   POST /api/action    {"action":"start|stop|restart|backup|health"}
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { isReady, psqlJson, serverInfo, gbrainMetrics, listBackups, ROOT, exe, run } from './gbrain-ctl.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const CTL = path.join(__dirname, 'gbrain-ctl.mjs');
const HTML = path.join(__dirname, 'dashboard.html');
const LOGS = path.join(ROOT, 'logs');
const args = process.argv.slice(2);
const pi = args.indexOf('--port');
const PORT = pi >= 0 ? Number(args[pi + 1]) : 8787;

function tail(name, n) {
  try { const l = fs.readFileSync(path.join(LOGS, name), 'utf8').split(/\r?\n/).filter(Boolean); return l.slice(-n); } catch { return []; }
}

const history = [];
const COMBINED_SQL = `SELECT json_build_object(
 'server', (SELECT json_build_object('version', current_setting('server_version'), 'started_at', pg_postmaster_start_time(), 'uptime_s', extract(epoch FROM now()-pg_postmaster_start_time())::bigint, 'port', current_setting('port'), 'data_dir', current_setting('data_directory'), 'db_size', pg_size_pretty(pg_database_size(current_database())), 'db_size_bytes', pg_database_size(current_database()), 'conns', (SELECT count(*) FROM pg_stat_activity WHERE datname=current_database()), 'max_conns', current_setting('max_connections')::int, 'cache_hit', COALESCE(ROUND(100.0*blks_hit/NULLIF(blks_hit+blks_read,0),1),0), 'xact_commit', xact_commit) FROM pg_stat_database WHERE datname=current_database()),
 'metrics', (SELECT json_build_object('pages',(SELECT count(*) FROM pages WHERE deleted_at IS NULL), 'pages_total',(SELECT count(*) FROM pages), 'chunks',(SELECT count(*) FROM content_chunks), 'embedded',(SELECT count(*) FROM content_chunks WHERE embedded_at IS NOT NULL), 'links',(SELECT count(*) FROM links), 'tags',(SELECT count(DISTINCT tag) FROM tags), 'timeline',(SELECT count(*) FROM timeline_entries))),
 'types', (SELECT COALESCE(json_object_agg(type,cnt),'{}'::json) FROM (SELECT type, count(*)::int cnt FROM pages WHERE deleted_at IS NULL GROUP BY type) s),
 'recent', (SELECT COALESCE(json_agg(t),'[]'::json) FROM (SELECT slug, type, to_char(updated_at,'MM-DD HH24:MI') updated FROM pages WHERE deleted_at IS NULL ORDER BY updated_at DESC LIMIT 8) t),
 'tables', (SELECT COALESCE(json_agg(t),'[]'::json) FROM (SELECT relname, pg_size_pretty(pg_total_relation_size(oid)) size, pg_total_relation_size(oid) bytes FROM pg_class WHERE relkind='r' AND relnamespace='public'::regnamespace ORDER BY bytes DESC LIMIT 8) t)
)`;

function collect() {
  const ts = Date.now();
  const out = { ts, up: false, backups: [], logs: {}, history: [] };
  const backs = listBackups().slice(0, 8).map(b => ({ name: b.name, size: b.size, mtime: b.mtime, age_h: +((ts - b.mtime) / 3600000).toFixed(1) }));
  out.backups = backs;
  out.backup_latest = backs[0] || null;
  out.logs = { pg: tail('pg.log', 14), backup: tail('backup.log', 3), health: tail('healthcheck.log', 3) };
  try {
    const all = psqlJson(COMBINED_SQL);
    out.up = true;
    out.server = all.server; out.metrics = all.metrics; out.types = all.types; out.recent = all.recent; out.tables = all.tables;
    const now = Date.now();
    const last = history[history.length - 1];
    if (!last || now - last.t > 5000) {
      history.push({ t: ts, pages: out.metrics.pages, chunks: out.metrics.chunks, links: out.metrics.links, conns: out.server.conns });
      if (history.length > 90) history.shift();
    }
  } catch (e) {
    out.error = 'PostgreSQL 5433 not running';
  }
  out.history = history;
  return out;
}

function doAction(action) {
  const allowed = new Set(['start', 'stop', 'restart', 'backup', 'health']);
  if (!allowed.has(action)) return { ok: false, output: 'action not allowed' };
  const r = spawnSync(process.execPath, [CTL, action], { encoding: 'utf8', timeout: 120000 });
  return { ok: r.status === 0, output: ((r.stdout || '') + (r.stderr || '')).trim().slice(-2000) };
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://127.0.0.1:${PORT}`);
  const json = (code, obj) => { res.writeHead(code, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' }); res.end(JSON.stringify(obj)); };
  try {
    if (req.method === 'GET' && (url.pathname === '/' || url.pathname === '/index.html')) {
      const html = fs.readFileSync(HTML, 'utf8');
      res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(html); return;
    }
    if (req.method === 'GET' && url.pathname === '/api/status') { json(200, collect()); return; }
    if (req.method === 'POST' && url.pathname === '/api/action') {
      let body = ''; for await (const c of req) body += c;
      let a = {}; try { a = JSON.parse(body || '{}'); } catch {}
      if (!a.action || typeof a.action !== 'string') { json(400, { ok: false, output: 'missing action' }); return; }
      json(200, doAction(a.action)); return;
    }
    json(404, { error: 'not found' });
  } catch (e) { json(500, { error: String(e.message || e) }); }
});

server.listen(PORT, '127.0.0.1', () => console.log(`[${new Date().toISOString()}] gbrain dashboard on http://127.0.0.1:${PORT}`));
process.on('SIGTERM', () => server.close(() => process.exit(0)));
process.on('SIGINT', () => server.close(() => process.exit(0)));
