// Les deux façons de lire la caméra en direct. Chacune : (video, url, failed) => de quoi l'arrêter. `failed` : appelé si la lecture s'arrête pour de bon.
import { api } from "./api.js";
import { h } from "./ui.js";

const GATHER_MAX_MS = 2_000;
const ALIVE_MS = 5_000; // sans nouvelles pendant trente secondes, le module ferme la caméra

export const hasWebrtc = () => typeof RTCPeerConnection === "function";

/** WebRTC, comme l'interface de Home Assistant : presque sans retard, la vidéo ne passe pas par le module. */
export async function playWebrtc(video, url, failed) {
  const { configuration } = await api.get(`${url}/webrtc`);
  const peer = new RTCPeerConnection(configuration);
  let session = null, timer = null, over = false, known = 0;
  const stop = () => {
    over = true;
    clearTimeout(timer);
    peer.close();
    video.srcObject = null;
    if (session) api.del(`${url}/webrtc/${session}`).catch(() => {});
  };
  const add = async (candidates) => {
    for (const c of candidates.slice(known)) await peer.addIceCandidate(c).catch(() => {}); // une adresse illisible n'empêche pas les autres
    known = candidates.length;
  };
  const listen = (ms) => {
    timer = setTimeout(async () => {
      try {
        const { candidates } = await api.get(`${url}/webrtc/${session}`);
        if (!over) await add(candidates);
      } catch (e) {
        if (e.status === 404 && !over) { failed(); return; }
      }
      if (!over) listen(Math.min(ms * 2, ALIVE_MS));
    }, ms);
  };
  peer.ontrack = (e) => {
    video.srcObject = new MediaStream([e.track]);
    video.play().catch(() => {});
  };
  peer.onconnectionstatechange = () => { if (peer.connectionState === "failed") failed(); };
  try {
    peer.addTransceiver("video", { direction: "recvonly" });
    await peer.setLocalDescription(await peer.createOffer());
    await new Promise((done) => { // les adresses du navigateur partent avec l'offre
      setTimeout(done, GATHER_MAX_MS);
      const check = () => { if (peer.iceGatheringState === "complete") done(); };
      peer.onicegatheringstatechange = check;
      check();
    });
    const found = await api.post(`${url}/webrtc`, { offer: peer.localDescription.sdp });
    session = found.session;
    await peer.setRemoteDescription({ type: "answer", sdp: found.answer });
    await add(found.candidates);
    listen(500);
  } catch (e) {
    stop();
    throw e;
  }
  return stop;
}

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

/** HLS, relayé par le module : marche aussi de loin, avec de six à vingt secondes de retard. */
export async function playHls(video, url, failed) {
  const { url: found } = await api.post(`${url}/stream`);
  const stream = new URL(found, document.baseURI).href;
  const Hls = await loadHls();
  if (Hls.isSupported()) {
    const hls = new Hls({ enableWorker: false });
    hls.on(Hls.Events.ERROR, (_, d) => { if (d.fatal) failed(); });
    hls.loadSource(stream);
    hls.attachMedia(video);
    video.play().catch(() => {});
    return () => hls.destroy();
  }
  video.onerror = failed; // iPhone : lit ce format sans aide
  video.src = stream;
  video.play().catch(() => {}); // il ne charge rien avant
  return () => { video.onerror = null; video.removeAttribute("src"); video.load(); };
}
