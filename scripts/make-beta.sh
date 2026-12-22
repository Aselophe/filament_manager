#!/usr/bin/env bash
# Génère l'add-on bêta (filament_manager_beta/) à partir du dossier
# filament_manager/ d'une référence git (branche, tag ou commit).
#
#   scripts/make-beta.sh <ref> <version> [dossier-cible]
#
# Exemple de version : 0.6.0-beta.1. Dossier-cible par défaut : filament_manager_beta
# à la racine du dépôt. Le dossier cible est remplacé entièrement.
set -euo pipefail

ref="${1:?usage: make-beta.sh <ref> <version> [dossier-cible]}"
version="${2:?usage: make-beta.sh <ref> <version> [dossier-cible]}"
root="$(git rev-parse --show-toplevel)"
target="${3:-$root/filament_manager_beta}"

git -C "$root" rev-parse --verify --quiet "$ref^{commit}" >/dev/null \
  || { echo "Référence inconnue : $ref" >&2; exit 1; }

# Garde-fou : on ne remplace qu'un dossier filament_manager_beta* du dépôt.
mkdir -p "$target"
target="$(cd "$target" && pwd -P)"
case "$target" in
  "$(cd "$root" && pwd -P)"/filament_manager_beta*) ;;
  *) echo "Dossier cible refusé : $target (attendu : $root/filament_manager_beta…)" >&2; exit 1 ;;
esac
rm -rf "$target"
mkdir -p "$target"
git -C "$root" archive "$ref" filament_manager | tar -x -C "$target" --strip-components=1

cfg="$target/config.yaml"
sed -i \
  -e 's/^name: .*/name: Gestion filaments (bêta)/' \
  -e 's/^slug: .*/slug: filament_manager_beta/' \
  -e "s/^version: .*/version: \"$version\"/" \
  -e 's/^panel_title: .*/panel_title: Filaments bêta/' \
  -e 's/^stage: .*/stage: experimental/' \
  "$cfg"

for key in 'name: Gestion filaments (bêta)' 'slug: filament_manager_beta' \
           "version: \"$version\"" 'panel_title: Filaments bêta' 'stage: experimental'; do
  grep -qxF "$key" "$cfg" || { echo "config.yaml : « $key » absent" >&2; exit 1; }
done

docs="$target/DOCS.md"
{
  cat <<EOF
> **Version d'essai ($version).** Ce module bêta est indépendant de « Gestion filaments » :
> ses données sont séparées et il peut tourner en même temps. Pour essayer avec vos bobines,
> cliquez « Télécharger une sauvegarde » dans les Paramètres du module normal, puis
> « Restaurer une sauvegarde » dans les Paramètres de la bêta.
> Ce que vous faites dans la bêta ne touche jamais le module normal, et n'y passe pas tout seul :
> voir « Passer ses données d'un module à l'autre » plus bas.

EOF
  cat "$docs"
} > "$docs.tmp"
mv "$docs.tmp" "$docs"

echo "Add-on bêta $version généré dans $target (depuis $ref)"
