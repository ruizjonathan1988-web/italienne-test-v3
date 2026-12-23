#!/usr/bin/env bash
# Lance toute la batterie de tests d'Italiennes depuis la racine du dépôt.
#   bash tests/lancer.sh
# Prérequis : node, python3, playwright (pip install playwright), Google Chrome ($CHROME pour un autre chemin).
cd "$(dirname "$0")/.." || exit 1
export PORT=${PORT:-8800}
python3 -m http.server "$PORT" >/dev/null 2>&1 & SRV=$!
trap 'kill $SRV' EXIT
sleep 1
echo "== Parseur";  node tests/test_parseur.js | tail -1 || exit 1
echo "== Worker";   node tests/test_worker.mjs | tail -1
for t in securite ux general import voix micro editeur edition gestes troupe troupe_fiabilite preparer_voix voix_enregistrees; do
  echo "== $t"; timeout 600 python3 tests/test_$t.py 2>&1 | tail -4
done
