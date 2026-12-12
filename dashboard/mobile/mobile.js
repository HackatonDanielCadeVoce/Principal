/* NEXO Mobile PWA — População & Funcionário/Equipe × Antes · Durante · Depois (Offline-First) */

const STORAGE_CACHE_KEY = "nexo_mobile_bootstrap_cache_v1";
const STORAGE_QUEUE_KEY = "nexo_mobile_offline_queue_v1";

const mState = {
  profile: "populacao",
  phase: "antes",
  simulatedOffline: false,
  bootstrap: null,
  queue: [],
  customLat: null,
  customLon: null,
  photoDataUrl: null,
};

const isEffectivelyOffline = () => mState.simulatedOffline || !navigator.onLine;

function showToast(msg) {
  const el = document.getElementById("m-toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.add("hidden"), 3000);
}

function loadQueue() {
  try { mState.queue = JSON.parse(localStorage.getItem(STORAGE_QUEUE_KEY) || "[]"); }
  catch (_e) { mState.queue = []; }
}

function saveQueue() {
  localStorage.setItem(STORAGE_QUEUE_KEY, JSON.stringify(mState.queue));
  renderQueueUI();
}

function enqueueOffline(kind, payload) {
  const item = {
    client_local_id: `mob_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
    kind,
    payload,
    created_at: new Date().toISOString(),
  };
  mState.queue.push(item);
  saveQueue();
  return item;
}

async function initMobile() {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/mobile/sw.js", { scope: "/mobile/" }).catch(() => {});
  }
  loadQueue();
  bindMobileControls();
  updateConnectivityUI();
  await loadBootstrapData();
  renderQueueUI();
  syncMobileView();

  window.addEventListener("online", () => {
    updateConnectivityUI();
    if (!mState.simulatedOffline && mState.queue.length > 0) syncOfflineQueue();
  });
  window.addEventListener("offline", updateConnectivityUI);
}

async function loadBootstrapData() {
  if (!isEffectivelyOffline()) {
    try {
      const resp = await fetch("/api/bootstrap");
      if (resp.ok) {
        mState.bootstrap = await resp.json();
        localStorage.setItem(STORAGE_CACHE_KEY, JSON.stringify(mState.bootstrap));
      }
    } catch (_e) {}
  }
  if (!mState.bootstrap) {
    try { mState.bootstrap = JSON.parse(localStorage.getItem(STORAGE_CACHE_KEY) || "null"); }
    catch (_e) { mState.bootstrap = null; }
  }
  if (mState.bootstrap) {
    populateMobileSectors();
    renderAllMobileSections();
  }
}

function populateMobileSectors() {
  const html = mState.bootstrap.static.sgb_sectors.items
    .map((s) => `<option value="${s.id}">${s.short_name}</option>`)
    .join("");
  ["mpop-sector-check", "rep-sector", "mpop-dmg-sector", "mdmg-sector"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.innerHTML = html;
  });
}

function getSectorLoc(selectId) {
  const sid = document.getElementById(selectId).value;
  const s = mState.bootstrap?.static?.sgb_sectors?.items?.find((x) => x.id === sid);
  return s ? { sector_id: sid, lat: s.centroid[0], lon: s.centroid[1] } : { sector_id: null, lat: -31.765, lon: -52.33 };
}

function syncMobileView() {
  document.querySelectorAll(".m-view").forEach((v) => {
    v.classList.toggle("active", v.id === `mview-${mState.profile}-${mState.phase}`);
  });
}

function updateConnectivityUI() {
  const off = isEffectivelyOffline();
  document.getElementById("offline-bar").classList.toggle("is-offline", off);
  document.getElementById("net-label").textContent = mState.simulatedOffline ? "Offline (Simulado)" : off ? "Sem Rede" : "Online";
  document.getElementById("btn-toggle-offline").textContent = mState.simulatedOffline ? "Voltar Online" : "Simular Offline";
  document.getElementById("queue-badge").textContent = `${mState.queue.length} pendente(s)`;
}

function bindMobileControls() {
  document.querySelectorAll(".profile-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      mState.profile = btn.dataset.profile;
      document.querySelectorAll(".profile-btn").forEach((b) => b.classList.toggle("active", b === btn));
      syncMobileView();
    });
  });

  document.querySelectorAll(".m-phase-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      mState.phase = btn.dataset.mphase;
      document.querySelectorAll(".m-phase-btn").forEach((b) => b.classList.toggle("active", b === btn));
      syncMobileView();
    });
  });

  document.getElementById("mpop-sector-check").addEventListener("change", renderPopSectorCheck);

  document.getElementById("btn-toggle-offline").addEventListener("click", async () => {
    mState.simulatedOffline = !mState.simulatedOffline;
    updateConnectivityUI();
    if (!mState.simulatedOffline && mState.queue.length > 0) await syncOfflineQueue();
    else if (mState.simulatedOffline) showToast("Modo Offline ativado! Ações serão salvas localmente.");
  });

  document.getElementById("btn-sync-now").addEventListener("click", syncOfflineQueue);

  document.getElementById("btn-get-gps").addEventListener("click", () => {
    if (!navigator.geolocation) return showToast("GPS indisponível; usando setor selecionado.");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        mState.customLat = Number(pos.coords.latitude.toFixed(5));
        mState.customLon = Number(pos.coords.longitude.toFixed(5));
        document.getElementById("rep-geo-hint").textContent = `GPS: ${mState.customLat}, ${mState.customLon}`;
        showToast("GPS capturado!");
      },
      () => showToast("GPS não autorizado; usando setor selecionado.")
    );
  });

  document.getElementById("rep-photo").addEventListener("change", (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const reader = new FileReader();
    reader.onload = () => { mState.photoDataUrl = String(reader.result).slice(0, 120000); showToast("Foto anexada!"); };
    reader.readAsDataURL(f);
  });

  // Relato (População · Durante)
  document.getElementById("m-report-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const loc = getSectorLoc("rep-sector");
    const payload = {
      source_profile: "populacao",
      reporter_name: document.getElementById("rep-name").value.trim() || "Morador(a) Pelotas",
      category: document.getElementById("rep-category").value,
      sector_id: loc.sector_id,
      lat: mState.customLat ?? loc.lat,
      lon: mState.customLon ?? loc.lon,
      severity: document.getElementById("rep-severity").value,
      description: document.getElementById("rep-desc").value.trim(),
      photo_data_url: mState.photoDataUrl,
    };
    await sendOrQueue("report", "/api/reports", "POST", payload, "Relato enviado à Defesa Civil!");
    e.target.reset();
    mState.customLat = mState.customLon = mState.photoDataUrl = null;
  });

  // Dano residencial (População · Depois)
  document.getElementById("mpop-damage-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const loc = getSectorLoc("mpop-dmg-sector");
    const payload = {
      sector_id: loc.sector_id,
      lat: loc.lat,
      lon: loc.lon,
      category: "habitacao",
      severity: "severo",
      affected_units: 1,
      estimated_loss_brl: 0,
      description: document.getElementById("mpop-dmg-desc").value.trim(),
      reporter: "Cidadão (Mobile PWA)",
    };
    await sendOrQueue("damage", "/api/damages", "POST", payload, "Solicitação de vistoria enviada!");
    e.target.reset();
  });

  // Vistoria de danos (Funcionário/Equipe · Depois)
  document.getElementById("m-damage-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const loc = getSectorLoc("mdmg-sector");
    const payload = {
      sector_id: loc.sector_id,
      lat: loc.lat,
      lon: loc.lon,
      category: document.getElementById("mdmg-category").value,
      severity: "severo",
      affected_units: parseInt(document.getElementById("mdmg-units").value, 10) || 1,
      estimated_loss_brl: 0,
      description: document.getElementById("mdmg-desc").value.trim(),
      reporter: "Funcionário / Equipe (Mobile)",
    };
    await sendOrQueue("damage", "/api/damages", "POST", payload, "Vistoria enviada para a Gestão!");
    e.target.reset();
  });
}

async function sendOrQueue(kind, url, method, payload, okMsg) {
  if (isEffectivelyOffline()) {
    enqueueOffline(kind, payload);
    showToast("📡 Salvo na fila offline! Sincroniza ao voltar a rede.");
    return;
  }
  try {
    const resp = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    if (!resp.ok) throw new Error();
    showToast(`✓ ${okMsg}`);
    await loadBootstrapData();
  } catch (_e) {
    enqueueOffline(kind, payload);
    showToast("Sem rede: salvo na fila offline.");
  }
}

async function syncOfflineQueue() {
  if (isEffectivelyOffline()) return showToast("Desative o modo offline para sincronizar.");
  if (mState.queue.length === 0) {
    await loadBootstrapData();
    return showToast("Tudo sincronizado!");
  }
  try {
    const resp = await fetch("/api/sync/offline", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ items: mState.queue }),
    });
    const res = await resp.json();
    const done = new Set(res.synced.map((x) => x.client_local_id));
    mState.queue = mState.queue.filter((it) => !done.has(it.client_local_id));
    saveQueue();
    await loadBootstrapData();
    showToast(`✓ ${res.synced_count} item(ns) sincronizado(s)!`);
  } catch (err) {
    showToast(`Erro no sync: ${err.message}`);
  }
}

function renderPopSectorCheck() {
  const sid = document.getElementById("mpop-sector-check").value;
  const s = mState.bootstrap.static.sgb_sectors.items.find((x) => x.id === sid);
  const c = mState.bootstrap.simulation.sectors.find((x) => x.territory_id === sid);
  if (!s || !c) return;
  document.getElementById("mpop-sector-info").innerHTML = `
    <div class="m-item-title">${s.short_name} — Nível: ${c.impact.priority.toUpperCase()}</div>
    <div class="m-item-body">Risco SGB: <b>${s.risk_level}</b> • Histórico: ${s.recurrence_label}</div>
  `;
}

function renderAllMobileSections() {
  const ops = mState.bootstrap.operational;
  const sim = mState.bootstrap.simulation;
  renderPopSectorCheck();

  // Abrigos (População Antes)
  document.getElementById("m-shelters-list").innerHTML = ops.shelters
    .map((sh) => `<div class="m-item"><div class="m-item-title">${sh.name}</div><div class="m-item-body">📍 ${sh.address} • ${Math.max(0, sh.capacity - sh.current_occupancy)} vagas livres</div></div>`)
    .join("");

  // Alertas (População Durante)
  const alerts = ops.alerts.filter((a) => a.status === "emitido" || a.status === "aprovado");
  document.getElementById("m-alerts-list").innerHTML = alerts.length
    ? alerts
        .map((a) => {
          const t = encodeURIComponent(`🚨 ALERTA NEXO PELOTAS: ${a.title} — ${a.message_pop}`);
          return `<div class="m-item"><div class="m-item-title">${a.title}</div><div class="m-item-body">${a.message_pop}</div><div class="m-item-actions"><a class="m-wa-link" target="_blank" href="https://wa.me/?text=${t}">WhatsApp</a><a class="m-sms-link" href="sms:?body=${t}">SMS</a></div></div>`;
        })
        .join("")
    : `<div class="m-item"><div class="m-item-body">Nenhum alerta oficial ativo no momento.</div></div>`;

  // Apoio pós-crise (População Depois)
  document.getElementById("mpop-batches-list").innerHTML = ops.batches
    .map((b) => `<div class="m-item"><div class="m-item-title">${b.item_type} (${b.quantity} ${b.unit})</div><div class="m-item-body">Destino: <b>${b.destination_name}</b> • Status: ${b.status.replace("_", " ")}</div></div>`)
    .join("");

  // Rotas & Áreas Prioritárias (Equipe Antes)
  const blocked = sim.mobility_graph.blocked_edges || [];
  document.getElementById("meq-routes-list").innerHTML = `
    <div class="m-item"><div class="m-item-title">🚧 Vias Bloqueadas (${blocked.length})</div><div class="m-item-body">${blocked.map((e) => e.name).join(" • ") || "Nenhuma via bloqueada"}</div></div>
    ${sim.sectors.slice(0, 4).map((c) => `<div class="m-item"><div class="m-item-title">${c.short_name}</div><div class="m-item-body">Prioridade: <b>${c.impact.priority}</b> • Exposição: ~${c.exposure.population} pess.</div></div>`).join("")}
  `;

  // Missões (Equipe Durante)
  const misEl = document.getElementById("m-missions-list");
  misEl.innerHTML = ops.missions
    .map(
      (m) => `
      <div class="m-item">
        <div class="m-item-title">${m.title}</div>
        <div class="m-item-body">Status: <b>${m.status.replace("_", " ")}</b></div>
        <div class="m-item-actions">
          ${m.status === "pendente" ? `<button class="m-btn-xs btn-m-mis" data-id="${m.id}" data-st="em_andamento">▶ Iniciar</button>` : ""}
          ${m.status !== "concluida" ? `<button class="m-wa-link btn-m-mis" style="cursor:pointer" data-id="${m.id}" data-st="concluida">✓ Concluir</button>` : `<span class="m-tag m-tag-green">Concluída</span>`}
        </div>
      </div>
    `
    )
    .join("");
  misEl.querySelectorAll(".btn-m-mis").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const mid = parseInt(btn.dataset.id, 10);
      await sendOrQueue("mission_update", `/api/missions/${mid}`, "PATCH", { mission_id: mid, status: btn.dataset.st, assigned_to: "Funcionário Mobile" }, "Missão atualizada!");
    });
  });

  // Lotes / Entregas de telhas e mantimentos (Equipe Durante)
  const batEl = document.getElementById("m-batches-list");
  batEl.innerHTML = ops.batches
    .map(
      (b) => `
      <div class="m-item">
        <div class="m-item-title mono">${b.tracking_code} • ${b.item_type} (${b.quantity} ${b.unit})</div>
        <div class="m-item-body">Destino: <b>${b.destination_name}</b> • Status: <b>${b.status.replace("_", " ")}</b></div>
        <div class="m-item-actions">
          ${b.status === "planejado" || b.status === "despachado" ? `<button class="m-btn-xs btn-m-bat" data-id="${b.id}" data-st="em_transito">🚚 Retirar / Em Trânsito</button>` : ""}
          ${b.status !== "entregue" ? `<button class="m-wa-link btn-m-bat" style="cursor:pointer" data-id="${b.id}" data-st="entregue">✓ Confirmar Entrega</button>` : `<span class="m-tag m-tag-green">Entregue</span>`}
        </div>
      </div>
    `
    )
    .join("");
  batEl.querySelectorAll(".btn-m-bat").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const bid = parseInt(btn.dataset.id, 10);
      const st = btn.dataset.st;
      await sendOrQueue(
        "batch_advance",
        `/api/logistics/batches/${bid}`,
        "PATCH",
        { batch_id: bid, status: st, actor: "Funcionário / Entregador Mobile", note: st === "entregue" ? "Entrega confirmada no destino" : "Retirado no hub" },
        "Rastreabilidade atualizada!"
      );
    });
  });
}

function renderQueueUI() {
  updateConnectivityUI();
  document.getElementById("queue-count-tag").textContent = `${mState.queue.length} item(ns)`;
  document.getElementById("m-queue-list").innerHTML = mState.queue.length
    ? mState.queue.map((it) => `<div class="m-item"><div class="m-item-title">${it.kind.toUpperCase()}</div><div class="m-item-body">${it.payload.description || it.payload.note || it.payload.status}</div></div>`).join("")
    : `<div class="m-item"><div class="m-item-body">Fila offline vazia.</div></div>`;
}

document.addEventListener("DOMContentLoaded", initMobile);
