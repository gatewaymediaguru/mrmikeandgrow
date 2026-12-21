/* Mr. Mike's Media: the site-wide media player.
 *
 * - Plays every .mp3 / .mp4 (and other common audio and video) in the site's media/ folder, in name order.
 * - On the home page it sits under the intro (the <div id="mmp-slot"> in content/pages/index.html) and starts
 *   playing with the sound off; one tap turns the sound on. On every other page it becomes a small bar at the
 *   bottom of the screen.
 * - Once someone taps it, it keeps playing for the whole visit: links inside the site swap only the page
 *   content, so the music never stops. It stops only when they pause it or close it.
 * - Cover art: a picture with the same name as the song (Song.mp3 + Song.jpg) wins, then the art saved inside
 *   the mp3 itself, then media/cover.jpg. The song title and artist saved in the mp3 are used when present.
 * - Albums: each folder inside media/ is an album (media/grow-harder/ shows as "Grow Harder"), with its own
 *   cover.jpg. Albums play in folder-name order, then any loose files in media/ itself.
 * - Order: files play in name order, so 01_, 02_ ... set the order (the number is hidden in titles).
 *   An optional media/playlist.json ([{"file":"grow-harder/Song.mp3","title":"...","album":"...","art":"..."}, ...])
 *   overrides all of this.
 * - Pages that may not show the Mr. Mike avatar (Ark Jordan, F.U.S.S., Hearthland, Fish & Loaves) hide the
 *   cover art and video picture; the sound keeps playing.
 * No packages, no keys. Everything here is public.
 */
(() => {
'use strict';
if (window.__mmp) return;
window.__mmp = true;

const CFG = { owner: 'gatewaymediaguru', repo: 'mrmikeandgrow', branch: 'main', folder: 'media', brand: "Mr. Mike's Media" };
const SITE = new URL('../', document.currentScript.src);   // this file lives in assets/
const MEDIA = new URL(CFG.folder + '/', SITE);
const KEY = 'mmp.v1';
const VIDEO = ['mp4', 'webm', 'm4v', 'mov', 'ogv'];
const AUDIO = ['mp3', 'm4a', 'aac', 'wav', 'ogg', 'oga', 'flac', 'opus'];
const IMAGE = ['jpg', 'jpeg', 'png', 'webp', 'gif'];

const ext = n => (n.split('.').pop() || '').toLowerCase();
const stem = n => n.replace(/\.[^.]+$/, '');
const titleCase = t => t.replace(/\b[a-z]/g, c => c.toUpperCase());
const pretty = n => stem(n).replace(/^\d+[\s._-]+/, '').replace(/[_-]+/g, ' ').replace(/\s+/g, ' ').trim();
const fileUrl = n => new URL(n.split('/').map(encodeURIComponent).join('/'), MEDIA).href;
const fmt = s => { if (!isFinite(s)) return '0:00'; s = Math.floor(s); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = String(s % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`; };
const store = {
  get(k, d) { try { return JSON.parse(sessionStorage.getItem(k)) ?? d; } catch (e) { return d; } },
  set(k, v) { try { sessionStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
};

/* ---------- reading the title, artist and cover art saved inside an mp3 (ID3v2) ---------- */
const syncsafe = (b, o) => (b[o] & 127) << 21 | (b[o + 1] & 127) << 14 | (b[o + 2] & 127) << 7 | (b[o + 3] & 127);
const be32 = (b, o) => (b[o] << 24 >>> 0) + (b[o + 1] << 16) + (b[o + 2] << 8) + b[o + 3];
const ascii = (b, o, n) => String.fromCharCode(...b.subarray(o, o + n));
const unsync = d => { const out = []; for (let i = 0; i < d.length; i++) { out.push(d[i]); if (d[i] === 0xFF && d[i + 1] === 0) i++; } return Uint8Array.from(out); };
function textOf(enc, d) {
  let label = ['windows-1252', 'utf-16le', 'utf-16be', 'utf-8'][enc] || 'windows-1252';
  if (enc === 1 && d[0] === 0xFE && d[1] === 0xFF) { label = 'utf-16be'; d = d.subarray(2); }
  else if (enc === 1 && d[0] === 0xFF && d[1] === 0xFE) d = d.subarray(2);
  try { return new TextDecoder(label).decode(d).split('\0')[0].trim(); } catch (e) { return ''; }
}
function afterTerm(d, i, enc) {
  if (enc === 1 || enc === 2) { for (; i + 1 < d.length; i += 2) if (d[i] === 0 && d[i + 1] === 0) return i + 2; }
  else { for (; i < d.length; i++) if (d[i] === 0) return i + 1; }
  return d.length;
}
function parseID3(b) {
  if (b.length < 10 || ascii(b, 0, 3) !== 'ID3') return null;
  const v = b[3], flags = b[5];
  if (v < 2 || v > 4) return null;
  let end = Math.min(b.length, 10 + syncsafe(b, 6)), o = 10;
  if ((flags & 0x80) && v < 4) { const body = unsync(b.subarray(10, end)); const nb = new Uint8Array(10 + body.length); nb.set(b.subarray(0, 10)); nb.set(body, 10); b = nb; end = nb.length; }
  if ((flags & 0x40) && v > 2) o += v === 4 ? syncsafe(b, 10) : be32(b, 10) + 4;
  const out = {}; let pic = null;
  const hdr = v === 2 ? 6 : 10;
  while (o + hdr <= end) {
    const id = ascii(b, o, v === 2 ? 3 : 4);
    if (!/^[A-Z0-9]{3,4}$/.test(id)) break;
    const size = v === 2 ? (b[o + 3] << 16 | b[o + 4] << 8 | b[o + 5]) : v === 4 ? syncsafe(b, o + 4) : be32(b, o + 4);
    if (size <= 0 || o + hdr + size > end) break;
    const ff = v === 2 ? 0 : b[o + 9];
    let d = b.subarray(o + hdr, o + hdr + size);
    o += hdr + size;
    if (v === 3 && (ff & 0xC0)) continue;          // compressed or encrypted: skip
    if (v === 4 && (ff & 0x0C)) continue;
    if (v === 4 && (ff & 0x02)) d = unsync(d);
    if (v === 4 && (ff & 0x01)) d = d.subarray(4);
    if (id === 'TIT2' || id === 'TT2') out.title = textOf(d[0], d.subarray(1));
    else if (id === 'TPE1' || id === 'TP1') out.artist = textOf(d[0], d.subarray(1));
    else if (id === 'APIC' || id === 'PIC') {
      const enc = d[0]; let i, mime, type;
      if (id === 'PIC') { mime = ascii(d, 1, 3).toUpperCase() === 'PNG' ? 'image/png' : 'image/jpeg'; type = d[4]; i = 5; }
      else { const m = afterTerm(d, 1, 0); mime = ascii(d, 1, m - 2) || 'image/jpeg'; type = d[m]; i = m + 1; }
      const data = d.subarray(afterTerm(d, i, enc));
      if (data[0] === 0x89 && data[1] === 0x50) mime = 'image/png';
      else if (data[0] === 0xFF && data[1] === 0xD8) mime = 'image/jpeg';
      if (data.length > 100 && (!pic || (type === 3 && pic.type !== 3))) pic = { type, mime, data };
    }
  }
  if (pic) out.art = URL.createObjectURL(new Blob([pic.data], { type: pic.mime.includes('/') ? pic.mime : 'image/' + pic.mime.toLowerCase() }));
  return out;
}
async function readHead(url, n) {
  const r = await fetch(url, { headers: { Range: `bytes=0-${n - 1}` } });
  if (!r.ok || !r.body) throw new Error('read failed');
  const rd = r.body.getReader(), parts = []; let got = 0;
  while (got < n) { const { done, value } = await rd.read(); if (done) break; parts.push(value); got += value.length; }
  rd.cancel().catch(() => {});
  const out = new Uint8Array(Math.min(got, n)); let o = 0;
  for (const p of parts) { const s = p.subarray(0, out.length - o); out.set(s, o); o += s.length; if (o >= out.length) break; }
  return out;
}
async function readTags(url, needArt) {         // titles sit at the front; the picture is read only when needed
  let b = await readHead(url, 32 * 1024);
  if (b.length < 10 || ascii(b, 0, 3) !== 'ID3') return null;
  let t = parseID3(b);
  const need = 10 + syncsafe(b, 6);
  if (needArt && !t.art && need > b.length && need <= 16 * 1024 * 1024) t = parseID3(await readHead(url, need));
  return t;
}

/* ---------- finding the files ---------- */
const byName = (a, b) => a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' });
function fromNames(names, dir = '', album = '') {    // names: the files in one folder; dir: that folder inside media/
  const path = n => (dir ? dir + '/' : '') + n;
  const art = {}; let cover = '';
  names.forEach(n => { if (IMAGE.includes(ext(n))) { art[stem(n).toLowerCase()] = fileUrl(path(n)); if (/^(cover|folder|art)$/i.test(stem(n))) cover = fileUrl(path(n)); } });
  return names
    .filter(n => VIDEO.includes(ext(n)) || AUDIO.includes(ext(n)))
    .sort((a, b) => byName(stem(a).replace(/_+/g, ' '), stem(b).replace(/_+/g, ' ')))   // "Song" before "Song II"
    .map(n => ({ file: path(n), url: fileUrl(path(n)), title: pretty(n), album, type: VIDEO.includes(ext(n)) ? 'video' : 'audio',
                 own: art[stem(n).toLowerCase()] || '', cover }));
}
async function loadList() {
  const cached = store.get(KEY + '.list', null);
  if (cached && Date.now() - cached.at < 30 * 60 * 1000 && cached.items.length) return cached.items;
  let items = [];
  try {                                              // 1) optional hand-made media/playlist.json
    const r = await fetch(new URL('playlist.json', MEDIA), { cache: 'no-cache' });
    if (r.ok) {
      const j = await r.json();
      items = (Array.isArray(j) ? j : (j.items || [])).filter(x => x && x.file).map(x => ({
        file: x.file, url: /^https?:/.test(x.file) ? x.file : fileUrl(x.file), title: x.title || pretty(x.file.split('/').pop()), fixedTitle: !!x.title, album: x.album || '',
        type: x.type || (VIDEO.includes(ext(x.file)) ? 'video' : 'audio'),
        own: x.art ? (/^https?:/.test(x.art) ? x.art : fileUrl(x.art)) : '', cover: '' }));
    }
  } catch (e) {}
  if (!items.length) {                               // 2) automatic: ask GitHub what is in the folder
    const api = p => fetch(`https://api.github.com/repos/${CFG.owner}/${CFG.repo}/contents/${p.split('/').map(encodeURIComponent).join('/')}?ref=${CFG.branch}`)
      .then(r => r.ok ? r.json() : []).catch(() => []);
    const top = await api(CFG.folder);
    const files = list => list.filter(f => f.type === 'file').map(f => f.name);
    const dirs = top.filter(f => f.type === 'dir').map(f => f.name).sort(byName);
    const albums = await Promise.all(dirs.map(d => api(`${CFG.folder}/${d}`)));
    dirs.forEach((d, i) => { items.push(...fromNames(files(albums[i]), d, titleCase(pretty(d)))); });
    items.push(...fromNames(files(top)));
  }
  if (items.length) store.set(KEY + '.list', { at: Date.now(), items });
  return items;
}

/* ---------- the player ---------- */
const root = document.createElement('div');
root.id = 'mmp'; root.className = 'mmp'; root.hidden = true;
root.setAttribute('role', 'region'); root.setAttribute('aria-label', 'Media player');
root.innerHTML = `
<div class="mmp-row">
  <div class="mmp-thumb"><video playsinline preload="metadata"></video><img alt=""><span class="mmp-letter">♪</span><span class="mmp-eq" aria-hidden="true"><i></i><i></i><i></i><i></i></span></div>
  <div class="mmp-info">
    <span class="mmp-brand"></span>
    <b class="mmp-title">Loading…</b>
    <span class="mmp-sub"></span>
    <div class="mmp-seek"><span class="mmp-cur">0:00</span><input type="range" min="0" max="1000" value="0" aria-label="Seek"><span class="mmp-dur">0:00</span></div>
  </div>
  <div class="mmp-ctrls">
    <button class="mmp-shuf" title="Shuffle" aria-label="Shuffle" aria-pressed="false">⤮</button>
    <button class="mmp-prev" title="Previous" aria-label="Previous">⏮</button>
    <button class="mmp-play" title="Play" aria-label="Play">▶</button>
    <button class="mmp-next" title="Next" aria-label="Next">⏭</button>
    <button class="mmp-mute" title="Sound off" aria-label="Sound off">🔊</button>
    <button class="mmp-full" title="Full screen" aria-label="Full screen">⛶</button>
    <button class="mmp-listbtn" title="Playlist" aria-label="Playlist" aria-expanded="false">☰</button>
    <button class="mmp-close" title="Stop and close" aria-label="Stop and close">✕</button>
  </div>
</div>
<ol class="mmp-list" aria-label="Playlist"></ol>
<button class="mmp-sound"><span>🔊 Tap for sound</span></button>`;
const q = s => root.querySelector(s);
const el = q('video'), artImg = q('.mmp-thumb img'), bar = q('.mmp-seek input'), soundBtn = q('.mmp-sound');
q('.mmp-brand').textContent = CFG.brand;

const S = store.get(KEY, {});
let items = [], order = [], pos = 0, shuffle = !!S.shuffle, failStreak = 0;
let activated = !!S.activated;   // the visitor has tapped the player this visit
let closed = !!S.closed;         // the visitor closed it with ✕
let previewing = false;          // playing with the sound off before the first tap
let userMuted = !!S.userMuted;   // the visitor turned the sound off themselves
let navigated = false, lastSave = 0, tagsRunning = false;

const cur = () => items[order[pos]];
const docked = () => root.classList.contains('docked');
const noAvatarPage = () => /assets\/logos\//.test(document.querySelector('link[rel="icon"][sizes="32x32"]')?.getAttribute('href') || '');
const artOf = it => it ? (it.own || it.embedded || it.cover || '') : '';

function save() {
  lastSave = Date.now();
  store.set(KEY, { url: cur()?.url, t: el.currentTime || 0, playing: !el.paused && !previewing, activated, closed, userMuted, shuffle });
}
function ask(text) { soundBtn.firstChild.textContent = text; root.classList.add('ask'); }
function unask() { root.classList.remove('ask'); }

function place() {
  const slot = document.getElementById('mmp-slot');
  if (slot) {
    if (root.parentNode !== slot) slot.appendChild(root);
    root.classList.add('docked'); root.classList.remove('floating', 'list-open');
    root.hidden = !items.length;
    const home = document.getElementById('mmp-home'); if (home) home.hidden = !items.length;
  } else {
    if (root.parentNode !== document.body) document.body.appendChild(root);
    root.classList.add('floating'); root.classList.remove('docked');
    if (!activated && !el.paused) { el.pause(); previewing = false; }   // the silent preview stays on the home page
    root.hidden = !(activated && !closed && items.length);
  }
  root.classList.toggle('noart', noAvatarPage());
  document.documentElement.classList.toggle('mmp-pad', !root.hidden && root.classList.contains('floating'));
  showNow();
}

function render() {
  const ol = q('.mmp-list'); ol.innerHTML = '';
  const albums = new Set(items.map(x => x.album)).size > 1 || items.some(x => x.album);
  items.forEach((it, i) => {
    if (albums && (i === 0 || it.album !== items[i - 1].album)) {
      const h = document.createElement('li'); h.className = 'mmp-album';
      const n = items.filter(x => x.album === it.album).length;
      h.textContent = `${it.album || 'More'} · ${n} ${n === 1 ? 'track' : 'tracks'}`;
      ol.appendChild(h);
    }
    const li = document.createElement('li'); li.dataset.i = i;
    const b = document.createElement('button');
    const ic = document.createElement('span'); ic.className = 'mmp-ic';
    const t = document.createElement('span'); t.className = 'mmp-t';
    b.append(ic, t); b.onclick = () => { pos = order.indexOf(i); start(); load(i); play(); };
    li.appendChild(b); ol.appendChild(li); paintRow(i);
  });
}
function paintRow(i) {
  const li = q(`.mmp-list li[data-i="${i}"]`); if (!li) return;
  const it = items[i], ic = li.querySelector('.mmp-ic'), a = artOf(it);
  li.querySelector('.mmp-t').textContent = it.title;
  ic.textContent = '';
  if (a) { const im = new Image(); im.src = a; im.alt = ''; im.loading = 'lazy'; ic.appendChild(im); }
  else ic.textContent = it.type === 'video' ? '▶' : '♪';
  li.classList.toggle('on', i === order[pos]);
}
function showNow() {
  const it = cur(); if (!it) return;
  const a = artOf(it), noart = root.classList.contains('noart');
  q('.mmp-title').textContent = it.title;
  q('.mmp-sub').textContent = [it.artist, it.album].filter(Boolean).join(' · ') || (it.type === 'video' ? 'Video' : 'Audio');
  root.classList.toggle('is-video', it.type === 'video');
  root.classList.toggle('has-art', !!a && it.type === 'audio');
  if (a && it.type === 'audio') { if (artImg.getAttribute('src') !== a) artImg.src = a; } else artImg.removeAttribute('src');
  if (it.type === 'video' && a && !noart) el.poster = a; else el.removeAttribute('poster');
  q('.mmp-letter').textContent = (it.title[0] || '♪').toUpperCase();
  if ('mediaSession' in navigator) {
    navigator.mediaSession.metadata = new MediaMetadata({ title: it.title, artist: it.artist || CFG.brand,
      artwork: a && !noart ? [{ src: new URL(a, location.href).href }] : [] });
  }
}
function load(i) {
  const it = items[i]; if (!it) return;
  q('.mmp-list').querySelectorAll('li[data-i]').forEach(li => li.classList.toggle('on', +li.dataset.i === i));
  const ol = q('.mmp-list'), li = ol.querySelector(`li[data-i="${i}"]`);   // scroll the playlist only, never the page
  if (li) ol.scrollTop = Math.max(0, li.offsetTop - ol.clientHeight / 2 + li.offsetHeight / 2);
  el.src = it.url;
  bar.value = 0; q('.mmp-cur').textContent = '0:00'; q('.mmp-dur').textContent = '0:00';
  showNow(); save();
}

/* play with sound if the browser allows it; otherwise play silently and ask for a tap */
function play() {
  el.muted = userMuted;
  return el.play().then(unask).catch(() => {
    if (el.muted) { ask('▶ Tap to play'); return; }
    el.muted = true;
    el.play().then(() => ask('🔊 Tap for sound')).catch(() => ask('▶ Tap to play'));
  });
}
function preview() {
  if (navigator.connection?.saveData) { ask('▶ Tap to play'); return; }
  el.muted = true; previewing = true;
  el.play().then(() => ask('🔊 Tap for sound')).catch(() => { previewing = false; ask('▶ Tap to play'); });
}
/* any tap on the player counts as the visitor choosing to listen */
function start() {
  if (previewing) { previewing = false; el.currentTime = 0; }
  activated = true; closed = false; userMuted = false; el.muted = false;
  q('.mmp-mute').textContent = '🔊'; unask();
}
function toggle() {
  if (!items.length) return;
  if (!activated || previewing || root.classList.contains('ask')) { start(); play(); save(); return; }
  if (el.paused) play(); else el.pause();
}
function step(d) {
  if (!items.length) return;
  if (d < 0 && el.currentTime > 3) { el.currentTime = 0; return; }
  pos = (pos + d + order.length) % order.length;
  load(order[pos]);
  if (previewing) { el.muted = true; el.play().catch(() => {}); } else play();
}
function mix() {
  const c = order[pos] ?? 0, rest = order.filter(x => x !== c);
  for (let i = rest.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [rest[i], rest[j]] = [rest[j], rest[i]]; }
  order = [c, ...rest]; pos = 0;
}
async function fillTags() {                        // read the art and titles saved inside the mp3s, current song first
  if (tagsRunning) return; tagsRunning = true;
  const todo = order.slice(pos).concat(order.slice(0, pos)).filter(i => items[i].type === 'audio' && /^(mp3)$/.test(ext(items[i].file)) && !items[i].tagged);
  for (const i of todo) {
    const it = items[i]; it.tagged = true;
    try {
      const t = await readTags(it.url, !it.own && !it.cover);
      if (t) { if (t.title && !it.fixedTitle) it.title = t.title; if (t.artist) it.artist = t.artist; if (t.art) it.embedded = t.art; }
    } catch (e) {}
    paintRow(i); if (i === order[pos]) showNow();
  }
}

/* ---------- controls ---------- */
el.addEventListener('play', () => { root.classList.add('playing'); q('.mmp-play').textContent = '❚❚'; q('.mmp-play').setAttribute('aria-label', 'Pause'); save(); });
el.addEventListener('pause', () => { root.classList.remove('playing'); q('.mmp-play').textContent = '▶'; q('.mmp-play').setAttribute('aria-label', 'Play'); save(); });
el.addEventListener('loadedmetadata', () => { q('.mmp-dur').textContent = fmt(el.duration); failStreak = 0; });
el.addEventListener('timeupdate', () => {
  if (el.duration) { bar.value = el.currentTime / el.duration * 1000; q('.mmp-cur').textContent = fmt(el.currentTime); }
  if (Date.now() - lastSave > 2000) save();
});
el.addEventListener('ended', () => step(1));
el.addEventListener('error', () => {               // skip files that will not play
  q(`.mmp-list li[data-i="${order[pos]}"]`)?.classList.add('bad');
  if (++failStreak < items.length) setTimeout(() => step(1), 800);
  else { q('.mmp-title').textContent = 'These files could not be played in this browser.'; }
});
el.addEventListener('click', toggle);
soundBtn.onclick = () => { start(); play(); save(); };
bar.addEventListener('input', () => { if (el.duration) el.currentTime = bar.value / 1000 * el.duration; });
q('.mmp-play').onclick = toggle;
q('.mmp-next').onclick = () => { start(); step(1); };
q('.mmp-prev').onclick = () => { start(); step(-1); };
q('.mmp-shuf').onclick = () => {
  shuffle = !shuffle; q('.mmp-shuf').classList.toggle('on', shuffle); q('.mmp-shuf').setAttribute('aria-pressed', shuffle);
  if (shuffle) mix(); else { pos = order[pos]; order = items.map((_, i) => i); }
  save();
};
q('.mmp-mute').onclick = () => {
  if (!activated || previewing) { start(); play(); save(); return; }
  userMuted = el.muted = !el.muted; q('.mmp-mute').textContent = el.muted ? '🔇' : '🔊'; save();
};
q('.mmp-full').onclick = () => {
  if (document.fullscreenElement) return document.exitFullscreen();
  (el.requestFullscreen || el.webkitRequestFullscreen || el.webkitEnterFullscreen || (() => {})).call(el);
};
q('.mmp-listbtn').onclick = () => { const o = root.classList.toggle('list-open'); q('.mmp-listbtn').setAttribute('aria-expanded', o); };
q('.mmp-close').onclick = () => { el.pause(); closed = true; root.classList.remove('list-open'); place(); save(); };
root.addEventListener('keydown', e => {
  if (e.target.tagName === 'INPUT') return;
  if (e.code === 'Space') { e.preventDefault(); toggle(); }
});
if ('mediaSession' in navigator) {
  navigator.mediaSession.setActionHandler('nexttrack', () => step(1));
  navigator.mediaSession.setActionHandler('previoustrack', () => step(-1));
}
addEventListener('pagehide', save);

/* ---------- keep playing while the visitor moves around the site ---------- */
const keepPlaying = () => activated && !closed && items.length > 0;
document.addEventListener('click', e => {
  if (!keepPlaying() || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  const a = e.target.closest('a[href]');
  if (!a || root.contains(a) || (a.target && a.target !== '_self') || a.hasAttribute('download')) return;
  const u = new URL(a.href, location.href);
  if (u.origin !== location.origin || !u.pathname.startsWith(SITE.pathname) || !/(\.html|\/)$/.test(u.pathname)) return;
  if (u.pathname === location.pathname && u.search === location.search && u.hash) return;   // a jump on the same page
  e.preventDefault();
  go(u.href, true);
});
addEventListener('popstate', () => { if (navigated) go(location.href, false); });

async function go(url, push) {
  let doc;
  try {
    const r = await fetch(url);
    if (!r.ok) throw new Error(r.status);
    doc = new DOMParser().parseFromString(await r.text(), 'text/html');
  } catch (e) { location.href = url; return; }
  const main = doc.querySelector('main#main'), header = doc.querySelector('header.site');
  if (!main || !header) { location.href = url; return; }
  if (push) { if (!navigated) history.replaceState({ mmp: 1 }, ''); history.pushState({ mmp: 1 }, '', url); }
  navigated = true;
  document.body.appendChild(root);                 // lift the player out before the page content is swapped
  document.title = doc.title;
  document.body.className = doc.body.className;
  const desc = doc.querySelector('meta[name="description"]'), myDesc = document.querySelector('meta[name="description"]');
  if (desc && myDesc) myDesc.content = desc.content;
  document.querySelectorAll('link[rel="icon"],link[rel="apple-touch-icon"]').forEach(l => l.remove());
  doc.querySelectorAll('link[rel="icon"],link[rel="apple-touch-icon"]').forEach(l => document.head.appendChild(document.adoptNode(l)));
  document.querySelector('header.site').replaceWith(document.adoptNode(header));
  document.querySelector('main#main').replaceWith(document.adoptNode(main));
  const foot = doc.querySelector('footer.site'), myFoot = document.querySelector('footer.site');
  if (foot && myFoot) myFoot.replaceWith(document.adoptNode(foot));
  document.querySelectorAll('main#main script').forEach(old => {   // run the new page's own scripts
    const s = document.createElement('script');
    [...old.attributes].forEach(a => s.setAttribute(a.name, a.value));
    s.textContent = old.textContent; old.replaceWith(s);
  });
  place();
  const h = new URL(url).hash, target = h && document.getElementById(decodeURIComponent(h.slice(1)));
  if (target) target.scrollIntoView(); else scrollTo(0, 0);
}

/* ---------- start ---------- */
place();
loadList().then(list => {
  items = list;
  order = items.map((_, i) => i);
  q('.mmp-shuf').classList.toggle('on', shuffle); q('.mmp-shuf').setAttribute('aria-pressed', shuffle);
  if (shuffle) mix();
  render();
  place();
  if (!items.length) return;
  const was = S.url ? items.findIndex(x => x.url === S.url) : -1;
  if (was >= 0) pos = order.indexOf(was);
  load(order[pos]);
  if (was >= 0 && S.t > 0) el.addEventListener('loadedmetadata', () => { if (S.t < el.duration) el.currentTime = S.t; }, { once: true });
  q('.mmp-mute').textContent = userMuted ? '🔇' : '🔊';
  if (activated && !closed && S.playing) play();       // carry on from the last page
  else if (docked() && !activated) preview();          // home page: play with the sound off until a tap
  fillTags();
});
})();
