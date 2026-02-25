const DATA_PATHS = ["../data/valorant_insights.json", "./../data/valorant_insights.json", "/data/valorant_insights.json"];
const chartInstances = [];

function fmt(value, decimals = 3) {
  if (value === null || value === undefined || Number.isNaN(value)) return "-";
  return Number(value).toFixed(decimals);
}

function kpiCard(label, value) {
  const el = document.createElement("article");
  el.className = "kpi";
  el.innerHTML = `<div class="label">${label}</div><div class="value">${value}</div>`;
  return el;
}

function resetTbody(selector) {
  const tbody = document.querySelector(selector);
  if (!tbody) return null;
  tbody.textContent = "";
  return tbody;
}

function renderKpis(metrics) {
  const edpi = metrics.edpiSummary || {};
  const container = document.getElementById("kpis");
  if (!container) return;
  container.textContent = "";
  container.appendChild(kpiCard("Jugadores analizados", metrics.totalPlayers ?? "-"));
  container.appendChild(kpiCard("eDPI medio", fmt(edpi.mean, 1)));
  container.appendChild(kpiCard("eDPI mediano", fmt(edpi.median, 1)));
  container.appendChild(kpiCard("Rango core P25-P75", `${fmt(edpi.p25, 1)} - ${fmt(edpi.p75, 1)}`));
  container.appendChild(kpiCard("Rango amplio P10-P90", `${fmt(edpi.p10, 1)} - ${fmt(edpi.p90, 1)}`));
  container.appendChild(kpiCard("Desv. estándar", fmt(edpi.stdDev, 1)));
  container.appendChild(kpiCard("Variación (CV%)", `${fmt(edpi.cvPercent, 1)}%`));
}

function renderRecommendation(metrics) {
  const box = document.getElementById("recommendation");
  if (!box) return;

  const recommendation = metrics.recommendation || {};
  const range = recommendation.safeRange || {};
  const proRange = recommendation.proRange || {};
  const micro = recommendation.microAdjustments || {};
  const starts = (recommendation.startPoints || [])
    .map((start) => {
      const options = (start.sensOptions || []).map((opt) => `${opt.dpi} DPI: ${fmt(opt.sens, 3)} sens`).join(" · ");
      return `<div class="chip"><strong>${start.profile || "Perfil"}</strong><span>Target: <b>${fmt(start.edpi, 1)} eDPI</b></span><span>${options || "-"}</span></div>`;
    })
    .join("");

  box.innerHTML = `
    <h2>Tu punto de partida recomendado</h2>
    <p>Enfócate en eDPI. Zona estable: <b>${fmt(range.min, 1)} - ${fmt(range.max, 1)} eDPI</b>. Zona amplia de pros: <b>${fmt(proRange.min, 1)} - ${fmt(proRange.max, 1)} eDPI</b>. Punto medio recomendado: <b>${fmt(recommendation.center, 1)} eDPI</b>.</p>
    <p class="small-note">Micro-ajuste sugerido: ${micro.slowDownPercent ?? "-"}% / +${micro.speedUpPercent ?? "-"}% de eDPI. ${micro.note || ""}</p>
    <div class="recommendation-grid">${starts}</div>
  `;
}

function createChart(ctx, config) {
  const chart = new Chart(ctx, config);
  chartInstances.push(chart);
}

function renderTopEdpiChart(metrics) {
  const canvas = document.getElementById("topEdpiChart");
  if (!canvas) return;
  const rows = metrics.topEdpi || [];

  createChart(canvas, {
    type: "bar",
    data: {
      labels: rows.map((entry) => entry.edpi),
      datasets: [
        {
          label: "Frecuencia de eDPI",
          data: rows.map((entry) => entry.count),
          backgroundColor: "rgba(34, 211, 238, 0.7)",
          borderColor: "rgba(34, 211, 238, 1)",
          borderWidth: 1,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: "#cbd5e1" }, title: { display: true, text: "eDPI (redondeado a 5)", color: "#cbd5e1" } },
        y: { ticks: { color: "#cbd5e1" }, beginAtZero: true },
      },
    },
  });
}

function renderEdpiDistChart(metrics) {
  const canvas = document.getElementById("edpiDistChart");
  if (!canvas) return;
  const entries = Object.entries(metrics.edpiDistribution || {});

  createChart(canvas, {
    type: "doughnut",
    data: {
      labels: entries.map((entry) => entry[0]),
      datasets: [
        {
          data: entries.map((entry) => entry[1]),
          backgroundColor: ["#22d3ee", "#60a5fa", "#818cf8", "#a78bfa", "#f472b6", "#f59e0b"],
        },
      ],
    },
    options: {
      plugins: { legend: { labels: { color: "#cbd5e1" } } },
    },
  });
}

function renderSegment(id, data, note) {
  const root = document.getElementById(id);
  if (!root) return;
  const players = (data?.samplePlayers || []).slice(0, 10);
  const range = data?.edpiP25 !== undefined && data?.edpiP75 !== undefined ? `${fmt(data.edpiP25, 1)} - ${fmt(data.edpiP75, 1)}` : "-";

  root.innerHTML = `
    <p><b>Jugadores:</b> ${data?.count ?? "-"}</p>
    <p><b>eDPI promedio:</b> ${fmt(data?.avgEdpi, 1)}</p>
    <p><b>Rango eDPI P25-P75:</b> ${range}</p>
    <p><b>Ejemplos:</b></p>
    <ul class="segment-list">${players.map((player) => `<li>${player}</li>`).join("")}</ul>
    <p class="small-note">${note || ""}</p>
  `;
}

function renderBands(metrics) {
  const tbody = resetTbody("#bandsTable tbody");
  if (!tbody) return;
  (metrics.edpiBandSummary || []).forEach((band) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${band.band}</td>
      <td>${band.players}</td>
      <td>${fmt(band.avgResultsScore, 1)}</td>
    `;
    tbody.appendChild(tr);
  });
}

function renderPros(metrics) {
  const tbody = resetTbody("#prosTable tbody");
  if (!tbody) return;
  (metrics.topProsByIndex || []).slice(0, 15).forEach((player) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${player.player}</td>
      <td>${player.team || "-"}</td>
      <td>${fmt(player.edpi, 1)}</td>
      <td>${player.resultsScore ?? "-"}</td>
      <td><b>${fmt(player.proIndex, 1)}</b></td>
    `;
    tbody.appendChild(tr);
  });
}

function renderDpi(metrics) {
  const tbody = resetTbody("#dpiTable tbody");
  if (!tbody) return;
  const rows = metrics.dpiSummary?.prosByDpi || [];
  rows.slice(0, 10).forEach((row) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${row.dpi}</td>
      <td>${row.players}</td>
      <td>${fmt(row.avgEdpi, 1)}</td>
      <td>${fmt(row.avgResultsScore, 1)}</td>
      <td>${(row.samplePlayers || []).slice(0, 4).join(", ") || "-"}</td>
    `;
    tbody.appendChild(tr);
  });
}

function renderTeams(metrics) {
  const tbody = resetTbody("#teamsTable tbody");
  if (!tbody) return;
  (metrics.topTeamsByPlayerCount || []).forEach((team) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${team.team}</td>
      <td>${team.players}</td>
      <td>${fmt(team.avgEdpi, 1)}</td>
      <td>${team.resultsScore ?? "-"}</td>
    `;
    tbody.appendChild(tr);
  });
}

function renderPlayerLookup(players) {
  const root = document.getElementById("playerLookup");
  if (!root) return;

  root.innerHTML = `
    <div class="chip lookup">
      <strong>Busca jugador</strong>
      <input id="playerInput" class="lookup-input" type="text" value="Wo0t" />
      <button id="playerBtn" class="lookup-button" type="button">Consultar eDPI</button>
      <div id="playerResult" class="small-note lookup-result"></div>
    </div>
  `;

  const input = document.getElementById("playerInput");
  const button = document.getElementById("playerBtn");
  const result = document.getElementById("playerResult");
  if (!input || !button || !result) return;

  const renderResult = () => {
    const query = (input.value || "").trim().toLowerCase();
    const found =
      players.find((player) => (player.player || "").toLowerCase() === query) ||
      players.find((player) => (player.player || "").toLowerCase().includes(query));

    if (!found) {
      result.textContent = "No encontré ese jugador en la muestra.";
      return;
    }

    result.innerHTML = `<b>${found.player}</b> · Team: ${found.team || "-"} · DPI: ${fmt(found.dpi, 0)} · Sens: ${fmt(found.sens, 3)} · eDPI: <b>${fmt(found.edpi, 1)}</b>`;
  };

  button.addEventListener("click", renderResult);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") renderResult();
  });
  renderResult();
}

async function loadData() {
  for (const path of DATA_PATHS) {
    try {
      const response = await fetch(path);
      if (!response.ok) continue;
      return await response.json();
    } catch {
      continue;
    }
  }
  throw new Error("No se encontró el archivo de datos. Ejecuta scraper.py y verifica data/valorant_insights.json");
}

async function main() {
  chartInstances.splice(0, chartInstances.length).forEach((chart) => chart.destroy());

  const data = await loadData();
  const metrics = data.metrics || {};

  renderKpis(metrics);
  renderRecommendation(metrics);
  renderTopEdpiChart(metrics);
  renderEdpiDistChart(metrics);
  renderBands(metrics);
  renderSegment("results", metrics.topResultsSegment || {}, metrics.topResultsSegment?.note || "");
  renderDpi(metrics);
  renderPros(metrics);
  renderTeams(metrics);
  renderPlayerLookup(data.players || []);
}

main().catch((error) => {
  console.error(error);
  document.body.innerHTML = `<main class="container"><h1>Error cargando datos</h1><p>${error.message}</p></main>`;
});
