# Plein écran pour les images et la caméra

**Pourquoi.** L'image du modèle fait 56 px, la photo de fin et la caméra s'arrêtent à la largeur d'une carte : on ne voit pas les détails
d'une pièce ni d'une impression en cours.

**Ce qu'on voit.** Une icône « plein écran » dans un coin de l'image du modèle, de la photo de fin, de la caméra et des photos d'une bobine.
L'image prend tout l'écran ; la croix, Échap ou « retour » referme. Sur un téléphone tenu droit, une image en largeur est tournée d'un quart
de tour pour remplir l'écran, et se remet droite si l'écran tourne. La caméra continue sans se reconnecter, avec son badge et son compteur ;
la toucher lance ou arrête le direct, comme dans la page. Dans l'historique, la petite image déplie toujours la ligne : l'image à agrandir
est dans la ligne dépliée.

**Limites.** Là où le navigateur refuse le vrai plein écran (iPhone), l'image remplit la fenêtre de l'application. Pas de zoom. Ni la base ni
l'API ne changent.

**Approches.** Retenue : une seule fenêtre pour tout, où la caméra est déplacée le temps du plein écran. Écartées : le plein écran du
lecteur vidéo (pas pour les images, ni le badge « En direct ») ; une deuxième caméra dans la fenêtre (une connexion de plus à l'imprimante).
Pendant que la caméra est en plein écran, la page derrière n'est pas redessinée : elle la reprendrait.
