// Paramètres > Historique et images : place prise, durée de conservation des impressions et de leurs images, tout vider.
import { api } from "../api.js";
import { dateFr, fileSize } from "../format.js";
import { printCount } from "../print-results.js";
import { attempt, confirmBox, field, h, select, setText, toast, whileBusy } from "../ui.js";

const HISTORY = [["tout", "Tout garder"], ["24", "2 ans"], ["12", "1 an"], ["6", "6 mois"], ["3", "3 mois"], ["1", "1 mois"]];

// Règle des images -> [libellé, libellé du nombre, nombres possibles, explication]
const months = (n) => (n === 12 ? "1 an" : `${n} mois`);
const RULES = {
  auto: ["Automatiquement (conseillé)", null, null,
    () => "Une image est gardée jusqu'à ce que la bobine soit finie. Les 30 dernières restent toujours, au cas où une bobine serait marquée finie par erreur ; 300 au plus."],
  finie: ["Dès que la bobine est finie", null, null, () => "Une bobine finie perd ses images dans l'heure."],
  bobines: ["Après plusieurs bobines finies", "Bobines finies gardées", [[3, "Les 3 dernières"], [2, "Les 2 dernières"], [5, "Les 5 dernières"], [10, "Les 10 dernières"]],
    (n) => `Les ${n} dernières bobines finies gardent leurs images, comme celles qui servent encore.`],
  mois: ["Après une période", "Garder les images", [6, 1, 3, 12].map((n) => [n, months(n)]),
    () => "Les images plus anciennes sont effacées, que la bobine soit finie ou non."],
  mo: ["Quand elles prennent trop de place", "Place maximale", [50, 10, 20, 100].map((n) => [n, `${n} Mo`]),
    () => "Les dernières images sont gardées, les plus anciennes laissent la place."],
};

export const pictureCount = (n) => (n === 1 ? "1 image" : `${n} images`);

/** « mois-6 » -> ["mois", 6] ; « auto » -> ["auto", null] */
export function splitRule(value) {
  const [kind, n] = value.split("-");
  return [kind, n ? Number(n) : null];
}

const ruleValue = (kind, n) => (n === null ? kind : `${kind}-${n}`);
const byNumber = (options) => [...options].sort((a, b) => a[0] - b[0]);

const NOT_IN_COPY = "Êtes-vous sûr ? Les images effacées ne reviendront pas, même avec une sauvegarde.";

export async function storageCard() {
  let state = await api.get("api/prints/storage");
  const figures = h("div", { class: "storage-figures" });
  const tile = (value, label) => h("div", { class: "storage-figure" }, h("strong", { class: "num" }, value), h("span", { class: "muted" }, label));

  // ---- images
  const ruleSel = select(Object.entries(RULES).map(([k, [label]]) => [k, label]), "auto");
  const numberHolder = h("div", {});
  const ruleHint = h("p", { class: "hint" });
  const clear = h("button", { type: "button", class: "btn danger", onclick: async () => {
    const { clearable: n, clearable_bytes: bytes } = state.images;
    if (!(await confirmBox(`Effacer ${pictureCount(n)} (${fileSize(bytes)}) ? Vos impressions, leurs grammes et vos statistiques restent.`,
      "Vider les images", true, NOT_IN_COPY))) return;
    await whileBusy([clear], async () => {
      state = await api.del("api/prints/storage/pictures");
      toast("Images effacées", "ok");
    });
    draw();
  } });
  const clearHint = h("p", { class: "hint" });

  /** Enregistre une règle d'images ; demande d'abord si des images partent tout de suite. */
  async function chooseRule(value) {
    const { count, bytes } = state.pictures_erases[value];
    if (!count || await confirmBox(`Ce choix efface maintenant ${pictureCount(count)} (${fileSize(bytes)}). Vos impressions, leurs grammes et vos statistiques restent.`,
      "Effacer", true, NOT_IN_COPY)) await save({ pictures: value });
    draw(); // refusé ou en échec : l'ancien choix revient
  }
  ruleSel.addEventListener("change", () => {
    const options = RULES[ruleSel.value][2];
    chooseRule(ruleValue(ruleSel.value, options ? options[0][0] : null));
  });

  // ---- historique
  const historySel = select(HISTORY, "tout");
  const historyHint = h("p", { class: "hint" });
  historySel.addEventListener("change", async () => {
    const value = historySel.value, count = state.history_erases[value];
    if (!count || await confirmBox(`Ce choix efface maintenant ${printCount(count)} de l'historique, avec leurs images et leurs chiffres de réussies et de ratées. Vos bobines, leur restant et vos dépenses ne changent pas.`,
      "Effacer", true, "Êtes-vous sûr ? Une copie de sécurité est faite d'abord, sans les images : Paramètres, Sauvegarde.")) await save({ history: value });
    draw();
  });

  const save = (choice) => attempt(async () => {
    state = await api.put("api/prints/storage", choice);
    toast("Paramètres enregistrés", "ok");
  });

  function draw() {
    const { prints, images } = state;
    figures.replaceChildren(
      tile(String(prints.count), prints.count ? `${prints.count === 1 ? "impression" : "impressions"} depuis le ${dateFr(prints.since)}` : "impression"),
      tile(fileSize(images.bytes), pictureCount(images.count)));
    const [kind, n] = splitRule(state.pictures);
    const [, label, options, about] = RULES[kind];
    ruleSel.value = kind;
    numberHolder.replaceChildren();
    if (options) {
      const numberSel = select(byNumber(options), n, { onchange: () => chooseRule(ruleValue(kind, numberSel.value)) });
      numberHolder.append(field(label, numberSel));
    }
    setText(ruleHint, about(n));
    clear.disabled = !images.clearable;
    setText(clear, images.clearable ? `Vider les images · ${fileSize(images.clearable_bytes)}` : "Vider les images");
    const waiting = images.count - images.clearable;
    setText(clearHint, waiting ? "Les images des impressions à valider restent, pour les reconnaître." : "");
    clearHint.hidden = !waiting;
    historySel.value = state.history;
    setText(historyHint, state.history === "tout" ? "Rien n'est effacé."
      : "Les impressions plus anciennes sont effacées, avec leurs images et leurs chiffres de réussies et de ratées. Vos bobines, leur restant et vos dépenses ne changent pas.");
  }
  draw();
  return h("section", { class: "card storage" },
    h("h2", {}, "Historique et images"),
    figures,
    h("h3", {}, "Images des pièces"),
    field("Les effacer", ruleSel), numberHolder, ruleHint,
    h("div", { class: "actions" }, clear), clearHint,
    h("h3", {}, "Historique et statistiques"),
    field("Garder", historySel), historyHint);
}
