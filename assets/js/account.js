import { $, toast } from "./utils.js";
import { getLanguage } from "./i18n.js";
import { directoryFighterById } from "./fighter-directory.js";

export function reconcileFollowing(base, desired, remote) {
  const baseSet = new Set(base), desiredSet = new Set(desired);
  const removed = new Set(base.filter(id => !desiredSet.has(id)));
  return [...new Set([...remote.filter(id => !removed.has(id)), ...desired.filter(id => !baseSet.has(id))])];
}

export class AccountError extends Error {
  constructor(message, status = 0, body = {}) { super(message); this.status = status; this.body = body; }
}

// A deploy restarts the server for a few seconds; Render answers 502-504 meanwhile.
const retryDelays = [1000, 2000, 4000, 8000, 15000];
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

const announce = name => globalThis.document?.dispatchEvent?.(new Event(`ufcinfo:server-${name}`));

export async function accountRequest(path, options = {}, delays = retryDelays) {
  let waited = false;
  for (let attempt = 0; ; attempt++) {
    try {
      const data = await requestOnce(path, options);
      if (waited) announce("back");
      return data;
    } catch (error) {
      // Gateway errors never reached the app, so any method may retry; a lost
      // connection is retried only for reads, which cannot apply a change twice.
      const restarting = [502, 503, 504].includes(error.status) || (error.status === 0 && (options.method || "GET") === "GET");
      if (!restarting || attempt >= delays.length) {
        if (waited) announce("back");
        throw error;
      }
      if (!waited) announce("restarting");
      waited = true;
      await wait(delays[attempt]);
    }
  }
}

async function requestOnce(path, {method = "GET", body, csrf} = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(`/api/${path}`, {
      method, credentials: "same-origin", cache: "no-store", signal: controller.signal,
      headers: {"Accept": "application/json", ...(body ? {"Content-Type": "application/json"} : {}), ...(csrf ? {"X-Octagon-CSRF": csrf} : {})},
      ...(body ? {body: JSON.stringify(body)} : {}),
    });
    if (!response.headers.get("Content-Type")?.includes("application/json")) throw new AccountError("El acceso a cuentas no está disponible en esta versión. Puedes seguir usando Mi esquina como invitado.", response.status);
    const data = await response.json();
    if (!response.ok) throw new AccountError(data.error || "No se pudo completar la solicitud.", response.status, data);
    return data;
  } catch (error) {
    if (error instanceof AccountError) throw error;
    throw new AccountError("No se pudo conectar con tu cuenta. Tus cambios siguen guardados en este navegador.");
  } finally { clearTimeout(timeout); }
}

const validFavorites = value => Array.isArray(value) && value.length <= 165 && new Set(value).size === value.length && value.every(id => typeof id === "string" && directoryFighterById(id));

export function initializeAccount({store, onChange}) {
  let user = null, csrf = "", revision = 0, base = [], dirty = false, generation = 0, expired = false;
  let worker = null, timer = null, mode = "login", available = true, ready = false, busy = false, googleEnabled = false, googleSignup = null, mailEnabled = false, panel = "", resetToken = "";
  const cacheKey = id => `octagon-following-sync:${id}`;
  const status = message => { $("#account-sync-status").textContent = message; if (user) $("#storage-status").textContent = expired ? "○ Sesión caducada" : dirty ? "○ Cuenta · cambios pendientes" : "● Cuenta sincronizada"; };
  function pendingCache() {
    if (!user) return;
    try {
      localStorage.setItem(cacheKey(user.id), JSON.stringify({base, desired: [...store.state.favorites], dirty}));
    } catch { /* Local storage failure is also reported by the main store. */ }
  }
  function readPending(id) {
    try {
      const pending = JSON.parse(localStorage.getItem(cacheKey(id)) || "null");
      return pending?.dirty && validFavorites(pending.base) && validFavorites(pending.desired) ? pending : null;
    } catch { return null; }
  }
  function render() {
    $("#account-open").textContent = user ? "Mi cuenta" : "Iniciar sesión";
    $("#account-panel-title").setAttribute("translate", user ? "no" : "yes");
    $("#account-panel-title").textContent = user ? user.username : "Guarda tu esquina en una cuenta";
    $("#account-panel-copy").textContent = user ? "Tu lista de luchadores seguidos se guarda en tu cuenta y se recupera al iniciar sesión desde otro dispositivo." : "Crea una cuenta o inicia sesión para recuperar tus luchadores seguidos desde otros dispositivos. También puedes seguir usando el modo invitado.";
    $("#account-logout").hidden = !user;
    $("#account-enter").hidden = !!user;
    $("#account-retry").hidden = !user || !dirty;
    $("#account-open").disabled = $("#account-enter").disabled = !ready || busy;
    $("#account-logout").disabled = busy;
    $("#auth-submit").disabled = busy || !ready || !available;
    $("#auth-login-tab").setAttribute("aria-pressed", String(mode === "login"));
    $("#auth-register-tab").setAttribute("aria-pressed", String(mode === "register"));
    $("#auth-password").autocomplete = mode === "login" ? "current-password" : "new-password";
    $("#auth-password").minLength = mode === "register" ? 12 : 1;
    $("#auth-import-local-row").hidden = mode !== "register";
    $("#auth-submit").textContent = busy ? "Espera…" : mode === "login" ? "Iniciar sesión" : "Crear cuenta";
    $("#auth-title").textContent = user ? "Tu cuenta" : mode === "login" ? "Inicia sesión" : "Crea tu cuenta";
    $("#auth-form").hidden = !!user && !expired;
    $("#auth-signed-in").hidden = !user || expired;
    document.querySelector("#auth-dialog .auth-tabs").hidden = !!user && !expired;
    $("#auth-register-tab").disabled = !!user && expired;
    $("#auth-username").maxLength = mode === "register" ? 24 : 254;
    $("#auth-username").pattern = mode === "register" ? "[A-Za-z0-9_\\-]{3,24}" : ".*";
    $("#auth-username").readOnly = !!user && expired;
    $("#auth-signed-username").textContent = user?.username || "";
    // «Continuar con Google»: only when the server has it configured.
    $("#auth-google").hidden = !googleEnabled || !!user || !!googleSignup;
    $("#auth-google-name").hidden = !googleSignup || !!user;
    // Forgotten password and the new-password form (from the emailed link) replace the sign-in form.
    $("#auth-forgot-open").hidden = !mailEnabled || mode !== "login" || !!user;
    $("#auth-forgot-form").hidden = panel !== "forgot" || !!user;
    $("#auth-reset-form").hidden = panel !== "reset";
    if (panel) { $("#auth-form").hidden = true; document.querySelector("#auth-dialog .auth-tabs").hidden = true; $("#auth-google").hidden = true;
      $("#auth-title").textContent = panel === "reset" ? "Nueva contraseña" : "Recupera tu contraseña"; }
    $("#auth-forgot-submit").disabled = $("#auth-reset-submit").disabled = $("#auth-email-submit").disabled = busy;
    // Email of the account: shown when confirmed; a form to add or change it.
    $("#auth-email-section").hidden = !user || expired || (!mailEnabled && !user?.email);
    $("#auth-robot").hidden = !user?.liveAdmin || expired;
    $("#auth-admin-link").hidden = !user?.siteOwner || expired;
    $("#auth-email-current").hidden = !user?.email;
    $("#auth-email-value").textContent = user?.email || "";
    $("#auth-email-form").hidden = !mailEnabled;
    $("#auth-email-label").textContent = user?.email ? "Cambiar de email" : "Añade tu email para poder recuperar la contraseña";
    if (googleSignup) { $("#auth-form").hidden = true; document.querySelector("#auth-dialog .auth-tabs").hidden = true; $("#auth-title").textContent = "Crea tu cuenta"; }
    $("#auth-google-submit").disabled = busy;
    $("#auth-google-submit").textContent = busy ? "Espera…" : "Crear mi cuenta";
    $("#auth-google-status").hidden = !user?.google;

    $("#auth-google-link").hidden = !googleEnabled || !user || !!user.google || expired;
    const passwordless = user && user.hasPassword === false;
    $("#account-delete-label").textContent = passwordless ? "Escribe tu nombre de usuario para confirmar" : "Escribe tu contraseña para confirmar";
    $("#account-delete-password").type = passwordless ? "text" : "password";
    $("#account-delete-password").autocomplete = passwordless ? "off" : "current-password";
  }
  function validateRemote(data) {
    if (!data.user?.id || !data.user?.username || !validFavorites(data.favorites) || !Number.isInteger(data.revision) || typeof data.csrf !== "string") throw new AccountError("La cuenta devolvió datos no válidos.");
  }
  async function sync() {
    if (!user || !dirty) return;
    if (worker) { await worker; if (dirty && user) return sync(); return; }
    const ticket = generation;
    const run = async () => {
      while (dirty && user && ticket === generation) {
        const sent = [...store.state.favorites];
        status("Guardando tu seguimiento en la cuenta…");
        try {
          const data = await accountRequest("me/following", {method:"PUT", csrf, body:{favorites:sent, revision}});
          if (ticket !== generation) return;
          validateRemote(data);
          base = [...data.favorites]; revision = data.revision;
          dirty = JSON.stringify(sent) !== JSON.stringify(store.state.favorites);
          pendingCache();
          status(dirty ? "Guardando cambios recientes…" : "Seguimiento guardado en tu cuenta.");
        } catch (error) {
          if (ticket !== generation) return;
          if (error.status === 409) {
            validateRemote(error.body);
            store.state.favorites = reconcileFollowing(base, store.state.favorites, error.body.favorites);
            base = [...error.body.favorites]; revision = error.body.revision;
            store.save(); pendingCache(); onChange();
            continue;
          }
          if (error.status === 401) { expired = true; mode = "login"; $("#auth-username").value = user.username; }
          status(error.status === 401 ? "Tu sesión ha caducado. Inicia sesión para guardar los cambios pendientes." : error.message);
          pendingCache();
          break;
        }
      }
      render();
    };
    worker = run();
    try { await worker; } finally { worker = null; }
  }
  async function activate(data) {
    validateRemote(data);
    const pending = readPending(data.user.id);
    generation++; clearTimeout(timer);
    user = data.user; expired = false; csrf = data.csrf; revision = data.revision; base = [...data.favorites];
    store.useScope(user.id);
    store.state.favorites = pending ? reconcileFollowing(pending.base, pending.desired, data.favorites) : [...data.favorites];
    dirty = !!pending;
    store.save(); pendingCache(); onChange();
    status(dirty ? "Recuperando cambios pendientes…" : "Seguimiento guardado en tu cuenta.");
    $("#auth-password").value = "";
    render();
    document.dispatchEvent(new Event("ufcinfo:account-changed"));
    if (dirty) await sync();
  }
  function notifyLocalChange() {
    if (!user) { status("Modo invitado · Datos guardados en este navegador."); return; }
    dirty = !!worker || JSON.stringify(base) !== JSON.stringify(store.state.favorites);
    pendingCache(); render();
    if (!dirty) { status("Seguimiento guardado en tu cuenta."); return; }
    status("Cambios pendientes de guardar en tu cuenta…");
    clearTimeout(timer); timer = setTimeout(sync, 350);
  }
  async function refresh() {
    if (!ready || !user || busy || worker) return;
    if (dirty) return sync();
    const ticket = generation;
    const before = JSON.stringify(store.state.favorites);
    try {
      const data = await accountRequest("me/following");
      if (ticket !== generation || dirty || before !== JSON.stringify(store.state.favorites)) return;
      validateRemote(data);
      store.state.favorites = [...data.favorites]; base = [...data.favorites]; revision = data.revision;
      store.save(); pendingCache(); onChange(); status("Seguimiento guardado en tu cuenta.");
    } catch (error) {
      if (error.status === 401) { expired = true; mode = "login"; $("#auth-username").value = user.username; render(); }
      status(error.message);
    }
  }
  function open() { $("#auth-error").textContent = available ? "" : "El acceso a cuentas no está disponible en esta versión. Puedes seguir usando Mi esquina como invitado."; render(); $("#auth-dialog").showModal(); loadRobots(); }
  $("#account-open").addEventListener("click", open);
  $("#account-enter").addEventListener("click", open);
  $("#account-retry").addEventListener("click", sync);
  $("#auth-login-tab").addEventListener("click", () => {mode="login"; $("#auth-error").textContent=""; render();});
  $("#auth-register-tab").addEventListener("click", () => {mode="register"; $("#auth-error").textContent=""; render();});
  $("#auth-form").addEventListener("submit", async event => {
    event.preventDefault(); if (busy || !available) return;
    busy = true; render(); $("#auth-error").textContent = "";
    try {
      const data = await accountRequest(`auth/${mode}`, {method:"POST", body:{username:$("#auth-username").value, password:$("#auth-password").value, ...(mode === "register" ? {favorites:$("#auth-import-local").checked ? [...store.state.favorites] : []} : {})}});
      await activate(data);
      $("#auth-dialog").close();
    } catch (error) { $("#auth-error").textContent = error.message; }
    finally { busy=false; render(); }
  });
  async function logout() {
    if (busy || !user) return;
    busy = true; render();
    try {
      clearTimeout(timer);
      if (!expired) await sync();
      if (dirty && !expired) { status("Hay cambios sin guardar. Reintenta la sincronización antes de cerrar sesión."); return; }
      if (!expired) await accountRequest("auth/logout", {method:"POST", csrf, body:{}});
      generation++; user=null; expired=false; csrf=""; base=[]; dirty=false;
      document.dispatchEvent(new Event("ufcinfo:account-changed"));
      store.useScope(); onChange(); status("Modo invitado · Datos guardados en este navegador.");
      if ($("#auth-dialog").open) $("#auth-dialog").close();
    } catch (error) { status(error.message); }
    finally {busy=false; render();}
  }
  // Privacy: the user can delete the account and everything linked to it.
  const deleteForm = $("#account-delete-form");
  const toggleDelete = open => {
    deleteForm.hidden = !open;
    $("#account-delete-open").setAttribute("aria-expanded", String(open));
    $("#account-delete-error").textContent = "";
    $("#account-delete-password").value = "";
    if (open) $("#account-delete-password").focus();
  };
  $("#account-delete-open").addEventListener("click", () => toggleDelete(deleteForm.hidden));
  $("#account-delete-cancel").addEventListener("click", () => toggleDelete(false));
  deleteForm.addEventListener("submit", async event => {
    event.preventDefault();
    if (busy || !user) return;
    busy = true; render(); $("#account-delete-confirm").disabled = true;
    try {
      const answer = $("#account-delete-password").value;
      await accountRequest("me/delete", {method:"POST", csrf, body: user.hasPassword === false ? {confirm: answer.trim().toLowerCase()} : {password: answer}});
      const id = user.id;
      clearTimeout(timer);
      try { localStorage.removeItem(cacheKey(id)); } catch { /* Nothing cached. */ }
      store.forgetScope(id);
      generation++; user=null; expired=false; csrf=""; base=[]; dirty=false;
      document.dispatchEvent(new Event("ufcinfo:account-changed"));
      store.useScope(); onChange(); toggleDelete(false);
      status("Cuenta eliminada. Seguimos en modo invitado · Datos guardados en este navegador.");
      if ($("#auth-dialog").open) $("#auth-dialog").close();
    } catch (error) { $("#account-delete-error").textContent = error.message; }
    finally { busy=false; $("#account-delete-confirm").disabled = false; render(); }
  });
  // Back from Google: /?cuenta=google-… tells how it went (the address is cleaned at once).
  const googleMessages = {
    "google-ok": "Sesión iniciada con Google.",
    "google-vinculado": "Tu cuenta está vinculada con Google: ya puedes entrar con él.",
    "google-en-uso": "Esa cuenta de Google ya está vinculada a otra cuenta de CageInfo.",
    "google-cancelado": "Has cancelado el acceso con Google.",
    "google-error": "No se pudo completar el acceso con Google. Inténtalo de nuevo.",
    "google-no-disponible": "El acceso con Google todavía no está disponible.",
  };
  const params = new URLSearchParams(location.search);
  const googleResult = params.get("cuenta");
  const linkToken = params.get("token") || "";
  if (googleResult?.startsWith("google-") || ["verificar", "restablecer"].includes(googleResult)) {
    params.delete("cuenta"); params.delete("token");
    history.replaceState(history.state, "", location.pathname + (params.size ? `?${params}` : "") + location.hash);
  }
  async function afterGoogle() {
    if (googleResult === "verificar" && linkToken) {
      try {
        const data = await accountRequest("auth/email/verify", {method:"POST", body:{token:linkToken}});
        if (user) user = {...user, email: data.email};
        render(); toast(`Email confirmado: ${data.email}`);
      } catch (error) { toast(error.message); }
      return;
    }
    if (googleResult === "restablecer" && linkToken) {
      resetToken = linkToken; panel = "reset"; $("#auth-error").textContent = "";
      render(); $("#auth-dialog").showModal(); $("#auth-reset-password").focus();
      return;
    }
    if (!googleResult?.startsWith("google-")) return;
    if (googleResult === "google-nombre") {
      try {
        googleSignup = await accountRequest("auth/google/pending");
        $("#auth-google-email").textContent = googleSignup.email;
        $("#auth-google-username").value = googleSignup.suggested;
        $("#auth-error").textContent = "";
        render(); $("#auth-dialog").showModal(); $("#auth-google-username").select();
      } catch (error) { toast(error.message); }
      return;
    }
    const message = googleMessages[googleResult];
    if (!message) return;
    if (["google-ok"].includes(googleResult)) { toast(message); return; }
    open();
    if (googleResult === "google-vinculado") status(message);
    else $("#auth-error").textContent = message;
  }
  $("#auth-google-name").addEventListener("submit", async event => {
    event.preventDefault(); if (busy || !googleSignup) return;
    busy = true; render(); $("#auth-error").textContent = "";
    try {
      const data = await accountRequest("auth/google/complete", {method:"POST", body:{username:$("#auth-google-username").value, favorites:$("#auth-google-import").checked ? [...store.state.favorites] : []}});
      googleSignup = null;
      await activate(data);
      $("#auth-dialog").close();
      toast("Cuenta creada con Google.");
    } catch (error) {
      $("#auth-error").textContent = error.message;
      if (error.status === 404) { googleSignup = null; }
    }
    finally { busy=false; render(); }
  });
  $("#auth-dialog").addEventListener("close", () => { if (googleSignup && !busy) { googleSignup = null; render(); } if (panel && !busy) { panel = ""; resetToken = ""; render(); } });
  // Forgotten password: always the same answer, whether or not the account exists.
  $("#auth-forgot-open").addEventListener("click", () => { panel = "forgot"; $("#auth-error").textContent = ""; $("#auth-forgot-status").textContent = "";
    $("#auth-forgot-login").value = $("#auth-username").value; render(); $("#auth-forgot-login").focus(); });
  $("#auth-forgot-back").addEventListener("click", () => { panel = ""; $("#auth-error").textContent = ""; render(); });
  $("#auth-forgot-form").addEventListener("submit", async event => {
    event.preventDefault(); if (busy) return;
    busy = true; render(); $("#auth-error").textContent = "";
    try {
      await accountRequest("auth/password/forgot", {method:"POST", body:{login:$("#auth-forgot-login").value, language:getLanguage()}});
      $("#auth-forgot-status").textContent = "Si existe una cuenta con ese nombre o email y tiene el email confirmado, te hemos enviado un enlace. Revisa también la carpeta de spam.";
    } catch (error) { $("#auth-error").textContent = error.message; }
    finally { busy = false; render(); }
  });
  $("#auth-reset-form").addEventListener("submit", async event => {
    event.preventDefault(); if (busy || !resetToken) return;
    busy = true; render(); $("#auth-error").textContent = "";
    try {
      const data = await accountRequest("auth/password/reset", {method:"POST", body:{token:resetToken, password:$("#auth-reset-password").value}});
      resetToken = ""; panel = ""; $("#auth-reset-password").value = "";
      await activate(data);
      $("#auth-dialog").close();
      toast("Contraseña cambiada. Ya has iniciado sesión.");
    } catch (error) { $("#auth-error").textContent = error.message; }
    finally { busy = false; render(); }
  });
  $("#auth-email-form").addEventListener("submit", async event => {
    event.preventDefault(); if (busy || !user) return;
    busy = true; render(); $("#auth-email-status").textContent = "";
    try {
      const data = await accountRequest("me/email", {method:"POST", csrf, body:{email:$("#auth-email-input").value, language:getLanguage()}});
      $("#auth-email-input").value = "";
      $("#auth-email-status").textContent = `Te hemos enviado un enlace a ${data.email}. Ábrelo para confirmarlo (revisa también la carpeta de spam).`;
    } catch (error) { $("#auth-email-status").textContent = error.message; }
    finally { busy = false; render(); }
  });
  $("#account-logout").addEventListener("click", logout);
  $("#auth-logout").addEventListener("click", logout);
  document.addEventListener("visibilitychange", () => {if (!document.hidden) refresh();});
  window.addEventListener("online", refresh);
  setInterval(refresh, 60000);
  render(); status("Comprobando si tienes una sesión abierta…");
  accountRequest("auth/session").then(data => { googleEnabled = Boolean(data.googleEnabled); mailEnabled = Boolean(data.mailEnabled); return data.user ? activate(data) : status("Modo invitado · Datos guardados en este navegador."); }).catch(error => {available=false; status(error.message);}).finally(() => {ready=true;render();afterGoogle();});
  // «Instalar robot» (cuentas de LIVE_ADMINS): un enlace de un solo uso al robot con su clave dentro; Tampermonkey lo
  // reconoce por terminar en .user.js y ofrece instalarlo. La clave nunca se muestra.
  $("#auth-robot-install")?.addEventListener("click", async () => {
    if (!confirmNewKey("browser")) return;
    const note = $("#auth-robot-status");
    note.textContent = "Preparando el robot…";
    try {
      const data = await accountRequest("robot/install", {method: "POST", csrf, body: {}});
      window.open(data.url, "_blank", "noopener");
      note.textContent = "Si Tampermonkey está instalado, te pedirá confirmar la instalación. Después abre la velada en UFC.com.";
    } catch (error) {
      note.textContent = error.message || "No se pudo preparar el robot.";
    }
  });
  // «Copiar el robot»: the same program, copied to the clipboard to paste in Tampermonkey (from the installed app,
  // links open inside its own window, where Tampermonkey cannot install).
  $("#auth-robot-copy")?.addEventListener("click", async () => {
    if (!confirmNewKey("browser")) return;
    const note = $("#auth-robot-status");
    note.textContent = "Preparando el robot…";
    try {
      const data = await accountRequest("robot/install", {method: "POST", csrf, body: {}});
      const response = await fetch(data.url, {cache: "no-store"});
      if (!response.ok) throw new Error("No se pudo descargar el robot.");
      await navigator.clipboard.writeText(await response.text());
      note.textContent = "Robot copiado. En Tampermonkey: «Crear un nuevo script», borra lo que aparece, pega (Ctrl+V) y guarda (Ctrl+S). No lo compartas: lleva tu clave.";
    } catch (error) {
      note.textContent = error.message || "No se pudo copiar el robot.";
    }
  });
  // «Tus robots»: what each running robot last reported (refreshed every 20 s while Tu cuenta is open). Built with
  // textContent: names come from the robots.
  const ago = seconds => seconds < 90 ? `hace ${Math.max(1, Math.round(seconds))} s` : seconds < 5400 ? `hace ${Math.round(seconds / 60)} min`
    : seconds < 172800 ? `hace ${Math.round(seconds / 3600)} h` : `hace ${Math.round(seconds / 86400)} días`;
  const line = (text, tone) => Object.assign(document.createElement("p"), {className: `robot-line${tone ? ` is-${tone}` : ""}`, textContent: text});
  const duration = seconds => seconds < 3600 ? `${Math.max(1, Math.round(seconds / 60))} min` : seconds < 86400 ? `${Math.round(seconds / 3600)} h`
    : `${Math.floor(seconds / 86400)} ${Math.floor(seconds / 86400) === 1 ? "día" : "días"}${Math.round(seconds % 86400 / 3600) ? ` ${Math.round(seconds % 86400 / 3600)} h` : ""}`;
  const gb = mb => (mb / 1024).toLocaleString("es-ES", {maximumFractionDigits: 1});
  const openLogs = new Set();   // Registers left open stay open across the 20-second refresh.
  const el = (tag, className, text) => Object.assign(document.createElement(tag), className ? {className} : {}, text === undefined ? {} : {textContent: text});
  // One robot: its state, its computer and what it last did, with «Reiniciar», «Quitar de la lista» and its log.
  function robotCard(robot, data) {
    const age = data.now - robot.lastSeen, pc = robot.kind === "pc", system = robot.system || {};
    const offline = pc && age > 400;   // A PC robot reports every 5 minutes (every minute during a card).
    const states = {siguiendo: ["Siguiendo la velada", "good"], esperando: ["En marcha", "good"], problema: ["Problema", "bad"], error: ["Error", "bad"]};
    const [label, tone] = !robot.keyCurrent ? ["Clave antigua", "bad"] : offline ? ["Sin conexión", "bad"]
      : pc ? (states[robot.state] || ["En marcha", "good"]) : ["Navegador", ""];
    const server = pc && (system.service === "systemd" || (system.os && !/windows/i.test(system.os)));
    const card = el("li", `robot-card${offline ? " is-offline" : ""}`);
    const head = el("div", "robot-head");
    head.append(el("strong", "robot-name", robot.name), el("span", `robot-pill${tone ? ` is-${tone}` : ""}`, label));
    card.append(head, el("p", "robot-line", [pc ? (server ? "Servidor" : "PC") : "Robot del navegador", system.os].filter(Boolean).join(" · ")));
    if (!robot.keyCurrent) card.append(line("Su clave ya no vale: pon en este equipo el archivo nuevo y ejecuta --instalar.", "bad"));
    else if (offline) card.append(line(`Último aviso ${ago(age)}. ${server ? "Mira el servidor (systemctl status ufcinfo-robot)." : "¿Está encendido ese equipo?"}`, "bad"));
    else if (robot.detail && pc) card.append(line(robot.detail, robot.state === "problema" || robot.state === "error" ? "bad" : ""));
    // The facts, as a list of name and value.
    const facts = [];
    if (robot.version) facts.push(["Versión", `${robot.version}${pc ? robot.version >= data.latestVersion ? " · al día" : ` · se actualizará sola a la ${data.latestVersion}` : ""}`]);
    else if (pc) facts.push(["Versión", "antigua: no se actualiza sola"]);
    facts.push(["Último aviso", ago(age)]);
    if (!offline && system.uptime !== undefined) facts.push(["En marcha desde hace", duration(system.uptime)]);
    if (system.hostUptime) facts.push(["Equipo encendido desde hace", duration(system.hostUptime)]);
    if (system.memTotal) facts.push(["Memoria libre", `${gb(system.memFree)} de ${gb(system.memTotal)} GB`]);
    if (system.diskTotal) facts.push(["Disco libre", `${gb(system.diskFree)} de ${gb(system.diskTotal)} GB`]);
    if (system.python) facts.push(["Python · Playwright", `${system.python}${system.playwright ? ` · ${system.playwright}` : ""}`]);
    facts.push(["Último envío de resultados", robot.lastSent ? ago(data.now - robot.lastSent) : "todavía ninguno"]);
    if (robot.check) facts.push(["Comprobación de UFC.com", `${robot.check.ok ? "✓" : "✗"} ${ago(data.now - robot.check.at)} · ${robot.check.detail || ""}`, robot.check.ok ? "good" : "bad"]);
    const list = el("dl", "robot-facts");
    for (const [name, value, factTone] of facts) {
      const row = el("div");
      row.append(el("dt", "", name), el("dd", factTone ? `is-${factTone}` : "", value));
      list.append(row);
    }
    card.append(list);
    if (pc && robot.checkRequested) card.append(line("Comprobación pedida: la hará en su próximo aviso (como mucho 5 minutos)."));
    if (pc && robot.restartRequested) card.append(line(robot.state === "siguiendo" ? "Reinicio pedido: se reiniciará al terminar la velada."
      : "Reinicio pedido: se reiniciará en su próximo aviso (como mucho 5 minutos)."));
    // Actions: restart a running PC robot; take an old one off the list.
    const actions = el("div", "robot-actions");
    if (pc && !offline && robot.keyCurrent) {
      const restart = el("button", "outline-button small", "Reiniciar");
      Object.assign(restart, {type: "button", disabled: robot.restartRequested});
      restart.addEventListener("click", () => robotAction("restart", robot.name, restart));
      actions.append(restart);
    }
    if (offline || !robot.keyCurrent || !pc) {
      const forget = el("button", "outline-button small", "Quitar de la lista");
      forget.type = "button";
      forget.addEventListener("click", () => window.confirm(`¿Quitar «${robot.name}» de la lista? Si sigue funcionando, volverá a aparecer en su próximo aviso.`)
        && robotAction("forget", robot.name, forget));
      actions.append(forget);
    }
    if (actions.childElementCount) card.append(actions);
    if (robot.log?.length) {
      const log = el("details", "robot-log");
      log.open = openLogs.has(robot.name);
      log.addEventListener("toggle", () => log.open ? openLogs.add(robot.name) : openLogs.delete(robot.name));
      log.append(el("summary", "", `Ver su registro (últimas ${robot.log.length} líneas)`), el("pre", "", robot.log.join("\n")));
      card.append(log);
    }
    return card;
  }
  async function robotAction(action, name, button) {
    button.disabled = true;
    try {
      await accountRequest(`robot/${action}`, {method: "POST", csrf, body: {name}});
    } catch (error) {
      $("#auth-robot-status").textContent = error.message || "No se pudo hacer.";
      button.disabled = false;
      return;
    }
    loadRobots();
  }
  // The main robot (your server, or the robot that works best): everything useful about it in one place.
  const facts = rows => {
    const list = el("dl", "robot-facts");
    for (const [name, value, tone] of rows) {
      if (value === undefined || value === null || value === "") continue;
      const row = el("div");
      row.append(el("dt", "", name), el("dd", tone ? `is-${tone}` : "", value));
      list.append(row);
    }
    return list;
  };
  const section = title => {
    const box = el("section", "robot-section");
    box.append(el("p", "robot-section-title", title));
    return box;
  };
  const folded = (key, title, ...content) => {
    const box = el("details", "robot-log");
    box.open = openLogs.has(key);
    box.addEventListener("toggle", () => box.open ? openLogs.add(key) : openLogs.delete(key));
    box.append(el("summary", "", title), ...content);
    return box;
  };
  const dateTime = time => new Date(time * 1000).toLocaleString("es-ES", {weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit"});
  function mainRobot(robot, data) {
    const age = data.now - robot.lastSeen, pc = robot.kind === "pc", system = robot.system || {};
    const offline = pc && age > 400;
    const states = {siguiendo: ["Siguiendo la velada", "good"], esperando: ["En marcha", "good"], problema: ["Problema", "bad"], error: ["Error", "bad"]};
    const [label, tone] = !robot.keyCurrent ? ["Clave antigua", "bad"] : offline ? ["Sin conexión", "bad"] : pc ? (states[robot.state] || ["En marcha", "good"]) : ["Navegador", ""];
    const server = pc && (system.service === "systemd" || (system.os && !/windows/i.test(system.os)));
    const card = el("div", `robot-main${offline ? " is-offline" : ""}`);
    const head = el("div", "robot-head");
    head.append(el("strong", "robot-name", robot.name), el("span", `robot-pill${tone ? ` is-${tone}` : ""}`, label));
    card.append(head, el("p", "robot-line", [pc ? (server ? "Tu servidor" : "PC") : "Robot del navegador", system.os, robot.address && `IP ${robot.address}`].filter(Boolean).join(" · ")));
    if (!robot.keyCurrent) card.append(line("Su clave ya no vale: pon en este equipo el archivo nuevo y vuelve a instalarlo.", "bad"));
    else if (offline) card.append(line(`No da señales desde ${ago(age).replace("hace ", "hace ")}. ${server ? "Entra al servidor y mira «systemctl status ufcinfo-robot», o pulsa Reiniciar cuando vuelva." : "¿Está encendido ese equipo?"}`, "bad"));
    else if (robot.detail) card.append(line(robot.detail, robot.state === "problema" || robot.state === "error" ? "bad" : ""));
    // Headline figures.
    const tiles = el("div", "robot-tiles");
    const tile = (value, name, toneTile) => { const t = el("div", `robot-tile${toneTile ? ` is-${toneTile}` : ""}`); t.append(el("strong", "", value), el("span", "", name)); tiles.append(t); };
    const availability = robot.availability;
    if (availability) tile(`${availability.day} %`, `conectado en 24 h · ${availability.week} % en 7 días`, availability.day >= 98 ? "good" : availability.day < 90 ? "bad" : "");
    tile(ago(age).replace("hace ", ""), "desde su último aviso", offline ? "bad" : "good");
    if (robot.version) tile(`v${robot.version}`, robot.version >= data.latestVersion ? "versión al día" : `se actualizará a la ${data.latestVersion}`, robot.version >= data.latestVersion ? "good" : "");
    if (system.latency !== undefined) tile(`${system.latency} ms`, "respuesta de CageInfo", system.latency > 3000 ? "bad" : "");
    card.append(tiles);
    // The last 24 hours, half an hour per bar.
    if (availability?.strip?.length) {
      const strip = el("div", "robot-strip");
      strip.setAttribute("role", "img");
      strip.setAttribute("aria-label", `Conectado el ${availability.day} % de las últimas 24 horas`);
      availability.strip.forEach((value, index) => {
        const bar = el("span", value === null ? "is-none" : value >= 0.99 ? "is-good" : value === 0 ? "is-bad" : "is-part");
        const from = new Date((data.now - (48 - index) * 1800) * 1000).toLocaleTimeString("es-ES", {hour: "2-digit", minute: "2-digit"});
        bar.title = `${from}: ${value === null ? "aún no estaba instalado" : `${Math.round(value * 100)} % conectado`}`;
        strip.append(bar);
      });
      const scale = el("div", "robot-strip-scale");
      scale.append(el("span", "", "hace 24 h"), el("span", "", "ahora"));
      card.append(strip, scale);
    }
    // Next card: when it starts and whether the robot can read its page.
    const next = data.nextCard, nextBox = section("PRÓXIMA VELADA");
    if (next) {
      const left = next.firstStart - data.now;
      nextBox.append(facts([
        ["Velada", next.title],
        ["Empieza", `${dateTime(next.firstStart)}${left > 0 ? ` (en ${duration(left)})` : " (en curso)"}`],
        ["Cartelera principal", dateTime(next.mainStart)],
        ["El robot la sigue", "desde 3 h antes del primer combate; lee los resultados cada 15 s"],
        ["Comprobación de UFC.com", robot.check ? `${robot.check.ok ? "✓" : "✗"} ${ago(data.now - robot.check.at)} · ${robot.check.detail || ""}${robot.checkSeconds ? ` · la página cargó en ${String(robot.checkSeconds).replace(".", ",")} s` : ""}` : "todavía no la ha hecho (la hace cada 2 h desde 8 h antes)", robot.check ? robot.check.ok ? "good" : "bad" : ""],
        ["Último envío de resultados", robot.lastSent ? ago(data.now - robot.lastSent) : "todavía ninguno"],
      ]));
    } else nextBox.append(line("No hay ninguna velada anunciada ahora mismo."));
    card.append(nextBox);
    // The computer.
    const computer = section(server ? "SERVIDOR" : "EQUIPO");
    computer.append(facts([
      ["Sistema", system.os],
      ["Procesador", system.cpus ? `${system.cpus} núcleos${system.load !== undefined ? ` · carga ${(system.load / 100).toLocaleString("es-ES", {maximumFractionDigits: 2})}` : ""}` : ""],
      ["Memoria libre", system.memTotal ? `${gb(system.memFree)} de ${gb(system.memTotal)} GB` : "", system.memTotal && system.memFree < 400 ? "bad" : ""],
      ["Disco libre", system.diskTotal ? `${gb(system.diskFree)} de ${gb(system.diskTotal)} GB` : "", system.diskTotal && system.diskFree < 2048 ? "bad" : ""],
      ["Robot en marcha desde hace", !offline && system.uptime !== undefined ? duration(system.uptime) : ""],
      ["Servidor encendido desde hace", system.hostUptime ? duration(system.hostUptime) : ""],
      ["Arranque automático", system.service === "systemd" ? "servicio ufcinfo-robot (se reinicia solo si falla)" : system.service === "windows" ? "con Windows" : ""],
      ["Python · Playwright · Chromium", [system.python, system.playwright, system.chromium].filter(Boolean).join(" · ")],
    ]));
    card.append(computer);
    if (pc && robot.checkRequested) card.append(line("Comprobación pedida: la hará en su próximo aviso (como mucho 5 minutos)."));
    if (pc && robot.restartRequested) card.append(line(robot.state === "siguiendo" ? "Reinicio pedido: se reiniciará al terminar la velada." : "Reinicio pedido: se reiniciará en su próximo aviso (como mucho 5 minutos)."));
    // Actions.
    const actions = el("div", "robot-actions");
    if (pc && robot.keyCurrent) {
      const check = el("button", "outline-button small", "Comprobar UFC.com ahora");
      Object.assign(check, {type: "button", disabled: robot.checkRequested || offline});
      check.addEventListener("click", async () => {
        check.disabled = true;
        try { await accountRequest("robot/check-now", {method: "POST", csrf, body: {}}); }
        catch (error) { $("#auth-robot-status").textContent = error.message || "No se pudo pedir la comprobación."; return; }
        loadRobots();
      });
      const restart = el("button", "outline-button small", "Reiniciar robot");
      Object.assign(restart, {type: "button", disabled: robot.restartRequested || offline});
      restart.addEventListener("click", () => window.confirm(`¿Reiniciar «${robot.name}»? Tarda unos segundos y vuelve solo.`) && robotAction("restart", robot.name, restart));
      actions.append(check, restart);
    }
    if (actions.childElementCount) card.append(actions);
    if (robot.log?.length) card.append(folded(`log:${robot.name}`, `Ver su registro (últimas ${robot.log.length} líneas)`, el("pre", "", robot.log.join("\n"))));
    if (server && robot.address) {
      const commands = [
        ["Entrar al servidor (desde PowerShell)", `ssh ubuntu@${robot.address}`],
        ["¿Está en marcha?", "systemctl status ufcinfo-robot"],
        ["Ver lo que hace en directo (Ctrl+C para salir)", "journalctl -u ufcinfo-robot -f"],
        ["Reiniciarlo", "sudo systemctl restart ufcinfo-robot"],
        ["Actualizar el sistema", "sudo apt update && sudo apt upgrade -y"],
      ];
      const list = el("dl", "robot-commands");
      for (const [name, command] of commands) {
        const row = el("div"), code = el("code", "", command), copy = el("button", "outline-button small", "Copiar");
        copy.type = "button";
        copy.addEventListener("click", async () => { try { await navigator.clipboard.writeText(command); copy.textContent = "Copiado"; } catch { copy.textContent = "No se pudo"; } setTimeout(() => { copy.textContent = "Copiar"; }, 2000); });
        const value = el("dd");
        value.append(code, copy);
        row.append(el("dt", "", name), value);
        list.append(row);
      }
      card.append(folded("ssh", "Entrar al servidor y comandos útiles", list,
        el("p", "data-note", "En OVH el usuario es «ubuntu». Si usas otro proveedor, cambia «ubuntu» por tu usuario.")));
    }
    return card;
  }
  let lastRobots = null;   // The latest «Tus robots» answer: the download buttons warn when they would cut robots off.
  // A new download replaces the key of that kind: every robot of that kind (yours and any copy you gave) stops working
  // until it gets the new file. Ask first when there are any.
  function confirmNewKey(kind) {
    const robots = (lastRobots?.robots || []).filter(r => r.kind === kind && r.keyCurrent);
    if (!robots.length) return true;
    const names = robots.map(r => r.name).join(", ");
    const one = robots.length === 1, type = kind === "pc" ? "PC" : "navegador";
    return window.confirm(`Al descargar un robot nuevo, ${one ? `tu robot de ${type} (${names}) dejará` : `tus ${robots.length} robots de ${type} (${names}) dejarán`} ` +
      `de funcionar hasta que ${one ? "le pongas" : "les pongas"} el archivo nuevo, también los que hayas pasado a otras personas.\n\n` +
      "Si solo quieres poner el robot en otro equipo, copia el archivo que ya tienes.\n\n¿Descargar uno nuevo de todos modos?");
  }
  async function loadRobots() {
    const box = $("#auth-robot-list");
    if (!box || $("#auth-robot").hidden || !$("#auth-dialog").open) return;
    try {
      const data = await accountRequest("robot/status", {}, []);
      lastRobots = data;
      // Working robots first and, among them, those on a server (the main one); then by last contact.
      const rank = r => (r.kind === "pc" && data.now - r.lastSeen > 400 ? 2 : 0) + (r.system?.service === "systemd" ? 0 : 1);
      const [main, ...others] = [...data.robots].sort((a, b) => rank(a) - rank(b) || b.lastSeen - a.lastSeen);
      const top = main ? [mainRobot(main, data)] : [line("Tu robot todavía no ha dado señales. Al arrancar, aparece aquí en unos minutos.", "bad")];
      const list = el("ul", "robot-cards");
      list.append(...others.map(robot => robotCard(robot, data)));
      const rest = others.length ? [folded("others", `Otros robots (${others.length})`, list)] : [];
      // Robot results against the official ones, for the cards of the last two weeks.
      const compared = (data.comparisons || []).map(c => {
        const item = document.createElement("li");
        item.className = "robot-card";
        item.append(Object.assign(document.createElement("p"), {className: "robot-name", textContent: `${c.title} · ${c.subtitle}`}),
          line(c.differences.length ? `${c.matched} de ${c.total} coinciden con los oficiales · ${c.differences.length} ${c.differences.length === 1 ? "diferencia" : "diferencias"}` : `${c.matched} de ${c.total} coinciden con los oficiales ✓`, c.differences.length ? "bad" : "good"));
        for (const d of c.differences) item.append(line(`${d.red} vs ${d.blue}: robot «${d.robot}», oficial «${d.official}»`, "bad"));
        return item;
      });
      const comparison = compared.length ? [Object.assign(document.createElement("p"), {className: "eyebrow robot-list-title", textContent: "ROBOT FRENTE A RESULTADOS OFICIALES"}),
        Object.assign(document.createElement("ul"), {className: "robot-cards"})] : [];
      if (compared.length) comparison[1].append(...compared);
      // A card about to start with no robot connected (the server also emails it once per card).
      const card = data.nextCard;
      const when = time => new Date(time * 1000).toLocaleTimeString("es-ES", {hour: "2-digit", minute: "2-digit"});
      const warning = card?.warning ? [line(`⚠ ${card.title} empieza a las ${when(card.firstStart)} y ningún robot está conectado. Revisa tu robot.`, "bad")] : [];
      // Robots still using a key replaced by a later download: they appear here instead of not at all.
      const rejected = (data.rejected || []).map(r => line(`«${r.name}» intentó conectarse ${ago(data.now - r.lastSeen)} con una clave antigua: pásale el archivo ${r.kind === "pc" ? "ufcinfo_robot.py" : "del robot"} que usan tus otros robots y que ejecute --instalar.`, "bad"));
      box.replaceChildren(...warning, ...top, ...rest, ...rejected, ...comparison);
    } catch (error) {
      box.replaceChildren(line(error.message || "No se pudo consultar el estado de los robots.", "bad"));
    }
  }
  setInterval(loadRobots, 20000);
  // «Enviarme un correo de prueba»: the warnings about robots and missing data go out the same way.
  $("#auth-robot-test-email")?.addEventListener("click", async event => {
    const button = event.currentTarget, note = $("#auth-robot-status");
    button.disabled = true;
    note.textContent = "Enviando el correo de prueba…";
    try {
      const data = await accountRequest("robot/test-email", {method: "POST", csrf, body: {}});
      note.textContent = `Correo enviado a ${data.to}. Si no lo ves en unos minutos, mira en spam y márcalo como «no es spam».`;
    } catch (error) {
      note.textContent = error.message || "No se pudo enviar el correo de prueba.";
    } finally {
      setTimeout(() => { button.disabled = false; }, 60000);
    }
  });
  // «Descargar robot para PC»: ufcinfo_robot.py with its own key (the browser robot keeps working).
  $("#auth-robot-pc")?.addEventListener("click", async () => {
    if (!confirmNewKey("pc")) return;
    const note = $("#auth-robot-status");
    note.textContent = "Preparando el robot para PC…";
    try {
      const data = await accountRequest("robot/install", {method: "POST", csrf, body: {kind: "pc"}});
      const link = Object.assign(document.createElement("a"), {href: data.url, download: "ufcinfo_robot.py"});
      document.body.append(link); link.click(); link.remove();
      note.textContent = "Descargado ufcinfo_robot.py. Muévelo a una carpeta y ejecuta en ella: python ufcinfo_robot.py --instalar. Si tienes el robot en otros equipos, su clave anterior deja de valer: copia este mismo archivo a todos. No lo compartas: lleva tu clave.";
    } catch (error) {
      note.textContent = error.message || "No se pudo preparar el robot.";
    }
  });
  return {notifyLocalChange};
}
