// Paramètres : seuil bas, regroupement par couleur, listes (matières, marques, fournisseurs,
// types de buse), sauvegarde et restauration.
import { api } from "../api.js";
import { dateTimeFr, grams } from "../format.js";
import { parseGrams } from "../parse.js";
import {
  attempt, confirmBox, field, formModal, go, h, numberInput, readNumber, toast,
} from "../ui.js";

// Chemin de la copie de sécurité de la dernière restauration (affiché après le rechargement de la page).
let lastSafetyCopy = null;

// Listes gérées : chemin d'API, titres et libellés ; `tare` = champ « support vide par défaut » (marques).
const LISTS = [
  { path: "api/materials", title: "Matières", what: "la matière", addLabel: "Nouvelle matière" },
  { path: "api/brands", title: "Marques", what: "la marque", addLabel: "Nouvelle marque", tare: true },
  { path: "api/suppliers", title: "Fournisseurs", what: "le fournisseur", addLabel: "Nouveau fournisseur" },
  { path: "api/nozzle-types", title: "Types de buse", what: "le type de buse", addLabel: "Nouveau type de buse" },
];

const TARE_LABEL = "Support vide par défaut (g)";

export async function render(root) {
  const app = await api.get("api/settings");
  const cards = await Promise.all(LISTS.map(listCard));
  const safetyCopies = await api.get("api/backup/safety-copies");
  root.append(
    h("div", { class: "page-head" }, h("h1", {}, "Paramètres")),
    rulesCard(app),
    ...cards,
    backupCard(safetyCopies));
}

// ---------- Règles ----------

function rulesCard(app) {
  const thresholdIn = numberInput(String(app.low_threshold_g), "100");
  const groupIn = h("input", { type: "checkbox", checked: app.group_by_color });
  return h("section", { class: "card" },
    h("h2", {}, "Règles"),
    h("form", {
      onsubmit: (e) => {
        e.preventDefault();
        attempt(async () => {
          const g = readNumber(thresholdIn, parseGrams, "Seuil bas");
          if (g === null || g < 0) throw new Error("Seuil bas : nombre de grammes positif attendu");
          const saved = await api.put("api/settings", { low_threshold_g: g, group_by_color: groupIn.checked });
          thresholdIn.value = String(saved.low_threshold_g);
          groupIn.checked = saved.group_by_color;
          toast("Paramètres enregistrés", "ok");
        });
      },
    },
    field("Seuil bas (g)", thresholdIn, "Les bobines dont le restant est inférieur ou égal sont signalées."),
    h("label", { class: "check" }, groupIn, "Regrouper par couleur pour le calcul des coûts"),
    h("p", { class: "hint" },
      "Coché : seules les bobines de même marque, modèle, matière, couleur et diamètre forment une même référence "
      + "pour la comptabilité « premier entré, premier sorti ». Décoché : la couleur n'est pas prise en compte. "
      + "Les chiffres sont recalculés aussitôt."),
    h("div", { class: "actions" }, h("button", { type: "submit", class: "btn primary" }, "Enregistrer"))));
}

// ---------- Listes ----------

async function listCard(def) {
  const list = h("ul", { class: "list" });

  async function refresh() {
    const items = await api.get(def.path);
    list.replaceChildren(...(items.length ? items.map(itemRow)
      : [h("li", { class: "muted empty-list" }, "Aucun élément.")]));
  }

  function itemRow(item) {
    const sub = def.tare
      ? (item.default_tare_g === null ? "Support vide par défaut : non renseigné"
        : `Support vide par défaut : ${grams(item.default_tare_g)}`)
      : null;
    return h("li", { class: "row item-row" },
      h("span", { class: "row-main" },
        h("span", { class: "row-title" }, item.name),
        sub ? h("span", { class: "row-sub" }, sub) : null),
      h("span", { class: "row-actions" },
        h("button", { type: "button", class: "btn small", onclick: () => edit(item) }, "Modifier"),
        h("button", { type: "button", class: "btn small danger", onclick: () => remove(item) }, "Supprimer")));
  }

  async function edit(item) {
    const nameIn = h("input", { type: "text", value: item.name, required: true });
    const tareIn = def.tare ? numberInput(item.default_tare_g ?? "", "") : null;
    const saved = await formModal(`Modifier ${def.what}`, [
      field("Nom", nameIn),
      tareIn ? field(TARE_LABEL, tareIn, "Vide = non renseigné") : null,
    ], () => api.put(`${def.path}/${item.id}`, body(nameIn, tareIn)));
    if (saved) {
      toast("Modification enregistrée", "ok");
      await attempt(refresh);
    }
  }

  async function remove(item) {
    if (!(await confirmBox(`Supprimer ${def.what} « ${item.name} » ?`, "Supprimer", true))) return;
    await attempt(async () => {
      await api.del(`${def.path}/${item.id}`);
      toast("Élément supprimé", "ok");
      await refresh();
    });
  }

  const nameIn = h("input", { type: "text", autocomplete: "off" });
  const tareIn = def.tare ? numberInput("", "") : null;
  const addForm = h("form", {
    class: "add-form",
    onsubmit: (e) => {
      e.preventDefault();
      attempt(async () => {
        await api.post(def.path, body(nameIn, tareIn));
        nameIn.value = "";
        if (tareIn) tareIn.value = "";
        toast("Élément ajouté", "ok");
        await refresh();
      });
    },
  },
  h("div", { class: "add-fields" },
    field(def.addLabel, nameIn),
    tareIn ? field(TARE_LABEL, tareIn) : null),
  h("button", { type: "submit", class: "btn" }, "Ajouter"));

  await refresh();
  return h("section", { class: "card" }, h("h2", {}, def.title), list, addForm);
}

/** Corps complet attendu par POST/PUT (les PUT remplacent tout). */
function body(nameIn, tareIn) {
  const name = nameIn.value.trim();
  if (!name) throw new Error("Le nom ne peut pas être vide");
  if (!tareIn) return { name };
  const tare = readNumber(tareIn, parseGrams, "Support vide");
  if (tare !== null && tare < 0) throw new Error("Support vide : nombre de grammes positif attendu");
  return { name, default_tare_g: tare };
}

// ---------- Sauvegarde ----------

/** Taille de fichier lisible : « 850 o », « 12.4 Ko », « 3.1 Mo ». */
function fileSize(bytes) {
  if (bytes < 1024) return `${bytes} o`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} Ko`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} Mo`;
}

/** Copies de sécurité écrites avant les restaurations (les 5 plus récentes), à télécharger. */
function safetyCopiesBlock(copies) {
  return h("div", { class: "safety-copies" },
    h("h3", {}, "Copies de sécurité"),
    h("p", { class: "hint" },
      "Avant chaque restauration, les données remplacées sont copiées ici. Les 5 plus récentes sont conservées."),
    h("ul", { class: "list" }, copies.length
      ? copies.map((c) => h("li", { class: "row item-row" },
        h("span", { class: "row-main" },
          h("span", { class: "row-title" }, `Copie du ${dateTimeFr(c.date)}`),
          h("span", { class: "row-sub" }, `${c.name} · ${fileSize(c.size)}`)),
        h("span", { class: "row-actions" },
          h("a", { class: "btn small", href: `api/backup/safety-copies/${encodeURIComponent(c.name)}`, download: "" },
            "Télécharger"))))
      : [h("li", { class: "muted empty-list" }, "Aucune copie de sécurité.")]));
}

function backupCard(safetyCopies) {
  const restored = lastSafetyCopy;
  lastSafetyCopy = null;
  const fileIn = h("input", { type: "file", accept: ".zip,application/zip", class: "visually-hidden",
    onchange: async () => {
      const file = fileIn.files[0];
      fileIn.value = "";
      if (!file) return;
      const ok = await confirmBox(
        "Toutes les données actuelles seront remplacées. Une copie de sécurité est conservée.",
        "Restaurer", true);
      if (!ok) return;
      await attempt(async () => {
        const r = await api.upload("api/backup", file);
        lastSafetyCopy = r.safety_copy;
        toast("Sauvegarde restaurée", "ok");
        go("#/parametres"); // recharge la page avec les données restaurées
      });
    } });
  return h("section", { class: "card" },
    h("h2", {}, "Sauvegarde"),
    h("p", {}, "Archive complète : données et photos. Les sauvegardes de Home Assistant incluent aussi ces données."),
    restored ? h("p", { class: "ok-box" },
      "Restauration terminée. Copie de sécurité des données remplacées : ",
      h("strong", {}, restored), " (à télécharger ci-dessous).") : null,
    h("div", { class: "actions wrap" },
      h("a", { class: "btn primary", href: "api/backup", download: "" }, "Télécharger une sauvegarde"),
      h("label", { class: "btn" }, fileIn, "Restaurer une sauvegarde")),
    safetyCopiesBlock(safetyCopies));
}
