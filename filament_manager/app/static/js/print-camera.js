// Caméra de l'imprimante (donnée par Home Assistant) : une image de temps en temps, et le direct quand on la touche.
import { api } from "./api.js";
import { h } from "./ui.js";

const STILL_EVERY_MS = 10_000;
const FAST_EVERY_MS = 1_000;
const RETRY_MS = 30_000;
const START_MAX_MS = 40_000; // l'imprimante met parfois du temps à ouvrir sa caméra
const WATCH_MS = 1_000;
const STEADY_MS = 10_000; // un direct coupé après ce temps est redemandé, pendant une minute
const RETRIES = 12;
const RETRY_LIVE_MS = 5_000;

const BADGES = { still: "Voir en direct", starting: "Connexion au direct…", live: "En direct", fast: "Images rapprochées" };
const HINTS = { starting: "La caméra s'ouvre : cela prend quelques secondes.", live: "Quelques secondes de retard. Touchez l'image pour arrêter.",
  fast: "Le direct ne marche pas avec cette caméra : une image par seconde environ. Touchez l'image pour arrêter." };

let hlsLoading = null;

/** Charge static/vendor/hls.light.min.js (UMD, définit window.Hls) une seule fois. */
function loadHls() {
  hlsLoading ||= new Promise((resolve, reject) => {
    const script = h("script", { src: "static/vendor/hls.light.min.js" });
    script.addEventListener("load", () => resolve(window.Hls));
    script.addEventListener("error", () => { hlsLoading = null; script.remove(); reject(new Error("Lecteur vidéo introuvable")); });
    document.head.append(script);
  });
  return hlsLoading;
}

/** Lit le flux dans `video` ; rend de quoi l'arrêter. `failed` : appelé si la lecture s'arrête pour de bon. */
async function play(video, url, failed) {
  const Hls = await loadHls();
  if (Hls.isSupported()) {
    // Home Assistant annonce ses morceaux d'une seconde : sans eux, la vidéo se fige entre deux segments
    const hls = new Hls({ enableWorker: false, lowLatencyMode: true });
    hls.on(Hls.Events.ERROR, (_, d) => { if (d.fatal) failed(); });
    hls.loadSource(url);
    hls.attachMedia(video);
    video.play().catch(() => {});
    return () => hls.destroy();
  }
  video.onerror = failed; // iPhone : lit ce format sans aide
  video.src = url;
  video.play().catch(() => {}); // il ne charge rien avant
  return () => { video.onerror = null; video.removeAttribute("src"); video.load(); };
}

/** Caméra : une image toutes les dix secondes tant qu'elle est affichée ; touchée, elle passe en direct, ou à défaut à une image
 *  par seconde, jusqu'à ce qu'on la touche de nouveau ou qu'on quitte la page.
 *  { el, start } : `start` après l'avoir mise dans la page. */
export function cameraView(url) {
  let running = false, mode = "still", turn = 0, timer = null, close = null;
  const img = h("img", { alt: "" });
  const video = h("video", { muted: true, playsinline: true, hidden: true });
  video.muted = true; // l'attribut seul ne suffit pas pour démarrer sans toucher « lecture »
  const badge = h("span", { class: "camera-badge is-still" }, BADGES.still);
  const button = h("button", { type: "button", class: "camera-view", hidden: true, onclick: () => (mode === "still" ? live() : stop()) }, img, video, badge);
  const text = h("p", { class: "hint", role: "status" }, "Caméra : chargement…");
  const el = h("div", { class: "live-camera", role: "group", "aria-label": "Caméra" }, button, text);

  function show(next) {
    mode = next;
    badge.textContent = BADGES[mode];
    badge.className = `camera-badge is-${mode}`;
    video.hidden = mode !== "live" && mode !== "starting"; // pendant l'ouverture : là, mais transparente, sinon elle ne se charge pas partout
    video.classList.toggle("opening", mode === "starting");
    img.hidden = mode === "live";
    text.textContent = HINTS[mode] || "";
    text.hidden = !HINTS[mode];
  }
  const again = (ms) => { clearTimeout(timer); timer = setTimeout(next, ms); };
  function next() {
    if (!el.isConnected) { running = false; return; } // autre page, ou impression finie
    if (mode === "live") return;
    if (document.hidden) { again(STILL_EVERY_MS); return; }
    img.src = `${url}?t=${Date.now()}`;
  }
  img.addEventListener("load", () => {
    button.hidden = false;
    if (mode === "still") text.hidden = true;
    again(mode === "fast" ? FAST_EVERY_MS : STILL_EVERY_MS);
  });
  img.addEventListener("error", () => {
    if (mode === "live") return;
    if (mode === "starting") { again(STILL_EVERY_MS); return; } // le direct peut marcher quand même
    if (mode === "fast") stop(false);
    button.hidden = true; // l'image d'avant ferait croire que la caméra marche
    text.hidden = false;
    text.textContent = "La caméra ne répond pas pour l'instant.";
    again(RETRY_MS);
  });

  function closeVideo() {
    close?.();
    close = null;
  }
  function stop(refresh = true) {
    turn++;
    closeVideo();
    show("still");
    if (!el.isConnected) { clearTimeout(timer); running = false; } // `start` la relancera si elle revient
    else if (refresh) again(0);
  }
  function live() {
    const mine = ++turn;
    const watch = setInterval(() => {
      if (mine !== turn) clearInterval(watch);
      else if (!el.isConnected || document.hidden) stop();
      else if (mode === "live" && video.paused) video.play().catch(() => {}); // la page a été redessinée
    }, WATCH_MS);
    connect(mine);
  }
  /** Demande le flux et le lit, tant que `mine` est le dernier geste ; `tries` : essais qui restent après une coupure. */
  async function connect(mine, tries = 0) {
    let over = false, since = null;
    show("starting");
    const failed = () => {
      if (over || mine !== turn) return;
      over = true;
      closeVideo();
      const left = since && Date.now() - since > STEADY_MS ? RETRIES : tries; // il marchait : Home Assistant redémarre peut-être
      if (left) {
        show("starting");
        setTimeout(() => { if (mine === turn) connect(mine, left - 1); }, RETRY_LIVE_MS);
        return;
      }
      show("fast");
      again(0);
    };
    setTimeout(() => { if (!since) failed(); }, START_MAX_MS);
    video.oncanplay = () => { if (mine === turn && video.paused) video.play().catch(() => {}); }; // cachée jusque-là : ne démarre pas seule
    video.onplaying = () => { if (!over && mine === turn && !since) { since = Date.now(); show("live"); } };
    try {
      const { url: stream } = await api.post(`${url}/stream`);
      if (over || mine !== turn) return;
      const done = await play(video, new URL(stream, document.baseURI).href, failed);
      if (over || mine !== turn) done();
      else close = done;
    } catch { failed(); }
  }
  return { el, start() { if (!running) { running = true; again(0); } } };
}
