"""Édition directe depuis l'écran de lecture (appui long sur une ligne, fenêtre « Personnages »).

Sur la pièce de référence, avec un rôle choisi, une note et un marque-page : modifier le texte,
changer de personnage, didascalie ↔ réplique, couper en deux, fusionner, insérer, supprimer,
renommer un personnage (répliques, groupes « A et B », voix et rôle choisi suivent), fusionner
deux personnages, supprimer un personnage, annuler (10 modifications de suite), sauvegarde
(rechargement de la page), et refus pour un membre de session. Captures en 380 × 800 (Fold plié)
dans /tmp/italiennes-edition-*.png.
"""
import sys, os, re, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import commun
from playwright.sync_api import sync_playwright

commun.exiger_piece()
PID = commun.PIECE_ID
errors, res = [], {}
def ok(name, cond, info=''):
    res[name] = bool(cond); print(('OK  ' if cond else 'FAIL'), name, info)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=commun.CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 380, 'height': 800}, has_touch=True, is_mobile=True, device_scale_factor=2)
    ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith(('http://localhost', 'http://127.0.0.1')) else r.abort())
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)))
    E = pg.evaluate
    def shot(nom): pg.wait_for_timeout(350); pg.screenshot(path=f'/tmp/italiennes-edition-{nom}.png')
    def attendre(): pg.wait_for_function("!_edBusy"); pg.wait_for_timeout(150)
    def act(sel): pg.click(sel); attendre()
    def D(i): return E(f"(d=>d&&d.role+'|'+d.text)(S.dialogues[{i}])")
    def n(): return E("S.dialogues.length")
    def toast(): return E("document.querySelector('#ed-toast .msg')?.textContent||''")
    def role_btn(nom):
        return pg.locator('#ed-sheet .ed-btn[data-act=role]').filter(has=pg.locator('.lbl', has_text=re.compile('^' + re.escape(nom) + '$')))
    def note_sur():
        return E("Object.entries(S.notes).filter(([k,v])=>v.text==='NOTE-TEST').map(([k])=>+k)")

    def ouvrir():
        pg.goto(commun.URL); pg.wait_for_timeout(1200)
        E("localStorage.setItem('it.welcomed','1');try{closeWelcome()}catch{}")
        E(f"openPlay('{PID}')"); pg.wait_for_timeout(1200)
        E("closeRoleLayer()")

    pg.goto(commun.URL); pg.wait_for_timeout(1200); commun.injecter_sync(pg)
    ouvrir()
    E("selectRole('ROSALIE')"); pg.wait_for_timeout(300)
    N0 = n()
    # Note sur la réplique 30, marque-page sur 40, voix de AXEL (pour vérifier qu'elle suit le renommage)
    TXT30 = D(30)
    E("openNote(30)"); pg.fill('#note-text', 'NOTE-TEST'); pg.click("#notes-modal button:has-text('Sauvegarder')"); pg.wait_for_timeout(250)
    E("toggleBookmark(40)"); pg.wait_for_timeout(200)
    TXT40 = D(40)
    E("S.voiceAssignments['AXEL']='voix-test-axel';_syncVoiceByPlay();saveSettings()")
    E("S.play.sessionPushedAt=Date.now()-1000")
    ok('note posée sur 30', note_sur() == [30])

    # ── 1. Modifier le texte (menu d'appui long → « Modifier le texte »)
    E("jumpLine(20)"); pg.wait_for_timeout(300)
    E("showLineMenu(20)"); shot('1-menu-replique')
    ok('menu : bouton Modifier le texte', pg.is_visible('#line-menu-edit'))
    pg.click('#line-menu-edit'); shot('2-modifier-texte')
    ancien20 = D(20)
    pg.fill('#ed-text', 'Texte corrigé par le metteur en scène.')
    act('#ed-ok')
    ok('texte modifié', D(20) == ancien20.split('|')[0] + '|Texte corrigé par le metteur en scène.', D(20))
    ok('toast « Réplique modifiée » + Annuler', 'Réplique modifiée' in toast() and pg.is_visible('#ed-toast-undo'), toast())
    shot('3-toast-annuler')
    ok('note toujours sur 30', note_sur() == [30] and D(30) == TXT30)
    ok('position de lecture gardée', E("S.lineIdx") == 20)
    ok('pièce marquée modifiée (non envoyée)', E("(S.play.editedAt||0)>(S.play.sessionPushedAt||0)"))
    ok('rôle choisi inchangé', E("S.myRoles") == ['ROSALIE'])

    # ── 2. Changer de personnage, puis Annuler par le toast
    role21 = D(21).split('|')[0]
    cible = 'MÈRE' if role21 != 'MÈRE' else 'PÈRE'
    E("showLineMenu(21)"); pg.click('#line-menu-more'); shot('4-corrections')
    pg.click('#ed-act-role'); shot('5-choix-personnage')
    role_btn(cible).click(); attendre()
    ok('personnage changé', D(21).split('|')[0] == cible, D(21))
    act('#ed-toast-undo')
    ok('Annuler (toast) : personnage remis', D(21).split('|')[0] == role21, D(21))

    # ── 3. Réplique → didascalie → réplique
    t22 = D(22)
    E("edLineSheet(S.play.lines.indexOf(S.dialogues[22]))"); act('#ed-act-todir')
    ok('réplique → didascalie', n() == N0 - 1 and D(22) != t22)
    ok('note suit (30 → 29)', note_sur() == [29] and D(29) == TXT30, str(note_sur()))
    li = E(f"S.play.lines.findIndex(l=>l.type==='direction'&&l.text===%s)" % json.dumps(t22.split('|', 1)[1]))
    E(f"edLineSheet({li})"); pg.click('#ed-act-todlg')
    role_btn(t22.split('|')[0]).click(); attendre()
    ok('didascalie → réplique', n() == N0 and D(22) == t22, D(22))
    ok('note revenue sur 30', note_sur() == [30] and D(30) == TXT30)

    # ── 4. Couper en deux, puis fusionner
    t25 = D(25); mots = t25.split('|', 1)[1].split()
    E("edLineSheet(S.play.lines.indexOf(S.dialogues[25]))"); pg.click('#ed-act-split')
    if len(mots) >= 3:
        pg.click('#ed-words .ed-word[data-w="2"]')
    shot('6-couper-en-deux')
    act('#ed-ok')
    ok('coupée en deux', n() == N0 + 1 and D(25).split('|')[0] == D(26).split('|')[0] == t25.split('|')[0], D(25) + ' / ' + D(26))
    ok('note suit (30 → 31)', note_sur() == [31])
    E("edLineSheet(S.play.lines.indexOf(S.dialogues[26]))"); act('#ed-act-merge')
    ok('fusion avec la précédente', n() == N0 and D(25) == t25.split('|')[0] + '|' + ' '.join(mots), D(25))
    ok('note revenue sur 30 après fusion', note_sur() == [30])

    # ── 5. Insérer une réplique après, puis la supprimer
    E("edLineSheet(S.play.lines.indexOf(S.dialogues[10]))"); pg.click('#ed-act-insert')
    role_btn('ANTOINE').click(); pg.wait_for_timeout(200); shot('7-inserer')
    pg.fill('#ed-text', 'Réplique ajoutée en répétition.'); act('#ed-ok')
    ok('réplique insérée', n() == N0 + 1 and D(11) == 'ANTOINE|Réplique ajoutée en répétition.', D(11))
    ok('note suit l\'insertion (30 → 31)', note_sur() == [31] and D(31) == TXT30)
    ok('marque-page suit (40 → 41)', E("[...S.bookmarks]") == [41] and D(41) == TXT40)
    E("edLineSheet(S.play.lines.indexOf(S.dialogues[11]))"); pg.click('#ed-act-del'); shot('8-supprimer-confirmer')
    ok('confirmation dans une fenêtre de l\'app', pg.is_visible('#ed-sheet #ed-ok'))
    act('#ed-ok')
    ok('réplique supprimée', n() == N0 and D(11) != 'ANTOINE|Réplique ajoutée en répétition.')
    ok('note suit la suppression (31 → 30)', note_sur() == [30] and D(30) == TXT30)
    ok('marque-page suit (41 → 40)', E("[...S.bookmarks]") == [40])
    # supprimer la réplique annotée, puis Annuler : la note revient
    E("edDelete(S.play.lines.indexOf(S.dialogues[30]))"); act('#ed-ok')
    ok('réplique annotée supprimée : note retirée', note_sur() == [] and n() == N0 - 1)
    act('#ed-toast-undo')
    ok('Annuler : réplique et note revenues', note_sur() == [30] and D(30) == TXT30 and n() == N0)

    # ── 6. Renommer un personnage (fenêtre Personnages)
    nb_ros = E("S.dialogues.filter(d=>d.role==='ROSALIE').length")
    E("edRolesSheet()"); shot('9-personnages')
    role_btn('ROSALIE').click(); shot('10-actions-personnage')
    pg.click('#ed-role-rename'); pg.fill('#ed-name', 'ROSALIE DUPONT'); shot('11-renommer'); act('#ed-ok')
    ok('renommage : les répliques suivent', E("S.dialogues.filter(d=>d.role==='ROSALIE DUPONT').length") == nb_ros and E("S.dialogues.filter(d=>d.role==='ROSALIE').length") == 0)
    ok('renommage : rôle choisi suit', E("S.myRoles") == ['ROSALIE DUPONT'] and E("S.myRole") == 'ROSALIE DUPONT', str(E("S.myRoles")))
    ok('renommage : liste des rôles', E("S.play.roles.some(r=>r.name==='ROSALIE DUPONT')&&!S.play.roles.some(r=>r.name==='ROSALIE')"))
    # groupe « AXEL et ALEX » et voix
    E("edRenameRole('AXEL','AXELLE')"); attendre()
    ok('renommage : le groupe suit (AXELLE et ALEX)', E("S.play.roles.some(r=>r.name==='AXELLE et ALEX')&&!S.play.roles.some(r=>r.name==='AXEL et ALEX')"))
    ok('renommage : la voix suit', E("S.voiceAssignments['AXELLE']") == 'voix-test-axel' and E("S.voiceAssignments['AXEL']") is None)
    ok('renommage : distribution rangée par pièce', E(f"JSON.parse(localStorage.getItem('it.settings')).voiceByPlay['{PID}'].voices['AXELLE']") == 'voix-test-axel')

    # ── 7. Fusionner deux personnages (faute de frappe créée par « Nouveau personnage… »)
    nb_clara = E("S.dialogues.filter(d=>d.role==='CLARA').length")
    i_clara = E("S.dialogues.findIndex(d=>d.role==='CLARA')")
    E(f"edChangeRole(S.play.lines.indexOf(S.dialogues[{i_clara}]))")
    pg.click("#ed-sheet .ed-btn[data-act=new]"); pg.fill('#ed-name', 'CLARRA'); act('#ed-ok')
    ok('nouveau personnage créé', E("S.play.roles.some(r=>r.name==='CLARRA')") and D(i_clara).startswith('CLARRA|'))
    E("edRolesSheet()"); role_btn('CLARRA').click(); pg.click('#ed-role-merge')
    role_btn('CLARA').click(); shot('12-fusionner-confirmer'); act('#ed-ok')
    ok('fusion : CLARRA disparaît, CLARA retrouve ses répliques', not E("S.play.roles.some(r=>r.name==='CLARRA')") and E("S.dialogues.filter(d=>d.role==='CLARA').length") == nb_clara)

    # ── 8. Supprimer un personnage inutile, puis Annuler
    E("edRolesSheet()"); role_btn('TOUS LES ENFANTS').click(); pg.click('#ed-role-del'); act('#ed-ok')
    ok('personnage supprimé : sa ligne devient didascalie', not E("S.play.roles.some(r=>r.name==='TOUS LES ENFANTS')") and E("S.play.lines.some(l=>l.type==='direction'&&l.text.startsWith('TOUS LES ENFANTS : '))") and n() == N0 - 1)
    ok('note suit', E("S.notes[%d]?.text" % (note_sur()[0] if note_sur() else -1)) == 'NOTE-TEST' and D(note_sur()[0]).split('|', 1)[1] == TXT30.split('|', 1)[1])
    act('#ed-toast-undo')
    ok('Annuler : personnage rétabli', E("S.play.roles.some(r=>r.name==='TOUS LES ENFANTS')") and n() == N0)

    # ── 9. Annuler 10 modifications de suite
    sig = E("_edSig(S.play.lines)")
    for k in range(10):
        E(f"edApply('Essai {k}',w=>{{const l=w.find(x=>x.type==='dialogue'&&x.idx>={100 + k});l.text='essai {k}';}})"); attendre()
    ok('10 modifications gardées', E("_edUndo.length") >= 10, str(E("_edUndo.length")))
    for k in range(10):
        E("edUndo()"); attendre()
    ok('10 annulations : texte d\'avant', E("_edSig(S.play.lines)") == sig)
    ok('note toujours sur la bonne réplique', note_sur() == [30] and D(30).split('|', 1)[1] == TXT30.split('|', 1)[1])

    # ── 10. Sauvegarde : rechargement de la page
    E("selectRole('ROSALIE DUPONT')")
    ouvrir()
    ok('rechargé : texte modifié gardé', D(20).endswith('|Texte corrigé par le metteur en scène.'), D(20))
    ok('rechargé : renommages gardés', E("S.play.roles.some(r=>r.name==='ROSALIE DUPONT')&&S.play.roles.some(r=>r.name==='AXELLE et ALEX')"))
    ok('rechargé : note sur la bonne réplique', note_sur() == [30] and D(30).split('|', 1)[1] == TXT30.split('|', 1)[1], str(note_sur()))
    ok('rechargé : marque-page', E("[...S.bookmarks]") == [40])
    ok('rechargé : voix de AXELLE', E("S.voiceAssignments['AXELLE']") == 'voix-test-axel')

    # ── 11. Membre d'une session de troupe : ne peut pas modifier
    E(f"localStorage.setItem('it.session_code','TESTCODE');localStorage.setItem('it.session_meta',JSON.stringify({{code:'TESTCODE',playId:'{PID}',createdBy:'uid-du-metteur-en-scene',playVersion:1}}))")
    ok('membre : canEditText() faux', E("canEditText()") is False)
    E("showLineMenu(5)"); shot('13-membre-menu')
    ok('membre : menu sans Modifier, avec message', pg.is_visible('#line-menu-locked') and not pg.is_visible('#line-menu-edit'))
    pg.click('#line-menu-locked'); shot('14-membre-message')
    ok('membre : fenêtre d\'explication', 'seul le metteur en scène' in E("document.querySelector('#ed-sheet .ed-hint')?.textContent||''"))
    E("_edClose()")
    t5 = D(5)
    r = E("edApply('x',w=>{w.find(l=>l.type==='dialogue').text='piraté';})")
    ok('membre : modification refusée', r is False and D(5) == t5 and 'piraté' not in D(0))
    ok('membre : renommage refusé', E("edRenameRole('ANTOINE','TONIO')") is False or not E("S.play.roles.some(r=>r.name==='TONIO')"))
    # Créateur de la session : peut modifier
    E("const m=troupeMeta();m.createdBy=FB_UID;troupeSetMeta(m)")
    ok('créateur : canEditText() vrai', E("canEditText()") is True)
    E("localStorage.removeItem('it.session_code');localStorage.removeItem('it.session_meta')")

    ok('aucune erreur de page', not errors, str(errors))
    b.close()

echo = [k for k, v in res.items() if not v]
print('RESULTAT', 'TOUT OK' if not echo else f'{len(echo)} ÉCHEC(S) : ' + ', '.join(echo))
sys.exit(1 if echo else 0)
