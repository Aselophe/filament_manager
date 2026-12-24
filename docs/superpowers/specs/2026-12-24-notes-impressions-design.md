# Notes sur les impressions, et au plus trois questions de fin

Demande : un bouton « Notes » (texte et évaluation de 1 à 10), une icône s'il y a un texte, une étoile avec le chiffre dedans ; et
si les trois dernières impressions restent sans réponse, la fenêtre se ferme pour ne pas surcharger la page.

## Règles

- Une impression a un texte (2000 caractères au plus) et une évaluation de 1 à 10, tous deux facultatifs. Les deux vides : plus de note.
- Bouton « Notes » dans l'historique, la question de fin, l'impression à valider et la fiche de la bobine. Noter ne répond pas à la
  question et ne touche pas au stock. L'avis sur un filament (« Ma note », « ★ 8 ») reste à part.
- L'accueil garde ouvertes les 3 dernières impressions sans réponse. À la fin d'une nouvelle, les plus anciennes déjà retirées se
  ferment pour de bon : répondre à une ne fait pas revenir les autres.
- Une impression dont rien n'est encore retiré ne se ferme jamais : au-delà de 3, elle est repliée sous une ligne.
- Retirée toute seule et sans réponse : « Terminée » dans l'historique, comptée « Sans réponse » dans les chiffres, jamais réussie.
  On peut répondre plus tard. Les impressions d'avant gardent leur résultat.

## Approches

- Résultat « sans réponse » : une table des impressions sans réponse, remplie au retrait automatique et vidée par la réponse (retenu).
  La déduire de « retirée toute seule et pas vue » aurait changé les chiffres déjà affichés.
- Notes : une table à part (retenu) plutôt que des colonnes dans `prints` : le module normal ouvre encore les sauvegardes.

## Tâches

1. Base, services et routes : notes, sans réponse, fermeture. 2. Écrans. 3. Documentation, relecture, bêta.
