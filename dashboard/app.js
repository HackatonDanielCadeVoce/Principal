/* NEXO — Sistema Integrado de Resiliência Climática (Pelotas / RS)
 * Arquitetura clara por 3 Perfis (Gestão · Funcionário/Equipe · População)
 * × 3 Fases (Antes · Durante · Depois), conectada à API FastAPI + SQLite.
 */

const HORIZONS = [0, 6, 12, 24, 36, 48, 72];

const PITCH_PRESETS = {
  normal: { label: "Normal", hazard: "compound", level: 0.2, rain: 15, wind: 10, horizonIdx: 2 },
  urban_storm: { label: "Chuva Urbana", hazard: "rain", level: 0.4, rain: 135, wind: 20, horizonIdx: 2 },
  lagoon_may24: { label: "Cheia Lagunar (Mai/24)", hazard: "lagoon", level: 1.8, rain: 35, wind: 75, horizonIdx: 5 },
  compound_extreme: { label: "Evento Composto Crítico", hazard: "compound", level: 1.9, rain: 130, wind: 70, horizonIdx: 4 },
};

const PHASE_SUBTITLES = {
  gestao: {
    antes: "Simulação territorial, risco e alertas preventivos",
    durante: "Aprovar alertas WhatsApp/SMS, relatos, missões e abrigos",
    depois: "Otimização logística, rastreabilidade SHA-256, danos e Atlas",
  },
  equipe: {
    antes: "Pré-posicionamento, rotas bloqueadas e status dos abrigos",
    durante: "Missões em campo e entregas de telhas, água e mantimentos",
    depois: "Vistoria de danos em campo e entregas concluídas",
  },
  populacao: {
    antes: "Consulte se seu bairro está em risco e veja abrigos próximos",
    durante: "Alertas oficiais (WhatsApp/SMS) e envio de relato/ajuda",
    depois: "Entregas de apoio em andamento e aviso de dano na casa",
  },
};

const state = {
  activeRole: "gestao",
  activePhase: "antes",
  staticData: null,
  ops: null,
  simResult: null,
  aiPlan: null,
  map: null,
  basemapMode: "osm-dark",
  cinemaMode: false,
  layers: { plume: null, heatmap: null, effects: null, routes: null, boundary: null, sectors: null, graph: null, shelters: null, reports: null },
  tileLayers: {},
  sectorLayerById: {},
  selectedSectorId: "RS_PELOTAS_SR_010_SGB",
  mapLens: "scenario",
  hotspotSort: "priority",
  eventFilter: "all",
  sim: { hazard: "compound", level: 1.2, rain: 85, wind: 45, horizonIdx: 3, playing: false, timerId: null },
  simDebounce: null,
  charts: {},
  auditChartsReady: false,
  depoisChartReady: false,
  liveForecast: null,
};

const fmtInt = (n) => (n == null || Number.isNaN(Number(n)) ? "—" : Math.round(Number(n)).toLocaleString("pt-BR"));
const fmtDec = (n, d = 1) =>
  n == null || Number.isNaN(Number(n))
    ? "—"
    : Number(n).toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });
const fmtBRL = (n) => {
  if (!n || Number(n) === 0) return "—";
  if (n >= 1e6) return `R$ ${fmtDec(n / 1e6, 1)} mi`;
  if (n >= 1e3) return `R$ ${fmtDec(n / 1e3, 0)} mil`;
  return `R$ ${fmtDec(n, 0)}`;
};

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.add("hidden"), 3000);
}

async function apiFetch(path, options = {}) {
  const resp = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}: ${await resp.text()}`);
  return resp.json();
}

function getSectorContract(sectorId) {
  return state.simResult?.sectors?.find((c) => c.territory_id === sectorId) || null;
}

/* =========================================================================
 * INICIALIZAÇÃO
 * ========================================================================= */
async function init() {
  try {
    const boot = await apiFetch("/api/bootstrap");
    state.staticData = boot.static;
    state.ops = boot.operational;
    state.simResult = boot.simulation;
    state.aiPlan = boot.ai_logistics;
  } catch (err) {
    document.body.innerHTML = `<div style="padding:32px;color:#fca5a5;font-family:sans-serif">
      <h2>Falha ao conectar à API FastAPI do NEXO</h2><p>${err.message}</p></div>`;
    return;
  }

  populateAllSectorSelects();
  bindRoleAndPhaseNavigation();
  bindMapControls();
  bindScenarioAndPitchControls();
  bindGestaoControls();
  bindEquipeAndPopulacaoControls();
  bindAuditModal();

  initMap();
  initAntesCharts();
  applySimulationToUI();
  renderAllOperationalViews();
  selectSector(state.selectedSectorId, false);
  fetchLiveForecast();

  setInterval(refreshOperationalData, 10000);
}

function populateAllSectorSelects() {
  const items = state.staticData.sgb_sectors.items;
  const opts = items.map((s) => `<option value="${s.id}">${s.short_name}</option>`).join("");
  document.getElementById("mission-sector").innerHTML = `<option value="">Pelotas (geral)</option>${opts}`;
  document.getElementById("eq-dmg-sector").innerHTML = `<option value="">Zona Rural / Geral</option>${opts}`;
  document.getElementById("pop-sector-select").innerHTML = opts;
  document.getElementById("pop-rep-sector").innerHTML = opts;
  document.getElementById("pop-dmg-sector").innerHTML = opts;
}

async function refreshOperationalData() {
  try {
    const [shelters, alertsData, reports, missions, batches, damages] = await Promise.all([
      apiFetch("/api/shelters"),
      apiFetch("/api/alerts"),
      apiFetch("/api/reports"),
      apiFetch("/api/missions"),
      apiFetch("/api/logistics/batches"),
      apiFetch("/api/damages"),
    ]);
    state.ops = { shelters, alerts: alertsData.alerts, outbox: alertsData.outbox, reports, missions, batches, damages };
    renderAllOperationalViews();
    renderReportMarkers();
    renderShelterMarkers();
    renderContextualKPIs();
  } catch (_e) {}
}

/* =========================================================================
 * NAVEGAÇÃO 3 PERFIS × 3 FASES + 4 KPIS CONTEXTUAIS
 * ========================================================================= */
function bindRoleAndPhaseNavigation() {
  document.querySelectorAll(".role-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeRole = btn.dataset.role;
      document.querySelectorAll(".role-btn").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", String(b === btn));
      });
      syncVisibleView();
    });
  });

  document.querySelectorAll(".phase-step").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activePhase = btn.dataset.phase;
      document.querySelectorAll(".phase-step").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", String(b === btn));
      });
      syncVisibleView();
    });
  });

  // Mini-abas laterais da Gestão (Ranking | Dossiê)
  document.querySelectorAll("#side-sector-tabs .mini-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#side-sector-tabs .mini-tab").forEach((b) => b.classList.toggle("active", b === btn));
      document.getElementById("subtab-ranking").classList.toggle("hidden", btn.dataset.subtab !== "ranking");
      document.getElementById("subtab-dossier").classList.toggle("hidden", btn.dataset.subtab !== "dossier");
    });
  });

  // Mini-abas do gráfico temporal na Gestão Antes
  const chartSubtitles = {
    forecast7d: "Previsão meteorológica gratuita ao vivo para Pelotas (Open-Meteo)",
    seasonality: "Climatologia ERA5 (1990–2025, 36 anos) cruzada com os 18 eventos do Atlas",
    may2024: "Reconstrução retrospectiva maio/2024: HidroSens bruto (datum pendente) + chuva ERA5",
  };
  document.querySelectorAll("#climate-chart-tabs .mini-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const k = btn.dataset.chart;
      document.querySelectorAll("#climate-chart-tabs .mini-tab").forEach((b) => b.classList.toggle("active", b === btn));
      document.getElementById("chart-live-forecast").classList.toggle("hidden", k !== "forecast7d");
      document.getElementById("chart-seasonality").classList.toggle("hidden", k !== "seasonality");
      document.getElementById("chart-may2024").classList.toggle("hidden", k !== "may2024");
      document.getElementById("climate-chart-subtitle").textContent = chartSubtitles[k];
    });
  });

  // Mini-abas Durante (Relatos | Missões)
  document.querySelectorAll("#durante-ops-tabs .mini-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#durante-ops-tabs .mini-tab").forEach((b) => b.classList.toggle("active", b === btn));
      document.getElementById("opstab-reports").classList.toggle("hidden", btn.dataset.opstab !== "reports");
      document.getElementById("opstab-missions").classList.toggle("hidden", btn.dataset.opstab !== "missions");
    });
  });
}

function syncVisibleView() {
  const subs = PHASE_SUBTITLES[state.activeRole];
  document.getElementById("phase-desc-antes").textContent = subs.antes;
  document.getElementById("phase-desc-durante").textContent = subs.durante;
  document.getElementById("phase-desc-depois").textContent = subs.depois;

  document.querySelectorAll(".role-container").forEach((el) => {
    el.classList.toggle("active", el.id === `role-${state.activeRole}`);
  });
  document.querySelectorAll(`#role-${state.activeRole} .phase-view`).forEach((el) => {
    el.classList.toggle("active", el.id === `view-${state.activeRole}-${state.activePhase}`);
  });

  renderContextualKPIs();

  if (state.activeRole === "gestao" && state.activePhase === "antes" && state.map) {
    setTimeout(() => state.map.invalidateSize(), 60);
  }
  if (state.activeRole === "gestao" && state.activePhase === "depois" && !state.depoisChartReady) {
    renderDepoisAtlasChart();
    state.depoisChartReady = true;
  }
}

function renderContextualKPIs() {
  if (!state.ops || !state.simResult) return;
  const u = state.simResult.uncertainty;
  const cf = state.simResult.models.connected_flood;
  const g = state.simResult.mobility_graph;

  const issuedAlerts = state.ops.alerts.filter((a) => a.status === "emitido").length;
  const pendingAlerts = state.ops.alerts.filter((a) => a.status === "sugerido").length;
  const openReports = state.ops.reports.filter((r) => r.status === "novo" || r.status === "verificado").length;
  const openMissions = state.ops.missions.filter((m) => m.status !== "concluida").length;
  const totalSheltered = state.ops.shelters.reduce((a, s) => a + s.current_occupancy, 0);
  const totalCap = state.ops.shelters.reduce((a, s) => a + s.capacity, 0);
  const deliveredBatches = state.ops.batches.filter((b) => b.status === "entregue").length;
  const activeBatches = state.ops.batches.filter((b) => b.status !== "entregue").length;

  const badgeDurante = document.getElementById("tab-badge-durante");
  const alertCount = openReports + pendingAlerts;
  badgeDurante.textContent = String(alertCount);
  badgeDurante.classList.toggle("hidden", alertCount === 0);

  let cards = [];
  if (state.activeRole === "gestao") {
    if (state.activePhase === "antes") {
      cards = [
        { label: "População em Risco (SGB 2025)", badge: "Dado real", bCls: "badge-real", val: "46.748", foot: "11 setores • 11.687 domicílios (fator 4×)" },
        { label: `Exposição Monte Carlo (T+${u.horizon_hours}h)`, badge: "Simulado", bCls: "badge-sim", val: `${fmtInt(u.total_exposed_p50)} pess.`, foot: `Banda p10–p90: ${fmtInt(u.total_exposed_p10)} a ${fmtInt(u.total_exposed_p90)} (ERA5)`, accent: true },
        { label: "Mancha Conectada (DEM Real)", badge: "Terrarium", bCls: "badge-reanalysis", val: `${fmtDec(cf.flooded_area_km2, 1)} km²`, foot: `Lâmina máx.: ${fmtDec(cf.max_simulated_depth_m, 2)} m • ${cf.flooded_cells_count || 0} células` },
        { label: "Isolamento Viário (NetworkX)", badge: "Grafos", bCls: "badge-sim", val: `${g.isolated_communities.length} área(s)`, foot: `${g.blocked_edges.length} via(s) bloqueada(s) • ${g.degraded_edges.length} degradada(s)` },
      ];
    } else if (state.activePhase === "durante") {
      cards = [
        { label: "Alertas Emitidos (WhatsApp/SMS)", badge: "Defesa Civil", bCls: "badge-real", val: `${issuedAlerts}`, foot: `${pendingAlerts} sugestão(ões) aguardando revisão humana`, accent: true },
        { label: "Relatos Ativos da População", badge: "Mobile PWA", bCls: "badge-sim", val: `${openReports}`, foot: `${state.ops.reports.length} recebidos (inclui sincronização offline)` },
        { label: "Missões de Campo Ativas", badge: "Equipes", bCls: "badge-high", val: `${openMissions}`, foot: `${state.ops.missions.length} total designadas a funcionários/voluntários` },
        { label: "Acolhimento nos 8 Abrigos", badge: "FIDE Base", bCls: "badge-real", val: `${fmtInt(totalSheltered)}`, foot: `Capacidade total: ${fmtInt(totalCap)} vagas (${Math.round((totalSheltered / Math.max(1, totalCap)) * 100)}%)` },
      ];
    } else {
      cards = [
        { label: "Lotes Logísticos Rastreados", badge: "SHA-256", bCls: "badge-real", val: `${deliveredBatches} / ${state.ops.batches.length}`, foot: `${activeBatches} lote(s) em preparo ou trânsito`, accent: true },
        { label: "Plano IA (MILP + Rotas)", badge: "HiGHS IA", bCls: "badge-sim", val: `${state.aiPlan?.fleet_used || 0} veíc. / ${state.aiPlan?.total_stops || 0} par.`, foot: `${fmtInt(state.aiPlan?.total_weight_kg || 0)} kg alocados • ${state.aiPlan?.triage?.duplicates_avoided || 0} duplic. evitadas` },
        { label: "Danos Registrados em Campo", badge: "Vistoria", bCls: "badge-high", val: `${state.ops.damages.length}`, foot: "Alimentam camada separada de aprendizado" },
        { label: "Histórico Oficial Preservado", badge: "Atlas", bCls: "badge-real", val: "18 eventos", foot: "1995–2025 • snapshot imutável" },
      ];
    }
  } else if (state.activeRole === "equipe") {
    cards = [
      { label: "Missões Pendentes / Em Campo", badge: "Equipe", bCls: "badge-high", val: `${openMissions}`, foot: "Vistorias, resgates e desobstruções", accent: true },
      { label: "Entregas Pendentes (Telhas/Água)", badge: "Logística", bCls: "badge-sim", val: `${activeBatches}`, foot: `${deliveredBatches} entrega(s) já confirmadas com hash` },
      { label: "Vias Bloqueadas no Grafo", badge: "Atenção", bCls: "badge-critical", val: `${g.blocked_edges.length}`, foot: `${g.isolated_communities.length} comunidade(s) com acesso restrito` },
      { label: "Vistorias de Danos Enviadas", badge: "Depois", bCls: "badge-real", val: `${state.ops.damages.length}`, foot: "Sincronizadas direto com a Defesa Civil" },
    ];
  } else {
    const freeSpots = Math.max(0, totalCap - totalSheltered);
    cards = [
      { label: "Alertas Oficiais Ativos", badge: "Defesa Civil", bCls: issuedAlerts > 0 ? "badge-critical" : "badge-real", val: `${issuedAlerts}`, foot: "Somente alertas validados oficialmente", accent: true },
      { label: "Abrigos Oficiais Abertos", badge: "Pelotas", bCls: "badge-real", val: `${state.ops.shelters.length} locais`, foot: `~${fmtInt(freeSpots)} vagas livres estimadas` },
      { label: "Seus Relatos / Comunidade", badge: "Participativo", bCls: "badge-sim", val: `${state.ops.reports.length}`, foot: "Funciona também sem internet no Mobile PWA" },
      { label: "Entregas de Apoio em Curso", badge: "Mantimentos", bCls: "badge-real", val: `${state.ops.batches.length} lotes`, foot: "Água, cestas básicas, lonas e telhas" },
    ];
  }

  document.getElementById("contextual-kpis").innerHTML = cards
    .map(
      (c) => `
      <article class="kpi-card ${c.accent ? "kpi-accent" : ""}">
        <div class="kpi-head">
          <span class="kpi-label">${c.label}</span>
          <span class="badge ${c.bCls}">${c.badge}</span>
        </div>
        <div class="kpi-value mono">${c.val}</div>
        <div class="kpi-foot">${c.foot}</div>
      </article>
    `
    )
    .join("");
}

/* =========================================================================
 * CAMADAS CANVAS (MANCHA DEM REAL + CALOR EXPOSIÇÃO) & MAPA LEAFLET
 * ========================================================================= */
const FloodPlumeCanvasLayer = L.Layer.extend({
  initialize() { this._cells = []; this._dlat = 0.003; this._dlon = 0.003; },
  setData(plume) { this._cells = plume?.cells || []; this._dlat = plume?.dlat || 0.003; this._dlon = plume?.dlon || 0.003; this._redraw(); },
  onAdd(map) {
    this._map = map;
    this._canvas = L.DomUtil.create("canvas", "leaflet-zoom-animated");
    this._canvas.style.pointerEvents = "none";
    this._canvas.style.position = "absolute";
    map.getPanes().overlayPane.appendChild(this._canvas);
    map.on("moveend zoomend resize", this._redraw, this);
    this._redraw();
  },
  onRemove(map) { L.DomUtil.remove(this._canvas); map.off("moveend zoomend resize", this._redraw, this); },
  _redraw() {
    if (!this._map || !this._canvas) return;
    const size = this._map.getSize();
    L.DomUtil.setPosition(this._canvas, this._map.containerPointToLayerPoint([0, 0]));
    this._canvas.width = size.x;
    this._canvas.height = size.y;
    const ctx = this._canvas.getContext("2d");
    ctx.clearRect(0, 0, size.x, size.y);
    if (!this._cells.length) return;

    const pA = this._map.latLngToContainerPoint([-31.74, -52.28]);
    const pB = this._map.latLngToContainerPoint([-31.74 - this._dlat, -52.28 + this._dlon]);
    const hexR = Math.max(4.5, Math.max(Math.abs(pB.x - pA.x), Math.abs(pB.y - pA.y)) * 0.72);

    for (const [lat, lon, depth, src] of this._cells) {
      const pt = this._map.latLngToContainerPoint([lat, lon]);
      if (pt.x < -40 || pt.y < -40 || pt.x > size.x + 40 || pt.y > size.y + 40) continue;
      const t = Math.min(1, depth / 1.8);
      const grad = ctx.createRadialGradient(pt.x, pt.y, 1, pt.x, pt.y, hexR * 1.9);
      if (src === 1) {
        grad.addColorStop(0, `rgba(168,85,247,${0.42 + t * 0.3})`);
        grad.addColorStop(1, "rgba(168,85,247,0)");
      } else {
        const r = Math.round(56 - t * 44), g = Math.round(189 - t * 115), b = Math.round(248 - t * 28);
        grad.addColorStop(0, `rgba(${r},${g},${b},${0.42 + t * 0.38})`);
        grad.addColorStop(1, `rgba(${r},${g},${b},0)`);
      }
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, hexR * 1.9, 0, Math.PI * 2);
      ctx.fill();
    }

    for (const [lat, lon, depth, src] of this._cells) {
      const pt = this._map.latLngToContainerPoint([lat, lon]);
      if (pt.x < -30 || pt.y < -30 || pt.x > size.x + 30 || pt.y > size.y + 30) continue;
      const t = Math.min(1, depth / 1.6);
      ctx.fillStyle =
        src === 1 ? `rgba(192,132,252,${0.32 + t * 0.42})`
        : depth >= 1.1 ? `rgba(29,78,216,${0.58 + t * 0.22})`
        : depth >= 0.45 ? `rgba(14,165,233,${0.48 + t * 0.22})`
        : `rgba(103,232,249,${0.34 + t * 0.22})`;
      ctx.strokeStyle = "rgba(224,242,254,0.22)";
      ctx.lineWidth = 0.8;
      ctx.beginPath();
      for (let i = 0; i < 6; i++) {
        const ang = (Math.PI / 3) * i - Math.PI / 6;
        const x = pt.x + hexR * 0.82 * Math.cos(ang);
        const y = pt.y + hexR * 0.82 * Math.sin(ang);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
  },
});

const ExposureHeatmapLayer = L.Layer.extend({
  initialize() { this._points = []; },
  setData(points) { this._points = points || []; this._redraw(); },
  onAdd(map) {
    this._map = map;
    this._canvas = L.DomUtil.create("canvas", "leaflet-zoom-animated");
    this._canvas.style.pointerEvents = "none";
    this._canvas.style.position = "absolute";
    map.getPanes().overlayPane.appendChild(this._canvas);
    map.on("moveend zoomend resize", this._redraw, this);
    this._redraw();
  },
  onRemove(map) { L.DomUtil.remove(this._canvas); map.off("moveend zoomend resize", this._redraw, this); },
  _redraw() {
    if (!this._map || !this._canvas) return;
    const size = this._map.getSize();
    L.DomUtil.setPosition(this._canvas, this._map.containerPointToLayerPoint([0, 0]));
    this._canvas.width = size.x;
    this._canvas.height = size.y;
    const ctx = this._canvas.getContext("2d");
    ctx.clearRect(0, 0, size.x, size.y);
    const zs = Math.max(0.65, Math.min(1.6, (this._map.getZoom() - 9) * 0.32));
    for (const p of this._points) {
      if (!p.exposed || p.exposed <= 0) continue;
      const pt = this._map.latLngToContainerPoint([p.lat, p.lon]);
      const intensity = Math.min(1, p.exposed / 9000);
      const r = (32 + intensity * 68) * zs;
      const grad = ctx.createRadialGradient(pt.x, pt.y, 4, pt.x, pt.y, r);
      grad.addColorStop(0, `rgba(239,68,68,${0.36 + intensity * 0.34})`);
      grad.addColorStop(0.5, `rgba(249,115,22,${0.2 + intensity * 0.2})`);
      grad.addColorStop(1, "rgba(245,158,11,0)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, r, 0, Math.PI * 2);
      ctx.fill();
    }
  },
});

function initMap() {
  state.map = L.map("pelotas-map", { center: [-31.742, -52.275], zoom: 12, zoomControl: true, preferCanvas: true });

  state.tileLayers.osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "&copy; OpenStreetMap", maxZoom: 19 });
  state.tileLayers.satellite = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { attribution: "&copy; Esri (gratuito)", maxZoom: 19 });
  state.tileLayers.topo = L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", { attribution: "&copy; OpenTopoMap", maxZoom: 17 });

  state.tileLayers.osm.addTo(state.map);
  document.getElementById("pelotas-map").classList.add("osm-dark-mode");

  state.layers.boundary = L.geoJSON(state.staticData.boundary_geojson, {
    style: { color: "#38bdf8", weight: 2, opacity: 0.75, dashArray: "7 5", fillOpacity: 0.02 },
    interactive: false,
  }).addTo(state.map);

  state.layers.plume = new FloodPlumeCanvasLayer().addTo(state.map);
  state.layers.heatmap = new ExposureHeatmapLayer().addTo(state.map);
  state.layers.sectors = L.geoJSON(state.staticData.sgb_sectors.geojson, {
    style: (feat) => getSectorStyle(feat.properties.id),
    onEachFeature: (feat, layer) => {
      const p = feat.properties;
      state.sectorLayerById[p.id] = layer;
      layer.bindTooltip(`<b>${p.short_name}</b><br/>Risco: ${p.risk_level} • ${fmtInt(p.people_estimated)} pess.`, { sticky: true });
      layer.on("click", () => {
        selectSector(p.id, true);
        // Abre automaticamente o Dossiê ao clicar no polígono!
        document.querySelector('#side-sector-tabs .mini-tab[data-subtab="dossier"]')?.click();
      });
    },
  }).addTo(state.map);

  state.layers.graph = L.layerGroup().addTo(state.map);
  state.layers.routes = L.layerGroup();
  state.layers.effects = L.layerGroup().addTo(state.map);
  state.layers.shelters = L.layerGroup().addTo(state.map);
  state.layers.reports = L.layerGroup().addTo(state.map);
  renderShelterMarkers();
  renderReportMarkers();
}

function renderShelterMarkers() {
  if (!state.layers.shelters || !state.ops) return;
  state.layers.shelters.clearLayers();
  for (const sh of state.ops.shelters) {
    L.circleMarker([sh.lat, sh.lon], {
      radius: Math.max(6, Math.min(11, 5 + Math.sqrt(sh.current_occupancy) * 0.5)),
      color: "#fff", weight: 1.6, fillColor: "#10b981", fillOpacity: 0.92,
    })
      .bindPopup(`<b>${sh.name}</b><br/>${sh.address}<br/>Ocupação: <b>${sh.current_occupancy}/${sh.capacity}</b>`)
      .addTo(state.layers.shelters);
  }
}

function renderReportMarkers() {
  if (!state.layers.reports || !state.ops) return;
  state.layers.reports.clearLayers();
  for (const rep of state.ops.reports) {
    if (rep.status === "duplicado") continue;
    const color = rep.category === "pessoa_ilhada" ? "#ef4444" : rep.category === "via_bloqueada" ? "#f97316" : "#a855f7";
    L.circleMarker([rep.lat, rep.lon], { radius: 7, color: "#fef08a", weight: 2, fillColor: color, fillOpacity: 0.95 })
      .bindPopup(`<b>Relato #${rep.id} (${rep.category})</b><br/>${rep.description}<br/>Por: ${rep.reporter_name}`)
      .addTo(state.layers.reports);
  }
}

function getSectorStyle(sectorId) {
  const s = state.staticData.sgb_sectors.items.find((x) => x.id === sectorId);
  const c = getSectorContract(sectorId);
  const sel = sectorId === state.selectedSectorId;
  let fill = "#0284c7", border = "#0c4a6e", opacity = 0.48;

  if (state.mapLens === "scenario" && c) {
    const f = c.hazard.scenario_inundation_frequency;
    if (f >= 0.75) { fill = "#ef4444"; border = "#7f1d1d"; opacity = 0.62; }
    else if (f >= 0.45) { fill = "#f97316"; border = "#7c2d12"; opacity = 0.54; }
    else if (f >= 0.2) { fill = "#f59e0b"; border = "#78350f"; opacity = 0.46; }
    else { fill = "#10b981"; border = "#064e3b"; opacity = 0.3; }
  } else if (state.mapLens === "vulnerability" && c) {
    const v = c.vulnerability.social_index;
    fill = v >= 0.8 ? "#9333ea" : v >= 0.7 ? "#c026d3" : "#f59e0b";
    border = "#3b0764";
    opacity = 0.6;
  } else if (state.mapLens === "recurrence") {
    fill = s.recurrence_score >= 5 ? "#ef4444" : s.recurrence_score === 4 ? "#f97316" : s.recurrence_score === 3 ? "#f59e0b" : "#0284c7";
    border = "#7f1d1d";
  } else if (state.mapLens === "risk") {
    fill = s.risk_level === "Muito alto" ? "#ef4444" : "#f59e0b";
    border = "#7f1d1d";
  } else {
    fill = s.people_estimated >= 7000 ? "#dc2626" : s.people_estimated >= 3500 ? "#f97316" : "#eab308";
    border = "#7f1d1d";
  }

  const plumeOn = document.getElementById("toggle-plume")?.checked;
  const op = plumeOn && state.mapLens === "scenario" ? Math.max(0.18, opacity * 0.52) : opacity;
  return { color: sel ? "#ffffff" : border, weight: sel ? 3.5 : 1.8, fillColor: fill, fillOpacity: sel ? Math.min(0.75, op + 0.16) : op };
}

function renderVisualSimulationOverlays() {
  if (!state.simResult) return;
  const cf = state.simResult.models.connected_flood;
  const g = state.simResult.mobility_graph;
  const u = state.simResult.uncertainty;

  state.layers.plume?.setData(cf.plume);
  state.layers.heatmap?.setData(
    state.simResult.sectors.map((c) => {
      const s = state.staticData.sgb_sectors.items.find((x) => x.id === c.territory_id);
      return { lat: s ? s.centroid[0] : -31.76, lon: s ? s.centroid[1] : -52.33, exposed: c.exposure.population };
    })
  );

  // Grafo
  state.layers.graph?.clearLayers();
  for (const e of g.edges || []) {
    const color = e.status === "blocked" ? "#ef4444" : e.status === "degraded" ? "#f59e0b" : "#10b981";
    L.polyline(e.coords, { color, weight: e.status === "blocked" ? 4 : 2.5, opacity: 0.85, dashArray: e.status === "open" ? null : "6 5" })
      .bindTooltip(`<b>${e.name}</b> • ${e.status}`)
      .addTo(state.layers.graph);
  }

  // Efeitos (vento + pulsos + X bloqueio + callouts)
  state.layers.effects?.clearLayers();
  if (state.sim.wind >= 20 && state.sim.hazard !== "rain") {
    const dur = Math.max(0.8, 2.4 - (state.sim.wind / 100) * 1.4).toFixed(2);
    for (const [wlat, wlon] of [[-31.795, -52.165], [-31.76, -52.15], [-31.725, -52.135], [-31.785, -52.205], [-31.74, -52.185]]) {
      L.marker([wlat, wlon], {
        interactive: false,
        icon: L.divIcon({ className: "", html: `<div class="wind-arrow-marker" style="animation-duration:${dur}s">↖</div>`, iconSize: [22, 22], iconAnchor: [11, 11] }),
      }).addTo(state.layers.effects);
    }
  }

  for (const sid of g.isolated_ids || []) {
    const s = state.staticData.sgb_sectors.items.find((x) => x.id === sid);
    const pt = s ? s.centroid : sid === "ZONA_RURAL_COLONIA" ? [-31.605, -52.425] : null;
    if (!pt) continue;
    L.marker(pt, {
      interactive: false,
      icon: L.divIcon({ className: "", html: `<div class="iso-pulse-wrap"><div class="iso-pulse-ring"></div><div class="iso-pulse-core"></div></div>`, iconSize: [26, 26], iconAnchor: [13, 13] }),
    }).addTo(state.layers.effects);
  }

  for (const edge of g.edges || []) {
    if (edge.status !== "blocked") continue;
    L.marker([(edge.coords[0][0] + edge.coords[1][0]) / 2, (edge.coords[0][1] + edge.coords[1][1]) / 2], {
      icon: L.divIcon({ className: "", html: `<div class="cut-badge">✕</div>`, iconSize: [21, 21], iconAnchor: [10, 10] }),
    })
      .bindTooltip(`<b>Via Bloqueada:</b> ${edge.name}`)
      .addTo(state.layers.effects);
  }

  for (const c of state.simResult.sectors.filter((x) => x.exposure.population >= 800 || x.impact.is_isolated).slice(0, 4)) {
    const s = state.staticData.sgb_sectors.items.find((x) => x.id === c.territory_id);
    if (!s) continue;
    const lbl = s.short_name.split("—")[0].split("(")[0].trim().slice(0, 17);
    L.marker([s.centroid[0] + 0.0045, s.centroid[1]], {
      interactive: false,
      icon: L.divIcon({
        className: "",
        html: `<div class="sector-callout ${c.impact.is_isolated ? "callout-crit" : ""}">${lbl} • ~${fmtInt(c.exposure.population)}</div>`,
        iconSize: [136, 20],
        iconAnchor: [68, 20],
      }),
    }).addTo(state.layers.effects);
  }

  document.getElementById("hud-horizon").textContent = `T+${u.horizon_hours}h`;
  document.getElementById("hud-exposed").textContent = `~${fmtInt(u.total_exposed_p50)}`;
  document.getElementById("hud-area").textContent = `${fmtDec(cf.flooded_area_km2 || 0, 1)} km²`;
  document.getElementById("hud-depth").textContent = `${fmtDec(cf.max_simulated_depth_m || 0, 2)} m`;
  document.getElementById("hud-isolated").textContent = `${g.isolated_communities.length}`;
}

function updateMapLegend() {
  document.getElementById("map-legend").innerHTML = `
    <div class="legend-title">Mancha DEM (binary_propagation)</div>
    <div class="legend-row"><span class="legend-swatch" style="background:#67e8f9"></span> 0,1–0,4m • <span class="legend-swatch" style="background:#0ea5e9"></span> 0,4–1,1m • <span class="legend-swatch" style="background:#1d4ed8"></span> &gt;1,1m</div>
    <div class="legend-row"><span class="legend-swatch" style="background:#c084fc"></span> Pluvial urbano • <span class="legend-line" style="background:#10b981"></span> Livre • <span class="legend-line" style="background:#ef4444"></span> Bloq.</div>
  `;
}

function bindMapControls() {
  document.getElementById("map-lens").addEventListener("change", (e) => {
    state.mapLens = e.target.value;
    state.layers.sectors?.eachLayer((l) => l.setStyle(getSectorStyle(l.feature.properties.id)));
  });

  const bindT = (id, key) => {
    document.getElementById(id).addEventListener("change", (e) => {
      if (e.target.checked) state.layers[key]?.addTo(state.map);
      else if (state.layers[key]) state.map.removeLayer(state.layers[key]);
      if (key === "plume") state.layers.sectors?.eachLayer((l) => l.setStyle(getSectorStyle(l.feature.properties.id)));
    });
  };
  bindT("toggle-plume", "plume");
  bindT("toggle-heatmap", "heatmap");
  bindT("toggle-effects", "effects");
  bindT("toggle-routes", "routes");
  bindT("toggle-graph", "graph");
  bindT("toggle-sectors", "sectors");
  bindT("toggle-shelters", "shelters");
  bindT("toggle-reports", "reports");

  const zooms = { urban: [[-31.745, -52.31], 12], laranjal: [[-31.766, -52.232], 14], z3: [[-31.699, -52.155], 14] };
  document.querySelectorAll("[data-zoom]").forEach((btn) => {
    btn.addEventListener("click", () => { const z = zooms[btn.dataset.zoom]; if (z) state.map.flyTo(z[0], z[1], { duration: 0.65 }); });
  });

  document.getElementById("basemap-select").addEventListener("change", (e) => {
    const mode = e.target.value;
    const mapEl = document.getElementById("pelotas-map");
    Object.values(state.tileLayers).forEach((tl) => { if (state.map.hasLayer(tl)) state.map.removeLayer(tl); });
    mapEl.classList.remove("osm-dark-mode");
    if (mode === "osm") state.tileLayers.osm.addTo(state.map);
    else if (mode === "osm-dark") { state.tileLayers.osm.addTo(state.map); mapEl.classList.add("osm-dark-mode"); }
    else if (mode === "satellite") state.tileLayers.satellite.addTo(state.map);
    else state.tileLayers.topo.addTo(state.map);
    state.basemapMode = mode;
  });

  document.getElementById("hotspot-sort").addEventListener("change", (e) => {
    state.hotspotSort = e.target.value;
    renderHotspotList();
  });
}

/* =========================================================================
 * SIMULADOR, PRESETS & MODO APRESENTAÇÃO
 * ========================================================================= */
function bindScenarioAndPitchControls() {
  const elHazard = document.getElementById("sim-hazard");
  const elLevel = document.getElementById("sim-level");
  const elRain = document.getElementById("sim-rain");
  const elWind = document.getElementById("sim-wind");
  const elHorizon = document.getElementById("sim-horizon");
  const cinSlider = document.getElementById("cinema-horizon-slider");

  document.getElementById("btn-toggle-sliders").addEventListener("click", () => {
    document.getElementById("fine-tune-sliders").classList.toggle("hidden");
  });

  const triggerSim = (immediate = false) => {
    state.sim.hazard = elHazard.value;
    state.sim.level = parseFloat(elLevel.value);
    state.sim.rain = parseInt(elRain.value, 10);
    state.sim.wind = parseInt(elWind.value, 10);
    state.sim.horizonIdx = parseInt(elHorizon.value, 10);

    document.getElementById("val-sim-level").textContent = `+${fmtDec(state.sim.level, 2)} m`;
    document.getElementById("val-sim-rain").textContent = `${state.sim.rain} mm`;
    document.getElementById("val-sim-wind").textContent = `${state.sim.wind} km/h`;
    document.getElementById("val-sim-horizon").textContent = `T + ${HORIZONS[state.sim.horizonIdx]}h`;
    cinSlider.value = String(state.sim.horizonIdx);

    clearTimeout(state.simDebounce);
    state.simDebounce = setTimeout(runRemoteSimulation, immediate ? 0 : 120);
  };

  [elHazard, elLevel, elRain, elWind, elHorizon].forEach((el) => el.addEventListener("input", () => triggerSim(false)));
  cinSlider.addEventListener("input", (e) => { elHorizon.value = e.target.value; triggerSim(false); });

  const togglePlay = () => {
    if (state.sim.playing) {
      stopSimAnimation();
    } else {
      state.sim.playing = true;
      document.getElementById("btn-play-sim").textContent = "⏸ Pausar";
      document.getElementById("btn-cinema-play").textContent = "⏸ Pausar";
      state.sim.timerId = setInterval(() => {
        state.sim.horizonIdx = (state.sim.horizonIdx + 1) % HORIZONS.length;
        elHorizon.value = String(state.sim.horizonIdx);
        triggerSim(true);
      }, 1300);
    }
  };
  document.getElementById("btn-play-sim").addEventListener("click", togglePlay);
  document.getElementById("btn-cinema-play").addEventListener("click", togglePlay);

  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.dataset.preset;
      const p = PITCH_PRESETS[key];
      if (!p) return;
      stopSimAnimation();
      elHazard.value = p.hazard;
      elLevel.value = String(p.level);
      elRain.value = String(p.rain);
      elWind.value = String(p.wind);
      elHorizon.value = String(p.horizonIdx);
      document.querySelectorAll(".preset-btn").forEach((b) => b.classList.toggle("active", b.dataset.preset === key));
      triggerSim(true);
      showToast(`Cenário: ${p.label}`);
    });
  });

  const toggleCinema = (force = null) => {
    const panel = document.querySelector(".map-panel");
    state.cinemaMode = force !== null ? force : !state.cinemaMode;
    panel.classList.toggle("cinema-mode", state.cinemaMode);
    document.getElementById("btn-cinema-mode").textContent = state.cinemaMode ? "✕ Sair" : "🎬 Apresentação";
    setTimeout(() => state.map?.invalidateSize(), 120);
  };
  document.getElementById("btn-cinema-mode").addEventListener("click", () => toggleCinema());
  document.getElementById("btn-cinema-exit").addEventListener("click", () => toggleCinema(false));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && state.cinemaMode) toggleCinema(false); });
}

function stopSimAnimation() {
  state.sim.playing = false;
  clearInterval(state.sim.timerId);
  state.sim.timerId = null;
  document.getElementById("btn-play-sim").textContent = "▶ Animar 72h";
  document.getElementById("btn-cinema-play").textContent = "▶ Animar 72h";
}

async function runRemoteSimulation() {
  try {
    state.simResult = await apiFetch("/api/engine/simulate", {
      method: "POST",
      body: JSON.stringify({
        hazard_mode: state.sim.hazard,
        water_level_rel_m: state.sim.level,
        rain_24h_mm: state.sim.rain,
        wind_sse_kmh: state.sim.wind,
        horizon_hours: HORIZONS[state.sim.horizonIdx],
        n_scenarios: 60,
      }),
    });
    applySimulationToUI();
  } catch (err) {
    showToast(`Erro: ${err.message}`);
  }
}

function applySimulationToUI() {
  const g = state.simResult.mobility_graph;

  // Isolamento
  const isoHtml = g.isolated_communities.length
    ? g.isolated_communities.map((c) => `<span class="iso-chip">⚠ ${c.name}</span>`).join("")
    : `<span class="iso-chip-ok">✓ Todas as áreas conectadas ao Hub</span>`;
  document.getElementById("isolation-body").innerHTML = `
    <div class="iso-chip-row">${isoHtml}</div>
    <div style="font-size:11px;color:#93a7c4"><strong>Vias bloqueadas (${g.blocked_edges.length}):</strong> ${g.blocked_edges.map((e) => e.name).join(" • ") || "Nenhuma"}</div>
  `;

  // Sugestão de alerta (ponte ANTES -> DURANTE)
  const sugBox = document.getElementById("alert-suggestion-bar");
  const sug = state.simResult.alert_suggestion;
  if (sug) {
    sugBox.classList.remove("hidden");
    sugBox.innerHTML = `
      <div><strong style="color:#fde68a">⚡ ${sug.title}</strong><div style="color:#cbd5e1;font-size:11.5px">${sug.message_ops}</div></div>
      <button class="btn-primary" id="btn-send-sug">Enviar p/ Durante (Aprovar) →</button>
    `;
    document.getElementById("btn-send-sug").onclick = async () => {
      await apiFetch("/api/alerts", {
        method: "POST",
        body: JSON.stringify({ ...sug, created_by: "Motor NEXO (Antes)" }),
      });
      await refreshOperationalData();
      showToast("Sugestão enviada para a aba 02 · DURANTE para aprovação humana!");
    };
  } else {
    sugBox.classList.add("hidden");
  }

  state.layers.sectors?.eachLayer((l) => l.setStyle(getSectorStyle(l.feature.properties.id)));
  renderVisualSimulationOverlays();
  updateMapLegend();
  renderHotspotList();
  renderSectorInspector(state.selectedSectorId);
  renderContextualKPIs();
  renderEquipeViews();
  renderPopulacaoViews();
  updateTrajectoryChart();
}

function renderHotspotList() {
  const items = state.staticData.sgb_sectors.items.map((s) => ({ s, c: getSectorContract(s.id) }));
  if (state.hotspotSort === "priority") items.sort((a, b) => (b.c?.impact.priority_score || 0) - (a.c?.impact.priority_score || 0));
  else if (state.hotspotSort === "recurrence") items.sort((a, b) => b.s.recurrence_score - a.s.recurrence_score);
  else if (state.hotspotSort === "vulnerability") items.sort((a, b) => (b.c?.vulnerability.social_index || 0) - (a.c?.vulnerability.social_index || 0));
  else items.sort((a, b) => b.s.people_estimated - a.s.people_estimated);

  const el = document.getElementById("hotspot-list");
  el.innerHTML = items
    .map(({ s, c }) => `
      <div class="hotspot-item ${s.risk_level === "Muito alto" ? "risk-muito-alto" : ""} ${s.id === state.selectedSectorId ? "selected" : ""}" data-id="${s.id}">
        <div class="hotspot-top">
          <div class="hotspot-name">${s.short_name}</div>
          <span class="hotspot-status-pill st-${c?.impact.priority || "low"}">${c?.impact.priority || "low"}</span>
        </div>
        <div class="hotspot-meta">
          <span>F_i: <b>${c ? Math.round(c.hazard.scenario_inundation_frequency * 100) + "%" : "—"}</b> • V_i: <b>${c ? fmtDec(c.vulnerability.social_index, 2) : "—"}</b>${c?.impact.is_isolated ? " 🚧" : ""}</span>
          <span><b>${fmtInt(s.people_estimated)}</b> pess.</span>
        </div>
      </div>
    `)
    .join("");
  el.querySelectorAll(".hotspot-item").forEach((row) => row.addEventListener("click", () => selectSector(row.dataset.id, true)));
}

function selectSector(sectorId, fly = false) {
  state.selectedSectorId = sectorId;
  state.layers.sectors?.eachLayer((l) => l.setStyle(getSectorStyle(l.feature.properties.id)));
  renderHotspotList();
  renderSectorInspector(sectorId);
  if (fly && state.map) {
    const lyr = state.sectorLayerById[sectorId];
    if (lyr?.getBounds) state.map.flyToBounds(lyr.getBounds().pad(0.6), { maxZoom: 15, duration: 0.6 });
  }
}

function renderSectorInspector(sectorId) {
  const s = state.staticData.sgb_sectors.items.find((x) => x.id === sectorId);
  const c = getSectorContract(sectorId);
  if (!s) return;
  document.getElementById("insp-title").textContent = s.short_name;
  document.getElementById("insp-subtitle").textContent = `${s.system} • ${s.recurrence_label}`;
  const badge = document.getElementById("insp-risk-badge");
  badge.textContent = s.risk_level;
  badge.className = `badge ${s.risk_level === "Muito alto" ? "badge-critical" : "badge-high"}`;
  const mc = c?.monte_carlo;
  document.getElementById("insp-body").innerHTML = `
    <div class="insp-metrics">
      <div class="insp-stat"><div class="insp-stat-label">Frequência F_i</div><div class="insp-stat-val mono">${mc ? Math.round(mc.scenario_inundation_frequency * 100) + "%" : "—"}</div></div>
      <div class="insp-stat"><div class="insp-stat-label">Exposição p10/p50/p90</div><div class="insp-stat-val mono" style="font-size:11.5px">${mc ? `${fmtInt(mc.exposed_p10)} / ${fmtInt(mc.exposed_p50)} / ${fmtInt(mc.exposed_p90)}` : "—"}</div></div>
      <div class="insp-stat"><div class="insp-stat-label">Vulnerabilidade V_i</div><div class="insp-stat-val mono">${c ? fmtDec(c.vulnerability.social_index, 3) : "—"}</div></div>
      <div class="insp-stat"><div class="insp-stat-label">População SGB</div><div class="insp-stat-val mono">${fmtInt(s.people_estimated)} (${fmtInt(s.dwellings)} dom.)</div></div>
    </div>
    <div class="insp-desc">${s.description}</div>
  `;
}

/* =========================================================================
 * OPERAÇÃO UNIFICADA (GESTÃO · FUNCIONÁRIO/EQUIPE · POPULAÇÃO)
 * ========================================================================= */
function renderAllOperationalViews() {
  renderGestaoDurante();
  renderGestaoDepois();
  renderEquipeViews();
  renderPopulacaoViews();
  renderContextualKPIs();
}

function bindGestaoControls() {
  document.getElementById("btn-toggle-new-alert").addEventListener("click", () => document.getElementById("form-new-alert").classList.toggle("hidden"));
  document.getElementById("form-new-alert").addEventListener("submit", async (e) => {
    e.preventDefault();
    await apiFetch("/api/alerts", {
      method: "POST",
      body: JSON.stringify({
        phase: document.getElementById("alert-phase").value,
        severity: document.getElementById("alert-severity").value,
        hazard_type: state.sim.hazard,
        target_sectors: [state.selectedSectorId],
        title: document.getElementById("alert-title").value.trim(),
        message_pop: document.getElementById("alert-msg-pop").value.trim(),
        created_by: "Defesa Civil Pelotas",
      }),
    });
    e.target.reset();
    e.target.classList.add("hidden");
    await refreshOperationalData();
    showToast("Sugestão criada! Aprove para liberar WhatsApp/SMS.");
  });

  document.getElementById("btn-toggle-new-mission").addEventListener("click", () => document.getElementById("form-new-mission").classList.toggle("hidden"));
  document.getElementById("form-new-mission").addEventListener("submit", async (e) => {
    e.preventDefault();
    const sid = document.getElementById("mission-sector").value || null;
    const s = state.staticData.sgb_sectors.items.find((x) => x.id === sid);
    await apiFetch("/api/missions", {
      method: "POST",
      body: JSON.stringify({
        title: document.getElementById("mission-title").value.trim(),
        type: document.getElementById("mission-type").value,
        sector_id: sid,
        lat: s ? s.centroid[0] : -31.765,
        lon: s ? s.centroid[1] : -52.33,
        assigned_to: document.getElementById("mission-assigned").value.trim(),
      }),
    });
    e.target.reset();
    e.target.classList.add("hidden");
    await refreshOperationalData();
    showToast("Missão atribuída para a visão Funcionário / Equipe!");
  });

  document.getElementById("btn-refresh-ops").addEventListener("click", async () => {
    await refreshOperationalData();
    await runRemoteSimulation();
    showToast("Operação atualizada.");
  });

  document.getElementById("btn-run-ai-logistics").addEventListener("click", runAILogisticsPlan);

  document.getElementById("btn-approve-ai-plan").addEventListener("click", async () => {
    if (!state.aiPlan || !state.aiPlan.vehicle_plans?.length) {
      return showToast("Execute a otimização IA primeiro.");
    }
    const res = await apiFetch("/api/logistics/ai-approve", {
      method: "POST",
      body: JSON.stringify({
        approved_by: "Coordenador Defesa Civil",
        vehicle_plans: state.aiPlan.vehicle_plans,
      }),
    });
    await refreshOperationalData();
    showToast(`✓ Plano despachado: ${res.created_batches_count} lotes SHA-256 + ${res.created_missions_count} missões enviadas às equipes!`);
  });

  document.getElementById("btn-show-routes-on-map").addEventListener("click", () => {
    const chk = document.getElementById("toggle-routes");
    if (chk && !chk.checked) {
      chk.checked = true;
      state.layers.routes?.addTo(state.map);
    }
    renderAIRoutesOnMap();
    document.querySelector('.phase-step[data-phase="antes"]')?.click();
    showToast("Camada '🚚 Rotas IA' ativada no mapa de Pelotas!");
  });

  document.getElementById("btn-trace-search").addEventListener("click", async () => {
    const code = document.getElementById("trace-search-input").value.trim();
    if (!code) return;
    try { renderTraceResult(await apiFetch(`/api/logistics/trace/${encodeURIComponent(code)}`)); }
    catch (_e) { document.getElementById("trace-result-box").innerHTML = `<span style="color:#fca5a5">Código não encontrado.</span>`; }
  });

  document.getElementById("btn-consolidate-learning").addEventListener("click", async () => {
    const res = await apiFetch("/api/history/learn", { method: "POST" });
    const box = document.getElementById("learning-summary-box");
    box.classList.remove("hidden");
    box.innerHTML = `<strong style="color:#6ee7b7">✓ Consolidado:</strong> ${res.field_damage_records} danos em campo (${fmtBRL(res.field_estimated_loss_brl)}) e ${res.verified_citizen_reports} relatos verificados. Atlas oficial (${res.atlas_official_events_preserved} eventos) intacto.`;
    await refreshOperationalData();
    showToast("Aprendizado histórico consolidado!");
  });

  document.getElementById("btn-toggle-atlas-table").addEventListener("click", () => {
    const panel = document.getElementById("atlas-full-panel");
    panel.classList.toggle("hidden");
    if (!panel.classList.contains("hidden")) renderEventsTable();
  });

  document.querySelectorAll("#event-type-filters .pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      document.querySelectorAll("#event-type-filters .pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      state.eventFilter = pill.dataset.filter;
      renderEventsTable();
    });
  });
}

function renderGestaoDurante() {
  // Alertas com WhatsApp & SMS integrados no próprio card!
  const outByAlert = new Map();
  for (const m of state.ops.outbox) {
    if (!outByAlert.has(m.alert_id)) outByAlert.set(m.alert_id, []);
    outByAlert.get(m.alert_id).push(m);
  }

  const alertsEl = document.getElementById("alerts-list");
  alertsEl.innerHTML = state.ops.alerts
    .map((a) => {
      const msgs = outByAlert.get(a.id) || [];
      const wa = msgs.find((x) => x.channel === "whatsapp" && x.audience === "populacao") || msgs.find((x) => x.channel === "whatsapp");
      const sms = msgs.find((x) => x.channel === "sms");
      return `
        <div class="card-item">
          <div class="card-item-head">
            <div class="card-item-title">${a.title}</div>
            <div class="card-actions">
              <span class="hotspot-status-pill st-${a.severity}">${a.severity}</span>
              <span class="hotspot-status-pill st-${a.status}">${a.status}</span>
            </div>
          </div>
          <div class="card-item-body">${a.message_pop}</div>
          <div class="card-item-foot">
            <span>${a.approved_by ? `Aprovado por: <b>${a.approved_by}</b>` : `Sugerido por: ${a.created_by}`}</span>
            <div class="card-actions">
              ${
                a.status === "sugerido"
                  ? `<button class="btn-primary btn-approve-alert" data-id="${a.id}">✓ Aprovar e Liberar WhatsApp/SMS</button>`
                  : `${wa ? `<a href="${wa.deep_link}" target="_blank" class="btn-wa">💬 WhatsApp</a>` : ""}
                     ${sms ? `<a href="${sms.deep_link}" class="btn-sms">📩 SMS</a>` : ""}`
              }
            </div>
          </div>
        </div>
      `;
    })
    .join("");

  alertsEl.querySelectorAll(".btn-approve-alert").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiFetch(`/api/alerts/${btn.dataset.id}/approve`, {
        method: "POST",
        body: JSON.stringify({ approved_by: "Coordenador Defesa Civil", dispatch_channels: true }),
      });
      await refreshOperationalData();
      showToast("Alerta aprovado! Links gratuitos WhatsApp e SMS liberados e visíveis para a População.");
    });
  });

  // Relatos
  document.getElementById("count-reports-tab").textContent = String(state.ops.reports.length);
  document.getElementById("count-missions-tab").textContent = String(state.ops.missions.length);

  const repEl = document.getElementById("reports-list");
  repEl.innerHTML = state.ops.reports.length
    ? state.ops.reports
        .map(
          (r) => `
        <div class="card-item">
          <div class="card-item-head">
            <div class="card-item-title">#${r.id} • ${r.category.replace("_", " ").toUpperCase()} (${r.reporter_name})</div>
            <span class="hotspot-status-pill st-${r.status}">${r.status}</span>
          </div>
          <div class="card-item-body">${r.description}</div>
          <div class="card-item-foot">
            <span class="mono">${r.offline_created_at ? "📡 Sync Offline" : "Tempo real"}</span>
            <div class="card-actions">
              ${r.status === "novo" ? `<button class="btn-xs btn-rep" data-id="${r.id}" data-st="verificado" data-m="0">✓ Verificar</button>` : ""}
              ${r.status !== "duplicado" && r.status !== "resolvido" ? `<button class="btn-primary btn-rep" data-id="${r.id}" data-st="verificado" data-m="1">→ Missão p/ Equipe</button>` : ""}
            </div>
          </div>
        </div>
      `
        )
        .join("")
    : `<div class="mini-note">Sem relatos ainda. Troque para o perfil <b>👤 População</b> (ou abra o Mobile PWA) para enviar um relato.</div>`;

  repEl.querySelectorAll(".btn-rep").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiFetch(`/api/reports/${btn.dataset.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: btn.dataset.st, create_mission: btn.dataset.m === "1", assigned_to: "Equipe de Campo Pelotas" }),
      });
      await refreshOperationalData();
      await runRemoteSimulation();
      showToast(btn.dataset.m === "1" ? "Missão criada para a Equipe de Campo!" : "Relato verificado.");
    });
  });

  // Missões (visão gestão)
  document.getElementById("missions-list").innerHTML = state.ops.missions
    .map(
      (m) => `
      <div class="card-item">
        <div class="card-item-head">
          <div class="card-item-title">${m.title}</div>
          <span class="hotspot-status-pill st-${m.status}">${m.status.replace("_", " ")}</span>
        </div>
        <div class="card-item-body">Equipe: <b>${m.assigned_to}</b> • ${m.note || m.type}</div>
      </div>
    `
    )
    .join("");

  // 8 Abrigos em cards com barra de lotação
  const shGrid = document.getElementById("gestao-shelters-grid");
  shGrid.innerHTML = state.ops.shelters
    .map((sh) => {
      const pct = Math.min(100, Math.round((sh.current_occupancy / Math.max(1, sh.capacity)) * 100));
      const color = pct >= 90 ? "#ef4444" : pct >= 70 ? "#f59e0b" : "#10b981";
      return `
        <div class="shelter-card">
          <div style="font-size:12.5px;font-weight:700">${sh.name}</div>
          <div style="font-size:11px;color:#93a7c4">${sh.address}</div>
          <div class="shelter-bar-bg"><div class="shelter-bar-fill" style="width:${pct}%;background:${color}"></div></div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
            <span class="mono" style="font-size:11.5px;color:${color}">${pct}% (${sh.current_occupancy}/${sh.capacity})</span>
            <div style="display:flex;gap:4px">
              <input type="number" class="input-sm mono sh-inp" data-id="${sh.id}" value="${sh.current_occupancy}" min="0" style="width:62px" />
              <button class="btn-xs sh-save" data-id="${sh.id}">OK</button>
            </div>
          </div>
        </div>
      `;
    })
    .join("");

  shGrid.querySelectorAll(".sh-save").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const inp = shGrid.querySelector(`.sh-inp[data-id="${btn.dataset.id}"]`);
      await apiFetch(`/api/shelters/${btn.dataset.id}`, {
        method: "PATCH",
        body: JSON.stringify({ current_occupancy: parseInt(inp.value, 10) || 0 }),
      });
      await refreshOperationalData();
      showToast("Ocupação atualizada!");
    });
  });
}

async function runAILogisticsPlan() {
  try {
    state.aiPlan = await apiFetch("/api/logistics/ai-plan", {
      method: "POST",
      body: JSON.stringify({
        hazard_mode: state.sim.hazard,
        water_level_rel_m: state.sim.level,
        rain_24h_mm: state.sim.rain,
        wind_sse_kmh: state.sim.wind,
        horizon_hours: HORIZONS[state.sim.horizonIdx],
        fleet: {
          trucks: parseInt(document.getElementById("fleet-trucks").value, 10) || 0,
          pickups_4x4: parseInt(document.getElementById("fleet-4x4").value, 10) || 0,
          boats: parseInt(document.getElementById("fleet-boats").value, 10) || 0,
          field_teams: parseInt(document.getElementById("fleet-teams").value, 10) || 0,
        },
      }),
    });
    renderAILogisticsUI(state.aiPlan);
    renderAIRoutesOnMap();
    renderContextualKPIs();
    showToast(`🧠 MILP (${state.aiPlan.solver_status}): ${state.aiPlan.fleet_used} veículo(s) • ${state.aiPlan.total_stops} parada(s) • ${fmtInt(state.aiPlan.total_weight_kg)} kg`);
  } catch (err) {
    showToast(`Erro na otimização IA: ${err.message}`);
  }
}

function renderAIRoutesOnMap() {
  if (!state.layers.routes || !state.aiPlan) return;
  state.layers.routes.clearLayers();
  for (const vp of state.aiPlan.vehicle_plans || []) {
    const isBoat = vp.vehicle_kind === "boat";
    L.polyline(vp.route_coords, {
      color: vp.color,
      weight: isBoat ? 4 : 4.5,
      opacity: 0.92,
      dashArray: isBoat ? "8 7" : null,
    })
      .bindTooltip(`<b>${vp.vehicle_name}</b> (${vp.modal})<br/>Carga: ${fmtInt(vp.total_weight_kg)} kg (${vp.load_pct}%) • ~${vp.total_km} km • ~${vp.eta_minutes} min`)
      .addTo(state.layers.routes);

    for (const st of vp.stops || []) {
      L.marker([st.lat, st.lon], {
        icon: L.divIcon({
          className: "",
          html: `<div class="stop-pin" style="background:${vp.color}">${st.stop_order}</div>`,
          iconSize: [22, 22],
          iconAnchor: [11, 11],
        }),
      })
        .bindPopup(`<b>${vp.vehicle_name} — Parada ${st.stop_order}</b><br/>${st.destination_name}<br/>${st.items.map((it) => `• ${it.quantity} ${it.unit} de ${it.item_label}`).join("<br/>")}`)
        .addTo(state.layers.routes);
    }
  }
}

function renderAILogisticsUI(plan) {
  if (!plan) return;
  document.getElementById("ai-solver-badge").textContent = `MILP: ${plan.solver_status} • ${plan.fleet_used}/${plan.fleet_total} veículos`;

  document.getElementById("logistics-stock-strip").innerHTML = (plan.stock_summary || [])
    .map((st) => `<div class="stock-chip"><span>${st.label}</span><strong class="mono">${fmtInt(st.allocated)}/${fmtInt(st.initial)}</strong></div>`)
    .join("");

  // Janelas de pré-posicionamento
  const preEl = document.getElementById("ai-prepos-list");
  preEl.innerHTML = (plan.prepositioning_windows || []).length
    ? plan.prepositioning_windows
        .map(
          (w) => `
          <div class="card-item">
            <div class="card-item-head">
              <div class="card-item-title">${w.name}</div>
              <span class="hotspot-status-pill st-${w.urgency}">Corte em T+${w.cut_horizon_hours}h</span>
            </div>
            <div class="card-item-body">${w.recommendation}</div>
          </div>
        `
        )
        .join("")
    : `<div class="mini-note">Nenhuma via com previsão de bloqueio nas próximas 72h neste cenário.</div>`;

  // Triagem NLP & Deduplicação
  const tri = plan.triage || { triaged_reports: [], duplicates_avoided: 0 };
  const triEl = document.getElementById("ai-triage-list");
  triEl.innerHTML = tri.triaged_reports.length
    ? `
      ${tri.duplicates_avoided > 0 ? `<div class="mini-note" style="color:#6ee7b7">✓ IA agrupou <b>${tri.duplicates_avoided} relato(s) duplicado(s)</b> por TF-IDF + proximidade.</div>` : ""}
      ${tri.triaged_reports
        .map(
          (r) => `
          <div class="card-item">
            <div class="card-item-head">
              <div class="card-item-title">Relato #${r.report_id} • Urgência ${r.urgency_score}/100</div>
              <span class="badge ${r.needs_rescue_boat ? "badge-critical" : "badge-sim"}">${r.detected_items.join(", ")}</span>
            </div>
            <div class="card-item-body">${r.description}</div>
          </div>
        `
        )
        .join("")}
    `
    : `<div class="mini-note">Sem relatos abertos no momento. Envie um relato em texto livre como <b>👤 População</b> (ex.: "destelhou 4 casas, precisamos de telhas e água") e rode a IA novamente!</div>`;

  // Cards por veículo/equipe
  const vGrid = document.getElementById("ai-vehicles-grid");
  vGrid.innerHTML = (plan.vehicle_plans || []).length
    ? plan.vehicle_plans
        .map(
          (vp) => `
          <div class="vehicle-card" style="border-top-color:${vp.color}">
            <div class="card-item-head">
              <div>
                <div class="card-item-title">${vp.vehicle_name}</div>
                <div style="font-size:11px;color:#93a7c4">Modal: <b>${vp.modal}</b> • Carga: <b class="mono">${fmtInt(vp.total_weight_kg)}/${fmtInt(vp.capacity_kg)} kg (${vp.load_pct}%)</b> • ~${vp.total_km} km (~${vp.eta_minutes} min)</div>
              </div>
              <div class="card-actions">
                <a href="${vp.whatsapp_link}" target="_blank" class="btn-wa">💬 Briefing</a>
                <a href="${vp.sms_link}" class="btn-sms">📩 SMS</a>
              </div>
            </div>
            ${vp.stops
              .map(
                (st) => `
                <div class="vehicle-stop">
                  <div><strong>Parada ${st.stop_order}: ${st.destination_name}</strong> <span class="mono" style="color:#7dd3fc">(${st.leg_km} km)</span></div>
                  <div style="color:#e2e8f0">${st.items.map((it) => `• <b>${fmtInt(it.quantity)} ${it.unit}</b> de ${it.item_label}`).join(" &nbsp; ")}</div>
                  <div class="xai-tag">🧠 XAI: ${st.xai_reasons.join(" · ")}</div>
                </div>
              `
              )
              .join("")}
          </div>
        `
        )
        .join("")
    : `<div class="mini-note">Nenhum veículo alocado. Aumente a frota acima e clique em Otimizar.</div>`;

  const unBox = document.getElementById("ai-unassigned-box");
  if ((plan.unassigned_packages || []).length > 0) {
    unBox.classList.remove("hidden");
    unBox.innerHTML = `<strong>⚠ 2ª Onda / Não alocados por limite de frota/modal (${plan.unassigned_packages.length}):</strong> ${plan.unassigned_packages
      .slice(0, 4)
      .map((u) => `${u.destination_name} (${u.item_label}: ${u.unassigned_reason})`)
      .join(" • ")}`;
  } else {
    unBox.classList.add("hidden");
  }
}

function renderGestaoDepois() {
  renderAILogisticsUI(state.aiPlan);
  renderAIRoutesOnMap();

  const listEl = document.getElementById("batches-list");
  listEl.innerHTML = state.ops.batches
    .map(
      (b) => `
      <div class="card-item">
        <div class="card-item-head">
          <div class="card-item-title mono">${b.tracking_code} • ${b.item_type} (${fmtInt(b.quantity)} ${b.unit})</div>
          <span class="hotspot-status-pill st-${b.status}">${b.status.replace("_", " ")}</span>
        </div>
        <div class="card-item-foot">
          <span>Destino: <b>${b.destination_name}</b></span>
          <button class="btn-xs btn-trace-item" data-code="${b.tracking_code}">Ver Cadeia</button>
        </div>
      </div>
    `
    )
    .join("");

  listEl.querySelectorAll(".btn-trace-item").forEach((btn) => {
    btn.addEventListener("click", async () => renderTraceResult(await apiFetch(`/api/logistics/trace/${encodeURIComponent(btn.dataset.code)}`)));
  });

  if (state.ops.batches.length && !document.getElementById("trace-result-box").innerHTML.trim()) {
    apiFetch(`/api/logistics/trace/${encodeURIComponent(state.ops.batches[0].tracking_code)}`).then(renderTraceResult).catch(() => {});
  }

  document.getElementById("damages-list").innerHTML = state.ops.damages.length
    ? state.ops.damages
        .map(
          (d) => `
        <div class="card-item">
          <div class="card-item-head">
            <div class="card-item-title">${d.category.toUpperCase()} • ${fmtInt(d.affected_units)} unid. (${d.severity})</div>
            <span class="badge ${d.merged_to_history ? "badge-real" : "badge-sim"}">${d.merged_to_history ? "Consolidado" : "Pendente"}</span>
          </div>
          <div class="card-item-body">${d.description}</div>
          <div class="card-item-foot"><span>Por: ${d.reporter}</span><span>${fmtBRL(d.estimated_loss_brl)}</span></div>
        </div>
      `
        )
        .join("")
    : `<div class="mini-note">Nenhum dano registrado ainda. Envie pelo perfil <b>👷 Funcionário / Equipe</b> ou <b>👤 População</b>.</div>`;
}

function renderLogisticsPlan(plan) {
  if (!plan) return;
  document.getElementById("logistics-stock-strip").innerHTML = (plan.stock_summary || [])
    .map((st) => `<div class="stock-chip"><span>${st.label}</span><strong class="mono">${fmtInt(st.allocated)}/${fmtInt(st.initial)}</strong></div>`)
    .join("");

  const tbody = document.getElementById("logistics-plan-tbody");
  tbody.innerHTML = (plan.allocations || [])
    .slice(0, 8)
    .map(
      (a, idx) => `
      <tr>
        <td><b>${a.destination_name}</b></td>
        <td>${a.item_label}</td>
        <td class="mono">${fmtInt(a.quantity)} ${a.unit}</td>
        <td><span class="hotspot-status-pill st-${a.priority}">${a.priority}</span></td>
        <td><button class="btn-xs btn-despachar" data-idx="${idx}">+ Despachar</button></td>
      </tr>
    `
    )
    .join("");

  tbody.querySelectorAll(".btn-despachar").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const a = plan.allocations[parseInt(btn.dataset.idx, 10)];
      const created = await apiFetch("/api/logistics/batches", {
        method: "POST",
        body: JSON.stringify({
          item_type: a.item_label,
          quantity: a.quantity,
          unit: a.unit,
          destination_type: a.destination_type,
          destination_id: a.destination_id,
          destination_name: a.destination_name,
          assigned_driver: "Equipe Entregas Pelotas",
          actor: "Gestão Defesa Civil",
        }),
      });
      await refreshOperationalData();
      renderTraceResult(created);
      showToast(`Lote ${created.tracking_code} enviado para a fila do Funcionário / Equipe!`);
    });
  });
}

function renderTraceResult(b) {
  document.getElementById("trace-result-box").innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
      <div><strong class="mono" style="color:#38bdf8">${b.tracking_code}</strong> • ${b.item_type} → <b>${b.destination_name}</b></div>
      <span class="badge ${b.chain_verified ? "badge-real" : "badge-critical"}">${b.chain_verified ? "✓ SHA-256 Íntegro" : "Erro"}</span>
    </div>
    <ul class="trace-timeline">
      ${b.trace.map((ev) => `<li><b>${ev.step.toUpperCase()}</b> • ${ev.actor} <code style="color:#7dd3fc;font-size:10px">${ev.event_hash}</code><div style="color:#93a7c4">${ev.note}</div></li>`).join("")}
    </ul>
  `;
}

/* =========================================================================
 * VISÕES DEDICADAS: FUNCIONÁRIO / EQUIPE & INDIVÍDUO DA POPULAÇÃO
 * ========================================================================= */
function bindEquipeAndPopulacaoControls() {
  document.getElementById("equipe-damage-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const sid = document.getElementById("eq-dmg-sector").value || null;
    const s = state.staticData.sgb_sectors.items.find((x) => x.id === sid);
    await apiFetch("/api/damages", {
      method: "POST",
      body: JSON.stringify({
        sector_id: sid,
        lat: s ? s.centroid[0] : -31.765,
        lon: s ? s.centroid[1] : -52.33,
        category: document.getElementById("eq-dmg-category").value,
        severity: document.getElementById("eq-dmg-severity").value,
        affected_units: parseInt(document.getElementById("eq-dmg-units").value, 10) || 1,
        estimated_loss_brl: parseFloat(document.getElementById("eq-dmg-loss").value) || 0,
        description: document.getElementById("eq-dmg-desc").value.trim(),
        reporter: "Funcionário / Equipe de Campo",
      }),
    });
    e.target.reset();
    await refreshOperationalData();
    showToast("✓ Vistoria enviada para a Gestão (Defesa Civil)!");
  });

  document.getElementById("pop-sector-select").addEventListener("change", renderPopulacaoSectorCard);

  document.getElementById("pop-report-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const sid = document.getElementById("pop-rep-sector").value;
    const s = state.staticData.sgb_sectors.items.find((x) => x.id === sid);
    await apiFetch("/api/reports", {
      method: "POST",
      body: JSON.stringify({
        source_profile: "populacao",
        reporter_name: document.getElementById("pop-rep-name").value.trim() || "Morador(a) Pelotas",
        category: document.getElementById("pop-rep-cat").value,
        sector_id: sid,
        lat: s ? s.centroid[0] : -31.765,
        lon: s ? s.centroid[1] : -52.33,
        severity: document.getElementById("pop-rep-sev").value,
        description: document.getElementById("pop-rep-desc").value.trim(),
      }),
    });
    e.target.reset();
    await refreshOperationalData();
    await runRemoteSimulation();
    showToast("✓ Relato recebido pela Defesa Civil!");
  });

  document.getElementById("pop-damage-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const sid = document.getElementById("pop-dmg-sector").value;
    const s = state.staticData.sgb_sectors.items.find((x) => x.id === sid);
    await apiFetch("/api/damages", {
      method: "POST",
      body: JSON.stringify({
        sector_id: sid,
        lat: s ? s.centroid[0] : -31.765,
        lon: s ? s.centroid[1] : -52.33,
        category: "habitacao",
        severity: document.getElementById("pop-dmg-sev").value,
        affected_units: 1,
        estimated_loss_brl: 0,
        description: document.getElementById("pop-dmg-desc").value.trim(),
        reporter: "Cidadão (Solicitação de Vistoria)",
      }),
    });
    e.target.reset();
    await refreshOperationalData();
    showToast("✓ Solicitação de vistoria enviada à Defesa Civil!");
  });
}

function renderEquipeViews() {
  if (!state.simResult || !state.ops) return;

  // Equipe ANTES: setores prioritários + rotas
  document.getElementById("equipe-priority-sectors").innerHTML = state.simResult.sectors
    .slice(0, 6)
    .map(
      (c) => `
      <div class="card-item">
        <div class="card-item-head">
          <div class="card-item-title">${c.short_name}</div>
          <span class="hotspot-status-pill st-${c.impact.priority}">${c.impact.priority}</span>
        </div>
        <div class="card-item-body">Exposição simulada: <b>~${fmtInt(c.exposure.population)} pess.</b> • ${c.impact.is_isolated ? "🚧 Acesso terrestre bloqueado (priorizar pré-posicionamento)" : "Acesso terrestre disponível"}</div>
      </div>
    `
    )
    .join("");

  const g = state.simResult.mobility_graph;
  document.getElementById("equipe-routes-box").innerHTML = `
    <div class="iso-chip-row">${
      g.blocked_edges.length
        ? g.blocked_edges.map((e) => `<span class="iso-chip">✕ ${e.name}</span>`).join("")
        : `<span class="iso-chip-ok">✓ Todas as vias principais liberadas</span>`
    }</div>
  `;
  document.getElementById("equipe-shelters-summary").innerHTML = state.ops.shelters
    .map((sh) => `<div class="card-item"><div class="card-item-head"><b>${sh.name}</b><span class="mono">${sh.current_occupancy}/${sh.capacity}</span></div><div style="font-size:11px;color:#93a7c4">${sh.address}</div></div>`)
    .join("");

  // Equipe DURANTE: missões + entregas
  const misEl = document.getElementById("equipe-missions-list");
  misEl.innerHTML = state.ops.missions
    .map(
      (m) => `
      <div class="card-item">
        <div class="card-item-head">
          <div class="card-item-title">${m.title}</div>
          <span class="hotspot-status-pill st-${m.status}">${m.status.replace("_", " ")}</span>
        </div>
        <div class="card-item-body">${m.note || `Tipo: ${m.type}`}</div>
        <div class="card-item-foot">
          <span>Equipe: ${m.assigned_to}</span>
          <div class="card-actions">
            ${m.status === "pendente" ? `<button class="btn-xs eq-mis-btn" data-id="${m.id}" data-st="em_andamento">▶ Assumir / Iniciar</button>` : ""}
            ${m.status !== "concluida" ? `<button class="btn-wa eq-mis-btn" data-id="${m.id}" data-st="concluida">✓ Concluir</button>` : ""}
          </div>
        </div>
      </div>
    `
    )
    .join("");

  misEl.querySelectorAll(".eq-mis-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiFetch(`/api/missions/${btn.dataset.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: btn.dataset.st, assigned_to: "Funcionário / Equipe Pelotas" }),
      });
      await refreshOperationalData();
      showToast("Status da missão atualizado para a Gestão!");
    });
  });

  const batEl = document.getElementById("equipe-batches-list");
  batEl.innerHTML = state.ops.batches
    .map(
      (b) => `
      <div class="card-item">
        <div class="card-item-head">
          <div class="card-item-title mono">${b.tracking_code} • ${b.item_type} (${fmtInt(b.quantity)} ${b.unit})</div>
          <span class="hotspot-status-pill st-${b.status}">${b.status.replace("_", " ")}</span>
        </div>
        <div class="card-item-body">Entregar em: <b>${b.destination_name}</b></div>
        <div class="card-item-foot">
          <span>Origem: ${b.origin}</span>
          <div class="card-actions">
            ${b.status === "planejado" || b.status === "despachado" ? `<button class="btn-xs eq-bat-btn" data-id="${b.id}" data-st="em_transito">🚚 Retirar / Em Trânsito</button>` : ""}
            ${b.status !== "entregue" ? `<button class="btn-wa eq-bat-btn" data-id="${b.id}" data-st="entregue">✓ Confirmar Entrega</button>` : `<span class="badge badge-real">Entregue</span>`}
          </div>
        </div>
      </div>
    `
    )
    .join("");

  batEl.querySelectorAll(".eq-bat-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiFetch(`/api/logistics/batches/${btn.dataset.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          status: btn.dataset.st,
          actor: "Funcionário / Entregador",
          note: btn.dataset.st === "entregue" ? "Entrega confirmada no destino pela equipe" : "Retirado no hub municipal",
        }),
      });
      await refreshOperationalData();
      showToast("✓ Rastreabilidade SHA-256 atualizada na Gestão!");
    });
  });

  // Equipe DEPOIS: resumo de entregas concluídas e danos
  const doneBatches = state.ops.batches.filter((b) => b.status === "entregue");
  document.getElementById("equipe-depois-summary").innerHTML = `
    <div class="mini-note">Entregas concluídas: <b>${doneBatches.length}</b> • Danos vistoriados: <b>${state.ops.damages.length}</b></div>
    ${state.ops.damages
      .map((d) => `<div class="card-item"><div class="card-item-title">${d.category.toUpperCase()} (${d.affected_units} unid.)</div><div class="card-item-body">${d.description}</div></div>`)
      .join("")}
  `;
}

function renderPopulacaoViews() {
  if (!state.ops || !state.simResult) return;
  renderPopulacaoSectorCard();

  document.getElementById("pop-shelters-list").innerHTML = state.ops.shelters
    .map((sh) => {
      const free = Math.max(0, sh.capacity - sh.current_occupancy);
      return `
        <div class="card-item">
          <div class="card-item-head">
            <div class="card-item-title">${sh.name}</div>
            <span class="badge ${free > 20 ? "badge-real" : "badge-high"}">${free} vagas livres</span>
          </div>
          <div class="card-item-body">📍 ${sh.address}</div>
        </div>
      `;
    })
    .join("");

  const issued = state.ops.alerts.filter((a) => a.status === "emitido" || a.status === "aprovado");
  document.getElementById("pop-alerts-list").innerHTML = issued.length
    ? issued
        .map((a) => {
          const txt = encodeURIComponent(`🚨 ALERTA DEFESA CIVIL PELOTAS: ${a.title} — ${a.message_pop}`);
          return `
            <div class="card-item">
              <div class="card-item-head">
                <div class="card-item-title">${a.title}</div>
                <span class="hotspot-status-pill st-${a.severity}">${a.severity}</span>
              </div>
              <div class="card-item-body">${a.message_pop}</div>
              <div class="card-actions">
                <a href="https://wa.me/?text=${txt}" target="_blank" class="btn-wa">💬 Compartilhar WhatsApp</a>
                <a href="sms:?body=${txt}" class="btn-sms">📩 Enviar SMS</a>
              </div>
            </div>
          `;
        })
        .join("")
    : `<div class="mini-note">Nenhum alerta emergencial ativo no momento. A Defesa Civil publica aqui assim que um alerta é validado.</div>`;

  document.getElementById("pop-support-batches").innerHTML = state.ops.batches
    .map(
      (b) => `
      <div class="card-item">
        <div class="card-item-head">
          <div class="card-item-title">${b.item_type} (${fmtInt(b.quantity)} ${b.unit})</div>
          <span class="hotspot-status-pill st-${b.status}">${b.status.replace("_", " ")}</span>
        </div>
        <div class="card-item-body">Destino: <b>${b.destination_name}</b></div>
      </div>
    `
    )
    .join("");
}

function renderPopulacaoSectorCard() {
  const sid = document.getElementById("pop-sector-select").value || state.selectedSectorId;
  const s = state.staticData.sgb_sectors.items.find((x) => x.id === sid);
  const c = getSectorContract(sid);
  if (!s || !c) return;
  const prio = c.impact.priority;
  const msg =
    prio === "critical" || prio === "high"
      ? "Atenção elevada neste cenário: separe documentos, medicamentos e acompanhe comunicados da Defesa Civil."
      : "Situação de monitoramento normal no momento. Mantenha os contatos dos abrigos salvos.";
  document.getElementById("pop-sector-card").innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
      <strong style="font-size:15px">${s.short_name}</strong>
      <span class="hotspot-status-pill st-${prio}">Nível: ${prio.toUpperCase()}</span>
    </div>
    <div style="font-size:13px;color:#e2e8f0">${msg}</div>
    <div style="font-size:12px;color:#93a7c4">
      • Histórico SGB da região: <b>${s.recurrence_label}</b><br/>
      • Classificação oficial de risco: <b>${s.risk_level}</b> (${s.system})
    </div>
  `;
}

/* =========================================================================
 * GRÁFICOS ESSENCIAIS & MODAL AUDITORIA
 * ========================================================================= */
function initAntesCharts() {
  state.charts.simTrajectory = new Chart(document.getElementById("chart-sim-trajectory"), {
    type: "line",
    data: buildTrajectoryData(),
    options: baseChartOptions({ yTitle: "Pessoas expostas (Monte Carlo)" }),
  });

  const seas = state.staticData.climate.seasonality;
  state.charts.seasonality = new Chart(document.getElementById("chart-seasonality"), {
    data: {
      labels: seas.map((m) => m.label),
      datasets: [
        { type: "bar", label: "Chuva média ERA5 (mm)", data: seas.map((m) => m.mean_rain_mm), backgroundColor: "rgba(56,189,248,0.45)", yAxisID: "y" },
        { type: "line", label: "Eventos Chuva/Cheia", data: seas.map((m) => m.events_water), borderColor: "#ef4444", borderWidth: 2, yAxisID: "y1" },
        { type: "line", label: "Eventos Seca", data: seas.map((m) => m.events_dry), borderColor: "#f59e0b", borderWidth: 2, yAxisID: "y1" },
      ],
    },
    options: {
      ...baseChartOptions({}),
      scales: {
        x: { ticks: { color: "#93a7c4" }, grid: { color: "rgba(30,47,74,0.4)" } },
        y: { position: "left", ticks: { color: "#7dd3fc" }, beginAtZero: true },
        y1: { position: "right", ticks: { color: "#fca5a5", stepSize: 1 }, grid: { drawOnChartArea: false }, beginAtZero: true },
      },
    },
  });

  const sg = state.staticData.hidrosens.series_3h["2541390"] || [];
  const ljMap = new Map((state.staticData.hidrosens.series_3h["2544062"] || []).map((p) => [p.ts, p.field1]));
  const rainMap = new Map(state.staticData.climate.may2024_daily.map((d) => [d.date, d.rain_mm]));
  const labels = sg.map((p) => p.ts);
  state.charts.may2024 = new Chart(document.getElementById("chart-may2024"), {
    data: {
      labels: labels.map((ts) => ts.slice(5, 16)),
      datasets: [
        { type: "line", label: "São Gonçalo bruto", data: sg.map((p) => p.field2), borderColor: "#38bdf8", borderWidth: 2, pointRadius: 0, yAxisID: "y" },
        { type: "line", label: "Laranjal bruto", data: labels.map((ts) => (ljMap.has(ts) ? ljMap.get(ts) : null)), borderColor: "#10b981", borderWidth: 2, pointRadius: 0, yAxisID: "y" },
        { type: "bar", label: "Chuva ERA5 (mm)", data: labels.map((ts) => (ts.endsWith("12:00") ? rainMap.get(ts.slice(0, 10)) ?? 0 : null)), backgroundColor: "rgba(245,158,11,0.7)", barThickness: 6, yAxisID: "y1" },
      ],
    },
    options: {
      ...baseChartOptions({}),
      scales: {
        x: { ticks: { color: "#93a7c4", maxTicksLimit: 9 } },
        y: { position: "left", ticks: { color: "#7dd3fc" } },
        y1: { position: "right", ticks: { color: "#fcd34d" }, grid: { drawOnChartArea: false }, beginAtZero: true },
      },
    },
  });
}

function buildTrajectoryData() {
  const traj = state.simResult?.uncertainty?.trajectory || [];
  return {
    labels: traj.map((t) => t.label),
    datasets: [
      { label: "p90 (severo)", data: traj.map((t) => t.exposed_p90), borderColor: "rgba(239,68,68,0.65)", borderDash: [4, 4], tension: 0.3, pointRadius: 2.5 },
      { label: "p50 (mediana)", data: traj.map((t) => t.exposed_p50), borderColor: "#a855f7", backgroundColor: "rgba(168,85,247,0.18)", fill: true, tension: 0.3, pointRadius: 4 },
      { label: "p10 (ameno)", data: traj.map((t) => t.exposed_p10), borderColor: "rgba(56,189,248,0.65)", borderDash: [4, 4], tension: 0.3, pointRadius: 2.5 },
    ],
  };
}

function updateTrajectoryChart() {
  if (!state.charts.simTrajectory) return;
  state.charts.simTrajectory.data = buildTrajectoryData();
  state.charts.simTrajectory.update("none");
}

async function fetchLiveForecast() {
  const badgeEl = document.getElementById("live-forecast-badge");
  const subEl = document.getElementById("climate-chart-subtitle");
  try {
    const resp = await fetch("https://api.open-meteo.com/v1/forecast?latitude=-31.77&longitude=-52.34&daily=precipitation_sum,wind_speed_10m_max&timezone=America%2FSao_Paulo&forecast_days=7");
    if (!resp.ok) throw new Error();
    const json = await resp.json();
    state.liveForecast = { dates: json.daily.time, rain: json.daily.precipitation_sum, wind: json.daily.wind_speed_10m_max };
    const tot = json.daily.precipitation_sum.reduce((a, b) => a + (b || 0), 0);
    badgeEl.textContent = "Ao Vivo";
    badgeEl.className = "badge badge-real";
    subEl.textContent = `Open-Meteo ao vivo • Acumulado 7 dias: ${fmtDec(tot, 1)} mm`;
  } catch (_e) {
    const rec = state.staticData.climate.may2024_daily.slice(18, 25);
    state.liveForecast = { dates: rec.map((d) => d.date), rain: rec.map((d) => d.rain_mm), wind: rec.map((d) => Number((d.wind_ms * 3.6).toFixed(1))) };
    badgeEl.textContent = "Offline ERA5";
    subEl.textContent = "Offline: exibindo janela real de 7 dias (maio/2024 ERA5)";
  }
  if (state.charts.liveForecast) state.charts.liveForecast.destroy();
  state.charts.liveForecast = new Chart(document.getElementById("chart-live-forecast"), {
    data: {
      labels: state.liveForecast.dates.map((d) => d.slice(5)),
      datasets: [
        { type: "bar", label: "Chuva (mm/dia)", data: state.liveForecast.rain, backgroundColor: "rgba(56,189,248,0.78)", borderRadius: 5, yAxisID: "y" },
        { type: "line", label: "Vento máx. (km/h)", data: state.liveForecast.wind, borderColor: "#f59e0b", borderWidth: 2, tension: 0.3, yAxisID: "y1" },
      ],
    },
    options: {
      ...baseChartOptions({}),
      scales: {
        x: { ticks: { color: "#93a7c4" } },
        y: { position: "left", ticks: { color: "#7dd3fc" }, beginAtZero: true },
        y1: { position: "right", ticks: { color: "#fcd34d" }, grid: { drawOnChartArea: false }, beginAtZero: true },
      },
    },
  });
}

function renderDepoisAtlasChart() {
  const displaced = state.staticData.events.filter((e) => e.human.desabrigados > 0 || e.human.desalojados > 0);
  state.charts.displaced = new Chart(document.getElementById("chart-displaced"), {
    type: "bar",
    data: {
      labels: displaced.map((e) => `${e.event_date.slice(0, 7)}`),
      datasets: [
        { label: "Desabrigados", data: displaced.map((e) => e.human.desabrigados), backgroundColor: "rgba(239,68,68,0.8)", borderRadius: 4 },
        { label: "Desalojados", data: displaced.map((e) => e.human.desalojados), backgroundColor: "rgba(245,158,11,0.8)", borderRadius: 4 },
      ],
    },
    options: baseChartOptions({ yTitle: "Pessoas (Atlas)" }),
  });
}

function renderEventsTable() {
  const filtered = [...state.staticData.events].reverse().filter((e) => {
    if (state.eventFilter === "all") return true;
    if (state.eventFilter === "dry") return e.type.includes("Seca") || e.type.includes("Estiagem");
    if (state.eventFilter === "wind") return e.type.includes("Vendaval");
    return !e.type.includes("Seca") && !e.type.includes("Estiagem") && !e.type.includes("Vendaval");
  });
  const tbody = document.getElementById("events-tbody");
  tbody.innerHTML = filtered
    .map(
      (e) => `
      <tr class="clickable" data-proto="${e.protocol}">
        <td class="mono">${e.event_date}</td><td><b>${e.type}</b></td>
        <td class="mono">${fmtInt(e.human.desabrigados)}</td><td class="mono">${fmtInt(e.human.desalojados)}</td>
        <td class="mono">${fmtInt(e.human.outros_afetados)}</td><td class="mono">${fmtInt(e.human.afetados_seca)}</td>
        <td class="mono">${e.env.rain_prev_3d_mm != null ? `${fmtDec(e.env.rain_prev_3d_mm, 0)}/${fmtDec(e.env.rain_prev_30d_mm, 0)}` : "—"}</td>
        <td class="mono">${e.census_sectors_count || "—"}</td>
      </tr>
    `
    )
    .join("");
  tbody.querySelectorAll("tr").forEach((tr) => {
    tr.addEventListener("click", () => {
      const ev = state.staticData.events.find((x) => x.protocol === tr.dataset.proto);
      if (ev) {
        document.getElementById("event-detail-box").innerHTML = `<b>${ev.type} (${ev.event_date}) — ${ev.protocol}</b><br/>${ev.descriptions.human || "Sem relato textual."}`;
      }
    });
  });
}

function bindAuditModal() {
  const modal = document.getElementById("audit-modal");
  document.getElementById("btn-open-audit").addEventListener("click", () => {
    modal.classList.remove("hidden");
    renderAuditModalContent();
  });
  document.getElementById("btn-close-audit").addEventListener("click", () => modal.classList.add("hidden"));
  modal.addEventListener("click", (e) => { if (e.target === modal) modal.classList.add("hidden"); });
}

function renderAuditModalContent() {
  const eb = state.simResult?.uncertainty?.empirical_basis;
  const q = state.simResult?.quality;
  document.getElementById("quality-audit-box").innerHTML = `
    <div class="card-item">
      <div class="card-item-title">Base Empírica Monte Carlo — ERA5 (1990–2025)</div>
      <div class="card-item-body">
        ${eb?.available ? `<b>${fmtInt(eb.source_days)} dias</b> • <b>${fmtInt(eb.wet_days_n)} dias chuvosos ≥10 mm</b> • CV chuva: <b>${eb.empirical_rain_cv_wet}</b> • Corr(chuva, vento): <b>+${eb.empirical_corr_rain_wind_wet}</b> • Persistência 24h/48h/72h: <b>${eb.persistence_rel_std["24h"]}/${eb.persistence_rel_std["48h"]}/${eb.persistence_rel_std["72h"]}</b>` : "Fallback paramétrico"}
      </div>
    </div>
    <div class="card-item">
      <div class="card-item-title">Qualidade &amp; Limites Científicos (${q?.validation_status})</div>
      <div class="card-item-body">Flags: ${(q?.flags || []).map((f) => `<code>${f}</code>`).join(" • ")}</div>
    </div>
  `;

  const c = getSectorContract(state.selectedSectorId);
  if (c) {
    const clean = { ...c };
    delete clean.monte_carlo;
    delete clean.vulnerability_detail;
    document.getElementById("canonical-contract-json").textContent = JSON.stringify(clean, null, 2);
  }

  if (!state.auditChartsReady) {
    const metrics = state.staticData.diagnostics.metrics_pelotas;
    const getMae = (t, m) => metrics.find((x) => x.target === t && x.model === m)?.mae || 0;
    new Chart(document.getElementById("chart-model-mae"), {
      type: "bar",
      data: {
        labels: ["Desabrigados", "Desalojados"],
        datasets: [
          { label: "Taxa média", data: [getMae("DH_DESABRIGADOS", "taxa_media_por_tipo"), getMae("DH_DESALOJADOS", "taxa_media_por_tipo")], backgroundColor: "rgba(148,163,184,0.75)" },
          { label: "RF Contexto", data: [getMae("DH_DESABRIGADOS", "rf_contexto"), getMae("DH_DESALOJADOS", "rf_contexto")], backgroundColor: "rgba(56,189,248,0.8)" },
          { label: "RF + Ambiente", data: [getMae("DH_DESABRIGADOS", "rf_contexto_ambiente"), getMae("DH_DESALOJADOS", "rf_contexto_ambiente")], backgroundColor: "rgba(168,85,247,0.85)" },
        ],
      },
      options: baseChartOptions({ yTitle: "MAE (pessoas)" }),
    });

    const preds = state.staticData.diagnostics.predictions_pelotas.filter((p) => p.protocol === "RS-F-4314407-13214-20240514");
    const getE = (t, m) => preds.find((p) => p.target === t && p.model === m)?.estimated || 0;
    const getD = (t) => preds.find((p) => p.target === t)?.declared || 0;
    new Chart(document.getElementById("chart-may24-models"), {
      type: "bar",
      data: {
        labels: ["Desabrigados", "Desalojados"],
        datasets: [
          { label: "Declarado Atlas", data: [getD("DH_DESABRIGADOS"), getD("DH_DESALOJADOS")], backgroundColor: "rgba(16,185,129,0.85)" },
          { label: "RF Contexto", data: [getE("DH_DESABRIGADOS", "rf_contexto"), getE("DH_DESALOJADOS", "rf_contexto")], backgroundColor: "rgba(56,189,248,0.8)" },
          { label: "RF + Ambiente", data: [getE("DH_DESABRIGADOS", "rf_contexto_ambiente"), getE("DH_DESALOJADOS", "rf_contexto_ambiente")], backgroundColor: "rgba(168,85,247,0.85)" },
        ],
      },
      options: baseChartOptions({ yTitle: "Pessoas" }),
    });
    state.auditChartsReady = true;
  }
}

function baseChartOptions({ yTitle } = {}) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: "index", intersect: false },
    plugins: {
      legend: { labels: { color: "#cbd5e1", font: { size: 11 }, boxWidth: 11 } },
      tooltip: { backgroundColor: "#0d1626", titleColor: "#f8fafc", bodyColor: "#cbd5e1", borderColor: "#2d456b", borderWidth: 1 },
    },
    scales: {
      x: { ticks: { color: "#93a7c4", font: { size: 10.5 } }, grid: { color: "rgba(30,47,74,0.4)" } },
      y: { beginAtZero: true, title: yTitle ? { display: true, text: yTitle, color: "#93a7c4" } : { display: false }, ticks: { color: "#93a7c4", font: { size: 10.5 } }, grid: { color: "rgba(30,47,74,0.45)" } },
    },
  };
}

document.addEventListener("DOMContentLoaded", init);
