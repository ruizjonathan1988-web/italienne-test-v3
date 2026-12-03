# Worker « score sémantique »

Le micro de l'app compare ce que l'enfant a dit au texte attendu grâce à un modèle HuggingFace,
appelé par un Worker Cloudflare qui garde la clé HuggingFace secrète.

Pour remplacer le Worker actuel (`shrill-math-c830`) :
1. Dans Cloudflare, ouvre le Worker shrill-math-c830, « Modifier le code », colle le contenu de `score-semantique.js` à la place de tout, puis « Déployer ». Rien d’autre : le secret HF_KEY existant est repris.
2. Dans l'app, dis une réplique au micro : un score doit s'afficher.

Si aucun score n'apparaît, ouvre les journaux (Logs) du Worker. « Modèle indisponible » sur les deux adresses veut dire que HuggingFace ne sert plus ces modèles : l'app se contente alors du score simple, sans planter.

Test sans Cloudflare : `node tests/test_worker.mjs`.
