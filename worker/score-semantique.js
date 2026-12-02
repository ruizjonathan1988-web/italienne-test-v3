// Worker Cloudflare « score sémantique » d'Italiennes
// Compare la réplique dite au micro avec le texte attendu (modèle de similarité de phrases HuggingFace).
//
// À déployer à la place du Worker actuel (Cloudflare > Workers > shrill-math-c830 > Modifier le code).
// Variables à définir dans Paramètres > Variables :
//   HF_TOKEN        (secret)  ta clé HuggingFace — même valeur qu'aujourd'hui
//   HF_URL          l'adresse du modèle appelée par ton Worker actuel (recopie-la telle quelle)
//   ORIGINES        origines autorisées, séparées par des virgules
//                   ex. https://ruizjonathan1988-web.github.io
//
// Protections : seules les pages de l'app peuvent l'appeler depuis un navigateur (contrôle de l'origine
// et CORS), textes limités en taille, et nombre d'appels limité par adresse IP.
// Limite honnête : un script hors navigateur peut imiter l'en-tête Origin. Le plafond par IP et la taille
// maximale bornent alors ce qu'il peut consommer de ton quota.

const MAX_CARACTERES = 600;      // par phrase
const MAX_APPELS = 40;           // par IP…
const FENETRE_MS = 60_000;       // …et par minute (mémoire de l'instance, approximatif mais suffisant)
const compteurs = new Map();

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
    const autorisees = (env.ORIGINES || '').split(',').map(s => s.trim()).filter(Boolean);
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
    if (!env.HF_TOKEN || !env.HF_URL) return reponse({ erreur: 'Worker mal configuré (HF_TOKEN / HF_URL)' }, 500, entetes);

    const hf = await fetch(env.HF_URL, {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${env.HF_TOKEN}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ inputs: { source_sentence: source, sentences: phrases } }),
    });
    // On relaie la réponse du modèle telle quelle (y compris 503 « modèle en chauffe », géré par l'app)
    return new Response(await hf.text(), { status: hf.status, headers: { 'Content-Type': 'application/json', ...entetes } });
  },
};
