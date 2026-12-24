# Simplifier l'application, vue par un débutant

**Pourquoi.** La bêta 0.7.9 a été parcourue comme par quelqu'un qui ne la connaît pas. Cinq points gênent ; la personne a choisi
de les traiter tous, dans l'ordre, d'après des maquettes. Son détail : des mots courants, au choix de Claude, sans rien d'ambigu.

**Limites.** Bêta seulement. Aucune fonction retirée, aucune donnée modifiée, base inchangée.

1. **« −50 g » est une impression.** Les retraits rapides (fiche bobine, fenêtre ⇄) passent par `POST api/prints`, donc comptent
   dans Impressions et dans la Comptabilité. Sur la fiche, un encadré permet aussitôt de changer le résultat ou d'annuler.
   Annuler efface l'impression (`DELETE api/prints/{id}`, notées à la main seulement). Corriger le restant (%, g, balance)
   n'est pas une impression. Les anciens « −50 g » restent des relevés : rien ne les distingue d'une correction.
2. **Une bobine en un formulaire.** « Filament déjà connu » ou « Nouveau filament » (marque, matière, couleur) ; la référence
   est créée avec la bobine, ou reprise si elle existe déjà. Le reste est sous « Plus de détails ».
3. **Accueil.** Une impression à valider tient sur une ligne, avec « Modifier » ; « À racheter » passe après les places.
   Une impression incertaine, à compléter ou qui viderait une bobine reste dépliée.
4. **Comptabilité.** Résumé, réussies et ratées, graphique ; les autres cartes, les dates et les filtres sont repliés.
5. **Barre du bas et mots.** Impressions entre Bobines et Références. « g net » : Filament ; « Poids brut » : Balance ;
   « Quote-part des frais » : Part des frais ; « Gammes » : Réglages.

**Autres façons écartées.** Point 1 : reconnaître les anciens retraits (on se tromperait), ou demander le résultat à chaque
« −50 g » (un geste de plus à chaque fois). Point 2 : garder deux pages reliées (deux formulaires quand même).
Point 4 : des onglets (cachent plus qu'un titre replié).
