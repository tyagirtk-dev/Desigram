// Shared frontend helpers: authenticated fetch wrapper, toasts, theme, avatars.
const API = {
  base: "",

  token() {
    return localStorage.getItem("access_token");
  },

  setToken(t) {
    localStorage.setItem("access_token", t);
  },

  clearToken() {
    localStorage.removeItem("access_token");
  },

  async request(path, options = {}) {
    const headers = options.headers || {};
    if (!(options.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
    }
    const token = this.token();
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const resp = await fetch(this.base + path, { ...options, headers });
    if (resp.status === 401) {
      this.clearToken();
      window.location.href = "/login";
      return null;
    }
    let data = null;
    try { data = await resp.json(); } catch (e) { /* no body */ }
    if (!resp.ok) {
      const detail = (data && data.detail) ? data.detail : "Something went wrong";
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    return data;
  },

  get(path) { return this.request(path, { method: "GET" }); },
  post(path, body) { return this.request(path, { method: "POST", body: JSON.stringify(body || {}) }); },
  put(path, body) { return this.request(path, { method: "PUT", body: JSON.stringify(body || {}) }); },
  del(path) { return this.request(path, { method: "DELETE" }); },

  // Multipart upload (profile photo). Never JSON-stringified, never gets a
  // Content-Type header (the browser sets the correct multipart boundary).
  upload(path, file, method = "POST") {
    const form = new FormData();
    form.append("file", file);
    return this.request(path, { method, body: form });
  },
};

function requireAuth() {
  if (!API.token()) {
    window.location.href = "/login";
  }
}

function toast(message, isError = false) {
  const container = document.getElementById("toast-container") || (() => {
    const c = document.createElement("div");
    c.id = "toast-container";
    c.className = "toast-container position-fixed bottom-0 end-0 p-3";
    document.body.appendChild(c);
    return c;
  })();
  const el = document.createElement("div");
  el.className = `toast align-items-center text-white ${isError ? "bg-danger" : "bg-success"} border-0`;
  el.setAttribute("role", "alert");
  el.innerHTML = `<div class="d-flex"><div class="toast-body">${message}</div>
    <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button></div>`;
  container.appendChild(el);
  const t = new bootstrap.Toast(el, { delay: 3000 });
  t.show();
  el.addEventListener("hidden.bs.toast", () => el.remove());
}

function initials(name) {
  if (!name) return "?";
  return name.trim().split(/\s+/).slice(0, 2).map(w => w[0].toUpperCase()).join("");
}

/**
 * Renders an avatar: the user's photo if they have one, initials otherwise.
 * Used everywhere a person's avatar appears so it stays consistent.
 */
function avatarHTML(user, sizeClass = "") {
  const name = (user && user.name) || "";
  if (user && user.profile_photo_url) {
    return `<div class="avatar ${sizeClass}"><img src="${user.profile_photo_url}" alt="${name}"></div>`;
  }
  return `<div class="avatar ${sizeClass}">${initials(name)}</div>`;
}

function setActiveNav() {
  const path = window.location.pathname;
  document.querySelectorAll(".bottom-nav .nav-item").forEach(a => {
    const href = a.getAttribute("href");
    if (href === path || (href !== "/" && path.startsWith(href))) a.classList.add("active");
  });
}

// ---------- Theme (light / dark / system) ----------
const Theme = {
  key: "theme_preference", // "light" | "dark" | "system"

  get() {
    return localStorage.getItem(this.key) || "system";
  },

  apply(pref) {
    const root = document.documentElement;
    if (pref === "system") {
      root.removeAttribute("data-theme");
    } else {
      root.setAttribute("data-theme", pref);
    }
  },

  set(pref) {
    localStorage.setItem(this.key, pref);
    this.apply(pref);
  },

  init() {
    this.apply(this.get());
  },
};
Theme.init();

document.addEventListener("DOMContentLoaded", setActiveNav);
