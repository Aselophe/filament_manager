# Fiche fabricant et réglages par gamme

Demande : une page éditable avec les valeurs utiles du fabricant (températures buse min/max, plateau,
caisson — « à ne pas oublier » —, vitesse…, « je te laisse voir ce qui est utile ») ; valeurs partagées
entre les couleurs d'une même marque et matière (Bambu Lab PETG Blanc → Noir) mais modifiables pour une
couleur ; séparer les valeurs du fabricant de celles qui dépendent de la buse (facteur K…). Esquisse
approuvée (« ok »).

## Modèle
- **Gamme** = marque + modèle + matière d'une référence (modèle comparé sans majuscules ni espaces de bord).
  Renommer le modèle d'une référence la fait changer de gamme.
- **Fiche fabricant** (ne dépend pas de la buse), par gamme (`line_specs`) et par couleur
  (`filament_specs`) : buse min/max, plateau min/max, caisson min/max (°C), vitesse max (mm/s), ventilateur
  min/max (%), séchage (°C, heures), ramollissement (°C), densité (g/cm³), plateau conseillé (texte),
  lien de la fiche technique (http/https), note.
- **Mes réglages par buse**, par gamme (`line_print_settings`) et par couleur (`print_settings`
  existant) : buse, plateau, caisson (°C), vitesse (mm/s), facteur K, ratio de débit, débit volumétrique
  max (mm³/s), note.
- **Héritage champ par champ** : valeur de la couleur si renseignée, sinon celle de la gamme. Chaque
  valeur indique sa source (« gamme » / « couleur »). Vider un champ de la couleur = reprendre la gamme.
  Les réglages déjà saisis deviennent des valeurs de la couleur (aucune perte).
- Contrôles : min ≤ max au même niveau, ventilateur ≤ 100 %, ratio de débit entre 0 et 2, lien
  http(s) seulement.

## Écrans
- Page « Réglages filament » (menu) : gammes par marque, avec leurs couleurs et ce qui est rempli.
- Page d'une gamme : fiche fabricant et réglages par buse de la gamme ; couleurs ayant leurs propres
  valeurs.
- Fiche d'une référence : cartes « Fiche fabricant » et « Réglages d'impression » avec valeurs effectives
  et leur source, modification au niveau de la couleur (la valeur de la gamme en indication), lien vers
  la gamme.
- Accueil (AMS) et fiche bobine : réglages effectifs pour la buse montée (gamme comprise).

## Approches écartées
- Copier les valeurs d'une couleur à l'autre (une fois) : les corrections de la gamme ne suivraient pas.
- Gamme = marque + matière : PETG HF et PETG Basic ont des fiches différentes.
