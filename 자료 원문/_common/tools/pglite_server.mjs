// 임시 DB(프로세스 내장 PGlite)를 127.0.0.1 의 한 포트로 연다. 실행 검사(run_db_checks.py)만 쓴다.
// 메모리 안에만 있고 프로세스가 끝나면 사라진다. 외부로 접속하지 않는다.
//
// Supabase 를 흉내 낸 부분(실제 Supabase 와 다를 수 있음):
//   - 역할 anon, authenticated, service_role(bypassrls) 을 직접 만든다.
//   - extensions 스키마를 만들고 anon·authenticated·service_role 에 usage 를 준다(Supabase 기본값과 같게).
//   - storage.buckets 표를 최소 컬럼으로 만든다.
// 사용: node pglite_server.mjs <port>
import { PGlite } from '@electric-sql/pglite';
import { pg_trgm } from '@electric-sql/pglite/contrib/pg_trgm';
import { vector } from '@electric-sql/pglite-pgvector';
import { PGLiteSocketServer } from '@electric-sql/pglite-socket';

const port = Number(process.argv[2]);
if (!Number.isInteger(port) || port < 1024) {
  console.error('사용: node pglite_server.mjs <port>');
  process.exit(2);
}
const db = await PGlite.create({ extensions: { pg_trgm, vector } });
await db.exec(`
  create role anon nologin;
  create role authenticated nologin;
  create role service_role nologin bypassrls;
  create schema extensions;
  grant usage on schema extensions to anon, authenticated, service_role;
  create schema storage;
  create table storage.buckets (id text primary key, name text not null, public boolean default false);
`);
const server = new PGLiteSocketServer({ db, port, host: '127.0.0.1' });
await server.start();
const version = (await db.query('select version() as v')).rows[0].v;
console.log(`READY ${port} ${version}`);
const stop = async () => { try { await server.stop(); await db.close(); } finally { process.exit(0); } };
process.on('SIGTERM', stop);
process.on('SIGINT', stop);
