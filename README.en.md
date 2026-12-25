<p align="center">
  <img src="docs/images/logo.png" width="112" alt="Filothèque logo">
</p>

<h1 align="center">Filothèque</h1>

<p align="center">
  <strong>The filament spool manager for Home Assistant.</strong><br>
  Stock, remaining weight, AMS slots, print settings, orders and costs — on your phone and on your PC.
</p>

<p align="center"><a href="README.md">Français</a> · <strong>English</strong> · <a href="https://aselophe.github.io/filotheque/en/">Website</a></p>

<p align="center">
  <img src="docs/images/apercu-en.png" alt="Filothèque: home with the current print, quick window of an AMS slot, spool details" width="900">
</p>

---

## Why Filothèque?

With dozens of spools, you end up not knowing **what is left**, **where they are**, **which settings work** and
**what they cost**. Filothèque answers these questions from the Home Assistant sidebar:

- a **dashboard** showing every spool on your printers, with or without an AMS, with the remaining weight of the spool
  and the settings to use;
- **remaining weight tracking** in percent, in grams or by weighing the spool (the empty spool is subtracted);
- your **prints**, logged by hand or followed through Home Assistant: the grams are then removed on their own at the end;
- **filaments** (brand, model, material, colour) with their settings per nozzle, your review and your warnings;
- **orders**, shipping fees spread over the spools, the **real cost** of each spool and **accounting**.

Everything stays at home: no external resources, no account, no data sent anywhere.

## Features

- **Home**: spools on your printers, with or without an AMS (AMS, AMS 2 Pro, AMS lite, AMS HT…); a ring shows what is left; temperatures,
  K factor and flow for the mounted nozzle; the current print with its progress (and end time on a Bambu Lab); tap an empty slot to load a spool (filters by state, brand, model, material and
  colour that only offer what you have; started spools first); ⇄ button to remove what you just printed (−50 / −100 / −250 g
  or the exact weight), change, store or
  finish a spool, and read its print settings and manufacturer data.
- **Spools and filaments**: grouped list with search and filters, details page with history and photos, several
  identical spools at once, barcodes (camera or USB scanner), quick colour picker, manufacturer data
  and nozzle settings shared by all colours of a filament, QR code labels (single or A4 sheet).
- **Printers and prints**: printers of any brand, with or without an AMS; log a print by hand or from its slicer file, with
  history, filters and cost; optionally follow prints through Home Assistant and have the grams removed when they end (the app asks first
  when the spool or the weight is in doubt); correct the grams or the spool afterwards; on a
  Bambu Lab, also the picture of the part, end time, temperatures, AMS humidity, live camera and a photo of the finished part; result (good, flawed, failed, test), notes and settings
  kept with each print; Bambu Lab spools are
  recognised by their chip once linked, and noted in the right AMS slot on their own.
- **Reviews and warnings**: rate each filament from 1 to 10, comment, mark it *discontinued*, *blocked* or
  *not compatible*; your own warnings (“Apply glue”, “Jams in the AMS”…) shown each time the spool is loaded.
- **Orders and accounting**: fees spread over spools, receiving, spending and usage per period, price per kg,
  successful and failed prints, breakdowns, chart, CSV exports, stock alerts (also as Home Assistant messages if you want).
- **Interface**: phone first, light / dark / automatic mode, 5 accent colours, currency of your choice
  (CHF, EUR, USD, GBP, CAD, AUD), **French and English**.
- **Data**: downloadable backup and restore, daily automatic backup, included in Home Assistant backups; you choose how
  long print history and pictures are kept.

## Screenshots

| Current print | Quick window ⇄ | Spool details |
|:---:|:---:|:---:|
| <img src="docs/images/accueil-en.png" width="200" alt="Current print"> | <img src="docs/images/fenetre-rapide-en.png" width="200" alt="Quick window ⇄"> | <img src="docs/images/fiche-bobine-en.png" width="200" alt="Spool details"> |

| Prints | Spools | Accounting |
|:---:|:---:|:---:|
| <img src="docs/images/impressions-en.png" width="200" alt="Prints"> | <img src="docs/images/bobines-en.png" width="200" alt="Spools"> | <img src="docs/images/compta-en.png" width="200" alt="Accounting"> |

<p align="center"><img src="docs/images/pc-accueil-en.png" alt="Filothèque on a PC" width="900"></p>

*Taken with sample data.*

## Installation

Filothèque is a **Home Assistant app** (called an "add-on" before Home Assistant 2026.2): you need Home Assistant
OS or Supervised. Architectures: `amd64` and `aarch64`.

> [!IMPORTANT]
> Install Filothèque from the **App store**, not from the **Marketplace** (formerly HACS). If you paste the
> repository link into the Marketplace, it refuses it with "holds apps, the Marketplace does not install apps".

[![Add the repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FAselophe%2Ffilotheque)

The button opens your Home Assistant with the repository address already filled in: confirm with **Add**, then
go on to step 2 below.

Or by hand:

1. **Settings → Apps → Install app** opens the **App store** (before Home Assistant 2026.2: **Settings → Add-ons →
   Add-on store**). Menu **⋮ → Repositories**, add `https://github.com/Aselophe/filotheque`.
2. Open **Gestion filaments** (the app is called Filothèque; reload the page if it isn't listed), click **Install**, then **Start**.
3. Turn on **Show in sidebar**.

First steps: **Settings → My setup** (your printers, their AMS units if any, storage places), then brands and
materials, your nozzles and a first spool. On the home page, tap an empty AMS slot to load it.

## Regular and beta add-ons

The repository holds two add-ons, **Gestion filaments** (everyday use) and **Gestion filaments (bêta)** (new
features first). They can run side by side and **keep separate data**: nothing you do in the beta moves to the
regular add-on on its own, even when the feature is released there. To copy your data, download a backup
(**Settings > Backup**) in one add-on and restore it in the other. A restore replaces all data of the add-on
that receives it (a safety copy is kept) and works when that add-on is the **same version or newer**; a backup
from a newer version is refused, or restored without its new features.

Moving from the beta to the regular add-on? **Stop the beta afterwards**: alert settings and the followed printer are
copied too, so every message would arrive twice.

From the regular add-on to the beta, one button in the beta does both: **Settings > Data from the normal add-on**.

## Development

FastAPI (Python) and SQLite on the server, plain JavaScript (ES modules, no framework, no external resource) in
the browser. The French text in the code is the reference; English translations live in
`app/static/js/i18n-en.js` (key = French text).

```bash
cd filament_manager_beta && pip install -r requirements.txt
DATA_DIR=/tmp/filotheque SHARE_DIR=/tmp/filotheque-share uvicorn app.main:app --port 8099
```

Tests: see [CONTRIBUTING.md](CONTRIBUTING.md) (written in French). Issues and pull requests in English are
welcome.

## License

[MIT](LICENSE).
