// Run with the local Web server already listening on port 5187.
// Node built-ins only; no models, API keys, writes or external services.
import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import { createHash } from 'node:crypto';

const origin = new URL(process.argv[2] || 'http://localhost:5187');
if (!['localhost', '127.0.0.1', '[::1]'].includes(origin.hostname)) throw new Error('Tests require a loopback server.');
const root = new URL('../data/recipes/', import.meta.url);
const checks = [];
async function check(name, run) {
  try { await run(); checks.push(name); console.log('OK ' + name); }
  catch (error) { console.error('FAIL ' + name); throw error; }
}
async function get(path, status = 200, options = {}) {
  const response = await fetch(new URL(path, origin), { ...options, signal: AbortSignal.timeout(10000) });
  assert.equal(response.status, status, path);
  return response;
}
async function search(params) { return (await get('/api/recipes?' + new URLSearchParams(params))).json(); }
const ids = result => result.items.filter(x => !x.isApproved).map(x => x.id);
async function snapshot(directory = root) {
  const files = [];
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const url = new URL(encodeURIComponent(entry.name) + (entry.isDirectory() ? '/' : ''), directory);
    if (entry.isDirectory()) files.push(...await snapshot(url));
    else files.push([url.pathname, createHash('sha256').update(await readFile(url)).digest('hex')]);
  }
  return files.sort(([a], [b]) => a.localeCompare(b));
}
const before = await snapshot();
const index = JSON.parse(await readFile(new URL('index.json', root), 'utf8'));
const original = async id => JSON.parse(await readFile(new URL(index.entries.find(x => x.id === id).directory + '/recipe.json', root), 'utf8'));

await check('HTML, CSS, JS and icon are served locally', async () => {
  const html = await (await get('/')).text();
  assert.match(html, /lang="pl"/); assert.match(html, /color-scheme" content="dark"/);
  for (const asset of ['/styles.css', '/app.js', '/icon.svg']) await get(asset);
  const response = await get('/api/recipes');
  assert.match(response.headers.get('content-security-policy'), /default-src 'self'/);
  assert.equal(response.headers.get('cache-control'), 'no-store');
});
await check('The collection contains the same 20 records and source counts', async () => {
  const data = await search({});
  assert.equal(data.items.length, 20 + data.catalog.approved); assert.equal(data.catalog.count, data.items.length);
  assert.deepEqual(data.items.filter(x => !x.isApproved).map(x => x.id).sort(), index.entries.map(x => x.id).sort());
  assert.equal(data.catalog.screenshots, 5); assert.equal(data.catalog.websites, 15);
  assert.equal(data.catalog.knownTime, 10 + data.catalog.approved);
});
await check('Demo is independently selectable and does not imply user approval', async () => {
  const demo = await search({ collection: 'demo' });
  assert.deepEqual(ids(demo), ['R008', 'R006', 'R011']);
  assert(demo.items.every(x => x.isDemo && !x.isApproved));
  assert.deepEqual(ids(await search({ collection: 'demo', maxMinutes: '40' })), ['R008', 'R006']);
  const saved = await search({ collection: 'approved' });
  assert.equal(saved.items.length, saved.catalog.approved);
  assert(saved.items.every(x => x.isApproved && !x.isDemo));
  await get('/api/recipes?collection=bad', 400);
});
await check('Chicken in less than one hour returns the two expected recipes', async () => {
  const data = await search({ q: 'z kurczakiem mniej niż godzinę' });
  assert.deepEqual(ids(data), ['R008', 'R006']);
  assert.equal(data.filters.maxMinutes, 60); assert.equal(data.filters.strictLimit, true);
});
await check('30-minute filter excludes overnight oats and unknown durations', async () => {
  const data = await search({ maxMinutes: '30' });
  assert.deepEqual(ids(data), ['R010', 'R007', 'R009']);
  assert(data.items.every(x => x.totalTime && x.totalTime.maxMinutes <= 30));
});
await check('Text and dropdown time bounds use the tighter bound', async () => {
  assert.deepEqual(ids(await search({ q: 'mniej niż 40 min', maxMinutes: '60', ingredient: 'kurczak' })), ['R008']);
  assert.deepEqual(ids(await search({ q: 'do godziny', maxMinutes: '30' })), ['R010', 'R007', 'R009']);
});
await check('Ingredient include, exclude and category combine', async () => {
  assert.deepEqual(ids(await search({ ingredient: 'kurczak,ryż' })), ['R008']);
  const data = await search({ category: 'zupa', without: 'soczewica' });
  assert.deepEqual(ids(data), ['R017']);
  assert.deepEqual(ids(await search({ category: 'zupa' })), ['R011', 'R017']);
});
await check('A legitimate query with no matching recipe returns an empty list', async () => {
  assert.deepEqual(ids(await search({ q: 'smoczyowoc' })), []);
});
await check('Sorting by catalog returns stable IDs', async () => {
  assert.deepEqual(ids(await search({ sort: 'catalog' })), index.entries.map(x => x.id).sort());
});
await check('Invalid filter values return 400 with a readable message', async () => {
  for (const params of [{ maxMinutes: '-1' }, { maxMinutes: '10081' }, { maxMinutes: 'abc' },
    { sort: 'bad' }, { category: 'bad' }, { q: 'około 30 min' }, { q: 'x'.repeat(301) }]) {
    const response = await get('/api/recipes?' + new URLSearchParams(params), 400);
    assert.equal(typeof (await response.json()).message, 'string');
  }
});
await check('R001 keeps its missing unit and missing preparation instructions visible', async () => {
  const data = await (await get('/api/recipes/R001')).json();
  assert.equal(data.steps.length, 0); assert.equal(data.servings, null); assert.equal(data.times.total, null);
  assert(data.missing.some(x => /coconut oil: nie podano jednostki/.test(x)));
  assert(data.missing.some(x => /nie ma instrukcji/.test(x)));
  assert.equal(data.source.imageUrl, '/api/recipes/R001/image');
  assert.equal(data.reviewStatus, 'pending-user-review');
});
await check('JSON download preserves the entire shared recipe document', async () => {
  for (const id of ['R001', 'R004', 'R005', 'R006']) {
    const response = await get('/api/recipes/' + id + '/json');
    assert.match(response.headers.get('content-disposition'), new RegExp(id + '\\.json'));
    assert.deepEqual(await response.json(), await original(id));
  }
});
await check('Screenshots are served only for records with an original image', async () => {
  const response = await get('/api/recipes/R001/image');
  assert.equal(response.headers.get('content-type'), 'image/jpeg');
  assert((await response.arrayBuffer()).byteLength > 1000);
  await get('/api/recipes/R006/image', 404);
});
await check('Unknown records return 404', async () => {
  for (const suffix of ['', '/json', '/image']) await get('/api/recipes/R999' + suffix, 404);
});
await check('API does not accept writes', async () => {
  await get('/api/recipes/R006', 405, { method: 'POST' });
  await get('/api/recipes/R006', 405, { method: 'DELETE' });
});
await check('No catalog source files changed during the tests', async () => {
  assert.deepEqual(await snapshot(), before);
});
console.log(`Passed ${checks.length} web checks.`);
