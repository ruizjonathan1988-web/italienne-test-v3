"""Import d'un texte (collé ou fichier) et bilan d'import, en format téléphone.

Vérifie : chiffres du bilan (répliques, scènes, personnages), bouton « Corriger » qui ouvre l'éditeur,
alerte quand le format n'est pas reconnu, « Voir le texte extrait », import d'un fichier TXT en
Windows-1252. Captures d'écran dans /tmp/italiennes-bilan-*.png.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import commun
from playwright.sync_api import sync_playwright

ICI = os.path.dirname(os.path.abspath(__file__))
TARTUFFE = open(os.path.join(ICI, 'fixtures', 'formats', 'tartuffe-nom-seul.txt'), encoding='utf-8').read()
TABS = os.path.join(ICI, 'fixtures', 'formats', 'tabulations-crlf.txt')
PROSE = '\n'.join(f"Le vent soufflait sur la lande depuis des heures et personne au village n'osait sortir ({i})." for i in range(30))
PROCHES = 'Scène 1\n' + '\n'.join(['Ursule : Qui est là ?', 'Victor : Moi.', 'Ursule : Encore toi ?', 'Victor : Toujours.',
                                    'Ursule Poivron : Je passais.', 'Ursule Poivron : Bonsoir.', 'LE FACTEUR : Un colis !'])

ko = 0
def ok(c, m):
    global ko
    print(('OK    ' if c else 'ÉCHEC ') + m)
    if not c: ko += 1

def coller(pg, texte, titre):
    pg.evaluate("closeBilan();showScreen('import')")
    pg.fill('#paste-area', texte); pg.fill('#play-title', titre)
    pg.click('button:has-text("Analyser")')
    pg.wait_for_selector('#bilan-modal.show', timeout=5000)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=commun.CHROME)
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
    pg.route('**/*', lambda r: r.continue_() if commun.est_local(r.request.url) else r.abort())
    pg.goto(commun.URL); pg.wait_for_timeout(1500)
    pg.evaluate("typeof closeWelcome==='function'&&closeWelcome()")

    # 1. Texte reconnu (nom seul sur sa ligne, Molière) : chiffres, personnages, aucune alerte
    coller(pg, TARTUFFE, 'Tartuffe')
    chiffres = [pg.inner_text(s) for s in ('#bilan-nb-repliques', '#bilan-nb-scenes', '#bilan-nb-roles')]
    ok(chiffres == ['10', '2', '2'], f'bilan Tartuffe : répliques/scènes/personnages = {chiffres}')
    roles = pg.locator('.bilan-roles li').all_inner_texts()
    ok([r.replace('\n', ' ') for r in roles] == ['TARTUFFE 5 répliques', 'DORINE 5 répliques'], f'liste des personnages : {roles}')
    ok(pg.locator('.bilan-alerte.ok').count() == 1 and pg.locator('.bilan-alerte.grave').count() == 0, 'aucune alerte, message « Tout semble bien reconnu »')
    ok(pg.evaluate("S.play&&S.play.title==='Tartuffe'"), 'la pièce est ouverte derrière le bilan')
    pg.screenshot(path='/tmp/italiennes-bilan-ok.png')
    pg.click('#bilan-corriger'); pg.wait_for_timeout(300)
    ok(not pg.is_visible('#bilan-modal') and pg.evaluate("document.getElementById('screen-editor').classList.contains('active')")
       and 'TARTUFFE : Laurent, serrez' in pg.input_value('#editor-area'), '« Corriger » ouvre l’éditeur sur la pièce importée')

    # 2. Noms proches et personnage qui ne parle qu'une fois
    coller(pg, PROCHES, 'Proches')
    alertes = ' | '.join(pg.locator('.bilan-alerte').all_inner_texts())
    ok('« Ursule » et « Ursule Poivron » se ressemblent' in alertes, 'alerte noms proches')
    ok("« LE FACTEUR » ne parle qu'une fois" in alertes, 'alerte personnage qui ne parle qu’une fois')
    pg.screenshot(path='/tmp/italiennes-bilan-alertes.png')
    pg.click('#bilan-ok'); pg.wait_for_timeout(200)
    ok(not pg.is_visible('#bilan-modal'), '« C’est bon » ferme le bilan')

    # 3. Texte non reconnu : alerte, « Voir le texte extrait », pas de pièce créée
    n_avant = pg.evaluate('S.plays.length')
    coller(pg, PROSE, 'Roman')
    grave = pg.locator('.bilan-alerte.grave').all_inner_texts()
    ok(pg.inner_text('#bilan-nb-repliques') == '0' and any("aucune réplique" in g and 'format' in g for g in grave), f'alerte format non reconnu : {grave}')
    ok(pg.locator('#bilan-corriger').count() == 0 and pg.is_visible('#bilan-voir'), 'bouton « Voir le texte extrait » à la place de « Corriger »')
    ok(not pg.is_visible('#bilan-texte'), 'texte extrait masqué au départ')
    pg.click('#bilan-voir'); pg.wait_for_timeout(200)
    ok(pg.is_visible('#bilan-texte') and 'Le vent soufflait sur la lande' in pg.inner_text('#bilan-texte'), '« Voir le texte extrait » montre ce que l’app a reçu')
    pg.screenshot(path='/tmp/italiennes-bilan-echec.png')
    ok(pg.evaluate('S.plays.length') == n_avant and pg.input_value('#paste-area').startswith('Le vent'), 'aucune pièce créée, le texte reste dans la zone à coller')

    # 4. Très peu de répliques pour la longueur du texte
    peu = 'Scène 1\nMARIE : Bonjour.\nPAUL : Salut.\n' + PROSE
    coller(pg, peu, 'Peu')
    ok(any("n'a reconnu que 2 répliques" in g for g in pg.locator('.bilan-alerte.grave').all_inner_texts()), 'alerte « n’a reconnu que 2 répliques »')

    # 5. Fichier TXT (tabulations, \r\n) puis TXT en Windows-1252
    pg.evaluate("closeBilan();showScreen('import')")
    pg.set_input_files('#file-input', TABS); pg.wait_for_selector('#bilan-modal.show', timeout=5000)
    ok(pg.inner_text('#bilan-nb-repliques') == '10' and pg.inner_text('#bilan-nb-roles') == '3', 'fichier TXT « NOM⇥texte » en \\r\\n : 10 répliques, 3 personnages')
    pg.evaluate("closeBilan();showScreen('import')")
    cp1252 = 'Scène 1\r\nHÉLÈNE : Déjà là ?\r\nGÉRARD : Évidemment.\r\nHÉLÈNE : Très bien.\r\n'.encode('cp1252')
    pg.set_input_files('#file-input', files=[{'name': 'windows.txt', 'mimeType': 'text/plain', 'buffer': cp1252}])
    pg.wait_for_selector('#bilan-modal.show', timeout=5000)
    ok([r.split('\n')[0] for r in pg.locator('.bilan-roles li').all_inner_texts()] == ['HÉLÈNE', 'GÉRARD'], 'fichier TXT Windows-1252 : accents corrects')

    ok(not errs, f'aucune erreur JavaScript {errs}')
    b.close()
print(f'\n{ko} ÉCHEC(S)' if ko else '\nTOUT OK')
sys.exit(1 if ko else 0)
