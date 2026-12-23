const tg=window.Telegram?.WebApp; tg?.ready(); tg?.expand();
let lang=localStorage.getItem('minora_lang')||'ar', page='home', S=null, tapQueue=0, tapTimer=null, adSession=null, taskOpened={};
const T={
ar:{home:'الرئيسية',tasks:'المهام',friends:'الأصدقاء',wallet:'المحفظة',profile:'حسابي',balance:'رصيدك',energy:'الطاقة',level:'المستوى',power:'قوة التعدين',tap:'اضغط العملة للتعدين',daily:'مكافأة يومية',claim:'استلم',upgrades:'الترقيات',tapUp:'قوة النقرة',energyUp:'سعة الطاقة',multUp:'المضاعف',upgrade:'ترقية',tasksT:'مركز المهام',ads:'شاهد إعلان واربح',watch:'شاهد الآن',friendsT:'دعوة الأصدقاء',copy:'نسخ الرابط',share:'مشاركة',invited:'أصدقاء مدعوون',refEarn:'أرباح الإحالة',walletT:'المحفظة',available:'المتاح',pending:'قيد الانتظار',withdraw:'طلب سحب',ton:'عنوان محفظة TON',connect:'ربط المحفظة',history:'سجل المعاملات',profileT:'الملف الشخصي',mined:'إجمالي التعدين',leader:'أفضل المعدّنين',admin:'لوحة المشرف',note:'MNR نقاط مكافآت داخلية، وليست عملة مشفرة مصدرة بعد حتى الإطلاق الرسمي والتمويل.',token:'معلومات العملة',supply:'إجمالي العرض المخطط',done:'تم',open:'افتح',verify:'تحقق',ach:'الإنجازات'},
en:{home:'Home',tasks:'Tasks',friends:'Friends',wallet:'Wallet',profile:'Profile',balance:'Your balance',energy:'Energy',level:'Level',power:'Mining power',tap:'Tap the coin to mine',daily:'Daily reward',claim:'Claim',upgrades:'Upgrades',tapUp:'Tap power',energyUp:'Energy capacity',multUp:'Multiplier',upgrade:'Upgrade',tasksT:'Task Center',ads:'Watch Ads & Earn',watch:'Watch now',friendsT:'Invite Friends',copy:'Copy link',share:'Share',invited:'Invited friends',refEarn:'Referral earnings',walletT:'Wallet',available:'Available',pending:'Pending',withdraw:'Request withdrawal',ton:'TON wallet address',connect:'Connect wallet',history:'Transactions',profileT:'Profile',mined:'Total mined',leader:'Top Miners',admin:'Admin Dashboard',note:'MNR are internal reward points, not an issued cryptocurrency until official launch and funding.',token:'Token info',supply:'Planned total supply',done:'Done',open:'Open',verify:'Verify',ach:'Achievements'}};
const t=k=>T[lang][k]||k, fmt=n=>Number(n||0).toLocaleString(lang==='ar'?'ar-EG':'en-US',{maximumFractionDigits:2});
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function headers(){return {'Content-Type':'application/json','X-Init-Data':tg?.initData||'','X-Start-Param':tg?.initDataUnsafe?.start_param||new URLSearchParams(location.search).get('start')||''}}
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:headers(),body:body?JSON.stringify(body):undefined});const j=await r.json();if(!r.ok)throw new Error(j.error||'error');return j}
function toast(m){const e=document.getElementById('toast');e.textContent=m;e.style.display='block';setTimeout(()=>e.style.display='none',2600)}
async function load(){S=await api('/api/state');render()}
async function act(path,body,msg){try{const j=await api(path,body||{});if(j.user)S.user=j.user;toast(msg||'✅');await load();return j}catch(e){toast('⚠️ '+e.message)}}
function nav(){const items=[['home','⛏️'],['tasks','📋'],['friends','👥'],['wallet','👛'],['profile','👤']];
 document.getElementById('nav').innerHTML=items.map(([k,i])=>`<button class="${page===k?'on':''}" onclick="go('${k}')"><span>${i}</span>${t(k)}</button>`).join('')}
window.go=p=>{page=p;render();scrollTo(0,0)};
function render(){document.documentElement.lang=lang;document.documentElement.dir=lang==='ar'?'rtl':'ltr';
 document.getElementById('langBtn').textContent=lang==='ar'?'EN':'عربي';nav();
 document.getElementById('announce').textContent=S.announcements?.[0]?.text||'';
 ({home,tasks,friends,wallet,profile}[page])()}
document.getElementById('langBtn').onclick=()=>{lang=lang==='ar'?'en':'ar';localStorage.setItem('minora_lang',lang);render()};
function home(){const u=S.user;document.getElementById('app').innerHTML=`
 <section class="card balance"><div class="muted">${t('balance')}</div><div class="amt">${fmt(u.balance)} MNR</div>
 <div class="muted">${t('level')} ${u.level} • VIP ${esc(u.vip_name)} • XP ${fmt(u.xp)}</div>
 <div class="bar" style="margin-top:10px"><i style="width:${(u.xp%1000)/10}%"></i></div></section>
 <div class="coinWrap" id="coinWrap"><img class="coin" id="coin" src="/static/coin.webp" alt="MINORA coin"></div>
 <p style="text-align:center" class="muted">${t('tap')} • +${fmt(u.tap_reward)} MNR</p>
 <section class="card"><div class="row"><b>⚡ ${t('energy')}</b><span>${fmt(u.energy)} / ${fmt(u.energy_max)}</span></div>
 <div class="bar"><i style="width:${100*u.energy/u.energy_max}%"></i></div>
 <div class="grid" style="margin-top:12px"><div class="stat"><span class="muted">${t('power')}</span><br><b>${fmt(u.tap_reward)}</b></div>
 <div class="stat"><span class="muted">Today taps</span><br><b>${fmt(u.taps_today)}</b></div></div></section>
 <section class="card row"><div><b>🎁 ${t('daily')}</b><div class="muted">Streak: ${u.daily_streak} / 7</div></div>
 <button class="btn gold" onclick="act('/api/daily',{},'🎁')">${t('claim')}</button></section>
 <section class="card"><h3>🚀 ${t('upgrades')}</h3>${[['tap',t('tapUp'),u.tap_level],['energy',t('energyUp'),u.energy_level],['multiplier',t('multUp'),u.multiplier_level]].map(([k,n,l])=>`
 <div class="row" style="margin:10px 0"><span>${n} <span class="badge">Lv ${l}</span></span>
 <button class="btn" onclick="act('/api/upgrade',{kind:'${k}'})">${t('upgrade')} ${fmt(1000*l*l)}</button></div>`).join('')}</section>
 <section class="card"><h3>🏆 ${t('ach')}</h3><p class="muted">⛏️ ${fmt(u.total_mined)} MNR • 📋 ${u.tasks_done} • 👥 ${u.referrals}</p></section>`;
 const coin=document.getElementById('coin');
 coin.addEventListener('pointerdown',e=>{if(S.user.energy<1)return toast('⚡');S.user.energy--;S.user.balance+=S.user.tap_reward;tapQueue++;
  const f=document.createElement('div');f.className='floatN';f.textContent='+'+fmt(S.user.tap_reward);
  f.style.left=(e.offsetX||120)+'px';f.style.top=(e.offsetY||80)+'px';document.getElementById('coinWrap').appendChild(f);setTimeout(()=>f.remove(),1000);
  tg?.HapticFeedback?.impactOccurred('light');renderBalanceOnly();
  clearTimeout(tapTimer);tapTimer=setTimeout(flushTaps,600)})}
function renderBalanceOnly(){const a=document.querySelector('.amt');if(a)a.textContent=fmt(S.user.balance)+' MNR'}
async function flushTaps(){if(!tapQueue)return;const n=Math.min(50,tapQueue);tapQueue-=n;
 try{const j=await api('/api/tap',{count:n,nonce:Date.now()+'-'+Math.random()});S.user=j.user;if(page==='home')home()}catch(e){toast('⚠️ '+e.message);load()}
 if(tapQueue)flushTaps()}
function tasks(){document.getElementById('app').innerHTML=`<h2>📋 ${t('tasksT')}</h2>
 <section class="card"><div class="task"><div><b>📺 ${t('ads')}</b><div class="muted">+${fmt(S.config.ad_reward)} MNR • ${S.demo?(lang==='ar'?'إعلان تجريبي محاكى':'Simulated demo ad'):''}</div></div>
 <button class="btn gold" onclick="watchAd()">${t('watch')}</button></div><div id="adBox"></div></section>`+
 S.tasks.filter(x=>x.active).map(x=>`<section class="card task"><div><b>${esc(lang==='ar'?x.title_ar:x.title_en)}</b>
 <div class="muted">${esc(x.description)} • ${esc(x.kind)}</div><b style="color:#ffd75e">+${fmt(x.reward)} MNR</b>
 ${x.my_status?`<span class="badge">${esc(x.my_status)}</span>`:''}</div>
 <div>${x.url?`<button class="btn ghost" onclick="openTask(${x.id},'${esc(x.url)}')">${t('open')}</button> `:''}
 <button class="btn" ${x.my_status?'disabled':''} onclick="completeTask(${x.id})">${x.my_status?t('done'):t('verify')}</button></div></section>`).join('')}
window.openTask=(id,url)=>{taskOpened[id]=Date.now();tg?.openLink?tg.openLink(url):open(url,'_blank')};
window.completeTask=async id=>{const waited=taskOpened[id]?Math.floor((Date.now()-taskOpened[id])/1000):0;
 let proof='';const task=S.tasks.find(x=>x.id===id);if(task.verify==='manual')proof=prompt(lang==='ar'?'الصق إثبات الإتمام':'Paste proof')||'';
 await act('/api/tasks/complete',{task_id:id,waited,proof})};
window.watchAd=async()=>{try{const j=await api('/api/ads/start',{});adSession=j.external_id;
 const box=document.getElementById('adBox');let sec=5;box.innerHTML=`<p class="muted">📺 ${j.note} … <b id="adSec">${sec}</b></p>`;
 const iv=setInterval(async()=>{sec--;const e=document.getElementById('adSec');if(e)e.textContent=sec;
  if(sec<=0){clearInterval(iv);if(j.demo)await act('/api/ads/demo-complete',{external_id:adSession},'📺 +MNR');
   else box.innerHTML='<p class="muted">Reward arrives after provider verification.</p>'}},1000)}catch(e){toast(e.message)}};
function friends(){const u=S.user;document.getElementById('app').innerHTML=`<h2>👥 ${t('friendsT')}</h2>
 <section class="card"><p class="muted">${lang==='ar'?'ادعُ صديقك واربح +10,000 MNR بمجرد فتحه التطبيق':'Invite a friend and earn +10,000 MNR as soon as they open the app'}</p>
 <input readonly value="${esc(u.referral_link)}"><div class="row"><button class="btn" onclick="navigator.clipboard.writeText('${esc(u.referral_link)}');toast('✅')">${t('copy')}</button>
 <button class="btn gold" onclick="shareRef()">${t('share')}</button></div></section>
 <div class="grid"><div class="stat">${t('invited')}<br><b>${u.referrals}</b></div><div class="stat">${t('refEarn')}<br><b>${fmt(u.referral_earnings)}</b></div></div>
 <section class="card"><h3>🏆 ${t('leader')}</h3>${S.leaderboard.map((x,i)=>`<div class="row"><span>${i+1}. ${esc(x.first_name||x.username||x.id)}</span><b>${fmt(x.total_mined)}</b></div>`).join('')}</section>`}
window.shareRef=()=>{const u=S.user.referral_link;const txt=encodeURIComponent('⛏️ MINORA — Tap • Mine • Earn • Grow');
 tg?.openTelegramLink?tg.openTelegramLink(`https://t.me/share/url?url=${encodeURIComponent(u)}&text=${txt}`):open(`https://t.me/share/url?url=${encodeURIComponent(u)}&text=${txt}`)};
function wallet(){const u=S.user;document.getElementById('app').innerHTML=`<h2>👛 ${t('walletT')}</h2>
 <section class="card balance"><div class="muted">${t('available')}</div><div class="amt">${fmt(u.balance)} MNR</div>
 <div class="muted">${t('pending')}: ${fmt(u.pending)} • ${t('mined')}: ${fmt(u.total_mined)}</div></section>
 <section class="card"><b>🔁 ${lang==='ar'?'استبدال العملات':'Exchange coins'}</b>
 <div class="muted" style="font-size:16px;margin:6px 0">1,000,000 MNR = <b>5 USDT</b> / <b>$5 TON</b></div>
 <label class="muted">${lang==='ar'?'اختر عملة الاستبدال':'Choose payout coin'}</label>
 <select id="wmethod" onchange="updConv()" style="width:100%;padding:12px;border-radius:12px;margin:6px 0">
  <option value="usdt">💵 USDT — BNB Smart Chain (BEP20)</option>
  <option value="ton">💎 TON — شبكة TON</option></select>
 <input id="wamt" type="number" min="1000000" step="100000" placeholder="1000000" oninput="updConv()">
 <div id="wconv" class="muted" style="margin:6px 0"></div>
 <input id="waddr" placeholder="0x...">
 <button class="btn gold" onclick="doWithdraw()">${lang==='ar'?'استبدال الآن':'Exchange now'}</button>
 <p class="muted">${lang==='ar'?'الحد الأدنى 1,000,000 MNR. طلبك يُراجع ويُدفع يدويًا؛ قيمة TON تُحسب بسعرها وقت الدفع.':'Minimum 1,000,000 MNR. Requests are reviewed and paid manually; TON value is set at payout time.'}</p>
 ${S.withdrawals.map(w=>`<div class="row"><span>${fmt(w.amount)} MNR → ${w.usd_value?('$'+w.usd_value):''} ${esc((w.method||'ton').toUpperCase())}</span><span class="badge">${esc(w.status)}</span></div>`).join('')}</section>
 <section class="card"><b>💎 TON</b><input id="ton" placeholder="UQ..." value="${esc(u.ton_address)}">
 <button class="btn" onclick="act('/api/wallet/ton',{address:document.getElementById('ton').value})">${t('connect')}</button></section>
 <section class="card"><b>💵 USDT (BNB / BEP20)</b><input id="bnb" placeholder="0x..." value="${esc(u.bnb_address||'')}">
 <button class="btn" onclick="act('/api/wallet/bnb',{address:document.getElementById('bnb').value})">${t('connect')}</button></section>

 <section class="card"><h3>${t('history')}</h3>${S.transactions.map(x=>`<div class="row"><span>${esc(x.kind)} <small class="muted">${esc(x.note||'')}</small></span><b style="color:${x.amount>=0?'#4ade80':'#f87171'}">${x.amount>=0?'+':''}${fmt(x.amount)}</b></div>`).join('')||'<p class="muted">—</p>'}</section>`}
function profile(){const u=S.user;document.getElementById('app').innerHTML=`<h2>👤 ${t('profileT')}</h2>
 <section class="card"><div class="row"><img src="/static/logo.webp" style="width:72px;height:72px;border-radius:50%"><div>
 <b>${esc(u.first_name||'Miner')}</b><div class="muted">@${esc(u.username||'')} • ID ${u.id}</div>
 <div class="muted">${new Date(u.created_at*1000).toLocaleDateString()}</div></div></div>
 <div class="grid" style="margin-top:12px">
 <div class="stat">${t('level')}<br><b>${u.level}</b></div><div class="stat">VIP<br><b>${esc(u.vip_name)}</b></div>
 <div class="stat">${t('mined')}<br><b>${fmt(u.total_mined)}</b></div><div class="stat">📋<br><b>${u.tasks_done}</b></div>
 <div class="stat">👥<br><b>${u.referrals}</b></div><div class="stat">XP<br><b>${fmt(u.xp)}</b></div></div></section>
 ${u.is_admin?`<section class="card"><h3>🛠️ ${t('admin')}</h3><button class="btn gold" onclick="loadAdmin()">${t('admin')}</button><div id="adminBox"></div></section>`:''}`}
window.loadAdmin=async()=>{const j=await api('/api/admin/stats',{});const s=j.stats;
 document.getElementById('adminBox').innerHTML=`<div class="grid">${Object.entries(s).map(([k,v])=>`<div class="stat">${k}<br><b>${fmt(v)}</b></div>`).join('')}</div>
 <canvas id="chart" width="700" height="220"></canvas>
 <h4>Tasks</h4><input id="ntAr" placeholder="العنوان بالعربية"><input id="ntEn" placeholder="Title EN"><input id="ntUrl" placeholder="URL">
 <input id="ntReward" type="number" placeholder="Reward"><select id="ntKind"><option>channel</option><option>group</option><option>social</option><option>daily</option><option>limited</option><option>ads</option></select>
 <select id="ntVerify"><option>manual</option><option>telegram</option><option>link_timer</option><option>auto_taps</option><option>ad</option></select>
 <input id="ntChat" placeholder="Telegram chat_id (@channel)"><button class="btn" onclick="adminTask()">+ Task</button>
 ${S.tasks.map(x=>`<div class="row"><span>${esc(x.title_en)} (${fmt(x.reward)}) ${x.active?'':'⏸️'}</span><span>
 <button class="btn ghost" onclick="toggleTask(${x.id},${x.active?0:1})">${x.active?'Pause':'Resume'}</button>
 <button class="btn ghost" onclick="delTask(${x.id})">🗑️</button></span></div>`).join('')}
 <h4>Pending tasks</h4>${j.pending_tasks.map(x=>`<div class="row"><span>#${x.id} user ${x.user_id} ${esc(x.title_en)} ${esc(x.proof||'')}</span><span>
 <button class="btn" onclick="reviewTask(${x.id},1)">✅</button><button class="btn ghost" onclick="reviewTask(${x.id},0)">❌</button></span></div>`).join('')||'—'}
 <h4>Withdrawals</h4>${j.withdrawals.filter(w=>w.status==='pending').map(w=>`<div class="row"><span>${w.user_id}: ${fmt(w.amount)} MNR → $${w.usd_value||''} ${esc((w.method||'ton').toUpperCase())} ${esc(w.network||'')} ${esc(w.address)}</span><span>
 <button class="btn" onclick="reviewWd(${w.id},1)">✅ Paid</button><button class="btn ghost" onclick="reviewWd(${w.id},0)">❌</button></span></div>`).join('')||'—'}
 <h4>Users</h4>${j.users.slice(0,20).map(x=>`<div class="row"><span>${x.id} @${esc(x.username||'')} ${fmt(x.balance)} ${x.banned?'🚫':''}</span><span>
 <button class="btn ghost" onclick="adminUser(${x.id},${x.banned?0:1})">${x.banned?'Unban':'Ban'}</button>
 <button class="btn ghost" onclick="adjustUser(${x.id})">±</button></span></div>`).join('')}
 <h4>Config</h4>${['tap_reward','referral_reward','ad_reward','ad_daily_limit','min_withdraw','announcement'].map(k=>`<label class="muted">${k}</label><input id="cfg_${k}" value="${esc(S.config[k])}">`).join('')}
 <button class="btn gold" onclick="saveConfig()">Save config</button>
 <h4>Announcement</h4><textarea id="annText"></textarea><button class="btn" onclick="act('/api/admin/announce',{text:document.getElementById('annText').value})">Publish</button>
 <button class="btn ghost" onclick="act('/api/admin/backup',{})">DB Backup</button>`;
 const cv=document.getElementById('chart'),ctx=cv.getContext('2d'),data=j.chart.slice().reverse(),mx=Math.max(1,...data.map(x=>x.amount));
 ctx.fillStyle='#ffd75e';data.forEach((x,i)=>{const h=180*x.amount/mx;ctx.fillRect(30+i*90,200-h,55,h);ctx.fillStyle='#fff';ctx.fillText(x.day.slice(5),30+i*90,215);ctx.fillStyle='#ffd75e'})};
window.adminTask=()=>act('/api/admin/task',{title_ar:ntAr.value,title_en:ntEn.value,url:ntUrl.value,reward:Number(ntReward.value),kind:ntKind.value,verify:ntVerify.value,chat_id:ntChat.value,active:true});
window.toggleTask=(id,active)=>{const x=S.tasks.find(t=>t.id===id);act('/api/admin/task',{...x,active:!!active})};
window.delTask=id=>act('/api/admin/task',{id,delete:true});
window.reviewTask=(id,approve)=>act('/api/admin/task-review',{id,approve:!!approve}).then(loadAdmin);
window.updConv=()=>{const m=document.getElementById('wmethod').value,a=Number(document.getElementById('wamt').value||0);const usd=(a/200000).toFixed(2);document.getElementById('wconv').textContent=a?('≈ '+(m==='usdt'?usd+' USDT':'$'+usd+' TON')):'';document.getElementById('waddr').placeholder=m==='usdt'?'USDT BEP20: 0x...':'TON: UQ...'};
window.doWithdraw=()=>{const m=document.getElementById('wmethod').value;act('/api/wallet/withdraw',{amount:Number(document.getElementById('wamt').value),method:m,address:document.getElementById('waddr').value})};
window.reviewWd=(id,approve)=>act('/api/admin/withdraw-review',{id,approve:!!approve}).then(loadAdmin);
window.adminUser=(user_id,banned)=>act('/api/admin/user',{user_id,banned:!!banned}).then(loadAdmin);
window.adjustUser=user_id=>{const a=prompt('Amount (+/-)');if(a)act('/api/admin/user',{user_id,adjust:Number(a)}).then(loadAdmin)};
window.saveConfig=()=>{const config={};['tap_reward','referral_reward','ad_reward','ad_daily_limit','min_withdraw','announcement'].forEach(k=>config[k]=document.getElementById('cfg_'+k).value);act('/api/admin/config',{config})};
load().catch(e=>{document.getElementById('app').innerHTML='<section class="card">⚠️ '+esc(e.message)+'</section>'});
setInterval(()=>{if(S&&page==='home'){S.user.energy=Math.min(S.user.energy_max,S.user.energy+1)}},1000);
