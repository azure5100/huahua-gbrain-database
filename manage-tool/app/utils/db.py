"""huahua-gbrain 数据库访问（只读查询 + 连接检测）。"""
import psycopg2
import psycopg2.extras

DSN = dict(host="127.0.0.1", port=5433, dbname="gbrain", user="huahua_admin", connect_timeout=3)


def connected() -> bool:
    try:
        with psycopg2.connect(**DSN) as c:
            return True
    except Exception:
        return False


def query(sql, params=None):
    with psycopg2.connect(**DSN) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params or ())
            return [dict(r) for r in cur.fetchall()]


def query_one(sql, params=None):
    rows = query(sql, params)
    return rows[0] if rows else None


def metrics():
    row = query_one("""
      SELECT
        (SELECT count(*) FROM pages WHERE deleted_at IS NULL) AS pages,
        (SELECT count(*) FROM pages) AS pages_total,
        (SELECT count(*) FROM content_chunks) AS chunks,
        (SELECT count(*) FROM content_chunks WHERE embedded_at IS NOT NULL) AS embedded,
        (SELECT count(*) FROM links) AS links,
        (SELECT count(DISTINCT tag) FROM tags) AS tags,
        (SELECT count(*) FROM timeline_entries) AS timeline
    """)
    return row or {}


def server_info():
    row = query_one("""
      SELECT current_setting('server_version') AS version,
             pg_postmaster_start_time() AS started_at,
             extract(epoch FROM now() - pg_postmaster_start_time())::bigint AS uptime_s,
             current_setting('port') AS port,
             current_setting('data_directory') AS data_dir,
             pg_size_pretty(pg_database_size(current_database())) AS db_size,
             (SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()) AS conns,
             current_setting('max_connections')::int AS max_conns,
             COALESCE(round(100.0 * blks_hit / NULLIF(blks_hit + blks_read, 0), 1), 0) AS cache_hit
      FROM pg_stat_database WHERE datname = current_database()
    """)
    return row or {}
