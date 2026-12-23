# Tests d'Italiennes

`bash tests/lancer.sh` lance tout : le parseur (node, sans navigateur), puis les scénarios Playwright
dans Chrome en format téléphone, réseau coupé (Firebase, ElevenLabs et Azure sont simulés).
Le faux Firebase des tests de troupe (transactions comprises) est dans `faux_firebase.py`.

| Fichier | Ce qu'il vérifie |
|---|---|
| `test_parseur.js` | formats de répliques (dont nom seul sur sa ligne, « Nom. — », tabulations, \r\n), didascalies ( ) [ ] * *, civilités, faux personnages, titres de scène (« I. », « ACTE PREMIER »), fusions de rôles, extraction DOCX et TXT (Windows-1252), bilan d'import |
| `test_import.py` | import collé et fichier TXT, bilan d'import (chiffres, personnages, « Corriger » → éditeur, alertes format non reconnu / noms proches / une seule réplique, « Voir le texte extrait ») ; captures dans `/tmp/italiennes-bilan-*.png` |
| `test_worker.mjs` | Worker du score sémantique : origine, CORS, taille des textes, plafond d'appels |
| `test_general.py` | import, les 8 modes, les écrans, partage de session entre deux appareils, audio (une seule voix à la fois, un seul AudioContext), injection HTML, hors ligne |
| `test_securite.py` | pièces piégées (fichier JSON, session de troupe), codes de session, suppression définitive, mémoire pleine, pause et navigation pendant la lecture, noms et mots avec apostrophe, quiz et jeu des lettres, recherche, bouton retour, micro maintenu, éditeur |
| `test_ux.py` | parcours sur téléphone : appui long, enregistrement de la voix (faux micro), surlignage, onglets, minuteur, réglages gardés, écran allumé, enchaînement automatique, notation du micro, aucun bouton coupé à 360 px |
| `test_voix.py` | distribution des voix par genre et âge, ton tiré des didascalies, contexte envoyé à ElevenLabs, SSML Azure |
| `test_micro.py` | évaluation de la réplique au relâchement du micro (appui maintenu) |
| `test_editeur.py` | l'éditeur garde le rôle choisi |
| `test_edition.py` | édition directe depuis l'écran de lecture (appui long) : texte, personnage, didascalie ↔ réplique, couper en deux, fusionner, insérer, supprimer, fenêtre Personnages (renommer avec groupes, voix et rôle choisi, fusionner, supprimer), Annuler ×10, note et marque-page qui suivent, sauvegarde après rechargement, refus pour un membre de session ; captures 380 × 800 dans `/tmp/italiennes-edition-*.png` |
| `test_gestes.py` | balayage, double tap, bouton « ⏭ MOI », réglage du balayage |
| `test_troupe.py` | versions du texte, coupes, notes partagées, à deux appareils |
| `test_troupe_fiabilite.py` | enregistrements qui suivent une nouvelle version (local, cloud, partagés, orphelins gardés), « Nouveau code » qui garde les notes partagées, note écrite par un membre pendant l'envoi d'une version |
| `test_preparer_voix.py` | voix préparées par le metteur en scène, retrouvées sans clé par un autre téléphone |
| `test_voix_enregistrees.py` | une voix générée est gardée sur le téléphone : aucun nouvel appel à la relecture ni après rechargement ; compteur, mémoire pleine ; page `comparer-voix.html` |

## Pièce de référence

Plusieurs scénarios utilisent *Orphelins à temps partiel* (686 répliques, conforme au tableau des
répliques du texte) via `tests/fixtures/orphelins.json`. Ce texte est protégé par le droit d'auteur :
le fichier est exclu du dépôt public (`.gitignore`). Sans lui, ces tests affichent « SAUTÉ ».
Les fichiers `scene-courte.txt` et `pieges-parseur.txt` sont des textes écrits pour les tests, comme ceux de
`fixtures/formats/` (un par format de pièce ; `tartuffe-nom-seul.txt` est un extrait de Molière, domaine public).
`test_parseur.js` vérifie aussi, s'ils sont présents, *L'Affaire Laferre* (`laferre.txt`, 634 répliques) et
*Orphelins* reconstruit en texte « NOM : réplique » (688 répliques), tous deux hors dépôt.
