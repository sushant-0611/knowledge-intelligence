const state = {
  meta: null,
  view: { type: "dashboard" },
  records: {},
  counts: {},
  chat: [],
};

const $ = (sel) => document.querySelector(sel);

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  let data = null;
  try {
    data = await res.json();
  } catch (err) {
    data = null;
  }
  if (!res.ok) {
    const detail = data && data.detail ? data.detail : `Request failed (${res.status})`;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

function toast(message, isError = false) {
  const el = $("#toast");
  el.textContent = message;
  el.className = "toast" + (isError ? " error" : "");
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => el.classList.add("hidden"), 3200);
}

function entityByName(name) {
  return state.meta.entities.find((e) => e.name === name);
}

function fmt(field, value) {
  if (value === null || value === undefined || value === "") return "—";
  if (field && field.type === "bool") return value ? "Yes" : "No";
  if (field && field.type === "money") return "₹ " + Number(value).toLocaleString("en-IN");
  if (typeof value === "number") return value.toLocaleString("en-IN");
  return String(value);
}

function heroSummary() {
  return state.meta.topic.summary;
}

function applyTheme() {
  const color = state.meta.topic.theme || "#2563eb";
  document.documentElement.style.setProperty("--accent", color);
  document.documentElement.style.setProperty(
    "--accent-soft",
    color + "22"
  );
}

function renderShell() {
  const t = state.meta.topic;
  $("#brandTitle").textContent = t.title;
  $("#brandSub").textContent = "AI platform";
  $("#storeMode").textContent = "store: " + state.meta.store_mode;
  $("#aiMode").textContent = state.meta.ai_enabled ? "ai: connected" : "ai: offline mode";
  document.title = t.title;
  applyTheme();
}

async function loadCounts() {
  const data = await api("/api/dashboard");
  return data;
}

function renderNav(counts) {
  const nav = $("#nav");
  const dashActive = state.view.type === "dashboard" ? " active" : "";
  let html = `<button data-nav="dashboard" class="${dashActive}">Dashboard</button>`;
  for (const entity of state.meta.entities) {
    const count =
      (counts && counts[entity.name]) ??
      state.counts[entity.name] ??
      (state.records[entity.name] || []).length;
    const active = state.view.type === "entity" && state.view.name === entity.name ? " active" : "";
    html += `<button data-nav="entity" data-name="${esc(entity.name)}" class="${active}">
      <span>${esc(entity.label)}</span><span class="count">${Number(count || 0)}</span>
    </button>`;
  }
  const aiActive = state.view.type === "ai" ? " active" : "";
  html += `<button data-nav="ai" class="${aiActive}">AI Assistant</button>`;
  if (state.meta.ml) {
    const mlActive = state.view.type === "ml" ? " active" : "";
    html += `<button data-nav="ml" class="${mlActive}">ML Model</button>`;
  }
  nav.innerHTML = html;

  nav.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.nav === "dashboard") setView({ type: "dashboard" });
      else if (btn.dataset.nav === "ai") setView({ type: "ai" });
      else if (btn.dataset.nav === "ml") setView({ type: "ml" });
      else setView({ type: "entity", name: btn.dataset.name });
    });
  });
}

async function setView(view) {
  state.view = view;
  renderNav();
  if (view.type === "dashboard") return renderDashboard();
  if (view.type === "entity") return renderEntity(view.name);
  if (view.type === "ai") return renderAI();
  if (view.type === "ml") return renderML();
}

async function renderDashboard() {
  $("#viewTitle").textContent = "Dashboard";
  $("#viewSub").textContent = heroSummary();
  $("#content").innerHTML = `<div class="empty">Loading dashboard…</div>`;
  try {
    const data = await loadCounts();
    const cards = data.cards
      .map(
        (c) => `<div class="card"><div class="label">${esc(c.label)}</div>
          <div class="value">${esc(typeof c.value === "number" ? c.value.toLocaleString("en-IN") : c.value)}</div></div>`
      )
      .join("");

    const charts = data.charts
      .map((chart) => {
        if (!chart.items.length) {
          return `<div class="panel"><h3>${esc(chart.title)}</h3><div class="empty">No data yet</div></div>`;
        }
        const max = Math.max(...chart.items.map((i) => i.value), 1);
        const rows = chart.items
          .map(
            (item) => `<div class="bar-row">
              <div class="blabel" title="${esc(item.label)}">${esc(item.label)}</div>
              <div class="bar-track"><div class="bar-fill" style="width:${Math.round((item.value / max) * 100)}%"></div></div>
              <div class="bvalue">${item.value}</div>
            </div>`
          )
          .join("");
        return `<div class="panel"><h3>${esc(chart.title)}</h3><div class="bars">${rows}</div></div>`;
      })
      .join("");

    const tiles = data.entities
      .map(
        (e) => `<div class="bar-row">
          <div class="blabel">${esc(e.label)}</div>
          <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, e.count * 10)}%"></div></div>
          <div class="bvalue">${e.count}</div>
        </div>`
      )
      .join("");

    $("#content").innerHTML = `
      <div class="cards">${cards}</div>
      <div class="charts">${charts}</div>
      <div class="panel"><h3>Records per module</h3><div class="bars">${tiles}</div></div>`;
    state.counts = data.entities.reduce((acc, e) => ((acc[e.name] = e.count), acc), {});
    renderNav(state.counts);
  } catch (err) {
    $("#content").innerHTML = `<div class="empty">${esc(err.message)}</div>`;
  }
}

async function renderEntity(name) {
  const entity = entityByName(name);
  if (!entity) return renderDashboard();
  $("#viewTitle").textContent = entity.label;
  $("#viewSub").textContent = "Create, search, edit and delete records. Data is stored in MongoDB.";
  $("#content").innerHTML = `<div class="empty">Loading records…</div>`;
  try {
    const data = await api(`/api/${encodeURIComponent(name)}`);
    state.records[name] = data.items;
    state.counts[name] = data.items.length;
    renderNav(state.counts);
    const columns = entity.fields.slice(0, 6);
    const allCols = entity.fields;

    const rows = data.items
      .map((rec) => {
        const cells = columns
          .map((f) => {
            const field = allCols.find((x) => x.name === f.name);
            const val = fmt(field, rec[f.name]);
            return `<td class="cell" title="${esc(val)}">${esc(val)}</td>`;
          })
          .join("");
        return `<tr>
          ${cells}
          <td><div class="rowactions">
            <button class="btn ghost small" data-edit="${esc(rec._id)}" type="button">Edit</button>
            <button class="btn danger small" data-del="${esc(rec._id)}" type="button">Delete</button>
          </div></td>
        </tr>`;
      })
      .join("");

    const head = columns.map((f) => `<th>${esc(f.label)}</th>`).join("");

    $("#content").innerHTML = `
      <div class="toolbar">
        <input type="search" id="searchBox" placeholder="Search ${esc(entity.label.toLowerCase())}…">
        <button class="btn" id="addBtn" type="button">Add ${esc(entity.label.replace(/s$/, ""))}</button>
      </div>
      <div class="tablewrap">
        ${
          data.items.length
            ? `<table><thead><tr>${head}<th>Actions</th></tr></thead><tbody id="tbody">${rows}</tbody></table>`
            : `<div class="empty">No records yet. Click “Add ${esc(entity.label.replace(/s$/, ""))}” to create the first one.</div>`
        }
      </div>`;

    const tbody = $("#tbody");
    if (tbody) {
      tbody.querySelectorAll("[data-edit]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const rec = state.records[name].find((r) => r._id === btn.dataset.edit);
          openModal(entity, rec);
        })
      );
      tbody.querySelectorAll("[data-del]").forEach((btn) =>
        btn.addEventListener("click", () => deleteRecord(name, btn.dataset.del))
      );
    }

    $("#addBtn").addEventListener("click", () => openModal(entity, null));
    $("#searchBox").addEventListener("input", (event) => {
      const needle = event.target.value.toLowerCase();
      const filtered = data.items.filter((rec) =>
        entity.fields.some((f) => String(rec[f.name] ?? "").toLowerCase().includes(needle))
      );
      const rowsHtml = filtered
        .map((rec) => {
          const cells = columns
            .map((f) => {
              const val = fmt(f, rec[f.name]);
              return `<td class="cell" title="${esc(val)}">${esc(val)}</td>`;
            })
            .join("");
          return `<tr>${cells}<td><div class="rowactions">
            <button class="btn ghost small" data-edit="${esc(rec._id)}" type="button">Edit</button>
            <button class="btn danger small" data-del="${esc(rec._id)}" type="button">Delete</button>
          </div></td></tr>`;
        })
        .join("");
      const table = document.querySelector("#content table");
      const body = $("#tbody");
      if (body) body.innerHTML = rowsHtml || "";
      if (!filtered.length && table) {
        body.innerHTML = `<tr><td colspan="${columns.length + 1}"><div class="empty">No matching records</div></td></tr>`;
      }
      document.querySelectorAll("[data-edit]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const rec = state.records[name].find((r) => r._id === btn.dataset.edit);
          openModal(entity, rec);
        })
      );
      document.querySelectorAll("[data-del]").forEach((btn) =>
        btn.addEventListener("click", () => deleteRecord(name, btn.dataset.del))
      );
    });
  } catch (err) {
    $("#content").innerHTML = `<div class="empty">${esc(err.message)}</div>`;
  }
}

function fieldControl(field, value) {
  const id = "f_" + field.name;
  const req = field.required ? " required" : "";
  if (field.type === "bool") {
    const checked = value ? " checked" : "";
    return `<label class="checkrow"><input type="checkbox" id="${id}" data-field="${esc(field.name)}"${checked}> ${esc(field.label)}</label>`;
  }
  if (field.type === "enum") {
    const options = (field.options || [])
      .map((opt) => `<option value="${esc(opt)}"${String(value) === String(opt) ? " selected" : ""}>${esc(opt)}</option>`)
      .join("");
    return `<label>${esc(field.label)}${field.required ? " *" : ""}
      <select id="${id}" data-field="${esc(field.name)}"${req}>
        <option value="">Select…</option>${options}
      </select></label>`;
  }
  if (field.type === "longtext") {
    return `<label>${esc(field.label)}${field.required ? " *" : ""}
      <textarea id="${id}" data-field="${esc(field.name)}"${req}>${esc(value ?? "")}</textarea></label>`;
  }
  const type =
    field.type === "number" || field.type === "money"
      ? "number"
      : field.type === "date"
      ? "date"
      : field.type === "email"
      ? "email"
      : "text";
  const step = field.type === "money" ? ' step="0.01"' : field.type === "number" ? ' step="any"' : "";
  return `<label>${esc(field.label)}${field.required ? " *" : ""}
    <input type="${type}" id="${id}" data-field="${esc(field.name)}" value="${esc(value ?? "")}"${step}${req}></label>`;
}

function openModal(entity, record) {
  state.editing = { entity, record };
  $("#modalTitle").textContent = (record ? "Edit " : "New ") + entity.label.replace(/s$/, "");
  const form = $("#modalForm");
  form.innerHTML =
    entity.fields.map((f) => fieldControl(f, record ? record[f.name] : "")).join("") +
    `<div class="rowactions">
      <button class="btn" type="submit">${record ? "Save changes" : "Create record"}</button>
      <button class="btn ghost" type="button" id="cancelBtn">Cancel</button>
    </div>`;
  $("#modal").classList.remove("hidden");
  $("#cancelBtn").addEventListener("click", closeModal);
  form.onsubmit = saveRecord;
  const first = form.querySelector("input, select, textarea");
  if (first) first.focus();
}

function closeModal() {
  $("#modal").classList.add("hidden");
  state.editing = null;
}

async function saveRecord(event) {
  event.preventDefault();
  const { entity, record } = state.editing;
  const payload = {};
  $("#modalForm").querySelectorAll("[data-field]").forEach((el) => {
    const field = entity.fields.find((f) => f.name === el.dataset.field);
    if (!field) return;
    if (field.type === "bool") {
      payload[field.name] = el.checked;
    } else if (field.type === "number" || field.type === "money") {
      payload[field.name] = el.value === "" ? "" : Number(el.value);
    } else {
      payload[field.name] = el.value;
    }
  });
  try {
    if (record) {
      await api(`/api/${entity.name}/${record._id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      toast("Record updated");
    } else {
      await api(`/api/${entity.name}`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast("Record created");
    }
    closeModal();
    renderEntity(entity.name);
    renderNav();
  } catch (err) {
    toast(err.message, true);
  }
}

async function deleteRecord(entityName, id) {
  if (!confirm("Delete this record permanently?")) return;
  try {
    await api(`/api/${entityName}/${id}`, { method: "DELETE" });
    toast("Record deleted");
    renderEntity(entityName);
  } catch (err) {
    toast(err.message, true);
  }
}

function recordsFor(entityName) {
  return state.records[entityName] || [];
}

function recordLabel(entity, rec) {
  const first = entity.fields[0];
  const second = entity.fields[1];
  const a = rec[first.name];
  const b = second ? rec[second.name] : "";
  return [a, b].filter(Boolean).join(" · ") || rec._id;
}

async function renderAI() {
  $("#viewTitle").textContent = "AI Assistant";
  $("#viewSub").textContent = state.meta.ai_enabled
    ? "Connected to the AI model configured in .env."
    : "AI key not set — modules run in offline analysis mode. Add OPENAI_API_KEY in .env for full AI output.";
  $("#content").innerHTML = `<div class="empty">Loading AI modules…</div>`;

  const needed = [...new Set(state.meta.ai_actions.map((a) => a.entity).filter(Boolean))];
  for (const name of needed) {
    if (!state.records[name]) {
      try {
        const data = await api(`/api/${encodeURIComponent(name)}`);
        state.records[name] = data.items;
      } catch (err) {
        state.records[name] = [];
      }
    }
  }

  const cards = state.meta.ai_actions
    .map((action) => {
      const entity = action.entity ? entityByName(action.entity) : null;
      const select = entity
        ? `<select data-ai-record="${esc(action.key)}">
            <option value="">Select ${esc(entity.label.replace(/s$/, ""))} (optional)…</option>
            ${recordsFor(entity.name)
              .slice(0, 100)
              .map((rec) => `<option value="${esc(rec._id)}">${esc(recordLabel(entity, rec))}</option>`)
              .join("")}
          </select>`
        : "";
      return `<div class="panel ai-card">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px">
          <h3 style="margin:0">${esc(action.label)}</h3>
          <span class="badge">${state.meta.ai_enabled ? "AI" : "Offline"}</span>
        </div>
        <p>${esc(action.prompt)}</p>
        ${select}
        <textarea data-ai-input="${esc(action.key)}" placeholder="${esc(action.input_label)}"></textarea>
        <div class="rowactions">
          <button class="btn" data-ai-run="${esc(action.key)}" type="button">Run analysis</button>
        </div>
        <div class="result" id="result_${esc(action.key)}"></div>
      </div>`;
    })
    .join("");

  $("#content").innerHTML = `
    <div class="ai-grid">${cards}</div>
    <div class="panel" style="margin-top:16px">
      <h3>Ask the platform assistant</h3>
      <div class="chatlog" id="chatlog"></div>
      <div class="chatbar">
        <textarea id="chatInput" placeholder="Ask about the data, trends or next actions…"></textarea>
        <button class="btn" id="chatSend" type="button">Send</button>
      </div>
    </div>`;

  document.querySelectorAll("[data-ai-run]").forEach((btn) =>
    btn.addEventListener("click", () => runAction(btn.dataset.aiRun, btn))
  );

  const chatInput = $("#chatInput");
  $("#chatSend").addEventListener("click", sendChat);
  chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendChat();
    }
  });
  renderChat();
}

async function runAction(key, btn) {
  const input = document.querySelector(`[data-ai-input="${key}"]`);
  const select = document.querySelector(`[data-ai-record="${key}"]`);
  const result = document.getElementById(`result_${key}`);
  const body = {
    input: input ? input.value : "",
    record_id: select && select.value ? select.value : null,
  };
  btn.disabled = true;
  btn.textContent = "Running…";
  result.classList.add("show");
  result.textContent = "Working on it…";
  try {
    const data = await api(`/api/ai/${key}`, { method: "POST", body: JSON.stringify(body) });
    result.textContent = data.result;
  } catch (err) {
    result.textContent = "Error: " + err.message;
  } finally {
    btn.disabled = false;
    btn.textContent = "Run analysis";
  }
}

async function renderML() {
  $("#viewTitle").textContent = "ML Model";
  $("#viewSub").textContent = state.meta.ml
    ? `Trained regression model that predicts: ${state.meta.ml.target}.`
    : "No model is configured for this topic.";
  $("#content").innerHTML = `<div class="empty">Loading model…</div>`;
  try {
    const info = await api("/api/ml/info");
    if (!info.available) {
      $("#content").innerHTML = `<div class="panel"><h3>Model not available</h3>
        <p class="muted">${esc(info.error || "Model files are missing.")}</p>
        <p class="muted">Run <code>python ml/train.py</code> inside the project folder, then refresh.</p></div>`;
      return;
    }
    const cards = `
      <div class="card"><div class="label">Holdout R²</div><div class="value">${esc(info.r2)}</div></div>
      <div class="card"><div class="label">Mean Absolute Error</div><div class="value">${esc(info.mae)}</div></div>
      <div class="card"><div class="label">Training Samples</div><div class="value">${esc(info.n_train)}</div></div>
      <div class="card"><div class="label">Test Samples</div><div class="value">${esc(info.n_test)}</div></div>`;

    const importances = (info.importances || [])
      .map((item) => {
        const pct = Math.round(Number(item.importance) * 100);
        return `<div class="bar-row">
          <div class="blabel" title="${esc(item.label)}">${esc(item.label)}</div>
          <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
          <div class="bvalue">${pct}%</div>
        </div>`;
      })
      .join("");

    const inputs = info.features
      .map((f) => {
        const mid = (Number(f.min) + Number(f.max)) / 2;
        return `<label>${esc(f.label)} <span class="muted">(${f.min} – ${f.max})</span>
          <input type="number" step="any" data-ml-feature="${esc(f.name)}" min="${f.min}" max="${f.max}" value="${Number(mid.toPrecision(6))}">
        </label>`;
      })
      .join("");

    $("#content").innerHTML = `
      <div class="cards">${cards}</div>
      <div class="charts">
        <div class="panel"><h3>Feature Influence</h3><div class="bars">${importances}</div></div>
        <div class="panel"><h3>Run a prediction</h3>
          <p class="muted">Target: ${esc(info.target)} · Model: ${esc(info.model)}</p>
          <form id="mlForm" class="form">${inputs}
            <div class="rowactions"><button class="btn" type="submit">Predict</button></div>
          </form>
          <div class="result show" id="mlResult">Fill the features and press Predict.</div>
        </div>
      </div>`;

    $("#mlForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      const features = {};
      document.querySelectorAll("[data-ml-feature]").forEach((el) => {
        features[el.dataset.mlFeature] = el.value;
      });
      const resultEl = $("#mlResult");
      resultEl.textContent = "Predicting…";
      try {
        const data = await api("/api/ml/predict", {
          method: "POST",
          body: JSON.stringify({ features }),
        });
        resultEl.textContent = `Predicted ${data.target}: ${data.prediction}`;
      } catch (err) {
        resultEl.textContent = "Error: " + err.message;
      }
    });
  } catch (err) {
    $("#content").innerHTML = `<div class="empty">${esc(err.message)}</div>`;
  }
}

function renderChat() {
  const log = $("#chatlog");
  if (!log) return;
  log.innerHTML = state.chat
    .map((m) => `<div class="msg ${m.role}">${esc(m.text)}</div>`)
    .join("");
  log.scrollTop = log.scrollHeight;
}

async function sendChat() {
  const input = $("#chatInput");
  const message = input.value.trim();
  if (!message) return;
  state.chat.push({ role: "user", text: message });
  input.value = "";
  renderChat();
  const btn = $("#chatSend");
  btn.disabled = true;
  try {
    const data = await api("/api/ai/chat", {
      method: "POST",
      body: JSON.stringify({ message }),
    });
    state.chat.push({ role: "bot", text: data.result });
  } catch (err) {
    state.chat.push({ role: "bot", text: "Error: " + err.message });
  } finally {
    btn.disabled = false;
    renderChat();
  }
}

function wireGlobal() {
  $("#refreshBtn").addEventListener("click", () => setView(state.view));
  $("#modalClose").addEventListener("click", closeModal);
  $("#modal").addEventListener("click", (e) => {
    if (e.target.id === "modal") closeModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("#modal").classList.contains("hidden")) closeModal();
  });
}

async function init() {
  wireGlobal();
  try {
    state.meta = await api("/api/meta");
    renderShell();
    await renderDashboard();
  } catch (err) {
    $("#content").innerHTML = `<div class="empty">Could not load platform meta: ${esc(err.message)}</div>`;
  }
}

init();
