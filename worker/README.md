# Worker « score sémantique »

Le micro de l'app compare ce que l'enfant a dit au texte attendu grâce à un modèle HuggingFace,
appelé par un Worker Cloudflare qui garde la clé HuggingFace secrète.

Pour remplacer le Worker actuel (`shrill-math-c830`) :
1. Dans Cloudflare, ouvre le Worker, note l'adresse du modèle HuggingFace qu'il appelle, puis colle à la place le contenu de `score-semantique.js`.
2. Dans Paramètres > Variables : `HF_TOKEN` (secret, ta clé actuelle), `HF_URL` (l'adresse notée), `ORIGINES` = `https://ruizjonathan1988-web.github.io`.
3. Déploie, puis vérifie dans l'app qu'une réplique dite au micro obtient bien un score.

Test sans Cloudflare : `node tests/test_worker.mjs`.
