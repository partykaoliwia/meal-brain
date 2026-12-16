'use strict';

const $ = id => document.getElementById(id);
const make = (tag, text, className) => {
  const element = document.createElement(tag);
  if (text !== null && text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
};
const iconPaths = {
  bowl: '<path d="M3 11h18c-.5 6-4 9-9 9s-8.5-3-9-9Z"/><path d="M8 7c-2-3 3-3 1-6m6 6c-2-3 3-3 1-6M8 21h8"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.7"/><rect x="14" y="3" width="7" height="7" rx="1.7"/><rect x="3" y="14" width="7" height="7" rx="1.7"/><rect x="14" y="14" width="7" height="7" rx="1.7"/>',
  heart: '<path class="heart-icon" d="M20.8 4.7a5.4 5.4 0 0 0-7.6 0L12 5.9l-1.2-1.2a5.4 5.4 0 0 0-7.6 7.6L12 21l8.8-8.7a5.4 5.4 0 0 0 0-7.6Z"/>',
  search: '<circle cx="10.8" cy="10.8" r="7.3"/><path d="m16.2 16.2 4.5 4.5"/>',
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  refresh: '<path d="M20 7v5h-5M4 17v-5h5"/><path d="M6.1 6a8 8 0 0 1 13.3 2M4.6 16A8 8 0 0 0 18 18"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  people: '<path d="M15 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2m22 0v-2a4 4 0 0 0-3-3.9"/><circle cx="8" cy="7" r="4"/><path d="M16 3.1a4 4 0 0 1 0 7.8"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/>',
  print: '<path d="M6 9V3h12v6M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><path d="M6 14h12v7H6zM18 12h.01"/>',
  download: '<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
  utensils: '<path d="M4 3v6a3 3 0 0 0 6 0V3M7 3v18M20 21V3c-4 2-5 8 0 10"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>',
  leaf: '<path d="M20 3C10 2 3 6 4 13c1 6 9 8 13 3 3-4 3-9 3-13Z"/><path d="M3 21 15 9"/>',
  fish: '<path d="M3 12c5-9 13-9 17 0-4 9-12 9-17 0Z"/><path d="m3 12-2-4v8l2-4Zm13 0h.01M10 5l2 4m-2 10 2-4"/>'
};
function icon(name) {
  const span = make('span');
  // Only trusted, built-in vector paths go through innerHTML. All catalogue
  // text is rendered with textContent, including recipe titles and instructions.
  span.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (iconPaths[name] || iconPaths.utensils) + '</svg>';
  return span;
}
document.querySelectorAll('[data-icon]').forEach(node => node.replaceChildren(icon(node.dataset.icon).firstChild));

const storageKey = 'mealbrain.favorites.v1';
let favorites = new Set();
try { const stored = JSON.parse(localStorage.getItem(storageKey) || '[]'); if (Array.isArray(stored)) favorites = new Set(stored.filter(id => typeof id === 'string')); } catch {}
const params = new URLSearchParams(location.search);
const state = { category: params.get('category') || '', favoritesOnly: params.get('favorites') === '1',
  lastItems: [], catalog: null, request: null, detailRequest: null, recipe: null, lastFocused: null };
$('query').value = params.get('q') || '';
$('ingredient').value = params.get('ingredient') || '';
$('without').value = params.get('without') || '';
if ([...$('max-time').options].some(o => o.value === params.get('maxMinutes'))) $('max-time').value = params.get('maxMinutes');
if ([...$('sort').options].some(o => o.value === params.get('sort'))) $('sort').value = params.get('sort');
if (['approved', 'demo'].includes(params.get('collection'))) $('collection').value = params.get('collection');

const categoryOptions = [['', 'Wszystkie'], ['obiad', 'Obiady'], ['śniadanie', 'Śniadania'], ['zupa', 'Zupy'], ['przekąska', 'Przekąski'], ['ryba', 'Ryby']];
function categoryIcon(tags) { return tags.includes('ryba') ? 'fish' : tags.includes('zupa') ? 'bowl' : tags.includes('śniadanie') ? 'sun' : tags.includes('sałatka') ? 'leaf' : 'utensils'; }
function mainCategory(tags) { return tags.find(t => ['obiad', 'śniadanie', 'zupa', 'przekąska', 'sałatka', 'pieczywo', 'pasta do pieczywa'].includes(t)) || tags[0] || 'Przepis'; }
function upperFirst(value) { return value ? value[0].toLocaleUpperCase('pl') + value.slice(1) : ''; }
function formatNumber(value) { return Number(value).toLocaleString('pl-PL', { maximumFractionDigits: 2 }); }
function minutes(value) { const hour = Math.floor(value / 60), rest = value % 60; return hour ? formatNumber(hour) + ' godz.' + (rest ? ' ' + formatNumber(rest) + ' min' : '') : formatNumber(value) + ' min'; }
function duration(time) { return !time ? 'Nie podano' : time.minMinutes === time.maxMinutes ? minutes(time.maxMinutes) : formatNumber(time.minMinutes) + '–' + formatNumber(time.maxMinutes) + ' min'; }

function renderCategories() {
  const focusedCategory = document.activeElement?.dataset.category;
  $('categories').replaceChildren();
  for (const [value, label] of categoryOptions) {
    if (value && state.catalog && !state.catalog.categories.includes(value)) continue;
    const button = make('button', label, 'category-button'); button.type = 'button'; button.dataset.category = value;
    button.setAttribute('aria-pressed', String(state.category === value));
    button.onclick = () => { state.category = value; renderCategories(); loadRecipes(); };
    $('categories').append(button);
  }
  if (focusedCategory !== undefined) $('categories').querySelector(`[data-category="${CSS.escape(focusedCategory)}"]`)?.focus();
}
function updateNavigation() {
  const ids = state.catalog?.ids;
  const count = ids ? ids.filter(id => favorites.has(id)).length : favorites.size;
  $('favorite-count').textContent = count;
  $('nav-all').classList.toggle('active', !state.favoritesOnly);
  $('nav-favorites').classList.toggle('active', state.favoritesOnly);
  $('nav-all').toggleAttribute('aria-current', !state.favoritesOnly);
  $('nav-favorites').toggleAttribute('aria-current', state.favoritesOnly);
  if (!state.favoritesOnly) $('nav-all').setAttribute('aria-current', 'page');
  else $('nav-favorites').setAttribute('aria-current', 'page');
  $('page-title').textContent = state.favoritesOnly ? 'Twoje ulubione przepisy.' : 'Na co masz dziś ochotę?';
  $('page-subtitle').textContent = state.favoritesOnly ? 'Pomysły, do których chcesz wracać.' : 'Wybierz składniki. Znajdź coś dla siebie.';
  $('collection-heading').firstChild.textContent = state.favoritesOnly ? 'Zapisane przepisy ' : 'Twoje przepisy ';
}
function setMode(favoritesOnly) { state.favoritesOnly = favoritesOnly; updateNavigation(); updateUrl(); renderCards(); }
function favoriteButton(id, title, detail = false) {
  const button = make('button', null, detail ? 'secondary-button' : 'icon-button favorite-button'); button.type = 'button';
  const selected = favorites.has(id); button.dataset.favoriteId = id;
  button.setAttribute('aria-pressed', String(selected));
  button.setAttribute('aria-label', (selected ? 'Usuń z ulubionych: ' : 'Dodaj do ulubionych: ') + title);
  button.title = selected ? 'Usuń z ulubionych' : 'Dodaj do ulubionych';
  button.append(icon('heart')); if (detail) { button.append(make('span', selected ? 'W ulubionych' : 'Dodaj do ulubionych')); button.classList.toggle('selected', selected); }
  button.onclick = () => {
    if (favorites.has(id)) favorites.delete(id); else favorites.add(id);
    try { localStorage.setItem(storageKey, JSON.stringify([...favorites])); } catch {
      $('live-status').textContent = 'Ulubione są dostępne w tej sesji. Przeglądarka nie pozwala ich zapisać.';
    }
    updateNavigation(); renderCards();
    if (state.recipe) renderDetail(state.recipe, false);
    if (!detail) document.querySelector(`[data-favorite-id="${CSS.escape(id)}"]`)?.focus();
    else $('recipe-dialog').querySelector('[data-favorite-id]')?.focus();
  };
  return button;
}

function updateUrl() {
  const p = new URLSearchParams();
  for (const [id, key] of [['query', 'q'], ['ingredient', 'ingredient'], ['without', 'without'], ['max-time', 'maxMinutes']]) if ($(id).value.trim()) p.set(key, $(id).value.trim());
  if (state.category) p.set('category', state.category);
  if ($('collection').value) p.set('collection', $('collection').value);
  if (state.favoritesOnly) p.set('favorites', '1');
  if ($('sort').value !== 'time') p.set('sort', $('sort').value);
  history.replaceState(null, '', location.pathname + (p.size ? '?' + p : '') + location.hash);
  $('reset-button').hidden = !['query', 'ingredient', 'without', 'max-time', 'collection'].some(id => $(id).value.trim()) && !state.category;
}
async function getJson(url, signal) {
  const response = await fetch(url, { signal, cache: 'no-store' });
  let data; try { data = await response.json(); } catch { throw new Error('Nie udało się odczytać odpowiedzi aplikacji.'); }
  if (!response.ok) throw new Error(data.message || 'Nie udało się pobrać przepisów. Spróbuj ponownie.');
  return data;
}
function showSkeleton() {
  $('recipe-grid').replaceChildren();
  for (let i = 0; i < 6; i++) {
    const card = make('div', null, 'recipe-card loading-card'); card.setAttribute('aria-hidden', 'true');
    for (const width of ['short', 'medium', '', 'medium']) card.append(make('div', null, 'loading-line ' + width));
    $('recipe-grid').append(card);
  }
}
async function loadRecipes() {
  updateUrl(); state.request?.abort(); const request = new AbortController(); state.request = request;
  $('search-error').hidden = true; $('empty-state').hidden = true; $('recipe-grid').setAttribute('aria-busy', 'true');
  $('refresh-button').disabled = true;
  if (!state.catalog) showSkeleton();
  const p = new URLSearchParams(location.search); p.delete('favorites');
  try {
    const data = await getJson('/api/recipes?' + p, request.signal);
    if (state.request !== request) return;
    state.lastItems = data.items; state.catalog = data.catalog;
    $('total-nav').textContent = data.catalog.count;
    $('about-stats').textContent = `W katalogu jest ${data.catalog.count} przepisów. Liczba lokalnych zapisów po zatwierdzeniu wynosi ${data.catalog.approved}.`;
    $('collection-note').textContent = ({
      demo: 'Sprawdzone ze źródłem na potrzeby demonstracji. Czekają na Twoją ocenę.',
      approved: 'Wersje zapisane po Twoim potwierdzeniu w konsoli.'
    })[$('collection').value] || 'Kolekcja startowa i Twoje lokalne zapisy.';
    $('search-hint').hidden = data.filters.maxMinutes === null;
    $('search-hint').textContent = data.filters.maxMinutes === null ? '' : `Czas całkowity: ${data.filters.strictLimit ? 'mniej niż' : 'do'} ${formatNumber(data.filters.maxMinutes)} min. Pomijamy przepisy bez podanego czasu całkowitego.`;
    renderCategories(); updateNavigation(); renderCards();
  } catch (error) {
    if (error.name === 'AbortError' || state.request !== request) return;
    state.lastItems = [];
    $('recipe-grid').replaceChildren(); $('result-count').textContent = '—';
    $('search-error').textContent = error.message; $('search-error').hidden = false;
    $('live-status').textContent = error.message;
  } finally { if (state.request === request) { $('recipe-grid').setAttribute('aria-busy', 'false'); $('refresh-button').disabled = false; } }
}
function renderCards() {
  if (!$('search-error').hidden) { $('recipe-grid').replaceChildren(); $('empty-state').hidden = true; return; }
  const items = state.lastItems.filter(r => !state.favoritesOnly || favorites.has(r.id));
  $('recipe-grid').replaceChildren();
  $('result-count').textContent = items.length;
  $('live-status').textContent = 'Liczba znalezionych przepisów: ' + items.length;
  $('empty-state').hidden = items.length !== 0;
  const noFavorites = state.favoritesOnly && !(state.catalog?.ids || []).some(id => favorites.has(id));
  $('empty-title').textContent = noFavorites ? 'Zachowaj coś na później.' : 'Nic nie pasuje do tych filtrów.';
  $('empty-description').textContent = noFavorites ? 'Kliknij serce przy przepisie, żeby mieć go zawsze pod ręką.' : 'Spróbuj zmienić składnik lub wybrać inny limit czasu.';
  $('empty-icon').replaceChildren(icon(noFavorites ? 'heart' : 'search'));
  $('empty-reset').textContent = noFavorites ? 'Przeglądaj przepisy' : 'Wyczyść filtry';
  for (const r of items) {
    const card = make('article', null, 'recipe-card'); card.dataset.recipeId = r.id;
    const top = make('div', null, 'card-top'), category = make('span', null, 'category-label');
    category.append(icon(categoryIcon(r.tags)), make('span', upperFirst(mainCategory(r.tags)))); top.append(category, favoriteButton(r.id, r.title));
    const h3 = make('h3'), title = make('button', r.title, 'card-title'); title.type = 'button';
    title.onclick = () => openRecipe(r.id, title); h3.append(title);
    const names = r.ingredients.filter(Boolean).join(', ') + (r.ingredientCount > r.ingredients.length ? '…' : '');
    const facts = make('div', null, 'card-facts');
    const time = make('span', null, 'fact' + (!r.totalTime ? ' fact-unknown' : '')); time.title = 'Czas całkowity';
    time.append(icon('clock'), make('span', r.totalTime ? duration(r.totalTime) : 'Czas niepodany'));
    const portions = make('span', null, 'fact'); portions.title = 'Liczba porcji lub uzysk ze źródła';
    portions.append(icon('people'), make('span', r.servings === null ? 'Porcje niepodane' : 'Porcje: ' + r.servings)); facts.append(time, portions);
    const bottom = make('div', null, 'card-bottom');
    if (r.hasMissingData) { const badge = make('span', null, 'missing-badge'); badge.append(icon('info'), make('span', 'Do uzupełnienia')); bottom.append(badge); }
    if (r.isApproved || r.isDemo) bottom.append(make('span', r.isDemo ? 'Demo' : 'Zatwierdzony', 'record-kind'));
    bottom.append(make('span', r.id, 'recipe-id'));
    card.append(top, h3, make('p', names, 'card-ingredients'), facts, bottom); $('recipe-grid').append(card);
  }
}
function clearFilters(all = false) {
  for (const id of ['query', 'ingredient', 'without', 'max-time']) $(id).value = '';
  $('sort').value = 'time'; $('collection').value = ''; state.category = '';
  if (all) state.favoritesOnly = false;
  updateNavigation(); renderCategories(); loadRecipes();
}

const checkedIngredients = new Map();
function detailFact(label, value, iconName) {
  const fact = make('div', null, 'detail-fact'), text = make('div'); text.append(make('small', label), make('strong', value)); fact.append(icon(iconName), text); return fact;
}
function renderDetail(r, focus = true) {
  state.recipe = r;
  const content = make('article', null, 'detail-content');
  const heading = make('div', null, 'detail-heading'), category = make('span', null, 'category-label');
  category.append(icon(categoryIcon(r.tags)), make('span', upperFirst(mainCategory(r.tags)))); heading.append(category, make('span', r.id, 'recipe-id'));
  const title = make('h2', r.title); title.id = 'recipe-title';
  const facts = make('div', null, 'detail-facts'); facts.append(detailFact('Czas całkowity', duration(r.times.total), 'clock'), detailFact('Porcje / uzysk', r.servings === null ? 'Nie podano' : String(r.servings), 'people'));
  content.append(heading, title, facts);
  const stages = [['Przygotowanie', r.times.preparation], ['Obróbka', r.times.cooking], ['Odpoczynek / chłodzenie', r.times.resting]].filter(([, value]) => value);
  if (stages.length) { const row = make('div', null, 'time-breakdown'); for (const [label, value] of stages) { const line = make('span'); line.append(make('span', label), make('strong', duration(value))); row.append(line); } content.append(row); }
  if (r.yieldNote) content.append(make('p', r.yieldNote, 'yield-note'));
  const actions = make('div', null, 'detail-actions'); actions.append(favoriteButton(r.id, r.title, true));
  const print = make('button', null, 'secondary-button'); print.type = 'button'; print.append(icon('print'), make('span', 'Drukuj')); print.onclick = () => window.print(); actions.append(print);
  const download = make('a', null, 'secondary-button'); download.href = `/api/recipes/${encodeURIComponent(r.id)}/json`; download.download = r.id + '.json'; download.append(icon('download'), make('span', 'Pobierz JSON')); actions.append(download); content.append(actions);
  const columns = make('div', null, 'detail-columns'), ingredients = make('section'), preparation = make('section');
  ingredients.append(make('h3', 'Składniki')); const ul = make('ul', null, 'ingredient-list');
  if (!checkedIngredients.has(r.id)) checkedIngredients.set(r.id, new Set()); const checked = checkedIngredients.get(r.id);
  for (const ingredient of r.ingredients) {
    const li = make('li'), label = make('label', null, 'ingredient-row'), check = make('input'); check.type = 'checkbox'; check.checked = checked.has(ingredient.id);
    check.onchange = () => check.checked ? checked.add(ingredient.id) : checked.delete(ingredient.id);
    const body = make('span', null, 'ingredient-body'); body.append(make('span', ingredient.name || 'Składnik bez nazwy', 'ingredient-name'));
    const quantity = ingredient.quantity.replace('[ILOŚĆ DO UZUPEŁNIENIA]', 'Ilość niepodana').replace('[BRAK JEDNOSTKI]', '— jednostka niepodana');
    body.append(make('span', quantity + (ingredient.optional ? ' · opcjonalnie' : ''), 'ingredient-quantity'));
    if (ingredient.qualifiers.length) body.append(make('span', ingredient.qualifiers.join('; '), 'ingredient-qualifier'));
    label.append(check, body); li.append(label); ul.append(li);
  }
  ingredients.append(ul, make('p', 'Odznaczaj składniki w trakcie przygotowania.', 'ingredient-tip')); preparation.append(make('h3', 'Przygotowanie'));
  if (!r.steps.length) preparation.append(make('p', 'W źródle nie ma instrukcji przygotowania. Ten fragment wymaga uzupełnienia.', 'no-steps'));
  else { const ol = make('ol', null, 'step-list'); r.steps.forEach(step => ol.append(make('li', step.text))); preparation.append(ol); }
  columns.append(ingredients, preparation); content.append(columns);
  if (r.missing.length) { const missing = make('section', null, 'missing-section'); missing.append(make('h3', 'Dane do uzupełnienia')); const list = make('ul'); r.missing.forEach(message => list.append(make('li', message))); missing.append(list); content.append(missing); }
  const source = make('section', null, 'source-section'); source.append(make('h3', 'Źródło przepisu'), make('p', r.source.author));
  if (r.source.url) { const link = make('a', 'Zobacz oryginalny przepis', 'source-link'); link.href = r.source.url; link.target = '_blank'; link.rel = 'noopener noreferrer'; source.append(link); }
  if (r.source.imageUrl) { const details = make('details'), summary = make('summary', 'Zobacz oryginalny screen'), img = make('img', null, 'source-image'); img.src = r.source.imageUrl; img.alt = 'Oryginalny screen przepisu: ' + r.title; img.loading = 'lazy'; details.append(summary, img); source.append(details); }
  if (r.source.basis === 'curated-polish-note') source.append(make('p', 'Opis opracowano po polsku na podstawie wskazanego źródła.', 'source-caption'));
  if (r.notes.length) { const notes = make('ul'); r.notes.forEach(note => notes.append(make('li', note))); source.append(notes); }
  if (r.hasOriginalMeasures) source.append(make('p', 'Zachowano oryginalne miary cup lub oz. Nie przeliczano ich automatycznie na gramy.', 'source-caption'));
  const status = r.reviewStatus === 'approved' ? `Zapis lokalny. Zatwierdzona wersja ${r.approvedRevision}.`
    : r.isDemo ? 'Przepis demonstracyjny. Czeka na Twoją ocenę.' : 'Ten przepis czeka na Twój przegląd.';
  content.append(source, make('p', status, 'review-footnote'));
  $('recipe-detail').replaceChildren(content);
  if (focus) { $('recipe-dialog').scrollTop = 0; $('close-recipe').focus(); }
  document.title = r.title + ' — MealBrAIn';
}
function openRecipe(id, trigger) { state.lastFocused = trigger; location.hash = 'przepis/' + encodeURIComponent(id); }
async function followHash() {
  const match = /^#przepis\/(.+)$/.exec(location.hash);
  if (!match) { state.detailRequest?.abort(); if ($('recipe-dialog').open) $('recipe-dialog').close(); state.recipe = null; document.title = 'MealBrAIn — Twoje przepisy'; return; }
  state.detailRequest?.abort(); state.detailRequest = new AbortController();
  if (!$('recipe-dialog').open) $('recipe-dialog').showModal();
  const loading = make('p', 'Otwieram przepis…', 'detail-loading'); loading.id = 'recipe-title';
  $('recipe-detail').replaceChildren(loading);
  try { const r = await getJson('/api/recipes/' + encodeURIComponent(decodeURIComponent(match[1])), state.detailRequest.signal); renderDetail(r); }
  catch (error) { if (error.name !== 'AbortError') { const message = make('p', error.message, 'detail-loading'); message.id = 'recipe-title'; $('recipe-detail').replaceChildren(message); } }
}
function closeRecipe() {
  const recipeId = state.recipe?.id;
  state.detailRequest?.abort(); if ($('recipe-dialog').open) $('recipe-dialog').close(); state.recipe = null;
  history.replaceState(null, '', location.pathname + location.search); document.title = 'MealBrAIn — Twoje przepisy';
  if (state.lastFocused?.isConnected) state.lastFocused.focus();
  else if (recipeId) (document.querySelector(`[data-recipe-id="${CSS.escape(recipeId)}"] .card-title`) || $('query')).focus();
  else $('query').focus();
}

$('search-form').onsubmit = event => { event.preventDefault(); loadRecipes(); };
for (const id of ['max-time', 'sort', 'collection']) $(id).onchange = () => loadRecipes();
$('query').addEventListener('search', () => { if (!$('query').value) loadRecipes(); });
$('reset-button').onclick = () => clearFilters();
$('empty-reset').onclick = () => clearFilters(state.favoritesOnly && !(state.catalog?.ids || []).some(id => favorites.has(id)));
$('refresh-button').onclick = () => loadRecipes();
$('nav-all').onclick = () => setMode(false);
$('nav-favorites').onclick = () => setMode(true);
$('close-recipe').onclick = closeRecipe;
$('recipe-dialog').addEventListener('cancel', event => { event.preventDefault(); closeRecipe(); });
$('recipe-dialog').addEventListener('click', event => { if (event.target === $('recipe-dialog')) { const rect = event.target.getBoundingClientRect(); if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) closeRecipe(); } });
$('about-button').onclick = () => $('about-dialog').showModal();
$('close-about').onclick = () => $('about-dialog').close();
window.addEventListener('hashchange', followHash);
window.addEventListener('storage', event => { if (event.key === storageKey) { try { const list = JSON.parse(event.newValue || '[]'); favorites = new Set(Array.isArray(list) ? list.filter(x => typeof x === 'string') : []); updateNavigation(); renderCards(); if (state.recipe) renderDetail(state.recipe, false); } catch {} } });
renderCategories(); updateNavigation(); loadRecipes(); followHash();
