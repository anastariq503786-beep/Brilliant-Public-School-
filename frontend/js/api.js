window.BPS = window.BPS || {};

BPS.esc = function (val) {
  if (val === null || val === undefined) return "";
  return String(val)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
};

BPS.money = function (val) {
  const num = Number(val || 0);
  return "$" + num.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
};

BPS.today = function () {
  return new Date().toISOString().slice(0, 10);
};

BPS.currentMonth = function () {
  return new Date().toISOString().slice(0, 7);
};

BPS.api = async function (path, options = {}) {
  const cfg = {
    method: options.method || "GET",
    headers: { ...(options.headers || {}) },
    credentials: "same-origin",
  };
  if (options.body !== undefined) {
    cfg.headers["Content-Type"] = "application/json";
    cfg.body = JSON.stringify(options.body);
  }
  const res = await fetch(path, cfg);
  let data = {};
  const ctype = res.headers.get("Content-Type") || "";
  if (ctype.includes("application/json")) {
    data = await res.json();
  }
  if (!res.ok) {
    const err = new Error(data.error || `Request failed (${res.status})`);
    err.status = res.status;
    err.field = data.field;
    throw err;
  }
  return data;
};

BPS.buildQuery = function (params) {
  const sp = new URLSearchParams();
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== "") {
      sp.set(k, String(v).trim());
    }
  });
  const q = sp.toString();
  return q ? "?" + q : "";
};

BPS.toast = function (message, type = "info") {
  const root = document.getElementById("toast-root");
  if (!root) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  root.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 3600);
};
