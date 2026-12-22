# Contribuer à Filothèque

Merci de vouloir améliorer Filothèque ! Toute aide est la bienvenue : signaler un bug, proposer une idée,
corriger une faute, améliorer le code.

## Signaler un bug ou proposer une idée

Ouvrez une [issue](https://github.com/Aselophe/filotheque/issues/new/choose) et choisissez le formulaire
**Signaler un bug** ou **Proposer une idée**. Plus c'est précis, plus c'est rapide à traiter : version du module,
téléphone ou PC, étapes pour reproduire, capture d'écran si possible.

Avant d'écrire du code pour une grosse nouveauté, ouvrez d'abord une issue pour en discuter : cela évite de
travailler sur quelque chose qui ne sera pas retenu.

## Proposer une modification du code

1. Faites un **fork** du dépôt (bouton *Fork* en haut à droite), puis créez une branche :
   `git checkout -b ma-correction`.
2. Faites vos changements **dans la bêta** (`filament_manager_beta/`) : le module normal (`filament_manager/`)
   reçoit les nouveautés une fois qu'elles ont été essayées.
3. Ajoutez une ligne au [journal de la bêta](filament_manager_beta/CHANGELOG.md), en français, du point de vue
   de l'utilisateur.
4. Lancez les tests (voir plus bas) : ils doivent tous passer.
5. Ouvrez une **pull request** vers `main` en expliquant ce qui change et pourquoi, avec une capture d'écran si
   l'interface change.

## Les règles du projet

- **Interface en français**, phrases simples, sans jargon. Les messages d'erreur disent quoi faire.
- **Et en anglais** : tout nouveau texte affiché reçoit sa traduction dans `app/static/js/i18n-en.js` (clé = le
  texte français exact, `{0}` pour une valeur variable). Sans elle, il reste en français dans l'interface anglaise.
- **Téléphone d'abord** : tout doit rester confortable à 390 px de large, au pouce. Vérifiez aussi le PC.
- **Aucune ressource externe** : pas de CDN, de police ou de bibliothèque téléchargée par la page. L'interface
  est en JavaScript (modules ES) et en CSS, sans framework.
- **Clair et sombre** : utilisez les variables CSS (`--text`, `--surface`, `--primary`…) plutôt que des couleurs
  fixes, pour suivre le mode et la couleur d'accent.
- **Accessibilité** : boutons avec un nom (texte ou `aria-label`), zones à toucher d'au moins 40 px.
- **Les données des utilisateurs sont sacrées** : tout changement de la base passe par une migration dans
  `app/db.py` et `app/schema.sql` (nouvelle version dans `PRAGMA user_version`), qui ne modifie ni ne perd
  aucune donnée existante, et un test de migration.
- **Pas de dépendance Python sans bonne raison** : les versions de `requirements.txt` sont figées.
- Code et commentaires en français, comme le reste du projet.

## Lancer en local

```bash
cd filament_manager_beta
pip install -r requirements.txt
DATA_DIR=/tmp/filotheque SHARE_DIR=/tmp/filotheque-share uvicorn app.main:app --port 8099
```

Puis ouvrez http://localhost:8099 (mode téléphone des outils de développement du navigateur pour la vue mobile).

## Tests

```bash
pip install pytest httpx
ADDON=filament_manager_beta python -m pytest tests        # API
node --test tests/js/*.mjs                                   # calculs de l'interface
npm install                                               # playwright-core
ADDON=filament_manager_beta PYTHON=$(which python) node tests/e2e/smoke.mjs   # parcours dans Chrome
```

Les mêmes tests se lancent tout seuls sur GitHub à chaque pull request (`.github/workflows/tests.yml`), pour les
deux modules, avec un démarrage de l'image Docker.

Sans `ADDON`, les tests visent le module normal. Une nouveauté de la bêta se teste de façon à être ignorée
(pas en échec) sur le module normal tant qu'elle n'y est pas.

## Licence

En proposant une contribution, vous acceptez qu'elle soit publiée sous la [licence MIT](LICENSE) du projet.
