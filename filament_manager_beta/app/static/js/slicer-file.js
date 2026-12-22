// Filament d'une impression, lu dans le fichier du logiciel d'impression : .gcode (Bambu Studio, OrcaSlicer, PrusaSlicer,
// SuperSlicer, Cura, Simplify3D), .gcode.3mf et .bgcode. Tout se passe dans le navigateur : le fichier n'est jamais envoyé.

const EDGE = 512 * 1024; // début et fin d'un .gcode : les chiffres y sont, même si le fichier pèse des centaines de Mo
const UNREADABLE = "Fichier illisible : il est peut-être abîmé";
const NOTHING = "Ce fichier n'indique pas le filament utilisé : tapez les grammes";

const numbers = (text) => text.split(",").map((t) => parseFloat(t)).map((n) => (Number.isFinite(n) && n >= 0 ? n : 0));
const list = (text) => (text ? text.split(";").map((t) => t.trim().replace(/^"|"$/g, "")) : []);
const find = (text, re) => re.exec(text)?.[1] ?? null;
const hex = (c) => (/^#[0-9a-f]{6}/i.test(c || "") ? c.slice(0, 7) : null);

/** Filaments écrits en commentaires (« ; filament used [g] = 3.02, 0.91 ») ; null s'il n'y en a pas. */
function fromText(text) {
  const line = (re) => find(text, new RegExp(`^;?[ \\t]*${re}`, "mi"));
  const grams = line("(?:filament used \\[g\\]|total filament weight \\[g\\])[ \\t]*[=:]([^\\n]*)")
    ?? line("(?:plastic|filament) weight[ \\t]*[=:][ \\t]*\\[?([\\d.]+)");
  const mm = line("(?:filament used \\[mm\\]|total filament length \\[mm\\])[ \\t]*[=:]([^\\n]*)")
    ?? line("filament length:[ \\t]*([\\d.]+)[ \\t]*mm");
  const metres = line("filament used:([^\\n]*)"); // Cura : « 1.23456m, 0m »
  const g = grams && numbers(grams), l = mm ? numbers(mm) : metres && numbers(metres).map((m) => Math.round(m * 1e5) / 100);
  if (!g && !l) return null;
  const types = list(line("filament_type[ \\t]*=([^\\n]*)")), colors = list(line("filament_colou?r[ \\t]*=([^\\n]*)"));
  return (g || l).map((_, i) => ({ type: types[i] || null, color: hex(colors[i]), grams: g?.[i] ?? null, mm: l?.[i] ?? null }))
    .filter((f) => f.grams || (f.grams === null && f.mm));
}

const view = async (blob) => new DataView(await blob.arrayBuffer());

async function inflate(blob, format) {
  return new Response(blob.stream().pipeThrough(new DecompressionStream(format))).text();
}

/** Contenu d'un fichier d'une archive zip, ou null ; seuls sa table et ce fichier sont lus. */
async function zipEntry(file, wanted) {
  const tailStart = Math.max(0, file.size - 65557);
  const tail = await view(file.slice(tailStart));
  let end = tail.byteLength - 22;
  while (end >= 0 && tail.getUint32(end, true) !== 0x06054b50) end--;
  if (end < 0) throw new Error(UNREADABLE);
  const start = tail.getUint32(end + 16, true);
  const dir = await view(file.slice(start, start + tail.getUint32(end + 12, true)));
  for (let at = 0; at + 46 <= dir.byteLength && dir.getUint32(at, true) === 0x02014b50;) {
    const length = dir.getUint16(at + 28, true);
    const name = new TextDecoder().decode(new Uint8Array(dir.buffer, at + 46, length));
    if (name === wanted) {
      const offset = dir.getUint32(at + 42, true);
      const local = await view(file.slice(offset, offset + 30));
      const from = offset + 30 + local.getUint16(26, true) + local.getUint16(28, true);
      const data = file.slice(from, from + dir.getUint32(at + 20, true));
      return dir.getUint16(at + 10, true) === 0 ? data.text() : inflate(data, "deflate-raw");
    }
    at += 46 + length + dir.getUint16(at + 30, true) + dir.getUint16(at + 32, true);
  }
  return null;
}

/** Plateaux d'un .3mf découpé (Metadata/slice_info.config). */
function fromSliceInfo(xml) {
  const attribute = (tag, name) => find(tag, new RegExp(`\\b${name}="([^"]*)"`));
  return xml.split("<plate>").slice(1).map((plate, i) => ({
    index: Number(find(plate, /key="index"\s+value="(\d+)"/)) || i + 1,
    filaments: (plate.match(/<filament\b[^>]*>/g) || []).map((tag) => ({
      type: attribute(tag, "type"), color: hex(attribute(tag, "color")),
      grams: parseFloat(attribute(tag, "used_g")) || 0, mm: Math.round((parseFloat(attribute(tag, "used_m")) || 0) * 1000) }))
      .filter((f) => f.grams),
  }));
}

const MAX_BLOCKS = 100;

/** Métadonnées d'un .bgcode (blocs avant le G-code), sous forme de texte. */
async function binaryText(file) {
  const head = await view(file.slice(0, 10));
  if (head.byteLength < 10 || head.getUint32(0, true) !== 0x45444347) throw new Error(UNREADABLE); // « GCDE »
  const checksum = head.getUint16(8, true) ? 4 : 0;
  let text = "";
  for (let at = 10, n = 0; at + 8 <= file.size; n++) {
    if (n === MAX_BLOCKS) throw new Error(UNREADABLE); // abîmé : un vrai fichier en a une dizaine
    const block = await view(file.slice(at, at + 12));
    const type = block.getUint16(0, true), compression = block.getUint16(2, true);
    if (type === 1 || type > 5) break; // le G-code lui-même
    const size = block.getUint32(compression ? 8 : 4, true);
    const from = at + (compression ? 12 : 8) + (type === 5 ? 6 : 2);
    if (type !== 5 && compression <= 1) {
      if (size > EDGE) throw new Error(UNREADABLE);
      const data = file.slice(from, from + size);
      text += `${compression ? await inflate(data, "deflate") : await data.text()}\n`;
    }
    at = from + size + checksum;
  }
  return text;
}

/** { name, plates: [{ index, filaments: [{ type, color, grams, mm }] }] } ; grams ou mm vide si le fichier ne le dit pas.
 *  Erreur en clair si le fichier ne donne rien. */
export async function readPrintFile(file) {
  const name = file.name.replace(/(\.gcode)?\.(3mf|gcode|bgcode|gco|g)$/i, "");
  let plates;
  try {
    if (/\.3mf$/i.test(file.name)) {
      const info = await zipEntry(file, "Metadata/slice_info.config");
      plates = info ? fromSliceInfo(info).filter((p) => p.filaments.length) : [];
      if (!plates.length) throw new Error("Projet pas encore découpé : exportez « fichier du plateau découpé », ou tapez les grammes", { cause: "clair" });
    } else if (/\.(gcode|gco|g|bgcode)$/i.test(file.name)) {
      const binary = /\.bgcode$/i.test(file.name);
      const text = binary ? await binaryText(file)
        : await file.slice(0, EDGE).text() + (file.size > EDGE ? `\n${await file.slice(Math.max(EDGE, file.size - EDGE)).text()}` : "");
      plates = [{ index: 1, filaments: fromText(text) || [] }];
      if (!plates[0].filaments.length) throw new Error(NOTHING, { cause: "clair" });
    } else {
      throw new Error("Choisissez un fichier .gcode, .gcode.3mf ou .bgcode", { cause: "clair" });
    }
  } catch (e) {
    throw e.cause === "clair" ? e : new Error(UNREADABLE);
  }
  return { name, plates };
}
