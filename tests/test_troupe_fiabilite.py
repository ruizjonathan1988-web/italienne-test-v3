"""Fiabilité de la troupe : enregistrements qui suivent les versions du texte, « Nouveau code »
qui garde les notes partagées, note écrite par un membre pendant l'envoi d'une version."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import commun
import json
from playwright.sync_api import sync_playwright
import faux_firebase as F
from faux_firebase import get, setv, make_ctx, wait, check

BASE = commun.URL
PLAY = commun.PIECE_ID
REC = f'rec_{PLAY}_'
commun.exiger_piece()

errors = []
with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path=commun.CHROME, headless=True)
    ctxA, A = make_ctx(br, 'uidA', errors, 'A')
    ctxB, B = make_ctx(br, 'uidB', errors, 'B')
    for P in (A, B):
        P.goto(BASE); P.wait_for_timeout(800); commun.injecter_sync(P)
        wait(P, "typeof FB!=='undefined'&&FB&&FB_UID&&!FB_UID.startsWith('dev_')&&S.plays.length>0")

    # ── Créateur : session sur la pièce
    A.click('.play-card'); wait(A, "S.play&&S.play.id==='%s'" % PLAY)
    A.wait_for_timeout(600); A.evaluate("selectRole('MÈRE');closeRoleLayer()")
    A.evaluate("openPartage()"); A.click("text=Générer un code de session")
    wait(A, "!!localStorage.getItem('it.session_code')&&!!troupeMeta()")
    code1 = A.evaluate("localStorage.getItem('it.session_code')")

    # ── Membre : rejoint, télécharge la pièce, publie deux notes partagées
    B.evaluate("(async()=>{await DB.del('plays','%s');S.plays=S.plays.filter(p=>p.id!=='%s');S.play=null;})()" % (PLAY, PLAY))
    B.evaluate("showScreen('partage');$('partage-body').innerHTML='<input id=join-code-input><button onclick=joinSession()>Rejoindre</button>'")
    B.fill('#join-code-input', code1); B.click("#partage-body button:has-text('Rejoindre')")
    wait(B, "S.plays.some(p=>p.id==='%s')" % PLAY)
    B.evaluate("showScreen('library');renderLibrary()")
    B.click('.play-card'); wait(B, "S.play&&S.play.id==='%s'" % PLAY)
    B.wait_for_timeout(600); B.evaluate("selectRole('ROSALIE');closeRoleLayer()")
    for di, txt in ((47, 'Côté jardin'), (60, 'Plus fort')):
        B.evaluate(f"troupePublishNote({di},{{text:{json.dumps(txt)},color:'#4A6E9A'}})")
    wait(B, "true"); B.wait_for_timeout(300)
    check(get(f'sessions/{code1}/notes/47/uidB') and get(f'sessions/{code1}/notes/60/uidB'), 'membre : notes partagées 47 et 60 publiées')
    oldD = B.evaluate("S.dialogues.map(d=>d.text)")

    # ── Enregistrements du membre : local (10, 20, 60), cloud de l'appareil (10, 60), partagés
    B.evaluate(f"""localStorage.setItem('{REC}10','data:audio/webm;base64,DIX');
                  localStorage.setItem('{REC}20','data:audio/webm;base64,VINGT');
                  localStorage.setItem('{REC}60','data:audio/webm;base64,SOIXANTE');""")
    setv(f'users/uidB/recordings/{REC}10', {'url': 'https://stockage.test/dix.webm', 'uploadedAt': 1, 'key': REC + '10'})
    setv(f'users/uidB/recordings/{REC}60', {'url': 'https://stockage.test/soixante.webm', 'uploadedAt': 2, 'key': REC + '60'})
    setv(f'shared_recordings/{REC}10', {'url': 'https://stockage.test/p-dix.webm', 'uploadedAt': 1, 'uploadedBy': 'uidB'})
    setv(f'shared_recordings/{REC}60', {'url': 'https://stockage.test/p-soixante.webm', 'uploadedAt': 2, 'uploadedBy': 'uidB'})
    # la réplique 61 a déjà un enregistrement partagé d'un autre membre : jamais écrasé
    setv(f'shared_recordings/{REC}61', {'url': 'https://stockage.test/autre.webm', 'uploadedAt': 3, 'uploadedBy': 'uidC'})
    # Créateur : un enregistrement local sur 60, pour l'éditeur
    A.evaluate(f"localStorage.setItem('{REC}60','data:audio/webm;base64,CREATEUR')")

    # ── Créateur : édition (ajout d'une réplique avant 10, réécriture de 20)
    A.evaluate("openEditor()")
    txt = A.input_value('#editor-area')
    assert 'MÈRE : Non, mais depuis un mois' in txt
    txt = txt.replace('MÈRE : Non, mais depuis un mois', 'MÈRE : Non, mais depuis deux mois', 1)
    txt = txt.replace('ROSALIE : Maman, maman, maman, maman…', 'ROSALIE : Maman, maman, maman, maman…\nROSALIE : Ouhou ? Y a quelqu’un ?', 1)
    A.fill('#editor-area', txt)
    A.evaluate("saveEditor()"); wait(A, "S.dialogues.length===%d" % (len(oldD) + 1))
    toastA = A.inner_text('#toast')
    A.wait_for_timeout(600); A.evaluate("closeRoleLayer()")
    check(A.evaluate(f"localStorage.getItem('{REC}61')") == 'data:audio/webm;base64,CREATEUR'
          and A.evaluate(f"localStorage.getItem('{REC}60')") is None,
          'éditeur : enregistrement local du créateur 60 → 61')
    newD = A.evaluate("S.dialogues.map(d=>d.text)")
    check(newD[11] == oldD[10] and newD[61] == oldD[60] and newD[31] == oldD[30] and oldD[20] not in newD,
          'texte : 10 → 11, 30 → 31, 60 → 61, réplique 20 réécrite')

    # ── Envoi de la version 2, avec une note du membre écrite PENDANT l'envoi :
    # elle arrive entre la lecture de la transaction et son écriture (2e écriture conditionnelle)
    vu = {'n': 0}
    def note_concurrente(path):
        if path != f'sessions/{code1}/notes': return
        vu['n'] += 1
        if vu['n'] == 2:
            setv(f'sessions/{code1}/notes/30/uidB', {'text': 'Écrite pendant l’envoi', 'color': '#4A6E9A',
                 'author': 'ROSALIE', 'at': 1234, 'line': oldD[30][:60]})
    F.HOOKS_CAS.append(note_concurrente)
    A.evaluate("openPartage()")
    A.click('#btn-push-version'); wait(A, "troupeMeta().playVersion===2")
    A.wait_for_timeout(300)
    F.HOOKS_CAS.remove(note_concurrente)
    notes = get(f'sessions/{code1}/notes') or {}
    print('   notes après envoi :', {k: sorted(v) for k, v in notes.items()})
    check(vu['n'] >= 3, f'transaction rejouée après l’écriture concurrente ({vu["n"]} tentatives)')
    check((get(f'sessions/{code1}/notes/31/uidB') or {}).get('text') == 'Écrite pendant l’envoi',
          'note écrite pendant l’envoi conservée et rattachée 30 → 31')
    check(get(f'sessions/{code1}/notes/48/uidB') and get(f'sessions/{code1}/notes/61/uidB')
          and set(notes) == {'31', '48', '61'}, 'notes partagées déplacées 47 → 48, 60 → 61, anciennes places libérées')

    # ── Membre : mise à jour, ses enregistrements suivent
    B.evaluate("troupeApplyVersion()"); wait(B, "S.play.sessionVersion===2")
    toastB = B.inner_text('#toast')
    print('   toast membre :', toastB)
    ls = B.evaluate(f"Object.fromEntries(Object.keys(localStorage).filter(k=>k.startsWith('{REC}')).map(k=>[k.slice({len(REC)}),localStorage.getItem(k)]))")
    print('   enregistrements locaux :', ls)
    check(ls.get('11') == 'data:audio/webm;base64,DIX' and ls.get('61') == 'data:audio/webm;base64,SOIXANTE'
          and '10' not in ls and '60' not in ls, 'local : enregistrements 10 → 11 et 60 → 61')
    orph = [k for k in ls if k.startswith('orphelin20-')]
    check(len(orph) == 1 and ls[orph[0]] == 'data:audio/webm;base64,VINGT' and '20' not in ls,
          'local : enregistrement de la réplique réécrite conservé sous une clé orpheline')
    check('1 enregistrement sans réplique correspondante' in toastB, 'bilan : enregistrement orphelin signalé')
    cloud = get('users/uidB/recordings') or {}
    print('   cloud membre :', {k[len(REC):]: v.get('url') for k, v in cloud.items()})
    check((cloud.get(REC + '11') or {}).get('url') == 'https://stockage.test/dix.webm'
          and (cloud.get(REC + '61') or {}).get('url') == 'https://stockage.test/soixante.webm'
          and REC + '10' not in cloud and REC + '60' not in cloud,
          'cloud : entrées réécrites sous les nouvelles clés, même URL')
    check((cloud.get(REC + '61') or {}).get('path') == f'recordings/uidB/{REC}60.webm',
          'cloud : chemin du fichier d’origine gardé (pas de retéléchargement)')
    check((get(f'shared_recordings/{REC}11') or {}).get('url') == 'https://stockage.test/p-dix.webm'
          and get(f'shared_recordings/{REC}10') is None, 'partagés : 10 → 11')
    check((get(f'shared_recordings/{REC}61') or {}).get('uploadedBy') == 'uidC'
          and (get(f'shared_recordings/{REC}60') or {}).get('uploadedBy') == 'uidB',
          'partagés : l’enregistrement d’un autre membre sur 61 n’est pas écrasé, le mien reste sur 60')
    B.evaluate("openEnregistrements()"); wait(B, "!document.getElementById('enreg-list').textContent.includes('Chargement')")
    check('Réplique retirée du texte (ancienne n° 21)' in B.inner_text('#enreg-list'), 'écran Enregistrements : orphelin affiché')

    # ── « Nouveau code » : les notes partagées suivent, l'ancienne session est intacte
    A.evaluate("showScreen('partage');renderPartage()")
    A.click("#partage-body span:has-text('Nouveau code')")
    wait(A, f"localStorage.getItem('it.session_code')!=={json.dumps(code1)}&&troupeMeta()&&troupeMeta().code===localStorage.getItem('it.session_code')")
    A.wait_for_timeout(400)
    code2 = A.evaluate("localStorage.getItem('it.session_code')")
    n2 = get(f'sessions/{code2}/notes') or {}
    check(set(n2) == {'31', '48', '61'} and all('uidB' in v for v in n2.values())
          and n2['48']['uidB']['text'] == 'Côté jardin', f'nouveau code {code2} : notes partagées reprises, auteur uidB')
    check(get(f'sessions/{code1}/members/uidB') is not None and set(get(f'sessions/{code1}/notes') or {}) == {'31', '48', '61'},
          'ancienne session intacte (membres et notes)')
    check('3 notes de la troupe reprises' in A.inner_text('#toast'), 'toast : notes reprises')

    # ── Session existante à moi : update(), membres et notes gardés
    setv(f'sessions/{code2}/members/uidB', {'joinedAt': 1, 'role': 'ROSALIE', 'uid': 'uidB'})
    v = A.evaluate(f"fbCreateSession({json.dumps(code2)},{json.dumps(PLAY)})")
    s2 = get(f'sessions/{code2}')
    check(v == 2 and s2.get('playVersion') == 2 and 'uidB' in (s2.get('members') or {})
          and set(s2.get('notes') or {}) == {'31', '48', '61'},
          'session existante à moi : membres et notes conservés, version 2')
    # Un autre appareil ne peut pas reprendre le code
    check(B.evaluate(f"fbCreateSession({json.dumps(code2)},{json.dumps(PLAY)})") == 0, 'code d’un autre : refusé')
    br.close()

print('DENIED:', F.DENIED)
print('pageerrors:', errors)
print('ÉCHECS:', check.fails)
sys.exit(1 if check.fails or errors else 0)
