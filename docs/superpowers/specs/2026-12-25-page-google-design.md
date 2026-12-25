# Page de présentation pour Google

Demande : « cette application n'est pas trouvable sur Google, il faut la référencer. »

## Constat
- Le dépôt date du 20 décembre 2026 : Google n'a eu que quelques jours pour le découvrir.
- La seule page est celle de GitHub. Son titre et sa présentation ne se règlent pas pour la recherche, et la recherche
  « gestion bobines filament Home Assistant » montre d'autres projets.

## Approches
- **Description et mots-clés du dépôt seulement** : rapide, mais ne donne aucune page à soi. Fait en plus, à la main.
- **Page sur GitHub Pages, une par langue** (choisie) : gratuite, titre et texte écrits pour les recherches visées, et on peut la
  déclarer dans Google Search Console, ce qui est impossible pour une page de github.com.
- **Nom de domaine à soi** : payant, à renouveler. Possible plus tard sans refaire la page.

## Choix
- `site/` : HTML et CSS simples, sans étape de construction ni ressource externe. Français à la racine, anglais dans `en/`.
- Chaque page : titre, description, adresse canonique, lien vers l'autre langue, données schema.org. Jamais d'avis ni de note inventés.
- `docs/` n'est pas publié : il contient les notes de travail.
- `robots.txt` absent : Google ne le lit qu'à la racine du domaine, pas dans `/filotheque/`.
- `tests/test_site.py` vérifie tout cela.

## À faire par le propriétaire du dépôt
1. Settings > Pages > Source : GitHub Actions, avant la fusion.
2. Google Search Console : ajouter `https://aselophe.github.io/filotheque/`, valider, envoyer `sitemap.xml`.
