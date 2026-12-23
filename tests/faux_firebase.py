"""Faux Firebase (Realtime Database compat) pour les tests de troupe, côté Python.

Les appels de l'app passent par https://fakefb.test/{op} et sont servis par handle_fb.
Les règles de database.rules.json sont imitées dans allowed() (sessions, users, shared_recordings).
Les transactions (ref.transaction) sont rejouées côté client : lecture, calcul, puis écriture
conditionnelle « cas » ; si la valeur a changé entre-temps, la fonction est rejouée, comme le SDK.
HOOKS_CAS : fonctions appelées avant chaque « cas » (pour simuler une écriture concurrente).
"""
import json
import commun

STORE = {}
WRITES = []; DENIED = []; CAS = []
HOOKS_CAS = []

def parts(p): return [x for x in (p or '').strip('/').split('/') if x]

def get(path):
    cur = STORE
    for k in parts(path):
        if isinstance(cur, dict): cur = cur.get(k)
        elif isinstance(cur, list):
            try: cur = cur[int(k)]
            except Exception: cur = None
        else: return None
        if cur is None: return None
    return cur

def setv(path, val):
    ks = parts(path)
    if not ks:
        STORE.clear(); STORE.update(val or {}); return
    cur = STORE
    for k in ks[:-1]:
        if not isinstance(cur.get(k), dict): cur[k] = {}
        cur = cur[k]
    if val is None: cur.pop(ks[-1], None)
    else: cur[ks[-1]] = json.loads(json.dumps(val))

def _note_ok(val):
    return val is None or (isinstance(val.get('text'), str) and isinstance(val.get('at'), (int, float)))

def allowed(uid, path, val):
    ks = parts(path)
    if not ks: return False
    if ks[0] == 'users': return len(ks) > 1 and ks[1] == uid
    if ks[0] == 'sessions' and len(ks) >= 2:
        sess = get('sessions/' + ks[1])
        if sess is None and not (len(ks) == 2 and isinstance(val, dict) and val.get('createdBy') == uid): return False
        if sess is None or sess.get('createdBy') == uid:
            # .validate des notes, même pour le créateur
            if len(ks) == 2 and isinstance(val, dict): notes = val.get('notes') or {}
            elif len(ks) == 3 and ks[2] == 'notes': notes = val or {}
            else: notes = {}
            for byUid in (notes or {}).values():
                for n in (byUid or {}).values():
                    if not _note_ok(n): return False
            return True
        if len(ks) >= 4 and ks[2] == 'members' and ks[3] == uid: return True
        if len(ks) >= 5 and ks[2] == 'notes' and ks[4] == uid: return _note_ok(val)
        return False
    if ks[0] == 'shared_recordings' and len(ks) >= 2:
        cur = get('shared_recordings/' + ks[1])
        return (cur is None or cur.get('uploadedBy') == uid) and (val is None or val.get('uploadedBy') == uid)
    return False

def _canon(v): return json.dumps(v, sort_keys=True)

def handle_fb(route):
    req = route.request; op = req.url.rsplit('/', 1)[-1]
    body = json.loads(req.post_data or '{}'); path = body.get('path', ''); uid = body.get('uid'); val = body.get('value')
    res = {'value': None}
    if op == 'get': res['value'] = get(path)
    elif op == 'cas':
        for h in list(HOOKS_CAS): h(path)
        CAS.append((uid, path))
        if _canon(get(path)) != _canon(val.get('expect')): res['value'] = {'ok': False}
        elif not allowed(uid, path, val.get('value')):
            DENIED.append((uid, [path])); res = {'error': 'PERMISSION_DENIED ' + path}
        else:
            setv(path, val.get('value')); WRITES.append((uid, 'cas', path)); res['value'] = {'ok': True}
    elif op in ('set', 'update'):
        items = [(path, val)] if op == 'set' else [((path.rstrip('/') + '/' + k) if path else k, v) for k, v in (val or {}).items()]
        bad = [p for p, v in items if not allowed(uid, p, v)]
        if bad: DENIED.append((uid, bad)); res = {'error': 'PERMISSION_DENIED ' + bad[0]}
        else:
            for p, v in items: setv(p, v); WRITES.append((uid, op, p))
    route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json'}, body=json.dumps(res))

FAKE_APP = r"""
(function(){
  const UID=window.__FAKE_UID||'anon';
  async function call(op,path,value){
    const r=await fetch('https://fakefb.test/'+op,{method:'POST',body:JSON.stringify({path,value:value===undefined?null:value,uid:UID})});
    const j=await r.json(); if(j.error){const e=new Error(j.error);e.code='PERMISSION_DENIED';throw e;} return j.value;
  }
  const snap=(path,v)=>({val:()=>v==null?null:JSON.parse(JSON.stringify(v)),exists:()=>v!=null,key:path.split('/').pop()});
  const LIS=[];
  function ref(path){
    path=(path||'').replace(/^\/+|\/+$/g,'');
    return {path,
      set:v=>call('set',path,v), update:v=>call('update',path,v), remove:()=>call('set',path,null),
      once:async()=>snap(path,await call('get',path)),
      // Comme le SDK : premier passage sur le cache local (ici vide), puis rejeu sur l'état réel
      async transaction(fn){
        let cur=null;
        for(let i=0;i<25;i++){
          const nv=fn(cur==null?null:JSON.parse(JSON.stringify(cur)));
          if(nv===undefined)return {committed:false,snapshot:snap(path,cur)};
          const r=await call('cas',path,{expect:cur??null,value:nv??null});
          if(r&&r.ok)return {committed:true,snapshot:snap(path,nv)};
          cur=await call('get',path);
        }
        throw new Error('transaction : trop de conflits');
      },
      on(ev,cb,err){let last='\u0000';const tick=async()=>{try{const v=await call('get',path);const s=JSON.stringify(v??null);if(s!==last){last=s;cb(snap(path,v));}}catch(e){err&&err(e);}};
        tick();const h=setInterval(tick,250);LIS.push({path,h});return cb;},
      off(){for(let i=LIS.length-1;i>=0;i--)if(LIS[i].path===path){clearInterval(LIS[i].h);LIS.splice(i,1);}},
      child(c){return ref(path+'/'+c);}};
  }
  window.__fakeListeners=LIS;
  const db={ref};
  const st={ref:()=>({put:async()=>({}),getDownloadURL:async()=>'',delete:async()=>{}})};
  window.firebase={apps:[],initializeApp(){this.apps.push({});},database:()=>db,storage:()=>st,
    auth:()=>({signInAnonymously:async()=>({user:{uid:UID}})})};
})();
"""

def make_ctx(browser, uid, errors, tag):
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, service_workers='block')
    ctx.add_init_script(f"window.__FAKE_UID={json.dumps(uid)};try{{localStorage.setItem('it.welcomed','1')}}catch(e){{}}")
    def router(route):
        u = route.request.url
        if u.startswith('https://fakefb.test/'): return handle_fb(route)
        if u.startswith('https://www.gstatic.com/firebasejs/'):
            body = FAKE_APP if u.endswith('firebase-app-compat.js') else '/* vide */'
            return route.fulfill(status=200, content_type='application/javascript', body=body)
        if commun.est_local(u): return route.continue_()
        return route.abort()
    ctx.route('**/*', router)
    page = ctx.new_page()
    page.on('pageerror', lambda e: errors.append(f'[{tag}] {e}'))
    page.on('dialog', lambda d: d.accept())
    return ctx, page

def wait(page, expr, timeout=8000):
    page.wait_for_function(expr, timeout=timeout)

def check(cond, msg):
    print(('OK   ' if cond else 'FAIL ') + msg)
    if not cond: check.fails += 1
check.fails = 0
