let config = null;

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

function getPath(object, path) {
  return path.split(".").reduce((value, key) => value?.[key], object);
}

function setPath(object, path, value) {
  const keys = path.split(".");
  const last = keys.pop();
  const parent = keys.reduce((target, key) => {
    target[key] = target[key] || {};
    return target[key];
  }, object);
  parent[last] = value;
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.error || response.statusText);
  }
  return payload;
}

function toast(message) {
  const box = $("#toast");
  box.textContent = message;
  box.classList.add("show");
  setTimeout(() => box.classList.remove("show"), 3600);
}

async function loadConfig() {
  config = await api("/api/config");
  bindForms();
  renderPlatforms();
  renderRaw();
}

async function loadStatus() {
  const status = await api("/api/status");
  const items = [
    ["配置文件", status.config_path],
    ["Google 凭据", status.credentials_exists ? "已保存" : "未保存"],
    ["Google Token", status.token_exists ? "已授权" : "未授权"],
    ["日历写入", status.calendar_enabled ? "启用" : "未启用"],
    ["Dry Run", status.dry_run ? "开启" : "关闭"],
    ["后台同步", status.auto_sync_enabled ? "开启" : "关闭"],
    ["运行状态", status.running ? "同步中" : "空闲"],
    ["上次同步", status.last_run_at || "尚未执行"],
  ];
  if (status.last_error) {
    items.push(["最近错误", status.last_error]);
  }
  $("#statusGrid").innerHTML = items
    .map(([label, value]) => `<div class="status-card"><span>${escapeHtml(label)}</span><strong>${escapeHtml(String(value))}</strong></div>`)
    .join("");
}

function bindForms() {
  $$("[data-path]").forEach((input) => {
    const value = getPath(config, input.dataset.path);
    if (input.type === "checkbox") {
      input.checked = Boolean(value);
    } else {
      input.value = value ?? "";
    }
  });
  const reminders = config.calendar?.reminders?.overrides || [];
  $("#reminderMinutes").value = reminders.map((item) => item.minutes).join(",");
}

function readForms() {
  $$("[data-path]").forEach((input) => {
    let value = input.type === "checkbox" ? input.checked : input.value;
    if (input.type === "number") {
      value = Number(value);
    }
    setPath(config, input.dataset.path, value);
  });
  const minutes = $("#reminderMinutes").value
    .split(",")
    .map((item) => Number(item.trim()))
    .filter((item) => Number.isFinite(item) && item > 0);
  config.calendar.reminders = {
    useDefault: false,
    overrides: minutes.map((value) => ({ method: "popup", minutes: value })),
  };
}

function renderPlatforms() {
  const list = $("#platformList");
  list.innerHTML = "";
  config.platforms.forEach((platform, index) => {
    const card = document.createElement("article");
    card.className = "platform-card";
    card.innerHTML = `
      <div class="platform-head">
        <strong>${escapeHtml(platform.name || "new-platform")}</strong>
        <div class="platform-actions">
          <label class="switch-row"><span>启用</span><input type="checkbox" data-platform-field="enabled" ${platform.enabled ? "checked" : ""}></label>
          <button type="button" class="danger" data-remove>删除</button>
        </div>
      </div>
      <div class="form-grid">
        <label>平台名<input data-platform-field="name" value="${escapeAttr(platform.name || "")}"></label>
        <label>标签<input data-platform-field="tags" value="${escapeAttr((platform.tags || []).join(","))}"></label>
        ${platformFields(platform)}
        <label style="grid-column: 1 / -1;">高级 Options JSON<textarea rows="6" data-platform-field="options">${escapeHtml(JSON.stringify(platform.options || {}, null, 2))}</textarea></label>
      </div>
    `;
    card.querySelector("[data-remove]").addEventListener("click", () => {
      config.platforms.splice(index, 1);
      renderPlatforms();
      renderRaw();
    });
    card.querySelectorAll("[data-platform-field]").forEach((input) => {
      input.addEventListener("input", () => updatePlatformFromCard(index, card));
      input.addEventListener("change", () => updatePlatformFromCard(index, card));
    });
    list.appendChild(card);
  });
}

function platformFields(platform) {
  const options = platform.options || {};
  if (platform.name === "ctftime") {
    return `
      <label>API URL<input data-option-field="url" value="${escapeAttr(options.url || "")}"></label>
      <label>Limit<input type="number" data-option-field="limit" value="${escapeAttr(options.limit ?? 100)}"></label>
    `;
  }
  if (platform.name === "codeforces") {
    return `
      <label>API URL<input data-option-field="url" value="${escapeAttr(options.url || "")}"></label>
      <label class="switch-row"><span>包含 Gym</span><input type="checkbox" data-option-field="include_gym" ${options.include_gym ? "checked" : ""}></label>
    `;
  }
  if (platform.name === "atcoder") {
    return `
      <label>比赛页 URL<input data-option-field="url" value="${escapeAttr(options.url || "")}"></label>
      <label>Table IDs<input data-option-field="table_ids" value="${escapeAttr((options.table_ids || []).join(","))}"></label>
    `;
  }
  return "";
}

function updatePlatformFromCard(index, card) {
  const platform = config.platforms[index];
  platform.name = card.querySelector('[data-platform-field="name"]').value.trim().toLowerCase();
  platform.enabled = card.querySelector('[data-platform-field="enabled"]').checked;
  platform.tags = card.querySelector('[data-platform-field="tags"]').value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);

  let options = {};
  try {
    options = JSON.parse(card.querySelector('[data-platform-field="options"]').value || "{}");
  } catch {
    options = platform.options || {};
  }

  card.querySelectorAll("[data-option-field]").forEach((input) => {
    let value = input.type === "checkbox" ? input.checked : input.value;
    if (input.type === "number") {
      value = Number(value);
    }
    if (input.dataset.optionField === "table_ids") {
      value = input.value.split(",").map((item) => item.trim()).filter(Boolean);
    }
    options[input.dataset.optionField] = value;
  });
  platform.options = options;
  renderRaw();
}

function renderRaw() {
  $("#rawJson").value = JSON.stringify(config, null, 2);
}

function readRawIfActive() {
  if ($("#raw").classList.contains("active")) {
    config = JSON.parse($("#rawJson").value);
  }
}

async function saveConfig() {
  readRawIfActive();
  readForms();
  await api("/api/config", {
    method: "PUT",
    body: JSON.stringify(config),
  });
  toast("配置已保存");
  await loadConfig();
  await loadStatus();
}

function switchTab(tabName) {
  $$(".tab").forEach((tab) => tab.classList.toggle("active", tab.dataset.tab === tabName));
  $$(".panel").forEach((panel) => panel.classList.toggle("active", panel.id === tabName));
  if (tabName === "raw") {
    readForms();
    renderRaw();
  }
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function escapeAttr(value) {
  return escapeHtml(value);
}

async function saveCredentials() {
  await api("/api/google-credentials", {
    method: "POST",
    body: JSON.stringify({ content: $("#credentialsText").value }),
  });
  $("#credentialsText").value = "";
  toast("OAuth JSON 已保存");
  await loadStatus();
}

async function startAuth() {
  const payload = await api("/api/auth/google/url", { method: "POST", body: "{}" });
  $("#authHint").textContent = `Redirect URI: ${payload.redirect_uri}`;
  window.open(payload.url, "_blank", "noopener");
}

async function runOnce() {
  toast("开始同步");
  const result = await api("/api/run-once", { method: "POST", body: "{}" });
  toast(result.running ? "已有同步正在运行" : `同步完成：抓取 ${result.fetched}，推送 ${result.synced}`);
  await loadStatus();
}

function addPlatform() {
  config.platforms.push({
    name: "ctftime",
    enabled: true,
    tags: [],
    options: { url: "https://ctftime.org/api/v1/events/", limit: 100 },
  });
  renderPlatforms();
  renderRaw();
}

document.addEventListener("DOMContentLoaded", async () => {
  $$(".tab").forEach((tab) => tab.addEventListener("click", () => switchTab(tab.dataset.tab)));
  $("#saveBtn").addEventListener("click", saveConfig);
  $("#refreshBtn").addEventListener("click", loadStatus);
  $("#runBtn").addEventListener("click", runOnce);
  $("#addPlatformBtn").addEventListener("click", addPlatform);
  $("#saveCredentialsBtn").addEventListener("click", saveCredentials);
  $("#startAuthBtn").addEventListener("click", startAuth);
  try {
    await loadConfig();
    await loadStatus();
    setInterval(loadStatus, 10000);
  } catch (error) {
    toast(error.message);
  }
});
