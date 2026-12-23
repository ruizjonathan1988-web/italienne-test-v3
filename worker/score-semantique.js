// Worker Cloudflare « score sémantique » d'Italiennes
// Compare la réplique dite au micro avec le texte attendu (modèle de similarité de phrases HuggingFace).
//
// À déployer à la place du Worker actuel (Cloudflare > Workers > shrill-math-c830 > Modifier le code).
// Aucune variable à créer : il reprend le secret HF_KEY déjà présent sur le Worker.
// Variables facultatives : HF_URL (autre modèle), ORIGINES (autres origines, séparées par des virgules).
//
// HuggingFace a fermé api-inference.huggingface.co (réponse 410) : on passe par router.huggingface.co.
// Si le modèle multilingue n'y est plus servi, on se rabat sur un second modèle.
//
// Protections : seules les pages de l'app peuvent l'appeler depuis un navigateur (contrôle de l'origine
// et CORS), textes limités en taille, et nombre d'appels limité par adresse IP.
// Limite honnête : un script hors navigateur peut imiter l'en-tête Origin. Le plafond par IP et la taille
// maximale bornent alors ce qu'il peut consommer de ton quota.

const MAX_CARACTERES = 600;      // par phrase
const MAX_APPELS = 40;           // par IP…
const FENETRE_MS = 60_000;       // …et par minute (mémoire de l'instance, approximatif mais suffisant)
const compteurs = new Map();
const ORIGINES_PAR_DEFAUT = 'https://ruizjonathan1988-web.github.io';
const MODELES = [
  'https://router.huggingface.co/hf-inference/models/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/pipeline/sentence-similarity',
  'https://router.huggingface.co/hf-inference/models/sentence-transformers/all-MiniLM-L6-v2/pipeline/sentence-similarity',
];

function cors(origine) {
  return {
    'Access-Control-Allow-Origin': origine,
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Max-Age': '86400',
    'Vary': 'Origin',
  };
}
function reponse(corps, statut, entetes) {
  return new Response(typeof corps === 'string' ? corps : JSON.stringify(corps), {
    status: statut, headers: { 'Content-Type': 'application/json', ...entetes },
  });
}
function tropDAppels(ip) {
  const maintenant = Date.now();
  const c = compteurs.get(ip);
  if (!c || maintenant - c.debut > FENETRE_MS) { compteurs.set(ip, { debut: maintenant, n: 1 }); return false; }
  c.n++;
  if (compteurs.size > 5000) compteurs.clear(); // éviter que la mémoire grossisse sans fin
  return c.n > MAX_APPELS;
}

export default {
  async fetch(requete, env) {
    const autorisees = (env.ORIGINES || ORIGINES_PAR_DEFAUT).split(',').map(s => s.trim()).filter(Boolean);
    const origine = requete.headers.get('Origin') || '';
    const locale = /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origine);
    if (!autorisees.includes(origine) && !locale) return reponse({ erreur: 'origine refusée' }, 403, {});
    const entetes = cors(origine);

    if (requete.method === 'OPTIONS') return new Response(null, { status: 204, headers: entetes });
    if (requete.method !== 'POST') return reponse({ erreur: 'méthode refusée' }, 405, entetes);

    const ip = requete.headers.get('CF-Connecting-IP') || 'inconnue';
    if (tropDAppels(ip)) return reponse({ erreur: 'trop d’appels, réessaie dans une minute' }, 429, entetes);

    let donnees;
    try { donnees = await requete.json(); } catch { return reponse({ erreur: 'JSON invalide' }, 400, entetes); }
    const source = donnees?.inputs?.source_sentence;
    const phrases = donnees?.inputs?.sentences;
    if (typeof source !== 'string' || !Array.isArray(phrases) || phrases.length !== 1 || typeof phrases[0] !== 'string')
      return reponse({ erreur: 'format attendu : {inputs:{source_sentence, sentences:[une phrase]}}' }, 400, entetes);
    if (source.length > MAX_CARACTERES || phrases[0].length > MAX_CARACTERES)
      return reponse({ erreur: 'texte trop long' }, 413, entetes);
    const cle = env.HF_KEY || env.HF_TOKEN;
    if (!cle) return reponse({ erreur: 'Worker mal configuré : secret HF_KEY absent' }, 500, entetes);

    const adresses = env.HF_URL ? [env.HF_URL] : MODELES;
    let derniere = null;
    for (const adresse of adresses) {
      let hf, texte;
      try {
        hf = await fetch(adresse, {
          method: 'POST',
          headers: { 'Authorization': `Bearer ${cle}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ inputs: { source_sentence: source, sentences: phrases } }),
        });
        texte = await hf.text();
      } catch (e) {
        // Panne réseau : réponse lisible par l'app (avec CORS) au lieu d'une erreur Cloudflare
        console.log('HuggingFace injoignable', e.message);
        return reponse({ erreur: 'service injoignable' }, 502, entetes);
      }
      // Modèle retiré ou introuvable : on essaie le suivant
      if (hf.status === 404 || hf.status === 410) { derniere = { statut: hf.status, texte }; console.log('Modèle indisponible', hf.status, adresse); continue; }
      // On relaie le vrai statut (dont 503 « modèle en chauffe », que l'app sait réessayer)
      return new Response(texte, { status: hf.status, headers: { 'Content-Type': 'application/json', ...entetes } });
    }
    return new Response(derniere?.texte || JSON.stringify({ erreur: 'aucun modèle disponible' }), { status: 502, headers: { 'Content-Type': 'application/json', ...entetes } });
  },
};
