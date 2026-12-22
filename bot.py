#!/usr/bin/env python3
"""MINORA companion bot (stdlib long polling). Token only from env."""
import json,os,time,urllib.request
TOKEN=os.environ.get('BOT_TOKEN',''); URL=os.environ.get('WEBAPP_URL','')
if not TOKEN or not URL: raise SystemExit('Set BOT_TOKEN and WEBAPP_URL')
def api(method,**kw):
 req=urllib.request.Request(f'https://api.telegram.org/bot{TOKEN}/{method}',
  data=json.dumps(kw).encode(),headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=35) as r: return json.load(r)
offset=0; print('MINORA bot running')
while True:
 try:
  for up in api('getUpdates',offset=offset,timeout=25).get('result',[]):
   offset=up['update_id']+1; m=up.get('message') or {}; text=m.get('text',''); chat=(m.get('chat') or {}).get('id')
   if chat and text.startswith('/start'):
    param=text.split(maxsplit=1)[1] if ' ' in text else ''
    app_url=URL+(('?start='+param) if param else '')
    api('sendMessage',chat_id=chat,text='⛏️ MINORA (MNR)\nTap • Mine • Earn • Grow\n\nافتح التطبيق وابدأ التعدين 👇',
     reply_markup={'inline_keyboard':[[{'text':'🚀 Open MINORA | افتح مينورا','web_app':{'url':app_url}}]]})
 except Exception as e:
  print('error',e); time.sleep(3)
