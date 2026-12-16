// Run after "dotnet build MealBrain.slnx". All consent and writes are synthetic, in a temporary catalogue.
import { mkdtemp, cp, rm, mkdir, readFile, readdir } from 'node:fs/promises';
import { spawn, execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { once } from 'node:events';
import assert from 'node:assert/strict';

const repo = fileURLToPath(new URL('../', import.meta.url));
const dll = name => join(repo, 'src', name, 'bin', 'Debug', 'net10.0', name + '.dll');
const root = await mkdtemp(join(tmpdir(), 'mealbrain-integration-'));
const recipes = join(root, 'data', 'recipes');
const serverPort = Number(process.argv[2] || 15187);
const origin = 'http://localhost:' + serverPort;
let server;
try {
  const seed = join(repo, 'data', 'recipes');
  await mkdir(recipes, {recursive:true});
  const index = JSON.parse(await readFile(join(seed, 'index.json'), 'utf8'));
  for (const item of ['index.json', ...index.entries.map(entry => entry.directory)])
    await cp(join(seed, item), join(recipes, item), {recursive:true});
  const run = (input, mode = '--tools') => execFileSync('dotnet', [dll('MealBrain.ModelLab'), mode], {
    cwd:root, input: input + '\n/exit\n', encoding:'utf8', timeout:20000 });
  assert.match(run('/case ryz\n/save\nn'), /ODMOWA/);
  assert(!(await readdir(recipes)).includes('local'));
  server = spawn('dotnet', [dll('MealBrain.Web'), '--port', String(serverPort)], {cwd:root, stdio:'ignore'});
  const get = async path => {
    const response = await fetch(origin + path, {signal:AbortSignal.timeout(3000)});
    assert.equal(response.status, 200);
    return response.json();
  };
  for (let i=0; i<80; i++) {
    assert.equal(server.exitCode, null, 'Serwer testowy zakończył pracę. Sprawdź port.');
    try { await get('/health'); break; } catch { await new Promise(resolve => setTimeout(resolve,150)); }
  }
  assert.equal((await get('/api/recipes')).catalog.count, 20);
  assert.match(run('/case ryz\n/save\nt\n/show'), /OK: .*U[0-9A-F]{16}/);
  const local = (await get('/api/recipes?collection=approved')).items;
  assert.equal(local.length, 1);
  assert.equal(local[0].title, 'Ryż z groszkiem');
  const detail = await get('/api/recipes/' + local[0].id);
  assert.equal(detail.approvedRevision, 1);
  assert.equal(detail.reviewStatus, 'approved');
  assert.equal((await get('/api/recipes?collection=approved&maxMinutes=30')).items[0].id, local[0].id);
  assert.match(run('/case ryz\n/save\nt', '--draft'), /OK: .*U[0-9A-F]{16}/);
  assert.equal((await readdir(join(recipes, 'local'))).length, 1);
  assert.equal((await get('/api/recipes?collection=demo')).items.length, 3);
  assert.equal((await get('/api/recipes')).catalog.count, 21);
  console.log('OK: refusal, confirmed tool save, Web reload, search, dialog retry and demo isolation.');
} finally {
  if (server && server.exitCode === null) {
    const closed = once(server, 'close');
    server.kill();
    await closed;
  }
  await rm(root, {recursive:true, force:true});
}
