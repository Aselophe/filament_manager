// Caméra de l'imprimante (donnée par Home Assistant) : une image de temps en temps, et le direct quand on la touche.
import { hasWebrtc, playHls, playWebrtc } from "./camera-players.js";
import { fullIcon, fullView } from "./fullscreen.js";
import { h } from "./ui.js";

const STILL_EVERY_MS = 10_000;
const FAST_EVERY_MS = 1_000;
const RETRY_MS = 30_000;
const WEBRTC_MAX_MS = 20_000; // plus que l'attente du module ; au-delà, on essaie l'autre façon
const FIRST_FRAME_MS = 10_000; // une fois la réponse reçue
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

/** Compte les images montrées : l'horloge de la vidéo peut tourner sans image, surtout en WebRTC. */
function frameCounter(video) {
  if (!video.requestVideoFrameCallback) return () => video.getVideoPlaybackQuality?.().totalVideoFrames || video.currentTime;
  let count = 0;
  const next = () => { count++; video.requestVideoFrameCallback(next); };
  video.requestVideoFrameCallback(next);
  return () => count;
}
const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

/** Caméra : une image toutes les dix secondes tant qu'elle est affichée ; touchée, elle passe en direct, ou à défaut à une image
 *  par seconde, jusqu'à ce qu'on la touche de nouveau ou qu'on quitte la page.
 *  { el, start } : `start` après l'avoir mise dans la page. */
export function cameraView(url) {
  let running = false, mode = "still", turn = 0, timer = null, close = null, fail = null;
  let far = false, near = false; // WebRTC n'a pas marché ici : inutile de le faire attendre de nouveau ; ou il a bien marché
  let frames = () => 0, moved = 0; // images montrées par l'essai en cours, et quand la dernière est arrivée
  const label = h("span", {}, BADGES.still), time = h("span", { class: "num", "aria-hidden": "true", hidden: true });
  const img = h("img", { alt: "" });
  const newVideo = () => {
    const v = h("video", { muted: true, playsinline: true, hidden: true });
    v.muted = true; // l'attribut seul ne suffit pas pour démarrer sans toucher « lecture »
    return v;
  };
  let video = newVideo();
  const badge = h("span", { class: "camera-badge is-still" }, label, time);
  const button = h("button", { type: "button", class: "camera-view", onclick: () => (mode === "still" ? live() : stop()) }, img, video, badge);
  const text = h("p", { class: "hint", role: "status" }, "Caméra : chargement…");
  const fullButton = h("button", { type: "button", class: "camera-full", title: "Plein écran", "aria-label": "Voir la caméra en plein écran", onclick: full }, fullIcon());
  const frame = h("div", { class: "camera-frame", hidden: true }, button, fullButton);
  const el = h("div", { class: "live-camera", role: "group", "aria-label": "Caméra" }, frame, text);

  /** Plein écran : la caméra elle-même y va puis revient à sa place, sans se reconnecter. */
  function full() {
    const place = h("div", { class: "live-camera", style: { height: `${el.offsetHeight}px` } }); // la page ne bouge pas derrière
    const resume = () => { if (!video.hidden && video.paused) video.play().catch(() => {}); }; // déplacée, une vidéo peut s'arrêter
    el.replaceWith(place);
    fullView("Caméra", el, { wide: true, onclose: () => {
      if (!place.isConnected) return; // page quittée
      place.replaceWith(el);
      resume();
      setTimeout(() => fullButton.focus({ preventScroll: true })); // une fois la fenêtre fermée
    } });
    resume();
  }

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
    frame.hidden = false;
    if (mode === "still") show("still"); // efface « ne répond pas »
    again(mode === "fast" ? FAST_EVERY_MS : STILL_EVERY_MS);
  });
  img.addEventListener("error", () => {
    if (mode === "live" || mode === "stopped") return;
    if (mode === "starting") { again(STILL_EVERY_MS); return; } // le direct peut marcher quand même
    if (mode === "fast") stop(false);
    frame.hidden = true; // l'image d'avant ferait croire que la caméra marche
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
    let count = 0, seconds = 0;
    const watch = setInterval(() => {
      if (mine !== turn) { clearInterval(watch); return; }
      if (!el.isConnected || document.hidden) { stop(); return; }
      if (mode !== "live" && mode !== "stopped") return;
      if (video.paused) video.play().catch(() => {}); // la page a été redessinée
      const now = Date.now(), seen = frames();
      if (seen !== count) {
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
    const own = newVideo(); // une par essai : un essai abandonné qui se termine tard ne touche pas au suivant
    video.replaceWith(own);
    video = own;
    show("starting");
    const failed = fail = () => {
      if (over || mine !== turn) return;
      over = true;
      closeVideo();
      const steady = since && moved - since > STEADY_MS; // figée depuis : ne compte pas
      if (webrtc && steady) near = true;
      if (webrtc && !steady && !(near && tries)) { far = true; connect(mine, tries, false); return; }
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
    own.oncanplay = () => { if (!over && mine === turn && own.paused) own.play().catch(() => {}); }; // cachée jusque-là : ne démarre pas seule
    own.onplaying = () => {
      if (over || mine !== turn || since) return;
      since = moved = Date.now();
      frames = frameCounter(own);
      show("live");
    };
    try {
      const done = await (webrtc ? playWebrtc : playHls)(own, url, failed);
      if (over || mine !== turn) done();
      else {
        close = done;
        if (webrtc) setTimeout(() => { if (!since) failed(); }, FIRST_FRAME_MS);
      }
    } catch { failed(); }
  }
  return { el, start() { if (!running) { running = true; again(0); } } };
}
