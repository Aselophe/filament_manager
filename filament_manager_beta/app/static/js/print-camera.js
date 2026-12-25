// Caméra de l'imprimante (donnée par Home Assistant) : une image de temps en temps, et le direct quand on la touche.
import { hasWebrtc, playHls, playWebrtc } from "./camera-players.js";
import { h } from "./ui.js";

const STILL_EVERY_MS = 10_000;
const FAST_EVERY_MS = 1_000;
const RETRY_MS = 30_000;
const WEBRTC_MAX_MS = 15_000; // au-delà, on essaie l'autre façon
const HLS_MAX_MS = 40_000; // l'imprimante met parfois du temps à ouvrir sa caméra
const STOPPED_MS = 3_000; // sans nouvelle image : arrêtée, et dite telle
const GIVE_UP_MS = 12_000; // puis nouvelle connexion
const WATCH_MS = 1_000;
const STEADY_MS = 10_000; // un direct coupé après ce temps est redemandé, pendant une minute
const RETRIES = 12;
const RETRY_LIVE_MS = 5_000;

const BADGES = { still: "Voir en direct", starting: "Connexion au direct…", live: "En direct", stopped: "Image arrêtée", fast: "Images rapprochées" };
const HINTS = { still: "Photo reprise toutes les 10 secondes. Touchez-la pour voir la vidéo.",
  starting: "La caméra s'ouvre : cela prend quelques secondes.",
  live: "Tant que le temps avance, c'est la vidéo en direct. Touchez l'image pour arrêter.",
  stopped: "La vidéo n'avance plus. Nouvelle connexion dans quelques secondes…",
  fast: "Le direct ne marche pas avec cette caméra : une image par seconde environ. Touchez l'image pour arrêter." };

/** Nombre d'images montrées : seul signe sûr que la vidéo avance (l'horloge d'un direct peut tourner sans image). */
const frames = (video) => video.getVideoPlaybackQuality?.().totalVideoFrames || video.currentTime;
const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

/** Caméra : une image toutes les dix secondes tant qu'elle est affichée ; touchée, elle passe en direct, ou à défaut à une image
 *  par seconde, jusqu'à ce qu'on la touche de nouveau ou qu'on quitte la page.
 *  { el, start } : `start` après l'avoir mise dans la page. */
export function cameraView(url) {
  let running = false, mode = "still", turn = 0, timer = null, close = null, fail = null;
  let far = false; // WebRTC n'a pas marché ici : inutile de le faire attendre de nouveau
  const label = h("span", {}, BADGES.still), time = h("span", { class: "num", "aria-hidden": "true", hidden: true });
  const img = h("img", { alt: "" });
  const video = h("video", { muted: true, playsinline: true, hidden: true });
  video.muted = true; // l'attribut seul ne suffit pas pour démarrer sans toucher « lecture »
  const badge = h("span", { class: "camera-badge is-still" }, label, time);
  const button = h("button", { type: "button", class: "camera-view", hidden: true, onclick: () => (mode === "still" ? live() : stop()) }, img, video, badge);
  const text = h("p", { class: "hint", role: "status" }, "Caméra : chargement…");
  const el = h("div", { class: "live-camera", role: "group", "aria-label": "Caméra" }, button, text);

  function show(next) {
    mode = next;
    label.textContent = BADGES[mode];
    time.hidden = mode !== "live";
    badge.className = `camera-badge is-${mode}`;
    const playing = mode === "live" || mode === "stopped";
    video.hidden = !playing && mode !== "starting"; // pendant l'ouverture : là, mais transparente, sinon elle ne se charge pas partout
    video.classList.toggle("opening", mode === "starting");
    img.hidden = playing;
    if (text.textContent !== HINTS[mode]) text.textContent = HINTS[mode]; // sinon relu à voix haute à chaque image
    text.hidden = false;
  }
  const again = (ms) => { clearTimeout(timer); timer = setTimeout(next, ms); };
  function next() {
    if (!el.isConnected) { running = false; return; } // autre page, ou impression finie
    if (mode === "live" || mode === "stopped") return;
    if (document.hidden) { again(STILL_EVERY_MS); return; }
    img.src = `${url}?t=${Date.now()}`;
  }
  img.addEventListener("load", () => {
    button.hidden = false;
    if (mode === "still") show("still"); // efface « ne répond pas »
    again(mode === "fast" ? FAST_EVERY_MS : STILL_EVERY_MS);
  });
  img.addEventListener("error", () => {
    if (mode === "live" || mode === "stopped") return;
    if (mode === "starting") { again(STILL_EVERY_MS); return; } // le direct peut marcher quand même
    if (mode === "fast") stop(false);
    button.hidden = true; // l'image d'avant ferait croire que la caméra marche
    text.textContent = "La caméra ne répond pas pour l'instant.";
    again(RETRY_MS);
  });

  function closeVideo() {
    close?.();
    close = fail = null;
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
    let count = 0, moved = 0, seconds = 0;
    const watch = setInterval(() => {
      if (mine !== turn) { clearInterval(watch); return; }
      if (!el.isConnected || document.hidden) { stop(); return; }
      if (mode !== "live" && mode !== "stopped") { count = moved = 0; return; }
      if (video.paused) video.play().catch(() => {}); // la page a été redessinée
      const now = Date.now(), seen = frames(video);
      if (seen !== count || !moved) {
        count = seen;
        moved = now;
        if (mode === "stopped") show("live");
        time.textContent = clock(++seconds);
      } else if (now - moved >= GIVE_UP_MS) fail?.();
      else if (now - moved >= STOPPED_MS && mode === "live") show("stopped");
    }, WATCH_MS);
    time.textContent = clock(0);
    connect(mine);
  }
  /** Ouvre le direct, tant que `mine` est le dernier geste : WebRTC, sinon HLS, sinon une image par seconde.
   *  `tries` : essais qui restent après une coupure. */
  async function connect(mine, tries = 0, webrtc = !far && hasWebrtc()) {
    let over = false, since = null;
    show("starting");
    const failed = fail = () => {
      if (over || mine !== turn) return;
      over = true;
      closeVideo();
      const steady = since && Date.now() - since > STEADY_MS;
      if (webrtc && !steady) { far = true; connect(mine, tries, false); return; }
      const left = steady ? RETRIES : tries; // il marchait : Home Assistant redémarre peut-être
      if (left) {
        show("starting");
        setTimeout(() => { if (mine === turn) connect(mine, left - 1); }, RETRY_LIVE_MS);
        return;
      }
      far = false; // rien ne marche : tout essayer la prochaine fois
      show("fast");
      again(0);
    };
    setTimeout(() => { if (!since) failed(); }, webrtc ? WEBRTC_MAX_MS : HLS_MAX_MS);
    video.oncanplay = () => { if (mine === turn && video.paused) video.play().catch(() => {}); }; // cachée jusque-là : ne démarre pas seule
    video.onplaying = () => { if (!over && mine === turn && !since) { since = Date.now(); show("live"); } };
    try {
      const done = await (webrtc ? playWebrtc : playHls)(video, url, failed);
      if (over || mine !== turn) done();
      else close = done;
    } catch { failed(); }
  }
  return { el, start() { if (!running) { running = true; again(0); } } };
}
