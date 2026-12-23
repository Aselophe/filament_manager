// Fichiers d'impression (bêta) : filament lu dans le navigateur, sans rien envoyer.
import assert from "node:assert/strict";
import test from "node:test";
import { deflateRawSync, deflateSync, crc32 } from "node:zlib";
import { readPrintFile } from "../../filament_manager_beta/app/static/js/slicer-file.js";

const file = (name, ...parts) => new File(parts, name);
const used = (r) => r.plates.map((p) => p.filaments.map((f) => [f.type, f.grams, f.mm]));

/** Archive zip minimale : [[nom, texte]], compressée. */
function zip(entries) {
  const locals = [], central = [];
  let offset = 0;
  for (const [name, text] of entries) {
    const n = Buffer.from(name), raw = Buffer.from(text), data = deflateRawSync(raw);
    const head = Buffer.alloc(30);
    head.writeUInt32LE(0x04034b50, 0); head.writeUInt16LE(8, 8); head.writeUInt32LE(crc32(raw), 14);
    head.writeUInt32LE(data.length, 18); head.writeUInt32LE(raw.length, 22); head.writeUInt16LE(n.length, 26);
    const c = Buffer.alloc(46);
    c.writeUInt32LE(0x02014b50, 0); c.writeUInt16LE(8, 10); c.writeUInt32LE(data.length, 20); c.writeUInt32LE(raw.length, 24);
    c.writeUInt16LE(n.length, 28); c.writeUInt32LE(offset, 42);
    locals.push(head, n, data); central.push(c, n);
    offset += 30 + n.length + data.length;
  }
  const dir = Buffer.concat(central), end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(entries.length, 10); end.writeUInt32LE(dir.length, 12); end.writeUInt32LE(offset, 16);
  return Buffer.concat([...locals, dir, end]);
}

test("PrusaSlicer et OrcaSlicer : grammes de chaque filament, ceux à 0 écartés", async () => {
  const r = await readPrintFile(file("Vase.gcode", "G1 X1\n".repeat(200000),
    "; filament used [mm] = 1000.5, 0.0, 300\n; filament used [g] = 3.02, 0.00, 0.91\n; total filament used [g] = 3.93\n; filament_type = PLA;PETG;TPU\n; filament_colour = #FF0000;#00FF00;#0000FF\n"));
  assert.equal(r.name, "Vase");
  assert.deepEqual(used(r), [[["PLA", 3.02, 1000.5], ["TPU", 0.91, 300]]]);
  assert.deepEqual(r.plates[0].filaments.map((f) => f.color), ["#FF0000", "#0000FF"]);
});

test("Bambu Studio : en-tête du .gcode", async () => {
  const r = await readPrintFile(file("plate_1.gcode", "; HEADER_BLOCK_START\n; total filament length [mm] : 5000.1,200\n; total filament weight [g] : 15.12,0.61\n; HEADER_BLOCK_END\n; filament_type = PLA;PLA\n"));
  assert.deepEqual(used(r), [[["PLA", 15.12, 5000.1], ["PLA", 0.61, 200]]]);
});

test("Cura : la longueur seulement ; Simplify3D : le poids", async () => {
  assert.deepEqual(used(await readPrintFile(file("a.gcode", ";FLAVOR:Marlin\n;TIME:66\n;Filament used: 1.23456m, 0m\n;Layer height: 0.2\n"))), [[[null, null, 1234.56]]]);
  assert.deepEqual(used(await readPrintFile(file("a.gcode", "G1\n;   Filament length: 5333.1 mm (5.33 m)\n;   Plastic weight: 15.90 g (0.04 lb)\n"))), [[[null, 15.9, 5333.1]]]);
});

test(".3mf découpé : plateaux et filaments", async () => {
  const config = `<?xml version="1.0"?><config><plate><metadata key="index" value="1"/><filament id="1" type="PLA" color="#FFFFFF" used_m="1.50" used_g="4.47"/>
    <filament id="3" type="PETG" color="#000000" used_m="0.2" used_g="0.6"/></plate><plate><metadata key="index" value="2"/><filament used_g="7" type="PLA" id="1" color="#fff" used_m="2"/></plate></config>`;
  const r = await readPrintFile(file("Boîte.gcode.3mf", zip([["3D/3dmodel.model", "x".repeat(9000)], ["Metadata/slice_info.config", config]])));
  assert.equal(r.name, "Boîte");
  assert.deepEqual(r.plates.map((p) => p.index), [1, 2]);
  assert.deepEqual(used(r), [[["PLA", 4.47, 1500], ["PETG", 0.6, 200]], [["PLA", 7, 2000]]]);
});

test("Prusa .bgcode : métadonnées compressées ou non", async () => {
  const block = (type, text, compress) => {
    const raw = Buffer.from(text), data = compress ? deflateSync(raw) : raw;
    const head = Buffer.alloc(compress ? 14 : 10);
    head.writeUInt16LE(type, 0); head.writeUInt16LE(compress ? 1 : 0, 2); head.writeUInt32LE(raw.length, 4);
    if (compress) head.writeUInt32LE(data.length, 8);
    return Buffer.concat([head, data, Buffer.alloc(4)]);
  };
  for (const compress of [false, true]) {
    const magic = Buffer.from("GCDE\x01\0\0\0\x01\0", "latin1");
    const r = await readPrintFile(file("Clip.bgcode", magic, block(0, "Producer=PrusaSlicer"),
      block(3, "printer_model=MK4\nfilament_type=PETG;PLA\nfilament used [mm]=1000,0\nfilament used [g]=3.03,0.00\n", compress), Buffer.alloc(5000, 7)));
    assert.deepEqual(used(r), [[["PETG", 3.03, 1000]]]);
  }
});

test("fichier sans filament, d'une autre sorte ou abîmé : dit clairement", async () => {
  const fails = (f, re) => assert.rejects(readPrintFile(f), re);
  await fails(file("a.gcode", "G28\nG1 X1\n"), /n'indique pas le filament/);
  await fails(file("projet.3mf", zip([["3D/3dmodel.model", "x"]])), /pas encore découpé/);
  await fails(file("a.3mf", "pas un zip"), /Fichier illisible/);
  await fails(file("a.bgcode", "GCDE"), /Fichier illisible/);
  // abîmé : plein de zéros, ou un bloc de métadonnées sans fin ; refusé tout de suite, sans lire tout le fichier
  const magic = Buffer.from("GCDE\x01\0\0\0\x01\0", "latin1");
  const began = Date.now();
  await fails(file("zeros.bgcode", magic, Buffer.alloc(4e6)), /Fichier illisible/);
  await fails(file("gros.bgcode", magic, Buffer.from([3, 0, 0, 0, 0, 0, 0x20, 0, 0, 0]), Buffer.alloc(4e6)), /Fichier illisible/);
  assert.ok(Date.now() - began < 1000);
  await fails(file("a.stl", "solid"), /\.gcode/);
  await fails(file("vide.gcode"), /n'indique pas le filament/);
});
