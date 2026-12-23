#!/usr/bin/env python3
"""MINORA (MNR) Telegram Mini App backend. Python stdlib + SQLite only.
MNR balances are internal reward points, not an issued cryptocurrency."""
import base64, hashlib, hmac, json, os, re, secrets, sqlite3, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT=Path(__file__).resolve().parent
DB_PATH=os.environ.get('DB_PATH',str(ROOT/'minora.db'))
BOT_TOKEN=os.environ.get('BOT_TOKEN','')
ADMIN_IDS={int(x) for x in os.environ.get('ADMIN_IDS','').replace(' ','').split(',') if x.isdigit()}
BOT_USERNAME=os.environ.get('BOT_USERNAME','MinoraCoinBot')
WEBAPP_URL=os.environ.get('WEBAPP_URL','')
AD_WEBHOOK_SECRET=os.environ.get('AD_WEBHOOK_SECRET','')
DEMO_MODE=os.environ.get('DEMO_MODE','1' if not BOT_TOKEN else '0')=='1'
PORT=int(os.environ.get('PORT','8080'))
DEFAULTS={
 'coin_name':'MINORA','coin_symbol':'MNR','total_supply':'1000000000',
 'tap_reward':'1','energy_max':'1000','energy_regen_per_sec':'1',
 'referral_reward':'10000','referral_l1_pct':'10','referral_l2_pct':'0','referral_l3_pct':'0',
 'referral_qualify':'register','ad_reward':'250','ad_daily_limit':'10',
 'min_withdraw':'1000000','mnr_per_usd':'200000','withdraw_enabled':'1','deposit_enabled':'0',
 'daily_rewards':'100,150,250,400,600,900,1500','announcement':'Welcome to MINORA! Tap, Mine, Earn, Grow. MNR are internal reward points until official launch.'}
RATE={}

def db():
 c=sqlite3.connect(DB_PATH,timeout=15); c.row_factory=sqlite3.Row
 c.execute('PRAGMA journal_mode=WAL'); c.execute('PRAGMA foreign_keys=ON'); return c

def init_db():
 c=db(); c.executescript('''
 CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT,first_name TEXT,photo_url TEXT,balance REAL DEFAULT 0,pending REAL DEFAULT 0,total_mined REAL DEFAULT 0,xp INTEGER DEFAULT 0,energy REAL DEFAULT 1000,energy_at REAL DEFAULT 0,tap_level INTEGER DEFAULT 1,energy_level INTEGER DEFAULT 1,multiplier_level INTEGER DEFAULT 1,vip INTEGER DEFAULT 0,banned INTEGER DEFAULT 0,ton_address TEXT,referrer_id INTEGER,qualified INTEGER DEFAULT 0,created_at REAL,taps_today INTEGER DEFAULT 0,taps_day TEXT,last_daily TEXT,daily_streak INTEGER DEFAULT 0);
 CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,amount REAL,kind TEXT,note TEXT,created_at REAL);
 CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,title_ar TEXT,title_en TEXT,description TEXT,kind TEXT,url TEXT,reward REAL,verify TEXT,chat_id TEXT,active INTEGER DEFAULT 1,expires_at REAL,created_at REAL);
 CREATE TABLE IF NOT EXISTS task_completions(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,task_id INTEGER,status TEXT,proof TEXT,created_at REAL,UNIQUE(user_id,task_id));
 CREATE TABLE IF NOT EXISTS referrals(id INTEGER PRIMARY KEY AUTOINCREMENT,referrer_id INTEGER,referred_id INTEGER UNIQUE,level INTEGER DEFAULT 1,rewarded INTEGER DEFAULT 0,created_at REAL);
 CREATE TABLE IF NOT EXISTS withdrawals(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,amount REAL,address TEXT,status TEXT,note TEXT,created_at REAL);
 CREATE TABLE IF NOT EXISTS config(key TEXT PRIMARY KEY,value TEXT);
 CREATE TABLE IF NOT EXISTS ad_views(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,provider TEXT,external_id TEXT UNIQUE,status TEXT,reward REAL,created_at REAL);
 CREATE TABLE IF NOT EXISTS nonces(nonce TEXT PRIMARY KEY,user_id INTEGER,created_at REAL);
 CREATE TABLE IF NOT EXISTS announcements(id INTEGER PRIMARY KEY AUTOINCREMENT,text TEXT,created_at REAL);
 ''')
 for k,v in DEFAULTS.items(): c.execute('INSERT OR IGNORE INTO config VALUES(?,?)',(k,v))
 for tbl,col,typ in [('users','bnb_address','TEXT'),('withdrawals','method','TEXT'),('withdrawals','network','TEXT'),('withdrawals','usd_value','REAL'),('withdrawals','payout_amount','REAL')]:
  if col not in [r[1] for r in c.execute(f'PRAGMA table_info({tbl})')]: c.execute(f'ALTER TABLE {tbl} ADD COLUMN {col} {typ}')
 if not c.execute("SELECT 1 FROM config WHERE key='exchange_v1'").fetchone():
  for k,v in [('min_withdraw','1000000'),('mnr_per_usd','200000')]: c.execute('INSERT INTO config VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,v))
  c.execute("INSERT INTO config VALUES('exchange_v1','1')")
 if not c.execute('SELECT 1 FROM tasks LIMIT 1').fetchone():
  now=time.time(); seed=[
   ('انضم لقناة MINORA','Join MINORA channel','انضم لقناة MINORA على تلجرام','channel','https://t.me/minoraapp',30000,'telegram','@minoraapp'),
   ('نزّل التطبيق وتحقق بالوجه','Download app & verify face','نزّل تطبيق MineMo Live من الرابط، أكمل التحقق بالوجه وتفعيل الحساب، ثم أرسل إثبات الإتمام للمراجعة','social','https://app.minemolive.com/invite/v2?r=B6D14T&ticket=',200000,'manual','')]
  for a,b,d,k,u,r,v,ch in seed:
   c.execute('INSERT INTO tasks(title_ar,title_en,description,kind,url,reward,verify,chat_id,active,expires_at,created_at) VALUES(?,?,?,?,?,?,?,?,1,NULL,?)',(a,b,d,k,u,r,v,ch,now))
 if not c.execute("SELECT 1 FROM config WHERE key='economy_v2'").fetchone():
  for k,v in [('referral_reward','10000'),('referral_l2_pct','0'),('referral_l3_pct','0'),('min_withdraw','500000')]:
   c.execute('INSERT INTO config VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,v))
  c.execute("UPDATE tasks SET active=0 WHERE url<>'https://app.minemolive.com/invite/v2?r=B6D14T&ticket=' AND kind<>'channel'")
  c.execute("UPDATE tasks SET reward=200000,active=1 WHERE url='https://app.minemolive.com/invite/v2?r=B6D14T&ticket='")
  c.execute("UPDATE tasks SET reward=30000,active=1 WHERE kind='channel'")
  if not c.execute("SELECT 1 FROM tasks WHERE kind='channel'").fetchone():
   c.execute('INSERT INTO tasks(title_ar,title_en,description,kind,url,reward,verify,chat_id,active,expires_at,created_at) VALUES(?,?,?,?,?,?,?,?,1,NULL,?)',('انضم لقناة MINORA','Join MINORA channel','انضم لقناة MINORA على تلجرام','channel','https://t.me/minoraapp',30000,'telegram','@minoraapp',time.time()))
  c.execute("INSERT INTO config VALUES('economy_v2','1')")
 if not c.execute("SELECT 1 FROM config WHERE key='referral_open_v1'").fetchone():
  c.execute("INSERT OR REPLACE INTO config(key,value) VALUES('referral_qualify','register')")
  for (ruid,) in c.execute('SELECT id FROM users WHERE referrer_id IS NOT NULL AND qualified=0').fetchall(): qualify_referral(c,ruid)
  c.execute("INSERT OR REPLACE INTO config(key,value) VALUES('referral_open_v1','1')")
 if not c.execute("SELECT 1 FROM config WHERE key='channel_v1'").fetchone():
  c.execute("UPDATE tasks SET url='https://t.me/minoraapp',chat_id='@minoraapp',reward=30000,active=1 WHERE kind='channel'")
  c.execute("INSERT INTO config VALUES('channel_v1','1')")
 if not c.execute("SELECT 1 FROM config WHERE key='proof_fix_v1'").fetchone():
  app_urls=('https://app.minemolive.com/invite/v2?r=B6D14T&ticket=','https://app.biubiuclub.com/invite/v2?r=QBL273&ticket=')
  c.execute("UPDATE tasks SET verify='manual' WHERE url IN (?,?)",app_urls)
  for tc in c.execute("SELECT tc.id,tc.user_id,t.reward FROM task_completions tc JOIN tasks t ON t.id=tc.task_id WHERE t.url IN (?,?) AND tc.status='approved' AND (tc.proof IS NULL OR tc.proof='' OR tc.proof NOT LIKE 'proofs/%')",app_urls).fetchall():
   c.execute('UPDATE users SET balance=balance-? WHERE id=?',(tc[2],tc[1]))
   c.execute("INSERT INTO transactions(user_id,amount,kind,note,created_at) VALUES(?,?, 'task_revoke','reward removed: no screenshot proof',?)",(tc[1],-tc[2],time.time()))
   c.execute('DELETE FROM task_completions WHERE id=?',(tc[0],))
  c.execute("DELETE FROM task_completions WHERE task_id IN (SELECT id FROM tasks WHERE url IN (?,?)) AND status='pending' AND (proof IS NULL OR proof='' OR proof NOT LIKE 'proofs/%')",app_urls)
  c.execute("INSERT INTO config VALUES('proof_fix_v1','1')")
 glow_url='https://app.biubiuclub.com/invite/v2?r=QBL273&ticket='
 if c.execute('SELECT 1 FROM tasks WHERE url=?',(glow_url,)).fetchone():
  c.execute("UPDATE tasks SET title_ar='نزّل Glow Live وتحقق بالوجه',title_en='Download Glow Live & verify face',reward=300000,active=1,verify='manual' WHERE url=?",(glow_url,))
 else:
  c.execute('INSERT INTO tasks(title_ar,title_en,description,kind,url,reward,verify,chat_id,active,expires_at,created_at) VALUES(?,?,?,?,?,?,?,?,1,NULL,?)',('نزّل Glow Live وتحقق بالوجه','Download Glow Live & verify face','نزّل تطبيق Glow Live من الرابط، أكمل التحقق بالوجه وتفعيل الحساب، ثم أرسل إثبات الإتمام للمراجعة','social',glow_url,300000,'manual','',time.time()))
 if not c.execute('SELECT 1 FROM announcements LIMIT 1').fetchone():
  c.execute('INSERT INTO announcements(text,created_at) VALUES(?,?)',(DEFAULTS['announcement'],time.time()))
 c.commit(); c.close()

def cfg(c,k):
 r=c.execute('SELECT value FROM config WHERE key=?',(k,)).fetchone(); return r[0] if r else DEFAULTS.get(k,'')
def cfgn(c,k): 
 try: return float(cfg(c,k))
 except: return float(DEFAULTS.get(k,0))
def level_of(xp): return int((max(0,xp)/1000)**0.5)+1
def vip_name(v): return ['Free','Bronze','Silver','Gold','Diamond'][min(4,max(0,v))]

def validate_init_data(init):
 if not BOT_TOKEN or not init: return None
 pairs=dict(urllib.parse.parse_qsl(init,keep_blank_values=True)); h=pairs.pop('hash',None)
 if not h: return None
 check='\n'.join(f'{k}={pairs[k]}' for k in sorted(pairs))
 secret=hmac.new(b'WebAppData',BOT_TOKEN.encode(),hashlib.sha256).digest()
 calc=hmac.new(secret,check.encode(),hashlib.sha256).hexdigest()
 if not hmac.compare_digest(calc,h): return None
 if abs(time.time()-int(pairs.get('auth_date',0)))>86400: return None
 try: return json.loads(pairs.get('user','{}'))
 except: return None

def credit(c,uid,amount,kind,note='',pending=False):
 if amount==0: return
 col='pending' if pending else 'balance'
 c.execute(f'UPDATE users SET {col}={col}+? WHERE id=?',(amount,uid))
 c.execute('INSERT INTO transactions(user_id,amount,kind,note,created_at) VALUES(?,?,?,?,?)',(uid,amount,kind,note,time.time()))

def regen(c,u):
 now=time.time(); mx=cfgn(c,'energy_max')+(u['energy_level']-1)*500
 e=min(mx,u['energy']+max(0,now-u['energy_at'])*cfgn(c,'energy_regen_per_sec'))
 c.execute('UPDATE users SET energy=?,energy_at=? WHERE id=?',(e,now,u['id'])); return e,mx

def ensure_user(c,info,ref=None):
 uid=int(info['id']); now=time.time(); day=time.strftime('%Y-%m-%d',time.gmtime())
 u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
 if not u:
  referrer=None
  if ref and str(ref).isdigit() and int(ref)!=uid:
   r=c.execute('SELECT id FROM users WHERE id=?',(int(ref),)).fetchone()
   # velocity anti-fraud: max 50 referrals/hour per referrer
   cnt=c.execute('SELECT COUNT(*) FROM referrals WHERE referrer_id=? AND created_at>?',(int(ref),now-3600)).fetchone()[0] if r else 999
   if r and cnt<50: referrer=int(ref)
  c.execute('INSERT INTO users(id,username,first_name,photo_url,energy,energy_at,referrer_id,created_at,taps_day) VALUES(?,?,?,?,?,?,?,?,?)',
   (uid,info.get('username',''),info.get('first_name',''),info.get('photo_url',''),cfgn(c,'energy_max'),now,referrer,now,day))
  if referrer:
   c.execute('INSERT OR IGNORE INTO referrals(referrer_id,referred_id,level,created_at) VALUES(?,?,1,?)',(referrer,uid,now))
   if cfg(c,'referral_qualify')=='register': qualify_referral(c,uid)
 else:
  c.execute('UPDATE users SET username=?,first_name=? WHERE id=?',(info.get('username',u['username']),info.get('first_name',u['first_name']),uid))
  if u['taps_day']!=day: c.execute('UPDATE users SET taps_today=0,taps_day=? WHERE id=?',(day,uid))
 if uid in ADMIN_IDS and not c.execute('SELECT 1 FROM config WHERE key=?',(f'owner_grant_2m_{uid}',)).fetchone():
  credit(c,uid,2000000,'owner_grant','owner balance top-up 2,000,000 MNR')
  c.execute('INSERT INTO config VALUES(?,?)',(f'owner_grant_2m_{uid}','1'))
 c.commit(); return c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()

def qualify_referral(c,uid):
 u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
 if not u or u['qualified'] or not u['referrer_id']: 
  if u: c.execute('UPDATE users SET qualified=1 WHERE id=?',(uid,))
  return
 base=cfgn(c,'referral_reward'); chain=[u['referrer_id']]
 for _ in range(2):
  p=c.execute('SELECT referrer_id FROM users WHERE id=?',(chain[-1],)).fetchone()
  if p and p[0]: chain.append(p[0])
  else: break
 pcts=[100,cfgn(c,'referral_l2_pct'),cfgn(c,'referral_l3_pct')]
 # L1 gets full base; ancestors get configured % of base. L1 pct config reserved for mining commission.
 for i,rid in enumerate(chain):
  amt=base if i==0 else base*pcts[i]/100
  if amt>0: credit(c,rid,amt,'referral',f'level {i+1} from {uid}')
 c.execute('UPDATE referrals SET rewarded=1 WHERE referred_id=?',(uid,))
 c.execute('UPDATE users SET qualified=1 WHERE id=?',(uid,))

def public_user(c,u):
 e,mx=regen(c,u); c.commit(); u=c.execute('SELECT * FROM users WHERE id=?',(u['id'],)).fetchone()
 refs=c.execute('SELECT COUNT(*) FROM referrals WHERE referrer_id=?',(u['id'],)).fetchone()[0]
 ref_earn=c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND kind='referral'",(u['id'],)).fetchone()[0]
 tasks_done=c.execute("SELECT COUNT(*) FROM task_completions WHERE user_id=? AND status='approved'",(u['id'],)).fetchone()[0]
 return dict(id=u['id'],username=u['username'],first_name=u['first_name'],balance=u['balance'],pending=u['pending'],
  total_mined=u['total_mined'],xp=u['xp'],level=level_of(u['xp']),energy=e,energy_max=mx,
  tap_reward=cfgn(c,'tap_reward')*u['tap_level']*u['multiplier_level'],tap_level=u['tap_level'],energy_level=u['energy_level'],
  multiplier_level=u['multiplier_level'],vip=u['vip'],vip_name=vip_name(u['vip']),banned=bool(u['banned']),
  ton_address=u['ton_address'] or '',bnb_address=(u['bnb_address'] or '') if 'bnb_address' in u.keys() else '',created_at=u['created_at'],taps_today=u['taps_today'],daily_streak=u['daily_streak'],
  last_daily=u['last_daily'],referrals=refs,referral_earnings=ref_earn,tasks_done=tasks_done,
  referral_link=f"https://t.me/{BOT_USERNAME}?start=ref_{u['id']}",is_admin=u['id'] in ADMIN_IDS or (DEMO_MODE and os.environ.get('DEMO_ADMIN','1')=='1'))

def telegram_member(chat_id,uid):
 if not BOT_TOKEN or not chat_id: return None
 try:
  url=f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMember?chat_id={urllib.parse.quote(str(chat_id))}&user_id={uid}"
  with urllib.request.urlopen(url,timeout=3) as r: data=json.load(r)
  return data.get('result',{}).get('status') in ('member','administrator','creator')
 except Exception: return None

def tg_api(method,**kw):
 req=urllib.request.Request(f'https://api.telegram.org/bot{BOT_TOKEN}/{method}',data=json.dumps(kw).encode(),headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=10) as r: return json.load(r)
def webhook_secret(): return hmac.new(BOT_TOKEN.encode(),b'minora-webhook',hashlib.sha256).hexdigest()[:32]
def setup_webhook():
 if not BOT_TOKEN or not WEBAPP_URL: return
 for _ in range(5):
  try: tg_api('setWebhook',url=WEBAPP_URL.rstrip('/')+'/telegram-webhook',secret_token=webhook_secret(),allowed_updates=['message']); print('webhook set'); return
  except Exception as e: print('webhook error',e); time.sleep(5)

class H(BaseHTTPRequestHandler):
 def log_message(self,*a): pass
 def send_json(self,obj,code=200):
  b=json.dumps(obj,ensure_ascii=False).encode(); self.send_response(code)
  self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
 def body(self):
  n=int(self.headers.get('Content-Length',0)); raw=self.rfile.read(n) if n else b'{}'
  try: return json.loads(raw or b'{}')
  except: return {}
 def auth(self,c,data=None):
  init=self.headers.get('X-Init-Data','')
  info=validate_init_data(init)
  if not info and DEMO_MODE:
   did=self.headers.get('X-Demo-User','100001')
   info={'id':int(did) if did.isdigit() else 100001,'username':'demo_user','first_name':'Demo'}
  if not info: return None
  ref=(data or {}).get('ref') or self.headers.get('X-Ref')
  # Telegram start_param passed by frontend
  sp=self.headers.get('X-Start-Param','')
  if sp.startswith('ref_'): ref=sp[4:]
  return ensure_user(c,info,ref)
 def rate(self,uid,limit=120):
  now=time.time(); a=[t for t in RATE.get(uid,[]) if now-t<60]; a.append(now); RATE[uid]=a; return len(a)<=limit
 def do_GET(self):
  p=urllib.parse.urlparse(self.path).path
  if p=='/health': return self.send_json({'ok':True,'demo':DEMO_MODE})
  if p in ('/','/index.html'): return self.file(ROOT/'static'/'index.html','text/html; charset=utf-8')
  if p.startswith('/static/'):
   f=ROOT/'static'/Path(p).name
   types={'.js':'text/javascript','.css':'text/css','.webp':'image/webp','.json':'application/json'}
   return self.file(f,types.get(f.suffix,'application/octet-stream'))
  if p=='/tonconnect-manifest.json':
   return self.send_json({'url':WEBAPP_URL or 'https://example.com','name':'MINORA','iconUrl':(WEBAPP_URL+'/static/logo.webp') if WEBAPP_URL else ''})
  if p=='/api/state':
   c=db(); u=self.auth(c)
   if not u: return self.send_json({'error':'unauthorized'},401)
   tasks=[dict(r) for r in c.execute('SELECT * FROM tasks ORDER BY id')]
   done={r['task_id']:r['status'] for r in c.execute('SELECT * FROM task_completions WHERE user_id=?',(u['id'],))}
   for t in tasks: t['my_status']=done.get(t['id'])
   tx=[dict(r) for r in c.execute('SELECT * FROM transactions WHERE user_id=? ORDER BY id DESC LIMIT 50',(u['id'],))]
   wd=[dict(r) for r in c.execute('SELECT * FROM withdrawals WHERE user_id=? ORDER BY id DESC LIMIT 20',(u['id'],))]
   ads=[dict(r) for r in c.execute('SELECT * FROM ad_views WHERE user_id=? ORDER BY id DESC LIMIT 20',(u['id'],))]
   board=[{'id':r['id'],'username':r['username'],'first_name':r['first_name'],'total_mined':r['total_mined'],'level':level_of(r['xp'])} for r in c.execute('SELECT * FROM users WHERE banned=0 ORDER BY total_mined DESC LIMIT 50')]
   ann=[dict(r) for r in c.execute('SELECT * FROM announcements ORDER BY id DESC LIMIT 5')]
   conf={k:cfg(c,k) for k in DEFAULTS}
   out={'user':public_user(c,u),'tasks':tasks,'transactions':tx,'withdrawals':wd,'ads':ads,'leaderboard':board,'announcements':ann,'config':conf,'demo':DEMO_MODE}
   c.close(); return self.send_json(out)
  return self.send_json({'error':'not found'},404)
 def file(self,f,ctype):
  if not f.exists(): return self.send_json({'error':'not found'},404)
  b=f.read_bytes(); self.send_response(200); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
 def do_POST(self):
  p=urllib.parse.urlparse(self.path).path; data=self.body(); c=db()
  if p=='/telegram-webhook':
   if BOT_TOKEN and not hmac.compare_digest(self.headers.get('X-Telegram-Bot-Api-Secret-Token',''),webhook_secret()): return self.send_json({'error':'bad secret'},403)
   m=data.get('message') or {}; text=m.get('text',''); chat=(m.get('chat') or {}).get('id')
   if chat and text.startswith('/start') and BOT_TOKEN and WEBAPP_URL:
    param=text.split(maxsplit=1)[1] if ' ' in text else ''
    app_url=WEBAPP_URL+(('?start='+urllib.parse.quote(param)) if param else '')
    try: tg_api('sendMessage',chat_id=chat,text='⛏️ MINORA (MNR)\nTap • Mine • Earn • Grow\n\nافتح التطبيق وابدأ التعدين 👇',reply_markup={'inline_keyboard':[[{'text':'🚀 Open MINORA | افتح مينورا','web_app':{'url':app_url}}]]})
    except Exception: pass
   return self.send_json({'ok':True})
  # Signed ad provider callback (no user auth; HMAC secret required)
  if p=='/api/ads/callback':
   if not AD_WEBHOOK_SECRET: return self.send_json({'error':'ad provider not configured'},503)
   sig=self.headers.get('X-Signature',''); msg=f"{data.get('external_id')}:{data.get('user_id')}:{data.get('status')}".encode()
   calc=hmac.new(AD_WEBHOOK_SECRET.encode(),msg,hashlib.sha256).hexdigest()
   if not hmac.compare_digest(sig,calc): return self.send_json({'error':'bad signature'},403)
   return self.send_json(self.complete_ad(c,int(data['user_id']),str(data['external_id']),data.get('status')=='completed','provider'))
  u=self.auth(c,data)
  if not u: return self.send_json({'error':'unauthorized'},401)
  if u['banned']: return self.send_json({'error':'banned'},403)
  if not self.rate(u['id']): return self.send_json({'error':'rate limit'},429)
  try: result=self.route(c,u,p,data)
  except Exception as e: c.rollback(); return self.send_json({'error':str(e)},400)
  c.commit(); out=result if isinstance(result,dict) else {'ok':True}
  if 'user' not in out: out['user']=public_user(c,c.execute('SELECT * FROM users WHERE id=?',(u['id'],)).fetchone())
  c.close(); return self.send_json(out)
 def complete_ad(self,c,uid,external,completed,provider):
  day_start=time.time()-(time.time()%86400)
  cnt=c.execute("SELECT COUNT(*) FROM ad_views WHERE user_id=? AND status='completed' AND created_at>=?",(uid,day_start)).fetchone()[0]
  if completed and cnt>=cfgn(c,'ad_daily_limit'): return {'error':'daily ad limit'}
  reward=cfgn(c,'ad_reward') if completed else 0
  existing=c.execute('SELECT * FROM ad_views WHERE external_id=?',(external,)).fetchone()
  if existing and existing['status']=='completed':
   return {'ok':True,'reward':0,'duplicate':True}
  if existing:
   c.execute('UPDATE ad_views SET status=?,reward=?,provider=? WHERE external_id=?',
    ('completed' if completed else 'failed',reward,provider,external)); cur_rowcount=1
  else:
   cur=c.execute('INSERT OR IGNORE INTO ad_views(user_id,provider,external_id,status,reward,created_at) VALUES(?,?,?,?,?,?)',
    (uid,provider,external,'completed' if completed else 'failed',reward,time.time())); cur_rowcount=cur.rowcount
  if cur_rowcount and completed:
   credit(c,uid,reward,'ads','rewarded ad'); c.execute('UPDATE users SET xp=xp+10 WHERE id=?',(uid,))
  c.commit(); return {'ok':True,'reward':reward if cur_rowcount else 0,'duplicate':not bool(cur_rowcount)}
 def route(self,c,u,p,d):
  uid=u['id']
  if p=='/api/tap':
   n=int(d.get('count',1)); nonce=str(d.get('nonce',''))
   if n<1 or n>50: raise ValueError('invalid tap batch')
   if nonce:
    cur=c.execute('INSERT OR IGNORE INTO nonces VALUES(?,?,?)',(nonce,uid,time.time()))
    if not cur.rowcount: raise ValueError('duplicate nonce')
   e,mx=regen(c,u); n=min(n,int(e))
   if n<=0: raise ValueError('no energy')
   reward=cfgn(c,'tap_reward')*u['tap_level']*u['multiplier_level']*n
   c.execute('UPDATE users SET energy=energy-?,total_mined=total_mined+?,xp=xp+?,taps_today=taps_today+? WHERE id=?',(n,reward,n,n,uid))
   credit(c,uid,reward,'mining',f'{n} taps')
   # L1 mining commission
   if u['referrer_id']:
    comm=reward*cfgn(c,'referral_l1_pct')/100
    if comm: credit(c,u['referrer_id'],comm,'referral','mining commission')
   return {'ok':True,'taps':n,'reward':reward}
  if p=='/api/daily':
   today=time.strftime('%Y-%m-%d',time.gmtime()); yesterday=time.strftime('%Y-%m-%d',time.gmtime(time.time()-86400))
   if u['last_daily']==today: raise ValueError('already claimed today')
   streak=u['daily_streak']+1 if u['last_daily']==yesterday else 1
   rewards=[float(x) for x in cfg(c,'daily_rewards').split(',') if x]
   reward=rewards[(streak-1)%len(rewards)]
   c.execute('UPDATE users SET last_daily=?,daily_streak=?,xp=xp+20 WHERE id=?',(today,streak,uid)); credit(c,uid,reward,'daily',f'day {streak}')
   return {'ok':True,'reward':reward,'streak':streak}
  if p=='/api/upgrade':
   kind=d.get('kind'); cols={'tap':'tap_level','energy':'energy_level','multiplier':'multiplier_level'}
   if kind not in cols: raise ValueError('bad upgrade')
   lvl=u[cols[kind]]; cost=1000*(lvl**2)
   if u['balance']<cost: raise ValueError('insufficient balance')
   credit(c,uid,-cost,'upgrade',kind); c.execute(f"UPDATE users SET {cols[kind]}={cols[kind]}+1 WHERE id=?",(uid,))
   return {'ok':True,'cost':cost}
  if p=='/api/tasks/complete':
   t=c.execute('SELECT * FROM tasks WHERE id=? AND active=1',(int(d['task_id']),)).fetchone()
   if not t: raise ValueError('task not found')
   if t['expires_at'] and t['expires_at']<time.time(): raise ValueError('task expired')
   prev=c.execute('SELECT * FROM task_completions WHERE user_id=? AND task_id=?',(uid,t['id'])).fetchone()
   if prev and prev['status'] in ('pending','approved'): raise ValueError('already submitted')
   status='pending'; proof=str(d.get('proof',''))[:1000]
   if t['verify']=='manual':
    img=str(d.get('proof_image',''))
    m=re.fullmatch(r'data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)',img)
    if not m: raise ValueError('screenshot proof required: upload a screenshot showing face verification completed')
    try: raw=base64.b64decode(m.group(2),validate=True)
    except Exception: raise ValueError('invalid screenshot image')
    if len(raw)<3000 or len(raw)>2000000: raise ValueError('screenshot image size invalid')
    magic={'jpeg':b'\xff\xd8\xff','png':b'\x89PNG','webp':b'RIFF'}[m.group(1)]
    if not raw.startswith(magic): raise ValueError('invalid screenshot image')
    pdir=Path(DB_PATH).resolve().parent/'proofs'; pdir.mkdir(parents=True,exist_ok=True)
    fname=f"proofs/{uid}_{t['id']}_{secrets.token_hex(6)}.{'jpg' if m.group(1)=='jpeg' else m.group(1)}"
    (Path(DB_PATH).resolve().parent/fname).write_bytes(raw); proof=fname
   if t['verify']=='auto_taps':
    if u['taps_today']<100: raise ValueError('need 100 taps today')
    status='approved'
   elif t['verify']=='link_timer':
    if int(d.get('waited',0))<10: raise ValueError('open link and wait 10 seconds')
    status='approved'
   elif t['verify']=='telegram':
    m=telegram_member(t['chat_id'],uid)
    if m is False: raise ValueError('not a member yet')
    status='approved' if m else 'pending'  # pending if bot/chat not configured
   elif t['verify']=='ad':
    raise ValueError('use Watch Ads')
   if prev: c.execute('UPDATE task_completions SET status=?,proof=?,created_at=? WHERE id=?',(status,proof,time.time(),prev['id']))
   else: c.execute('INSERT INTO task_completions(user_id,task_id,status,proof,created_at) VALUES(?,?,?,?,?)',(uid,t['id'],status,proof,time.time()))
   if status=='approved':
    credit(c,uid,t['reward'],'task',t['title_en']); c.execute('UPDATE users SET xp=xp+25 WHERE id=?',(uid,)); qualify_referral(c,uid)
   return {'ok':True,'status':status,'reward':t['reward'] if status=='approved' else 0}
  if p=='/api/ads/start':
   ext='ad_'+secrets.token_hex(8)
   c.execute('INSERT INTO ad_views(user_id,provider,external_id,status,reward,created_at) VALUES(?,?,?,?,0,?)',(uid,'demo' if DEMO_MODE else 'provider',ext,'started',time.time()))
   return {'ok':True,'external_id':ext,'demo':DEMO_MODE,'note':'Simulated ad (demo)' if DEMO_MODE else 'Open provider ad; reward only after signed callback'}
  if p=='/api/ads/demo-complete':
   if not DEMO_MODE: raise ValueError('unverified ads are never rewarded in production')
   ext=str(d.get('external_id',''))
   row=c.execute('SELECT * FROM ad_views WHERE external_id=? AND user_id=?',(ext,uid)).fetchone()
   if not row or row['status']!='started': raise ValueError('invalid ad session')
   c.execute('DELETE FROM ad_views WHERE external_id=?',(ext,))
   return self.complete_ad(c,uid,ext,True,'demo-simulated')
  if p=='/api/wallet/ton':
   addr=str(d.get('address','')).strip()
   if not re.fullmatch(r'[A-Za-z0-9_-]{40,70}',addr): raise ValueError('invalid TON address')
   c.execute('UPDATE users SET ton_address=? WHERE id=?',(addr,uid)); return {'ok':True}
  if p=='/api/wallet/bnb':
   addr=str(d.get('address','')).strip()
   if not re.fullmatch(r'0x[0-9a-fA-F]{40}',addr): raise ValueError('invalid BNB (BEP20) address')
   c.execute('UPDATE users SET bnb_address=? WHERE id=?',(addr,uid)); return {'ok':True}
  if p=='/api/wallet/withdraw':
   amt=float(d.get('amount',0)); method=str(d.get('method','usdt')).lower()
   if cfg(c,'withdraw_enabled')!='1': raise ValueError('withdrawals disabled')
   if amt<cfgn(c,'min_withdraw'): raise ValueError('below minimum exchange: 1,000,000 MNR')
   if amt>u['balance']: raise ValueError('insufficient balance')
   usd=round(amt/cfgn(c,'mnr_per_usd'),2)
   if method=='usdt':
    addr=str(d.get('address') or u['bnb_address'] or '').strip(); network='BNB Smart Chain (BEP20)'; payout=usd
    if not re.fullmatch(r'0x[0-9a-fA-F]{40}',addr): raise ValueError('valid USDT BEP20 address required (0x...)')
   elif method=='ton':
    addr=str(d.get('address') or u['ton_address'] or '').strip(); network='TON'; payout=None
    if not re.fullmatch(r'[A-Za-z0-9_-]{40,70}',addr): raise ValueError('valid TON address required')
   else: raise ValueError('choose USDT (BNB) or TON')
   credit(c,uid,-amt,'withdrawal_hold',f'exchange {amt:.0f} MNR -> {usd} USD via {method.upper()}')
   c.execute('UPDATE users SET pending=pending+? WHERE id=?',(amt,uid))
   c.execute('INSERT INTO withdrawals(user_id,amount,address,status,created_at,method,network,usd_value,payout_amount) VALUES(?,?,?,?,?,?,?,?,?)',(uid,amt,addr,'pending',time.time(),method,network,usd,payout))
   return {'ok':True,'status':'pending','usd_value':usd,'method':method,'network':network}
  if p.startswith('/api/admin/'):
   if not (uid in ADMIN_IDS or (DEMO_MODE and os.environ.get('DEMO_ADMIN','1')=='1')): raise ValueError('admin only')
   return self.admin(c,u,p,d)
  raise ValueError('not found')
 def admin(self,c,u,p,d):
  if p=='/api/admin/stats':
   stats={
    'users':c.execute('SELECT COUNT(*) FROM users').fetchone()[0],
    'active_24h':c.execute('SELECT COUNT(DISTINCT user_id) FROM transactions WHERE created_at>?',(time.time()-86400,)).fetchone()[0],
    'mined':c.execute('SELECT COALESCE(SUM(total_mined),0) FROM users').fetchone()[0],
    'tasks_done':c.execute("SELECT COUNT(*) FROM task_completions WHERE status='approved'").fetchone()[0],
    'referrals':c.execute('SELECT COUNT(*) FROM referrals').fetchone()[0],
    'pending_withdrawals':c.execute("SELECT COUNT(*) FROM withdrawals WHERE status='pending'").fetchone()[0],
    'pending_tasks':c.execute("SELECT COUNT(*) FROM task_completions WHERE status='pending'").fetchone()[0]}
   chart=[{'day':r[0],'amount':r[1]} for r in c.execute("SELECT date(created_at,'unixepoch'),SUM(amount) FROM transactions WHERE amount>0 GROUP BY 1 ORDER BY 1 DESC LIMIT 7")]
   users=[dict(r) for r in c.execute('SELECT id,username,first_name,balance,total_mined,xp,banned,vip,created_at FROM users ORDER BY created_at DESC LIMIT 100')]
   wds=[dict(r) for r in c.execute('SELECT * FROM withdrawals ORDER BY id DESC LIMIT 50')]
   pend=[dict(r) for r in c.execute("SELECT tc.*,t.title_en,t.reward FROM task_completions tc JOIN tasks t ON t.id=tc.task_id WHERE tc.status='pending' ORDER BY tc.id DESC LIMIT 50")]
   return {'ok':True,'stats':stats,'chart':chart,'users':users,'withdrawals':wds,'pending_tasks':pend}
  if p=='/api/admin/task':
   if d.get('delete'): c.execute('DELETE FROM tasks WHERE id=?',(int(d['id']),)); return {'ok':True}
   vals=(d.get('title_ar',''),d.get('title_en',''),d.get('description',''),d.get('kind','social'),d.get('url',''),float(d.get('reward',0)),d.get('verify','manual'),d.get('chat_id',''),1 if d.get('active',True) else 0,d.get('expires_at'))
   if d.get('id'): c.execute('UPDATE tasks SET title_ar=?,title_en=?,description=?,kind=?,url=?,reward=?,verify=?,chat_id=?,active=?,expires_at=? WHERE id=?',vals+(int(d['id']),))
   else: c.execute('INSERT INTO tasks(title_ar,title_en,description,kind,url,reward,verify,chat_id,active,expires_at,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',vals+(time.time(),))
   return {'ok':True}
  if p=='/api/admin/proof':
   tc=c.execute('SELECT proof FROM task_completions WHERE id=?',(int(d['id']),)).fetchone()
   if not tc or not str(tc['proof'] or '').startswith('proofs/'): raise ValueError('no screenshot proof')
   f=Path(DB_PATH).resolve().parent/tc['proof']
   if not f.exists(): raise ValueError('proof file missing')
   ext=f.suffix.lstrip('.'); mime='image/jpeg' if ext in ('jpg','jpeg') else f'image/{ext}'
   return {'ok':True,'image':f'data:{mime};base64,'+base64.b64encode(f.read_bytes()).decode()}
  if p=='/api/admin/task-review':
   tc=c.execute('SELECT tc.*,t.reward FROM task_completions tc JOIN tasks t ON t.id=tc.task_id WHERE tc.id=?',(int(d['id']),)).fetchone()
   if not tc or tc['status']!='pending': raise ValueError('not pending')
   st='approved' if d.get('approve') else 'rejected'
   c.execute('UPDATE task_completions SET status=? WHERE id=?',(st,tc['id']))
   if st=='approved': credit(c,tc['user_id'],tc['reward'],'task','admin approved'); qualify_referral(c,tc['user_id'])
   return {'ok':True,'status':st}
  if p=='/api/admin/withdraw-review':
   w=c.execute('SELECT * FROM withdrawals WHERE id=?',(int(d['id']),)).fetchone()
   if not w or w['status']!='pending': raise ValueError('not pending')
   if d.get('approve'):
    c.execute("UPDATE withdrawals SET status='paid',note=? WHERE id=?",(str(d.get('note','')),w['id']))
    c.execute('UPDATE users SET pending=MAX(0,pending-?) WHERE id=?',(w['amount'],w['user_id']))
    c.execute('INSERT INTO transactions(user_id,amount,kind,note,created_at) VALUES(?,?,?,?,?)',(w['user_id'],-w['amount'],'withdrawal_paid','admin paid',time.time()))
   else:
    c.execute("UPDATE withdrawals SET status='rejected',note=? WHERE id=?",(str(d.get('note','')),w['id']))
    c.execute('UPDATE users SET pending=MAX(0,pending-?) WHERE id=?',(w['amount'],w['user_id']))
    credit(c,w['user_id'],w['amount'],'withdrawal_refund','rejected, points returned')
   return {'ok':True}
  if p=='/api/admin/user':
   target=int(d['user_id'])
   if 'banned' in d: c.execute('UPDATE users SET banned=? WHERE id=?',(1 if d['banned'] else 0,target))
   if 'vip' in d: c.execute('UPDATE users SET vip=? WHERE id=?',(int(d['vip']),target))
   if d.get('adjust'): credit(c,target,float(d['adjust']),'admin_adjust',str(d.get('note','')))
   return {'ok':True}
  if p=='/api/admin/config':
   for k,v in (d.get('config') or {}).items():
    if k in DEFAULTS: c.execute('INSERT INTO config VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,str(v)))
   return {'ok':True}
  if p=='/api/admin/announce':
   txt=str(d.get('text',''))[:1000]
   if txt: c.execute('INSERT INTO announcements(text,created_at) VALUES(?,?)',(txt,time.time()))
   return {'ok':True}
  if p=='/api/admin/backup':
   dest=ROOT/'backups'; dest.mkdir(exist_ok=True); name=f"minora-{int(time.time())}.db"
   src=sqlite3.connect(DB_PATH); dst=sqlite3.connect(dest/name); src.backup(dst); dst.close(); src.close()
   return {'ok':True,'backup':name}
  raise ValueError('admin route not found')

if __name__=='__main__':
 init_db(); threading.Thread(target=setup_webhook,daemon=True).start(); print(f'MINORA running on http://0.0.0.0:{PORT} demo={DEMO_MODE}')
 ThreadingHTTPServer(('0.0.0.0',PORT),H).serve_forever()
