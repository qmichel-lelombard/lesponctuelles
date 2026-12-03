# Tirages au sort – Calendrier de l'Avent (Avant !) 2026

1. Récupérer les commentaires par l'API Agorapulse (clé API personnelle, jamais écrite dans le dépôt) :

       python3 telecharger.py     # tous les commentaires Instagram du 07/11 au 30/11 23:59 → exports/api/
       python3 repartir.py        # un fichier par jour : exports/jour01.csv … jour24.csv (posts listés dans posts_concours.csv)

   Variante manuelle : export CSV Agorapulse d'un post, enregistré dans `exports/jourNN.csv`.
2. Contrôler les participations, sans tirer :

       python3 tirage.py exports/jour01.csv --jour 1 --simulation

3. Tirage officiel (un gagnant + 3 suppléants par défaut) :

       python3 tirage.py exports/jour01.csv --jour 1

   ou tous les jours dont l'export est présent : `./tirage_tous.sh` (les jours déjà tirés sont ignorés).

Le résultat est écrit dans `resultats/pv_jourNN.md` (procès-verbal : nombre de participants, règles, gagnant,
suppléants, graine aléatoire, empreinte du fichier) et ajouté à `resultats/gagnants.csv`.
Un jour déjà tiré ne peut pas être retiré par erreur ; `--graine <valeur du PV>` permet de vérifier un tirage.

Règles par défaut : une chance par compte ; au moins un autre compte mentionné ; @lelombard exclu ;
gagnants des jours précédents exclus ; date limite 30/11/2026 23:59 (le tirage est refusé avant la clôture) ; 1 gagnant par jour.
Options : `--gagnants N`, `--suppleants N`, `--mentions-min N` (0 = mention non exigée),
`--date-limite "JJ/MM/AAAA HH:MM"`, `--chance-par-commentaire`, `--exclure compte1,compte2`,
`--garder-gagnants-precedents`, `--forcer`, `--organisateur`.

`exports/` et `resultats/` contiennent des données personnelles (pseudos, commentaires) : ils ne sont pas versionnés.

Contacter les gagnants (réponse publique sous le commentaire, ou message privé si le commentaire a moins de 7 jours) :

    python3 contacter.py public            # aperçu
    python3 contacter.py public --envoyer
    python3 contacter.py prive --jours 20,21 --envoyer
    python3 contacter.py public --reseau facebook --envoyer     # gagnants Facebook (resultats/facebook/)

Les envois sont notés dans `resultats/envois.csv` ; un message déjà parti n'est jamais renvoyé.

## Facebook

Mêmes tirages pour la page Facebook Le Lombard :

    python3 telecharger.py --profil facebook_651851 --sortie facebook/api
    python3 repartir.py facebook          # posts listés dans posts_concours_facebook.csv
    ./tirage_tous.sh facebook             # résultats dans resultats/facebook/

Différences : les participants sont identifiés par nom + identifiant (deux personnes peuvent porter le même nom) ;
l'identification d'un ami n'a pas de @ dans le texte Facebook, elle ne peut donc pas être contrôlée automatiquement :
elle se vérifie sur le commentaire du gagnant (à défaut, on passe au suppléant suivant, ce qui revient au même
qu'un filtrage avant tirage) ; les gagnants Facebook et Instagram sont gérés séparément (comptes non comparables).
