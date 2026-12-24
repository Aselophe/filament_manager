"""Capteurs tels que Home Assistant les rend au module, par intégration (noms et états lus dans leur code)."""
PRINTER = "a" * 32
OTHER = "b" * 32
BAMBU = ["failed", "finish", "idle", "init", "offline", "pause", "prepare", "running", "slicing", "unknown"]


def row(entity, state, device=PRINTER, printer="P1S", **extra):
    return {"entity": f"sensor.{printer.lower()}_{entity}", "device": device, "part": None, "printer": printer,
            "title": entity.replace("_", " ").title(), "state": str(state), "unit": None, "icon": None, "class": None,
            "options": [], "mapped": False, "numbers": [], "more": {}, **extra}


def sensors(status, progress=0, total=0, trays=None, name="Support casque", device=PRINTER, printer="P1S", parts=(), start=None):
    """ha-bambulab, avec des noms français. `parts` : [(appareil rattaché, attributs)]."""
    of = {"device": device, "printer": printer}
    rows = [
        row("etat_de_l_impression", status, options=BAMBU, **of),
        row("type_d_impression", "cloud", options=["cloud", "idle", "local"], **of),
        row("ventilateur", 40, unit="%", icon="mdi:fan", **of),
        row("progression", progress, unit="%", icon="mdi:progress-clock", **of),
        row("poids", total, unit="g", numbers=[[k, v] for k, v in (trays or {}).items()], **of),
        row("nom_de_la_tache", name, mapped=True, **of)]
    if start:
        rows += [row("heure_de_debut", start, icon="mdi:clock", **of, **{"class": "timestamp"}),
                 row("heure_de_fin", "2099-01-01T00:00:00+00:00", icon="mdi:clock", **of, **{"class": "timestamp"})]
    return rows + [row(f"{part.lower()}_{i}", "Bambu PLA", part=part, more=more, **of) for i, (part, more) in enumerate(parts)]


FRENCH = {"buse": ("Température de la buse", "Température cible de la buse"),
          "buse_gauche": ("Température de la buse gauche", "Température cible de la buse gauche"),
          "buse_droite": ("Température de la buse droite", "Température cible de la buse droite"),
          "lit": ("Température du lit", "Température cible du lit"),
          "chambre": ("Température de la chambre", "Température cible de la chambre")}


def temperatures(printer="X2D chambre", names=FRENCH, **values):
    """Températures de ha-bambulab, `buse=(mesurée, réglée)`. Le nom de l'imprimante est devant celui du capteur."""
    return [row(f"t_{kind}_{i}", value, unit="°C", title=f"{printer} {names[kind][i]}", printer=printer, **{"class": "temperature"})
            for kind, pair in values.items() for i, value in enumerate(pair)]


def progress_details(layer=(120, 240), speed="standard", percent=None, end="2099-01-01T00:00:00+00:00", printer="X2D chambre"):
    """Couches, vitesse et heures de ha-bambulab ; à côté, d'autres capteurs avec la même icône."""
    of, nozzle = {"printer": printer}, {"icon": "mdi:printer-3d-nozzle"}
    clock = {"icon": "mdi:clock", "class": "timestamp"}
    return [row("nombre_total_de_couches", layer[1], **nozzle, **of), row("couche_actuelle", layer[0], **nozzle, **of),
            row("type_de_buse", "hardened_steel", **nozzle, **of),
            row("diametre_de_la_buse", 0.4, unit="mm", **nozzle, **of, **{"class": "distance"}),
            row("profil_de_vitesse", speed, options=["silent", "standard", "sport", "ludicrous"], more={} if percent is None else {"modifier": percent}, **of,
                **{"class": "enum"}),
            row("heure_de_debut", "2026-12-24T10:00:00+00:00", **clock, **of), row("heure_de_fin", end, **clock, **of)]


def nozzles(active="left", printer="X2D chambre", **mm):
    """Buse qui imprime, et diamètre de chaque buse : `buse_gauche=0.4`."""
    name = {"buse": "la buse", "buse_gauche": "la buse gauche", "buse_droite": "la buse droite"}
    return [row("buse_active", active, options=["left", "right"], printer=printer, icon="mdi:printer-3d-nozzle", **{"class": "enum"})] + [
        row(f"diametre_{k}", v, unit="mm", title=f"{printer} Diamètre de {name[k]}", printer=printer, icon="mdi:printer-3d-nozzle", **{"class": "distance"})
        for k, v in mm.items()]


def ams_humidity(part, percent, **of):
    """Capteur d'humidité d'un AMS (ha-bambulab) ; à côté, son indice de 1 à 5, sans classe : le relevé ne le garde pas."""
    return row(f"{part.lower()}_humidite", percent, part=part, unit="%", **of, **{"class": "humidity"})


def media(cover="2026-12-24T10:00:00+00:00", camera="streaming", **of):
    """Images de ha-bambulab : état = date de la dernière image, ou « unavailable »."""
    rows = [row("image_des_pieces_selectionnees", "2026-12-24T09:00:00+00:00", **of), row("image_du_modele", cover, **of),
            row("imprimer_un_instantane", "unknown", **of), row("camera", camera, **of)]
    for r in rows:
        r["entity"] = r["entity"].replace("sensor.", "camera." if r["entity"].endswith("camera") else "image.")
    return rows


def klipper(state, progress, filename, metres, device=PRINTER):
    of = {"device": device, "printer": "Voron"}
    return [
        row("printer_state", "ready", options=["ready", "startup", "shutdown", "error"], **of),
        row("current_print_state", state, options=["standby", "printing", "paused", "complete", "cancelled", "error"], **of),
        row("idle_timeout_state", "Printing", options=["idle", "ready", "printing"], **of),
        row("filename", filename, **of),
        row("progress", progress, unit="%", icon="mdi:percent", **of),
        row("fan_speed", 80, unit="%", icon="mdi:fan", **of),
        row("filament_used", metres, unit="m", icon="mdi:tape-measure", **of),
        row("totals_filament_used", 5000, unit="m", icon="mdi:clock", **of),
        row("object_height", 12, unit="mm", **of)]


def elegoo(state, percent, grams=None, length=0, device=PRINTER):
    of = {"device": device, "printer": "Centauri"}
    states = ["idle", "homing", "printing", "paused", "stopped", "complete", "file_checking"]
    return [
        row("current_status", "printing", options=["idle", "printing", "file_transferring"], **of),
        row("print_status", state, options=states, icon="mdi:file", **of),
        row("percent_complete", percent, unit="%", icon="mdi:percent", **of),
        row("file_name", "vase.gcode", icon="mdi:file", **of),
        row("total_extrusion", 5000, unit="mm", **of), row("current_extrusion", length, unit="mm", **of),
        *(row(f"a{i}_grams", g, unit="g", **of) for i, g in enumerate(grams or [], start=1))]


def creality(state, percent, used_cm, active, device=PRINTER):
    of = {"device": device, "printer": "K2"}
    states = ["idle", "printing", "paused", "stopped", "completed", "error", "self-testing"]
    return [
        row("print_status", state, options=states, icon="mdi:printer-3d", more={"file": "boite.gcode"}, **of),
        row("print_progress", percent, unit="%", **of), row("cfs_box_1_slot_1_percent", 90, unit="%", **of),
        row("used_material_length", used_cm, unit="cm", icon="mdi:counter", **of),
        row("active_filament", active, icon="mdi:printer-3d-nozzle", **of)]


def prusalink(state, percent, device=PRINTER):
    of = {"device": device, "printer": "MK4"}
    states = ["idle", "busy", "printing", "paused", "finished", "stopped", "error", "attention", "ready"]
    return [row("mk4", state, options=states, **of), row("progress", percent, unit="%", **of),
            row("filename", "piece.bgcode", **of), row("print_speed", 100, unit="%", **of),
            row("nozzle_diameter", 0.4, unit="mm", **of)]


def octoprint(state, percent, device=PRINTER):
    of = {"device": device, "printer": "Octo"}
    states = ["operational", "printing", "printing_sd", "pausing", "paused", "resuming", "finishing", "offline", "error", "cancelling"]
    return [row("octoprint_current_state", state, options=states, **of),
            row("octoprint_job_percentage", percent, unit="%", icon="mdi:file-percent", **of),
            row("octoprint_current_file", "piece.gcode", **of), row("octoprint_current_file_size", 4, unit="MB", **of)]


def paper(device):
    return [row("laserjet", "idle", device=device, printer="LaserJet", options=["idle", "printing", "stopped"]),
            row("toner", 40, device=device, printer="LaserJet", unit="%")]
