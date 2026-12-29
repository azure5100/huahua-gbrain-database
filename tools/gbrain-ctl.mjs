#!/usr/bin/env node
// gbrain-ctl.mjs — huahua-gbrain-database 生命周期管理工具（零依赖，直接调用 pg\bin\*.exe）
// 用法：
//   node tools/gbrain-ctl.mjs status            查看运行状态 + gbrain 指标
//   node tools/gbrain-ctl.mjs start|stop|restart
//   node tools/gbrain-ctl.mjs backup            调用 scripts\backup-pg.ps1
//   node tools/gbrain-ctl.mjs health            调用 scripts\healthcheck.ps1
//   node tools/gbrain-ctl.mjs logs [pg|backup|health|dash] [N]
//   node tools/gbrain-ctl.mjs dash               前台启动可视化面板（默认 127.0.0.1:8787）
//   node tools/gbrain-ctl.mjs dash-start [--port N]   后台启动面板
//   node tools/gbrain-ctl.mjs dash-status | dash-stop
//   node tools/gbrain-ctl.mjs autostart-status  查看开机自启/计划任务状态
import { spawnSync, spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
export const ROOT = path.resolve(__dirname, '..');
const BIN = path.join(ROOT, 'pg', 'bin');
const DATA = path.join(ROOT, 'pg', 'data');
const LOGS = path.join(ROOT, 'logs');
const BAK = path.join(ROOT, 'backups');
const PORT = 5433;
const DASH_PORT = 8787;
const STARTUP = path.join(process.env.APPDATA || '', 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup', 'huahua-gbrain-pg-start.cmd');

export const exe = (n) => path.join(BIN, n.toLowerCase().endsWith('.exe') ? n : n + '.exe');
export function run(file, args, opts = {}) {
  const r = spawnSync(file, args, { encoding: 'utf8', timeout: 90000, ...opts });
  return { code: r.status === null ? -1 : r.status, out: (r.stdout || '').trim(), err: (r.stderr || '').trim() };
}
export function isReady() {
  return run(exe('pg_isready'), ['-h', '127.0.0.1', '-p', String(PORT)], { timeout: 5000 }).code === 0;
}
export function psqlJson(sql) {
  const r = run(exe('psql'), ['-h', '127.0.0.1', '-p', String(PORT), '-U', 'huahua_admin', '-d', 'gbrain', '-tA', '-c', sql], { env: { ...process.env, PGCONNECT_TIMEOUT: '3' } });
  if (r.code !== 0) throw new Error(r.err || r.out || 'psql failed');
  return JSON.parse(r.out);
}
const pad = (s, n) => String(s).padEnd(n);
const fmtBytes = (b) => b >= 1e9 ? (b / 1e9).toFixed(2) + ' GB' : b >= 1e6 ? (b / 1e6).toFixed(1) + ' MB' : b >= 1e3 ? (b / 1e3).toFixed(0) + ' KB' : b + ' B';
const fmtUptime = (s) => { s = Number(s) || 0; const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60); return (d ? d + 'd ' : '') + (h ? h + 'h ' : '') + m + 'm ' + (s % 60) + 's'; };

export function gbrainMetrics() {
  return psqlJson(`SELECT json_build_object(
    'pages',(SELECT count(*) FROM pages WHERE deleted_at IS NULL),
    'pages_total',(SELECT count(*) FROM pages),
    'chunks',(SELECT count(*) FROM content_chunks),
    'embedded',(SELECT count(*) FROM content_chunks WHERE embedded_at IS NOT NULL),
    'links',(SELECT count(*) FROM links),
    'tags',(SELECT count(DISTINCT tag) FROM tags),
    'timeline',(SELECT count(*) FROM timeline_entries)) AS j`);
}
export function serverInfo() {
  return psqlJson(`SELECT json_build_object(
    'version', current_setting('server_version'),
    'started_at', pg_postmaster_start_time(),
    'uptime_s', extract(epoch FROM now() - pg_postmaster_start_time())::bigint,
    'port', current_setting('port'),
    'data_dir', current_setting('data_directory'),
    'db_size', pg_size_pretty(pg_database_size(current_database())),
    'db_size_bytes', pg_database_size(current_database()),
    'conns', (SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()),
    'max_conns', current_setting('max_connections')::int,
    'cache_hit', COALESCE(ROUND(100.0 * blks_hit / NULLIF(blks_hit + blks_read, 0), 1), 0),
    'xact_commit', xact_commit)
    AS j FROM pg_stat_database WHERE datname = current_database()`.replace(/\n/g, ' '));
}
export function listBackups() {
  if (!fs.existsSync(BAK)) return [];
  return fs.readdirSync(BAK).filter(f => /^gbrain-.*\.dump$/.test(f)).map(f => {
    const st = fs.statSync(path.join(BAK, f));
    return { name: f, size: st.size, mtime: st.mtimeMs };
  }).sort((a, b) => b.mtime - a.mtime);
}
function tailFile(p, n = 12) {
  try { const lines = fs.readFileSync(p, 'utf8').split(/\r?\n/).filter(Boolean); return lines.slice(-n); } catch { return []; }
}

// ---------------- commands ----------------
function cmdStatus() {
  const ready = isReady();
  console.log(`\n  huahua-gbrain-database  ${ready ? '● RUNNING' : '○ STOPPED'}`);
  console.log(`  ───────────────────────────────────────────`);
  if (ready) {
    const s = serverInfo(), g = gbrainMetrics();
    console.log(`  PG       ${s.version}  port ${s.port}  uptime ${fmtUptime(s.uptime_s)}`);
    console.log(`  DB       ${s.db_size}  conns ${s.conns}/${s.max_conns}  cache hit ${s.cache_hit}%`);
    console.log(`  Data dir ${s.data_dir}`);
    console.log(`  Pages ${g.pages}  Chunks ${g.chunks}  Embedded ${g.embedded} (${g.chunks ? Math.round(100 * g.embedded / g.chunks) : 0}%)`);
    console.log(`  Links ${g.links}  Tags ${g.tags}  Timeline ${g.timeline}`);
  } else {
    console.log(`  PostgreSQL 5433 未运行 —— 启动: node tools/gbrain-ctl.mjs start`);
  }
  const b = listBackups()[0];
  if (b) console.log(`  Latest backup: ${b.name}  ${fmtBytes(b.size)}  (${((Date.now() - b.mtime) / 3600000).toFixed(1)}h ago)`);
  else console.log('  No backup found');
  console.log('');
}

function waitReady(want, ms = 15000) {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) { if (isReady() === want) return true; Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 400); }
  return isReady() === want;
}

function cmdStart() {
  if (isReady()) { console.log('already running (127.0.0.1:5433)'); return 0; }
  fs.mkdirSync(LOGS, { recursive: true });
  fs.rmSync(path.join(DATA, 'postmaster.pid'), { force: true });
  const r = run(exe('pg_ctl'), ['-D', DATA, '-l', path.join(LOGS, 'pg.log'), '-o', `-p ${PORT}`, 'start'], { stdio: 'ignore' });
  if (!waitReady(true)) { console.error('start failed — see logs/pg.log'); return 1; }
  console.log('started: PostgreSQL 5433 ready');
  return 0;
}
function cmdStop() {
  if (!isReady()) { console.log('already stopped'); return 0; }
  run(exe('pg_ctl'), ['-D', DATA, '-m', 'fast', 'stop']);
  waitReady(false, 15000);
  console.log('stopped');
  return 0;
}
function cmdRestart() { cmdStop(); return cmdStart(); }

function cmdBackup() {
  const r = run('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(ROOT, 'scripts', 'backup-pg.ps1')]);
  const last = tailFile(path.join(LOGS, 'backup.log'), 1)[0] || '';
  console.log(r.code === 0 ? ('OK ' + last) : ('FAIL ' + (r.err || last)));
  return r.code;
}
function cmdHealth() {
  const r = run('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(ROOT, 'scripts', 'healthcheck.ps1')]);
  for (const l of tailFile(path.join(LOGS, 'healthcheck.log'), 4)) console.log(l);
  return r.code;
}

function cmdLogs(which = 'pg', n = 20) {
  const map = { pg: 'pg.log', backup: 'backup.log', health: 'healthcheck.log', healthcheck: 'healthcheck.log', dash: 'dash.log' };
  const name = which === 'all' ? null : (map[which] || which);
  if (name) { for (const l of tailFile(path.join(LOGS, name), n)) console.log(l); return 0; }
  for (const f of ['pg.log', 'backup.log', 'healthcheck.log', 'dash.log']) { console.log(`--- ${f}`); for (const l of tailFile(path.join(LOGS, f), 3)) console.log('  ' + l); }
  return 0;
}

function httpGet(url, timeout = 1500) {
  return new Promise((resolve) => {
    const req = http.get(url, { timeout: Math.max(timeout, 6000) }, (res) => { let b = ''; res.on('data', c => b += c); res.on('end', () => resolve({ code: res.statusCode, body: b })); });
    req.on('error', () => resolve(null)); req.on('timeout', () => { req.destroy(); resolve(null); });
  });
}
async function dashAlive(port = DASH_PORT) { return !!(await httpGet(`http://127.0.0.1:${port}/api/status`)); }

function cmdDashStart(port = DASH_PORT) {
  fs.mkdirSync(LOGS, { recursive: true });
  const out = fs.openSync(path.join(LOGS, 'dash.log'), 'a');
  const child = spawn(process.execPath, [path.join(__dirname, 'gbrain-dash.mjs'), '--port', String(port)], { detached: true, stdio: ['ignore', out, out], windowsHide: true });
  child.unref();
  fs.writeFileSync(path.join(LOGS, 'dash.pid'), String(child.pid));
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 800);
  console.log(`dashboard: http://127.0.0.1:${port}  (pid ${child.pid})`);
  return 0;
}
function cmdDashStop() {
  const pf = path.join(LOGS, 'dash.pid');
  if (!fs.existsSync(pf)) { console.log('no dash.pid (dashboard may not be running)'); return 0; }
  const pid = fs.readFileSync(pf, 'utf8').trim();
  try { run('taskkill', ['/PID', pid, '/T', '/F'], { timeout: 5000 }); } catch {}
  try { fs.unlinkSync(pf); } catch {}
  console.log('dashboard stopped (pid ' + pid + ')');
  return 0;
}

function cmdAutostart() {
  console.log('Startup cmd:', fs.existsSync(STARTUP) ? 'present → ' + STARTUP : 'MISSING');
  const r = run('powershell.exe', ['-NoProfile', '-Command', "Get-ScheduledTask | Where-Object { $_.TaskName -like 'HuahuaGBrain*' } | ForEach-Object { $_.TaskName + ' ' + $_.State }"]);
  console.log('Scheduled tasks:\n' + (r.out || '(none)'));
  return 0;
}

export async function main(argv = process.argv.slice(2)) {
  const [cmd = 'status', ...rest] = argv;
  switch (cmd) {
    case 'status': case 'st': cmdStatus(); return 0;
    case 'start': return cmdStart();
    case 'stop': return cmdStop();
    case 'restart': return cmdRestart();
    case 'backup': return cmdBackup();
    case 'health': case 'healthcheck': return cmdHealth();
    case 'logs': return cmdLogs(rest[0] || 'pg', Number(rest[1]) || 20);
    case 'dash': {
      const i = rest.indexOf('--port'); const p = i >= 0 ? rest[i + 1] : DASH_PORT;
      const r = spawnSync(process.execPath, [path.join(__dirname, 'gbrain-dash.mjs'), '--port', String(p)], { stdio: 'inherit' });
      return r.status ?? 0;
    }
    case 'dash-start': {
      const i = rest.indexOf('--port'); const p = i >= 0 ? rest[i + 1] : DASH_PORT;
      return cmdDashStart(Number(p));
    }
    case 'dash-stop': return cmdDashStop();
    case 'dash-status': {
      const alive = await dashAlive();
      console.log(alive ? `dashboard running: http://127.0.0.1:${DASH_PORT}` : 'dashboard not running');
      return alive ? 0 : 1;
    }
    case 'autostart-status': return cmdAutostart();
    case 'help': case '--help': case '-h':
      console.log('commands: status | start | stop | restart | backup | health | logs [pg|backup|health|dash] [N] | dash | dash-start [--port N] | dash-stop | dash-status | autostart-status');
      return 0;
    default:
      console.error(`unknown command: ${cmd}\nrun: node tools/gbrain-ctl.mjs help`);
      return 2;
  }
}

const isMain = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) main().then(c => process.exit(c ?? 0)).catch(e => { console.error(e.message || e); process.exit(1); });
