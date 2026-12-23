import hashlib,hmac,json,os,subprocess,sys,tempfile,time,urllib.parse,urllib.request
ROOT=os.path.dirname(os.path.abspath(__file__))
tmp=tempfile.mkdtemp(); env=dict(os.environ,DB_PATH=os.path.join(tmp,'t.db'),PORT='18099',BOT_TOKEN='123:testtoken',ADMIN_IDS='1',DEMO_MODE='0',AD_WEBHOOK_SECRET='adsecret',BOT_USERNAME='MinoraCoinBot')
proc=subprocess.Popen([sys.executable,os.path.join(ROOT,'server.py')],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
def init(uid,username='u',start=None):
 pairs={'auth_date':str(int(time.time())),'user':json.dumps({'id':uid,'username':username,'first_name':'T'})}
 if start:pairs['start_param']=start
 check='\n'.join(f'{k}={pairs[k]}' for k in sorted(pairs))
 secret=hmac.new(b'WebAppData',b'123:testtoken',hashlib.sha256).digest()
 pairs['hash']=hmac.new(secret,check.encode(),hashlib.sha256).hexdigest()
 return urllib.parse.urlencode(pairs)
def call(path,uid=1,body=None,headers=None):
 req=urllib.request.Request('http://127.0.0.1:18099'+path,data=json.dumps(body).encode() if body is not None else None,
  headers={'Content-Type':'application/json','X-Init-Data':init(uid),**(headers or {})},method='POST' if body is not None else 'GET')
 try:
  with urllib.request.urlopen(req,timeout=5) as r:return r.status,json.load(r)
 except urllib.error.HTTPError as e:return e.code,json.load(e)
passed=0
def check(name,cond):
 global passed;assert cond,name;passed+=1;print('PASS',name)
try:
 for _ in range(50):
  try:
   if call('/health')[0]==200:break
  except Exception:time.sleep(.1)
 check('health+initData auth',call('/api/state',1)[0]==200)
 check('bad initData rejected',call('/api/state',1,headers={'X-Init-Data':'x'})[0]==401)
 s=call('/api/state',1)[1];check('seed tasks',len(s['tasks'])==3 and any(t['reward']==300000 for t in s['tasks']))
 glow=[t for t in s['tasks'] if t['reward']==300000][0]
 check('manual task needs screenshot',call('/api/tasks/complete',5,{'task_id':glow['id']})[0]==400)
 import base64 as _b64; _img='data:image/jpeg;base64,'+_b64.b64encode(b'\xff\xd8\xff'+b'0'*4000).decode()
 _r=call('/api/tasks/complete',5,{'task_id':glow['id'],'proof_image':_img})[1]
 check('manual proof pending no reward',_r.get('status')=='pending' and _r.get('reward')==0)
 check('tap rewards+energy',call('/api/tap',1,{'count':10,'nonce':'n1'})[1]['reward']==10)
 check('duplicate nonce blocked',call('/api/tap',1,{'count':1,'nonce':'n1'})[0]==400)
 check('daily claim',call('/api/daily',1,{})[1]['reward']==100)
 check('daily duplicate blocked',call('/api/daily',1,{})[0]==400)
 # referral chain: 1 <- 2 <- 3 ; user3 qualifies via link task -> 2 full, 1 gets L2%
 call('/api/state',2,headers={'X-Init-Data':init(2,'two','ref_1'),'X-Start-Param':'ref_1'})
 call('/api/state',3,headers={'X-Init-Data':init(3,'three','ref_2'),'X-Start-Param':'ref_2'})
 check('self referral ignored',call('/api/state',4,headers={'X-Init-Data':init(4,'four','ref_4'),'X-Start-Param':'ref_4'})[1]['user']['referrals']==0)
 tasks=call('/api/state',3)[1]['tasks']; link=[t for t in tasks if t['kind']=='channel'][0]
 check('task complete',call('/api/tasks/complete',3,{'task_id':link['id']})[0]==200)
 pend=call('/api/admin/stats',1,{})[1]['pending_tasks'][0];call('/api/admin/task-review',1,{'id':pend['id'],'approve':True})
 check('task duplicate blocked',call('/api/tasks/complete',3,{'task_id':link['id'],'waited':11})[0]==400)
 u2=call('/api/state',2)[1]['user'];u1=call('/api/state',1)[1]['user']
 check('referral L1 reward',u2['referral_earnings']>=10000)
 check('referral paid on open only',u1['referral_earnings']==10000 and u2['referral_earnings']==10000)
 # ads: unverified demo-complete blocked in prod; signed callback rewards once
 ext=call('/api/ads/start',1,{})[1]['external_id']
 check('unverified ad no reward',call('/api/ads/demo-complete',1,{'external_id':ext})[0]==400)
 msg=f'{ext}:1:completed'.encode();sig=hmac.new(b'adsecret',msg,hashlib.sha256).hexdigest()
 req=urllib.request.Request('http://127.0.0.1:18099/api/ads/callback',data=json.dumps({'external_id':ext,'user_id':1,'status':'completed'}).encode(),headers={'Content-Type':'application/json','X-Signature':sig})
 with urllib.request.urlopen(req) as r:ad=json.load(r)
 check('verified ad callback reward',ad['reward']==250)
 # upgrade + wallet: grant via admin adjust, upgrade, withdraw reject refunds, approve pays
 check('admin adjust',call('/api/admin/user',1,{'user_id':1,'adjust':3000000})[0]==200)
 check('non-admin blocked',call('/api/admin/stats',2,{})[0]==400)
 check('upgrade',call('/api/upgrade',1,{'kind':'tap'})[0]==200)
 check('ton connect',call('/api/wallet/ton',1,{'address':'UQ'+'A'*46})[0]==200)
 bal=call('/api/state',1)[1]['user']['balance']
 check('withdraw request',call('/api/wallet/withdraw',1,{'amount':1000000,'method':'ton'})[0]==200)
 w=call('/api/admin/stats',1,{})[1]['withdrawals'][0]
 check('withdraw reject refunds',call('/api/admin/withdraw-review',1,{'id':w['id'],'approve':False})[0]==200 and abs(call('/api/state',1)[1]['user']['balance']-bal)<.01)
 call('/api/wallet/withdraw',1,{'amount':1000000,'method':'ton'});w=call('/api/admin/stats',1,{})[1]['withdrawals'][0]
 check('withdraw approve',call('/api/admin/withdraw-review',1,{'id':w['id'],'approve':True})[0]==200)
 check('admin config',call('/api/admin/config',1,{'config':{'tap_reward':'2'}})[0]==200)
 check('admin ban',call('/api/admin/user',1,{'user_id':4,'banned':True})[0]==200 and call('/api/state',4)[1]['user']['banned'])
 check('leaderboard',len(call('/api/state',1)[1]['leaderboard'])>=3)
 check('admin backup',call('/api/admin/backup',1,{})[1].get('backup','').endswith('.db'))
 print(f'\n{passed}/{passed} tests passed')
finally:
 proc.terminate()
