# Les grammes sont retirés tout seuls à la fin d'une impression

## Pourquoi

« J'ai un message quand l'impression est finie, réussie ou ratée. Retirer les grammes : de toute manière il faut le retirer
directement, car ils ne sont plus là. » Puis : « si c'est déjà retiré c'est bien, mais ça porte à confusion ».

**À éviter** : retirer deux fois ; retirer d'une mauvaise bobine sans le dire ; toucher en silence aux impressions déjà en attente.

## Règles

- Retrait tout seul dès la fin, terminée ou arrêtée, si la bobine et les grammes de chaque place sont connus. C'est la valeur
  par défaut ; qui a choisi « Me demander avant » le garde.
- Arrêtée : grammes estimés d'après l'avancement, et dits estimés. Avancement inconnu : on demande.
- On demande toujours si : fin ou début pas vus, bobine changée ou différente de celle notée, place ou poids inconnu, restant
  noté à la main pendant l'impression, même heure de début qu'une impression déjà enregistrée.
- Un restant changé par une autre impression (validée, annulée, corrigée) n'est pas un doute.
- Plus de grammes que le restant : la bobine passe à 0 g, « À vérifier ». « Terminée » seulement si l'AMS l'a vue se vider
  (règle existante).
- Les impressions en attente à la mise à jour restent en attente, comme avant.

## Ce qu'on voit

Accueil : « Support casque — **45 g déjà retirés** de Azure Film Noir. Comment est la pièce ? » [Réussie] [Avec défauts] [Ratée]
[Test]. Répondre range la carte ; rien n'est retiré une deuxième fois. Arrêtée : « environ 12 g », et [OK]. « Corriger » :
changer la bobine, corriger les grammes, annuler le retrait. Une impression à valider dit que rien n'est encore retiré.

## Corriger plus tard

Annuler et corriger les grammes marchent même si d'autres impressions ont suivi : leurs restants sont refaits. Un restant noté
à la main depuis ne bouge pas. Seule une bobine sortie du stock bloque.

## Approches

1. **Changer la valeur par défaut et réduire les doutes (retenue).**
2. Tout retirer, même incertain : écarté, une mauvaise bobine serait débitée.
3. Valider tout seul après un délai : écarté, plus difficile à comprendre.

« Déjà vue » demande une table `seen_prints` (base 18, sans toucher aux données).

## Tâches

1. Retrait : print_job, print_log, prints, réglage. 2. Annuler et corriger : print_correct, routes. 3. Écrans : print-done.js,
historique, réglages, messages, anglais. 4. Documentation, parcours Chrome, relecture.
