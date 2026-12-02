"""Outils partagés par les tests Playwright d'Italiennes.

Les tests attendent un serveur sur la racine du dépôt :  python3 -m http.server 8800
(le script lancer.sh s'en occupe). Chrome : /usr/bin/google-chrome par défaut, ou $CHROME.
"""
import json, os
ICI = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get('PORT', '8800'))
URL = f'http://localhost:{PORT}/index.html'
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
MP3 = open(os.path.join(ICI, 'fixtures', 'silence.mp3'), 'rb').read()
SCENE_COURTE = open(os.path.join(ICI, 'fixtures', 'scene-courte.txt'), encoding='utf-8').read()

# Pièce de référence (Orphelins à temps partiel, 686 répliques). Texte protégé par le droit
# d'auteur : le fichier n'est PAS dans le dépôt public (voir .gitignore). Sans lui, les tests
# qui en dépendent sont sautés.
_CHEMIN_PIECE = os.path.join(ICI, 'fixtures', 'orphelins.json')
PIECE = json.load(open(_CHEMIN_PIECE, encoding='utf-8')) if os.path.exists(_CHEMIN_PIECE) else None
PIECE_ID = 'orphelins-babouin-bundled'

JS_INJECTER = """async p=>{await DB.put('plays',p);if(!S.plays.some(x=>x.id===p.id))S.plays.unshift(p);renderLibrary();}"""

def exiger_piece():
    if PIECE is None:
        print('SAUTÉ : tests/fixtures/orphelins.json absent (pièce de référence hors dépôt)')
        raise SystemExit(0)

def injecter_sync(page):
    exiger_piece(); page.evaluate(JS_INJECTER, PIECE)

async def injecter(page):
    exiger_piece(); await page.evaluate(JS_INJECTER, PIECE)

def est_local(url):
    return url.startswith(f'http://localhost:{PORT}/')
