// Fenêtres rapides d'une place d'AMS ou d'un support externe (accueil) : y mettre une bobine, la changer,
// la remettre au stock, la marquer terminée, retirer ce qui vient d'être imprimé. Sans quitter l'accueil.
import { api } from "./api.js";
import { grams } from "./format.js";
import { isPrinterLocation, loadLocations, locationLabel } from "./locations.js";
import { attempt, confirmBox, h, modal, swatch, toast } from "./ui.js";
import { icon } from "./icons.js";

const ring = (s, size = "sm") => h("span", { class: `ring ${size}`, style: `--p: ${Math.max(0, Math.min(100, s.percent || 0))}%` },
  swatch(s.color_hex, size === "sm" ? "" : "lg", s.translucent));

/** Bobines qu'on peut mettre dans une place : neuves et entamées, pas sorties ; entamées d'abord (à finir),
 *  puis même référence que la bobine actuelle, puis par nom. */
async function candidates(location, current) {
  const rows = await api.get("api/spools");
  const usable = rows.filter((s) => !s.exit_at && (s.status === "neuve" || s.status === "entamee") && s.location !== location);
  // rangées d'abord (pas déjà sur l'imprimante), puis entamées (à finir), puis même référence que l'actuelle
  const rank = (s) => (isPrinterLocation(s.location) ? 4 : 0) + (s.status === "entamee" ? 0 : 2)
    + (current && s.filament_id === current.filament_id ? 0 : 1);
  return usable.sort((a, b) => rank(a) - rank(b) || a.label.localeCompare(b.label, "fr") || a.id - b.id);
}

/** Où ranger une bobine qui quitte l'imprimante : Stock et les emplacements de stock (Paramètres > Mon
 *  installation). Une bobine vide ou une installation sans autre emplacement va au Stock sans question.
 *  Résout le code choisi, ou null si la fenêtre est fermée. */
async function chooseStorage(spool) {
  const places = (await loadLocations()).filter((l) => l.kind === "stock" || l.kind === "storage");
  if (spool.remaining_g <= 0 || places.length <= 1) return places[0]?.code || "STOCK";
  return modal(`Où ranger ${spool.label} ?`, (close) => h("div", { class: "sheet-body" },
    h("p", { class: "hint" }, `Il reste ${grams(spool.remaining_g)} (${spool.percent} %).`),
    h("div", { class: "store-choices" }, places.map((l) => h("button", { type: "button", class: "sheet-action store-choice",
      onclick: () => close(l.code) }, icon(l.kind === "stock" ? "bobines" : "accueil"), h("span", {}, l.label))))));
}

/** « Mettre une bobine » dans `slot` (vide ou à remplacer). Résout true si une bobine a été placée. */
export async function openLoadSheet(slot, current = null) {
  const list = await candidates(slot.location, current);
  return modal(current ? `Changer : ${slot.label}` : `Mettre une bobine : ${slot.label}`, (close) => {
    const results = h("ul", { class: "list pick-list" });
    const search = h("input", { type: "search", placeholder: "Rechercher (marque, couleur…)", "aria-label": "Rechercher une bobine",
      autocomplete: "off", oninput: () => draw() });
    function draw() {
      const words = search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
      const shown = list.filter((s) => words.every((w) => s.label.toLowerCase().includes(w)));
      results.replaceChildren(...(shown.length ? shown.map((s) => h("li", {},
        h("button", { type: "button", class: "row row-button pick-row", onclick: async () => {
          const place = current ? await chooseStorage(current) : null;
          if (current && !place) return; // fenêtre « Où ranger » fermée : rien ne change
          await attempt(async () => {
            if (current) await api.put(`api/spools/${current.id}/location`, { location: place });
            await api.put(`api/spools/${s.id}/location`, { location: slot.location });
            toast(current ? `${s.label} : ${slot.label} · l'ancienne rangée (${locationLabel(place)})` : `${s.label} : ${slot.label}`, "ok");
            close(true);
          });
        } },
        ring(s),
        h("span", { class: "row-main" },
          h("span", { class: "row-title" }, s.label),
          h("span", { class: "row-sub" }, `${s.status === "entamee" ? "Entamée" : "Neuve"} · ${grams(s.remaining_g)} · n° ${s.id}`)),
        h("span", { class: `loc-badge${isPrinterLocation(s.location) ? "" : " stock"}` }, locationLabel(s.location)))))
        : [h("li", { class: "muted empty-list" }, list.length ? "Aucune bobine ne correspond." : "Aucune bobine neuve ou entamée.")]));
    }
    draw();
    return h("div", { class: "sheet-body" },
      list.length > 5 ? search : null,
      current ? h("p", { class: "hint" }, `Ensuite, vous choisirez où ranger ${current.label}.`) : null,
      results,
      h("div", { class: "actions" }, h("a", { class: "btn small ghost", href: "#/bobine/nouvelle", onclick: () => close(false) },
        icon("ajouter"), "Nouvelle bobine")));
  });
}

/** Bobine présente dans `slot` : retirer ce qui est imprimé, changer, remettre au stock, terminer, fiche.
 *  Résout true si quelque chose a changé (l'accueil se redessine) ; « Changer de bobine » enchaîne sur la liste. */
export async function openSlotSheet(slot) {
  const choice = await slotMenu(slot);
  if (choice === "changer") return openLoadSheet(slot, slot.spool);
  return choice === true;
}

function slotMenu(slot) {
  const s = slot.spool;
  return modal(slot.label, (close) => {
    const act = (label, cls, ic, run) => h("button", { type: "button", class: `sheet-action ${cls}`, onclick: run },
      icon(ic), h("span", {}, label));
    const minus = (g) => h("button", { type: "button", class: "chip-btn", disabled: s.remaining_g <= 0,
      "aria-label": `Retirer ${g} g`, onclick: () => attempt(async () => {
        await api.post(`api/spools/${s.id}/remaining`, { mode: "net", value: Math.max(0, s.remaining_g - g) });
        toast(`−${g} g`, "ok");
        close(true);
      }) }, `−${g} g`);
    return h("div", { class: "sheet-body" },
      h("div", { class: "sheet-spool" }, ring(s, "md"),
        h("div", { class: "row-main" },
          h("span", { class: "row-title" }, s.label),
          h("span", { class: "row-sub" }, `${s.percent} % · ${grams(s.remaining_g)}`))),
      h("div", { class: "quick-minus" }, h("span", { class: "hint" }, "Imprimé :"), [50, 100, 250].map(minus)),
      h("div", { class: "sheet-actions" },
        act("Changer de bobine", "", "bobines", () => close("changer")),
        act("Ranger", "", "retirer", async () => {
          const place = await chooseStorage(s);
          if (!place) return;
          await attempt(async () => {
            await api.put(`api/spools/${s.id}/location`, { location: place });
            toast(`${slot.label} libéré : bobine rangée (${locationLabel(place)})`, "ok");
            close(true);
          });
        }),
        act("Terminée", "danger", "supprimer", async () => {
          if (!(await confirmBox("Marquer la bobine comme terminée ? Le restant passe à 0 g et la place se libère.", "Terminer"))) return;
          await attempt(async () => {
            await api.post(`api/spools/${s.id}/finish`, {});
            toast("Bobine terminée", "ok");
            close(true);
          });
        }),
        h("a", { class: "sheet-action", href: `#/bobine/${s.id}`, onclick: () => close(false) },
          icon("references"), h("span", {}, "Voir la fiche"))));
  });
}
