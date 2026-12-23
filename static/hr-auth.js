"use strict";

window.HrAuth = (() => {
  const SUPABASE_JS = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.121.0/dist/umd/supabase.js";
  let clientPromise = null;
  let logoutBtn = null;

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = src;
      script.onload = resolve;
      script.onerror = () => reject(new Error("Supabase ბიბლიოთეკა ვერ ჩაიტვირთა. შეამოწმეთ ინტერნეტი."));
      document.head.appendChild(script);
    });
  }

  function getClient() {
    if (!clientPromise) {
      clientPromise = (async () => {
        const res = await fetch("/auth/config");
        const cfg = await res.json();
        if (!cfg.enabled) throw new Error("HR-ის შესვლა არ არის დაყენებული (SUPABASE_URL და SUPABASE_PUBLISHABLE_KEY .env-ში).");
        await loadScript(SUPABASE_JS);
        return window.supabase.createClient(cfg.url, cfg.key);
      })().catch((err) => {
        clientPromise = null;
        throw err;
      });
    }
    return clientPromise;
  }

  function hasSession() {
    return Object.keys(localStorage).some((k) => k.startsWith("sb-") && k.endsWith("-auth-token"));
  }

  function showLogout() {
    if (logoutBtn) logoutBtn.classList.toggle("hidden", !hasSession());
    window.dispatchEvent(new Event("authchange"));
  }

  function askCredentials(message) {
    const dialog = document.getElementById("adminDialog");
    const email = document.getElementById("adminEmail");
    const password = document.getElementById("adminPassword");
    password.value = "";
    document.getElementById("adminError").textContent = message || "";
    return new Promise((resolve) => {
      dialog.onclose = () => {
        const creds = { email: email.value.trim(), password: password.value };
        resolve(dialog.returnValue === "ok" && creds.email && creds.password ? creds : null);
      };
      dialog.showModal();
      (email.value ? password : email).focus();
    });
  }

  async function signIn(client) {
    let message = "";
    for (;;) {
      const creds = await askCredentials(message);
      if (!creds) return null;
      const { data, error } = await client.auth.signInWithPassword(creds);
      if (!error) {
        showLogout();
        return data.session.access_token;
      }
      message = error.message === "Invalid login credentials" ? "არასწორი ელფოსტა ან პაროლი." : error.message;
    }
  }

  async function headers(ask) {
    const client = await getClient();
    const { data } = await client.auth.getSession();
    let token = data.session ? data.session.access_token : null;
    if (!token && ask) token = await signIn(client);
    return token ? { Authorization: "Bearer " + token } : null;
  }

  async function signOut() {
    try {
      const client = await getClient();
      await client.auth.signOut({ scope: "local" });
    } catch {
      Object.keys(localStorage).filter((k) => k.startsWith("sb-") && k.endsWith("-auth-token")).forEach((k) => localStorage.removeItem(k));
    }
    showLogout();
  }

  function bindLogout(id) {
    logoutBtn = document.getElementById(id);
    logoutBtn.addEventListener("click", signOut);
    showLogout();
  }

  return { headers, signOut, hasSession, bindLogout, client: getClient, refresh: showLogout };
})();
