/* ── AIS Tracker — frontend ───────────────────────────────────────────── */

const REFRESH_INTERVAL = 5000; // ms

// ── Map setup ──────────────────────────────────────────────────────────
const map = L.map('map', {
  center: [30, 10],
  zoom: 3,
  zoomControl: false,
});

L.control.zoom({ position: 'bottomright' }).addTo(map);

L.tileLayer(
  'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
  {
    attribution: '&copy; <a href="https://carto.com/">CARTO</a>',
    subdomains: 'abcd',
    maxZoom: 19,
  }
).addTo(map);

// ── State ──────────────────────────────────────────────────────────────
let vessels = [];          // latest vessel list from API
let markers = {};          // mmsi → L.Marker
let selectedMmsi = null;
let routeLayer = null;
let routeMarkers = L.layerGroup().addTo(map);
let searchQuery = '';

// ── Helpers ────────────────────────────────────────────────────────────
function speedClass(speed) {
  if (speed == null) return 'stopped';
  if (speed >= 2)   return 'moving';
  if (speed > 0)    return 'slow';
  return 'stopped';
}

function fmt(val, unit = '', decimals = 1) {
  return val != null ? `${Number(val).toFixed(decimals)}${unit}` : '—';
}

function timeAgo(iso) {
  if (!iso) return '—';
  const diff = Math.floor((Date.now() - new Date(iso)) / 1000);
  if (diff < 60)   return `${diff}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  return `${Math.floor(diff / 3600)}h ago`;
}

// ── Marker icon ────────────────────────────────────────────────────────
function makeIcon(vessel) {
  const cls = speedClass(vessel.speed);
  const html = `<div class="vessel-marker-wrap">
    <div class="vessel-marker ${cls}" style="transform:rotate(${vessel.heading ?? 0}deg)">🚢</div>
  </div>`;
  return L.divIcon({ html, className: '', iconSize: [28, 28], iconAnchor: [14, 14] });
}

function popupHtml(v) {
  return `<b>${v.name}</b><br>
    MMSI: ${v.mmsi}<br>
    SOG: ${fmt(v.speed, ' kn')}&nbsp;&nbsp;HDG: ${fmt(v.heading, '°', 0)}<br>
    ${fmt(v.latitude, '', 4)}, ${fmt(v.longitude, '', 4)}`;
}

// ── Marker management ──────────────────────────────────────────────────
function upsertMarker(vessel) {
  const latlng = [vessel.latitude, vessel.longitude];

  if (markers[vessel.mmsi]) {
    markers[vessel.mmsi]
      .setLatLng(latlng)
      .setIcon(makeIcon(vessel))
      .setPopupContent(popupHtml(vessel));
  } else {
    const m = L.marker(latlng, { icon: makeIcon(vessel) })
      .bindPopup(popupHtml(vessel))
      .addTo(map);

    m.on('click', () => selectVessel(vessel.mmsi));
    markers[vessel.mmsi] = m;
  }
}

function removeStaleMarkers(currentMmsis) {
  const current = new Set(currentMmsis);
  for (const mmsi of Object.keys(markers)) {
    if (!current.has(mmsi)) {
      markers[mmsi].remove();
      delete markers[mmsi];
    }
  }
}

// ── Route drawing ──────────────────────────────────────────────────────
async function loadRoute(mmsi) {
  if (routeLayer) { routeLayer.remove(); routeLayer = null; }
  routeMarkers.clearLayers();

  let points;
  try {
    const res = await fetch(`/api/vessels/${mmsi}/route`);
    if (!res.ok) return;
    points = await res.json();
  } catch { return; }

  if (!points.length) return;

  const latlngs = points.map(p => [p.latitude, p.longitude]);

  routeLayer = L.polyline(latlngs, {
    color: '#0ea5e9',
    weight: 2,
    opacity: 0.7,
    dashArray: '4 4',
  }).addTo(map);

  // Start dot
  L.circleMarker(latlngs[0], {
    radius: 5, color: '#22c55e', fillColor: '#22c55e', fillOpacity: 1, weight: 0,
  }).bindTooltip('Start').addTo(routeMarkers);

  document.getElementById('route-points').textContent = points.length;
}

// ── Vessel selection ────────────────────────────────────────────────────
function selectVessel(mmsi) {
  selectedMmsi = mmsi;
  const vessel = vessels.find(v => v.mmsi === mmsi);
  if (!vessel) return;

  // Sidebar highlight
  document.querySelectorAll('.vessel-item').forEach(el => {
    el.classList.toggle('active', el.dataset.mmsi === mmsi);
  });

  // Fly to marker
  map.flyTo([vessel.latitude, vessel.longitude], Math.max(map.getZoom(), 7), {
    duration: 1.2,
  });
  markers[mmsi]?.openPopup();

  // Detail panel
  document.getElementById('detail-name').textContent = vessel.name;
  document.getElementById('d-mmsi').textContent    = vessel.mmsi;
  document.getElementById('d-speed').textContent   = fmt(vessel.speed, ' kn');
  document.getElementById('d-heading').textContent = fmt(vessel.heading, '°', 0);
  document.getElementById('d-lat').textContent     = fmt(vessel.latitude, '', 5);
  document.getElementById('d-lon').textContent     = fmt(vessel.longitude, '', 5);
  document.getElementById('d-time').textContent    = timeAgo(vessel.timestamp);
  document.getElementById('route-points').textContent = '…';
  document.getElementById('detail-panel').classList.remove('hidden');

  loadRoute(mmsi);
}

function deselectVessel() {
  selectedMmsi = null;
  document.querySelectorAll('.vessel-item').forEach(el => el.classList.remove('active'));
  document.getElementById('detail-panel').classList.add('hidden');
  if (routeLayer) { routeLayer.remove(); routeLayer = null; }
  routeMarkers.clearLayers();
  markers[selectedMmsi]?.closePopup();
}

// ── Sidebar rendering ──────────────────────────────────────────────────
function renderList(data) {
  const list = document.getElementById('vessel-list');
  document.getElementById('vessel-count').textContent = data.length;

  if (!data.length) {
    list.innerHTML = `<div id="empty-state">
      <div class="empty-icon">⚓</div>
      No vessels yet.<br>Run <code>python main.py track</code> to start.
    </div>`;
    return;
  }

  const fragment = document.createDocumentFragment();

  data.forEach(v => {
    const li = document.createElement('li');
    li.className = 'vessel-item';
    li.dataset.mmsi = v.mmsi;
    if (v.mmsi === selectedMmsi) li.classList.add('active');

    const cls = speedClass(v.speed);
    li.innerHTML = `
      <div class="vessel-icon ${cls}">🚢</div>
      <div class="vessel-info">
        <div class="vessel-name">${v.name}</div>
        <div class="vessel-meta">${v.mmsi} &middot; ${timeAgo(v.timestamp)}</div>
      </div>
      <div class="vessel-speed">${v.speed != null ? v.speed.toFixed(1) + ' kn' : '—'}</div>
    `;
    li.addEventListener('click', () => selectVessel(v.mmsi));
    fragment.appendChild(li);
  });

  list.innerHTML = '';
  list.appendChild(fragment);
}

// ── Data fetching ──────────────────────────────────────────────────────
async function fetchVessels() {
  const url = searchQuery
    ? `/api/vessels?search=${encodeURIComponent(searchQuery)}`
    : '/api/vessels';

  let data;
  try {
    const res = await fetch(url);
    if (!res.ok) return;
    data = await res.json();
  } catch { return; }

  vessels = data;

  const mmsis = data.map(v => v.mmsi);
  removeStaleMarkers(mmsis);
  data.forEach(upsertMarker);
  renderList(data);

  document.getElementById('last-update').textContent =
    new Date().toLocaleTimeString();

  // Refresh detail panel if a vessel is selected
  if (selectedMmsi) {
    const v = data.find(x => x.mmsi === selectedMmsi);
    if (v) {
      document.getElementById('d-speed').textContent   = fmt(v.speed, ' kn');
      document.getElementById('d-heading').textContent = fmt(v.heading, '°', 0);
      document.getElementById('d-time').textContent    = timeAgo(v.timestamp);
    }
  }
}

// ── Search ─────────────────────────────────────────────────────────────
let searchTimer;
document.getElementById('search-input').addEventListener('input', e => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    searchQuery = e.target.value.trim();
    fetchVessels();
  }, 300);
});

// ── Detail close ───────────────────────────────────────────────────────
document.getElementById('detail-close').addEventListener('click', deselectVessel);

// ── Boot ───────────────────────────────────────────────────────────────
fetchVessels();
setInterval(fetchVessels, REFRESH_INTERVAL);
