# Trace des réglages de chaque impression — conception

Demande : « rajouter sur les impressions passées la valeur K, les températures de buse, de plateau, du caisson, les informations
utiles ; si on souhaite faire d'autres réglages, on a une trace des anciens ».

**Pourquoi** : comparer des essais (« à 215 °C et K 0.02 c'était mieux ») et retrouver un réglage qui marchait.
**À éviter** : une valeur qui change après coup, une température de fin d'impression quand tout refroidit, un historique chargé.

## Ce qu'on voit

- Historique, impression dépliée : buse (chaque buse qui a servi), plateau, caisson, diamètre de buse, vitesse, couches, durée. Sous
  chaque bobine : valeur K et ratio de débit.
- Fiche de la bobine, liste des impressions : une ligne, buse, plateau, caisson, K. C'est là qu'on compare les essais.
- Impression notée à la main ou autre marque : les réglages notés dans l'application pour ce filament, dits « réglages notés ».
- Impressions d'avant : début et durée si elles étaient suivies, car la base avait déjà ces heures ; rien d'autre.
- En cours (demandes du 24 décembre) : début, fin et temps restant, « ≈ 35 / 90 g » d'après l'avancement. Plusieurs bobines : le
  total seulement, un partage par bobine serait inventé. Temps d'impression : page Impressions.

## Approches

1. Relever pendant l'impression et enregistrer avec elle (retenue).
2. Relire l'historique de Home Assistant à la fin : dépend de sa durée de conservation, et une API de plus.
3. Pointer vers les réglages du filament : ils changent, la trace serait fausse.

## Choix

- Température retenue : celle réglée le plus longtemps pendant que l'imprimante imprime. Ni la première couche, ni la fin, ni une
  pause ne la changent. Deux buses : seule compte la buse qui imprime au moment du relevé, l'autre est peut-être en attente.
- Vitesse : la plus élevée vue pendant l'impression (demande du 24 décembre). Home Assistant ne donne que le mode (Silencieux,
  Standard, Sport, Ludicrous) et son pourcentage, jamais des mm/s.
- Caisson sans température réglée : la médiane mesurée, dite « mesuré ».
- Réglages notés : copiés à la fin de l'impression, pour la buse montée. Autre bobine choisie en validant : recopiés pour elle.
  Bobine changée après coup, d'un autre filament : effacés, car ceux d'aujourd'hui ne sont peut-être plus ceux d'alors.
- Rien n'est relevé avant la première couche : la chauffe et la mise à niveau peuvent durer plus qu'une petite pièce.
- Durée : du début donné par Home Assistant à la fin vue, pauses comprises ; rien si la fin n'a pas été vue à temps.
- Base version 17 : `print_conditions` et `print_line_settings`, une valeur JSON chacune, car rien n'y est cherché. Tables à part :
  le module normal ouvre quand même une sauvegarde de la bêta.
