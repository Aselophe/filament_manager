// Accès à l'API. Chemins relatifs (« api/... ») : l'application est servie sous le préfixe Ingress.

async function send(method, path, init) {
  let r;
  try {
    r = await fetch(path, { method, ...init });
  } catch {
    throw new Error("Serveur injoignable");
  }
  const text = await r.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  if (!r.ok) {
    const detail = data && typeof data.detail === "string" ? data.detail : `Erreur ${r.status}`;
    const err = new Error(detail);
    err.status = r.status;
    throw err;
  }
  return data;
}

function json(method, path, body) {
  if (body === undefined) return send(method, path, {});
  return send(method, path, { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

export const api = {
  get: (path) => json("GET", path),
  post: (path, body) => json("POST", path, body),
  put: (path, body) => json("PUT", path, body),
  del: (path) => json("DELETE", path),
  upload(path, file) {
    const form = new FormData();
    form.append("file", file);
    return send("POST", path, { body: form });
  },
};
