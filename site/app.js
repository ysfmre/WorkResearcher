"use strict";
{
const $=i=>document.getElementById(i),E=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const PM={bolum:['Bölüm',25],beceri:['Beceri',30],deneyim:['Deneyim',25],sehir:['Şehir',10],dil:['Dil',10]};
const ST={yeni:'Yeni',basvurdum:'Başvurdum',mulakat:'Mülakat',teklif:'Teklif',olumsuz:'Olumsuz',sorunlu:'İlanda sıkıntı var',alandisi:'İlgi alanım değil'};
const F={hepsi:'Hepsi',tr:'Türkiye',uzak:'Yurt dışı uzaktan',vize:'Vize / taşınma',kamu:'Kamu'};
let own=[],jobs=[],st={},runs=[],prof={text:'',skills:[]},got={},f='hepsi',low=false,sel=null,open=null,err='';
const p2=n=>String(n).padStart(2,'0'),today=()=>{const d=new Date;return d.getFullYear()+'-'+p2(d.getMonth()+1)+'-'+p2(d.getDate())};
const D=s=>{const m=/^(\d{4})-(\d\d)-(\d\d)/.exec(s||'');return m?new Date(+m[1],m[2]-1,+m[3]):null};
const dt=s=>{const d=D(s);return d?d.toLocaleDateString('tr-TR',{day:'numeric',month:'long'}):''};
const gap=(a,b)=>Math.round((D(b)-D(a))/864e5);
const score=j=>{let s=0;for(const k in PM)s+=Math.max(0,Math.min(PM[k][1],+j.parts?.[k]||0));return j.block?Math.min(s,45):Math.round(s)};
/* Eski "İlgilenmiyorum" (ilgisiz) işaretleri: 1. profilde ilan sorunluydu, 2. profilde ilgi alanı değildi. Kayıt değiştirilmez, yalnız böyle okunur. */
const S=j=>{const s=st[j.id]?.status||'yeni';return s=='ilgisiz'?(Store.p==1?'sorunlu':'alandisi'):s},url=u=>/^https:\/\//.test(u||'')?u:'';
const live=()=>jobs.filter(j=>S(j)=='yeni'&&!j.gone&&!(j.deadline&&gap(today(),j.deadline)<0));
const pick=()=>live().filter(j=>!j.noscore);
const CUT=60; // yıl ve beceri yazmayan ilan en çok 66 alabilir, 70 sınırı onları gizliyordu
/* Kamu sırası: bölümü uymayan en sona, başvurusu açılmamış ondan önceye; açıklarda şartı okunan, sonra en yeni. */
const wait=j=>j.block?2:j.starts&&j.starts>today()?1:0,gov=(a,b)=>wait(a)-wait(b)||!!b.terms?.length-!!a.terms?.length||String(b.posted).localeCompare(String(a.posted))||(b.rank||0)-(a.rank||0);
const vis=()=>{const q=$('q').value.trim().toLocaleLowerCase('tr');return live().filter(j=>(f=='hepsi'?!j.noscore||q:(j.region||'tr')==f)&&(low||q||j.noscore||score(j)>=CUT)&&(!q||[j.title,j.company,j.city,...(j.asks||[])].join(' ').toLocaleLowerCase('tr').includes(q))).sort((a,b)=>a.region=='kamu'&&b.region=='kamu'?gov(a,b):(b.rank||0)-(a.rank||0)||score(b)-score(a)||String(b.posted).localeCompare(String(a.posted)))};
const item=(j,x='')=>`<button class="li" data-o="${E(j.id)}"><b>${j.region=='kamu'?Pixel.svg(Pixel.gov,2.5):j.manual||j.noscore?'':score(j)}</b><span><strong>${E(j.title)}</strong><span class="m">${E([j.company,j.city,j.mode].filter(Boolean).join(', '))}</span>${j.block?`<span class="tag w1">${Pixel.svg(Pixel.stop,1.5)}Engel var</span>`:''}${j.region=='vize'?'<span class="tag w1">Taşınma gerekir</span>':''}${j.letter?`<span class="tag ok">${Pixel.svg(Pixel.mail,1.5)}Paket hazır</span>`:''}${j.kind?`<span class="tag${j.rank%3==0?' ok':''}">${E(j.kind)}</span>`:''}${j.terms?.length?'<span class="tag">Şartları okundu</span>':''}${j.starts&&j.starts>today()?`<span class="tag">Başvuru başlangıcı ${E(dt(j.starts))}</span>`:''}${j.by=='claude'?'<span class="tag ok">Claude seçti</span>':''}${j.risky?'<span class="tag w1">Riskli işaret</span>':''}${j.region=='kamu'&&j.posted==today()?'<span class="tag ok">Bugün açıldı</span>':j.firstSeen==today()?'<span class="tag">Bugün geldi</span>':''}${j.deadline?`<span class="tag${gap(today(),j.deadline)<8?' w1':''}">Son gün ${E(dt(j.deadline))}</span>`:''}${x}</span></button>`;
/* Şehir: 40 altı ve 5'er puanlık 12 aralık. */
const slot=n=>n<40?0:Math.min(12,Math.floor((n-40)/5)+1),name=i=>i?`${35+i*5} ile ${i==12?100:39+i*5} arası`:'40 altı';
let at=-1,wt=0;
function cityV(all,c){
 const b=Array.from({length:13},()=>[]);all.forEach(j=>b[slot(score(j))].push(j));
 const mx=Math.max(1,...b.map(x=>x.length)),u=innerWidth<760?2:4,cur=c?slot(score(c)):8;
 $('bld').innerHTML=b.map((l,i)=>l.length?`<button data-b="${i}" class="${i==cur?'on':''}${i>6?' hi':''}" aria-label="${name(i)} puan, ${l.length} ilan"><b>${l.length}</b>${Pixel.tower(mx>42?Math.max(1,Math.round(l.length/mx*42)):l.length,1+i%3,u)}</button>`:'<span></span>').join('');
 $('lbl').innerHTML=b.map((_,i)=>`<span class="${i>6?'hi':''}">${i?(i%2?35+i*5:''):'0'}</span>`).join('');
 const me=$('me');me.style.left=`clamp(24px,${(cur+.5)/13*100}%,100% - 22px)`;
 if(at>=0&&at!=cur){me.classList.toggle('back',cur<at);me.classList.add('go');clearTimeout(wt);wt=setTimeout(()=>me.classList.remove('go'),650)}at=cur;
}
function jobsV(){
 const all=pick().sort((a,b)=>score(b)-score(a)),v=vis(),lowN=pick().filter(j=>score(j)<CUT).length;
 let c=v.filter(j=>!j.noscore).find(j=>j.id==sel)||all.find(j=>j.id==sel)||all[0];
 $('read').innerHTML=c?`<div class="n">${score(c)}</div><div><h2>${E(c.title)}</h2><p>${E([c.company,c.city].filter(Boolean).join(', '))}</p><p class="m">${E(c.block||c.why||'')}</p></div><div class="row a"><button class="pri" data-o="${E(c.id)}">${'Detayı aç'}</button>${all.length>1?'<button data-s="-1">Önceki</button><button data-s="1">Sonraki</button>':''}</div>`
 :`<div class="n">0</div><div><h2>${got.jobs?'Bekleyen ilan yok':err?'Verilere ulaşılamadı':'İlanlar yükleniyor'}</h2><p class="m">${E(err||(got.jobs?'Yeni tarama gelince ilanlar burada sıralanır.':''))}</p></div>`;
 cityV(all,c);
 $('chips').innerHTML=Object.entries(F).map(([k,n])=>`<button class="chip" data-f="${k}" aria-pressed="${k==f}">${n}</button>`).join('')+`<button class="chip" data-low aria-pressed="${low}">${CUT} altını göster (${lowN})</button>`;
 $('jobs').innerHTML=v.map(j=>item(j)).join('')||`<p class="empty">${got.jobs?'Bu filtrede bekleyen ilan yok.':'Yükleniyor'}</p>`;
 const g=live().filter(j=>j.region=='kamu').sort(gov);
 $('kamu').innerHTML=f=='hepsi'&&!$('q').value.trim()&&g.length?`<h2 class="sec">Kamu ilanları</h2><p class="m" style="margin-bottom:12px">Puan verilmez, şartları ilandan kontrol et. Şartları okunanlar üstte, sonra en yeni açılanlar. Başvurusu başlamamış olanlar altta.</p><div class="list">${g.slice(0,8).map(j=>item(j)).join('')}</div>${g.length>8?`<button data-f="kamu" data-up>Kamu ilanlarının hepsi (${g.length})</button>`:''}`:'';
}
const stale=j=>S(j)=='basvurdum'&&st[j.id].appliedAt&&gap(st[j.id].appliedAt,today())>=7;
function appsV(){
 const by=k=>jobs.filter(j=>S(j)==k),n=k=>by(k).length,w=jobs.filter(stale);
 $('cnt').innerHTML=[['Başvuru',n('basvurdum')+n('mulakat')+n('teklif')+n('olumsuz')],['Mülakat',n('mulakat')],['Teklif',n('teklif')],['Olumsuz',n('olumsuz')]].map(([a,b])=>`<div><b>${b}</b>${a}</div>`).join('');
 const g=(t,l,x)=>l.length?`<h2 class="sec">${t}</h2><div class="list">${l.map(j=>item(j,x?x(j):'')).join('')}</div>`:'';
 $('apps').innerHTML=g('Takip maili at',w,j=>`<span class="tag w1">${gap(st[j.id].appliedAt,today())} gündür ses yok</span>`)+['mulakat','teklif','basvurdum','olumsuz','sorunlu','alandisi'].map(k=>g(ST[k],by(k).filter(j=>!w.includes(j)),j=>st[j.id]?.appliedAt?`<span class="tag">Başvuru ${E(dt(st[j.id].appliedAt))}</span>`:'')).join('')||'<p class="list empty">Bir ilanı açıp "Başvurdum" dediğinde burada görünür. 7 gün ses çıkmazsa takip maili atmanı hatırlatırım.</p>';
}
/* Beceri düzeyi: önce senin işaretin, yoksa profil. İşaretler durumlarla birlikte saklanır ve eşitlenir. */
const lo=s=>s.toLocaleLowerCase('tr'),nm=a=>Gelistir.skills?Gelistir.names(a):[a];
/* Aynı yetkinliğin eski adla konmuş işareti de geçerli; en son konan kazanır. */
const mark=a=>{const k=Object.entries(st).filter(([k,v])=>k.startsWith('beceri:')&&v&&(k=='beceri:'+lo(a)||nm(k.slice(7)).some(n=>lo(n)==lo(a))));return k.sort((x,y)=>(y[1].ts||0)-(x[1].ts||0))[0]?.[1].level||''};
let mine={of:null,set:new Set};const inProf=a=>{if(mine.of!=prof||mine.dic!=Gelistir.skills)mine={of:prof,dic:Gelistir.skills,set:new Set([...(Gelistir.skills?Gelistir.known(prof.skills||[],prof.text):prof.skills||[])].map(lo))};return mine.set.has(lo(a))},hasS=a=>mark(a)?mark(a)=='var':inProf(a);
const weak=()=>(prof.skills||[]).filter(a=>!hasS(a));
let mt=0;function move(a){const to=hasS(a)?'eksik':'var';st['beceri:'+lo(a)]={level:(to=='var')==inProf(a)?'':to,updatedAt:today(),ts:Date.now()};const ok=Store.saveState(st);later();mkV();
 $('mkmsg').textContent=ok?`${a} ${to=='var'?'“Sende olanlar”':'“Eksiklerin”'} listesine taşındı.`:'Kaydedilemedi. Tarayıcı depolaması kapalı olabilir.';clearTimeout(mt);mt=setTimeout(()=>$('mkmsg').textContent='',4000);[...document.querySelectorAll('[data-k]')].find(b=>b.dataset.k==a)?.focus({preventScroll:true})}
function mkV(){
 if(!Gelistir.skills){$('mk').innerHTML='<p class="m">Yetkinlik listesi yüklenemedi. Sayfayı yenile.</p>';return}
 const memo={},r=Gelistir.run(jobs,a=>memo[a]??=hasS(a),j=>gap(j.firstSeen||today(),today())),M=Gelistir.MIN;
 if(!r.total){$('mk').innerHTML='<p class="m">Analiz için henüz ilan yok.</p>';return}
 const mx=Math.max(1,...[...r.own,...r.gaps].map(s=>s.count)),pc=n=>Math.round(n/r.total*100),none=t=>`<p class="m">${t}</p>`,top=r.first[0];
 const B=s=>`<div class="bar${s.has?'':' no'}"><span>${E(s.name)}</span><i style="width:${s.count/mx*100}%"></i><span class="m">${s.count} ilan, %${pc(s.count)}${mark(s.name)?', sen taşıdın':''}</span><button data-k="${E(s.name)}" aria-label="${E(s.name)}: ${s.has?'eksiklerime taşı':'sende olanlara taşı'}">${s.has?'Eksiğe taşı':'Bende var'}</button></div>`;
 const R=(n,w,v,x)=>`<div class="bar flat${x?' '+x:''}"><span>${n}</span><i style="width:${w}%"></i><span class="m">${v}</span></div>`,fm=r.first[0]?.worth||1;
 $('mk').innerHTML=`<h2 class="lead">${top?`Önce bunu geliştir: ${E(top.name)}`:r.own.length?'Sık istenenlerin hepsi sende var':'Sonuç için ilan sayısı az'}</h2>
 <p class="m" style="margin:10px 0 0">Son ${Gelistir.DAYS} günde gelen ${r.total} özel sektör ilanına göre. Yalnızca en az ${M} ilanda istenen yetkinlikler gösterilir${r.hidden?`, daha az istenen ${r.hidden} yetkinlik gizli`:''}.</p>
 ${r.rated?`<div class="big three"><div><b>${r.own.length+r.gaps.length}</b>Sık istenen yetkinlik</div><div><b>${r.own.length}</b>Sende olan</div><div><b>%${Math.round(r.full/r.rated*100)}</b>Yetkinliklerin yettiği ilan</div></div>`:''}
 ${r.first.length?`<h3 class="sec">Öğrenme sıran</h3><p class="m">Çok ilanda istenen ve seni ilanı tamamlamaya en çok yaklaştıran eksik üstte. “Tek eksiğin” yazan ilanlarda, onu öğrenirsen sık istenen yetkinliklerin hepsini karşılarsın.</p>${r.first.map(s=>R(E(s.name),s.worth/fm*100,`${s.count} ilan${s.only?`, ${s.only} tanesinde tek eksiğin`:''}`,'gold')).join('')}`:''}
 <h3 class="sec">Eksiklerin</h3><p class="m">Katılmadığın yetkinliği yanındaki düğmeyle öbür listeye taşı, analiz yeniden hesaplanır.</p>${r.gaps.map(B).join('')||none(`En az ${M} ilanda istenip sende olmayan yetkinlik yok.`)}
 <h3 class="sec">Sende olanlar</h3>${r.own.map(B).join('')||none(`Sende olup en az ${M} ilanda istenen yetkinlik yok.`)}
 ${r.roles.length?`<h3 class="sec">Hangi alana daha hazırsın?</h3><p class="m">Yüzde, o alandaki ilanların sık istediği yetkinliklerin ortalama ne kadarının sende olduğunu gösterir. En az ${M} ilanı olan alanlar listelenir. Deneyim yılı ve bölüm şartı hesaba katılmaz.</p>${r.roles.map(x=>R(E(x.name),x.ready,`<b>%${x.ready}</b>, ${x.count} ilan${x.miss.length?`<br>En sık eksik: ${E(x.miss.map(m=>m[0]).join(', '))}`:''}`)).join('')}`:''}`;
}
function srcV(){
 const r=[...runs].sort((a,b)=>String(b.at).localeCompare(String(a.at)));
 $('last').textContent=r[0]?`Son kayıt ${dt(r[0].at)} ${String(r[0].at).slice(11,16)}`:got.runs?'Henüz tarama kaydı yok':err||'Veriler yükleniyor';
 $('src').innerHTML=r.slice(0,10).map((x,i)=>`<h2 class="sec" style="margin-top:${i?30:0}px">${E(dt(x.at))} ${E(String(x.at).slice(11,16))}</h2><p class="m">${E(x.note||'')}</p><div class="list" style="margin-top:10px">${(x.sources||[]).map(s=>`<div class="li"><b style="font-size:20px">${E(s.fit??'?')}</b><span><strong>${E(s.name)}</strong><span class="m">${E([s.status,s.note].filter(Boolean).join('. '))}</span></span></div>`).join('')}</div>`).join('')+(r.length?'<p class="m">Soldaki sayı o kaynaktan çıkan uygun ilan sayısıdır. Soru işareti sayılmadığını gösterir.</p>':'<p class="m">Tarama kaydı gelince burada hangi sitenin açıldığını görürsün.</p>');
}
function dlgV(){
 const j=jobs.find(x=>x.id==open);if(!j)return;const s=st[j.id]||{},L=a=>`<ul>${(a||[]).map(x=>`<li>${E(x)}</li>`).join('')}</ul>`,u=url(j.url),let_=s.letter||j.letter;
 $('dbody').innerHTML=`<div><h2 id="dt">${E(j.title)}</h2><p>${E([j.company,j.city,j.mode].filter(Boolean).join(', '))}</p><p class="m">${E([j.exp,j.posted&&'Yayın '+dt(j.posted),j.deadline&&'Son başvuru '+dt(j.deadline),j.source].filter(Boolean).join('. '))}</p></div>
 ${j.block?`<p class="warn"><b>Engel:</b> ${E(j.block)}</p>`:''}${j.region=='vize'?'<p class="warn">Bu iş için o ülkeye taşınman gerekir. Vize garanti değildir. Kimseye vize, evrak veya danışmanlık parası gönderme.</p>':''}${j.trust?`<p><b>Güven kontrolü:</b> ${E(j.trust)}</p>`:''}
 <div class="row">${u?`<a class="btn pri" target="_blank" rel="noopener" href="${E(u)}">İlana git</a>`:''}<select id="dst" aria-label="Durum" style="width:auto;flex:1">${Object.entries(ST).map(([k,n])=>`<option value="${k}"${k==S(j)?' selected':''}>${n}</option>`).join('')}</select></div><p class="m" id="dmsg" role="status" style="margin-top:-12px"></p>
 <div${j.manual||j.noscore?' hidden':''}><h3>Uyum ${score(j)} / 100</h3><p class="m">${j.by=='claude'?'Claude ilanı okuyarak puanladı.':j.ai?'Yapay zekâ ilanı okuyarak puanladı.':'Sabit kurallarla puanlandı.'}</p>${Object.entries(PM).map(([k,[n,m]])=>{const v=+j.parts?.[k]||0;return `<div class="pt"><span>${n}</span><u><i style="width:${v/m*100}%"></i></u><span class="m">${v} / ${m}</span></div>`}).join('')}</div>
 ${j.region=='kamu'?`${j.why?`<p>${E(j.why)}</p>`:''}${j.terms?.length?`<div><h3>İstenen şartlar</h3><dl>${j.terms.map(([a,b])=>`<dt>${E(a)}</dt><dd>${E(b)}</dd>`).join('')}</dl></div>`:''}<div><h3>Başvurmadan önce ilanda bak</h3>${L([...(Store.p==2?['Başvuru için mezun olmak gerekiyor mu']:[]),'Bölüm adın listede birebir yazıyor mu','İstenen KPSS puan türü, yılı ve taban puanı','Yaş sınırı ve askerlik şartı','Sertifika, dil belgesi veya deneyim şartı','Başvurunun başlangıç ve son günü'])}</div>`:''}${j.fits?.length?`<div><h3>Uyan</h3>${L(j.fits)}</div>`:''}${j.gaps?.length?`<div><h3>Eksik veya sınırda</h3>${L(j.gaps)}</div>`:''}${(j.asks||[]).some(a=>weak().some(w=>lo(w)==lo(a)))?`<p><b>Kendini zayıf gördüğün:</b> ${E(j.asks.filter(a=>weak().some(w=>lo(w)==lo(a))).join(', '))}</p>`:''}${j.check?`<p class="m">${E(j.check)}</p>`:''}
 <div${j.region=='kamu'?' hidden':''}><h3>Ön yazı</h3><textarea id="dl" rows="8" aria-label="Ön yazı" placeholder="Ön yazını buraya yaz veya yapıştır">${E(let_||'')}</textarea><div class="row" style="margin-top:8px"><button data-copy>Ön yazıyı kopyala</button><button data-write>Claude için istem kopyala</button></div></div>
 ${j.bullets?.length?`<div><h3>CV’nde öne çıkar</h3>${L(j.bullets)}</div>`:''}${j.talk?`<div><h3>Mülakatta eksiğini anlat</h3><p>${E(j.talk)}</p></div>`:''}
 <div><h3>Notların</h3><textarea id="dnote" rows="4" placeholder="Görüştüğün kişi, tarih, maaş">${E(s.note||'')}</textarea></div>`;
}
const say=t=>{const e=$('dmsg');if(e)e.textContent=t};
const save=(id,o)=>{st[id]={...(st[id]||{}),...o,updatedAt:today(),ts:Date.now()};later();say(Store.saveState(st)?'Kaydedildi':'Kaydedilemedi. Tarayıcı depolaması kapalı olabilir.')};
let nt;const flush=()=>{if(nt){clearTimeout(nt);nt=0;if(open&&$('dnote'))save(open,{note:$('dnote').value,letter:$('dl').value})}};
const show=id=>{open=id;dlgV();if(!$('dlg').open)$('dlg').showModal();$('dlg').scrollTop=0};
const all=()=>{jobsV();appsV();mkV();srcV()};
const route=()=>{const x=location.hash.slice(1).replace('pazar','gelistir'),h=['ilanlar','basvurular','gelistir','kaynaklar'].includes(x)?x:'ilanlar';document.querySelectorAll('nav a').forEach(a=>a.hash=='#'+h?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));document.querySelectorAll('main>section').forEach(s=>s.hidden=s.id!='v-'+h)};
addEventListener('hashchange',()=>{route();scrollTo(0,0)});
$('q').oninput=jobsV;$('dx').onclick=()=>$('dlg').close();$('dlg').addEventListener('close',()=>{flush();open=null;all()});addEventListener('pagehide',flush);
$('dlg').addEventListener('click',e=>{if(e.target==$('dlg'))$('dlg').close()});
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if(d.o)show(d.o);else if(d.k)move(d.k);else if(d.b){const l=pick().filter(j=>slot(score(j))==+d.b).sort((x,y)=>score(y)-score(x)),i=l.findIndex(j=>j.id==sel);sel=l[(i+1)%l.length].id;jobsV();document.querySelector(`[data-b="${d.b}"]`)?.focus({preventScroll:true})}else if(d.f){f=d.f;sel=null;jobsV();if('up'in d)$('chips').scrollIntoView({block:'center'})}else if('low'in d){low=!low;jobsV()}
 else if(d.s){const a=pick().sort((x,y)=>score(y)-score(x)),i=Math.max(0,a.findIndex(j=>j.id==sel));sel=a[(i+ +d.s+a.length)%a.length].id;jobsV();document.querySelector(`[data-s="${d.s}"]`)?.focus()}
 else if('copy'in d){try{await navigator.clipboard.writeText($('dl').value);b.textContent='Kopyalandı'}catch{b.textContent='Metni seçip kopyala'}}
 else if('write'in d){const j=jobs.find(x=>x.id==open);const t=`Aşağıdaki adayın ağzından bu ilan için 130-160 kelimelik, doğal bir ön yazı yaz. İlan İngilizce ise İngilizce yaz. Yalnız profilde geçen gerçekleri kullan, eksik beceriyi varmış gibi yazma.\n\nADAY\n${prof.text}${weak().length?`\nKendini zayıf gördüğü beceriler, güçlü gibi yazma: ${weak().join(', ')}`:''}\n\nİLAN\n${j.title}, ${j.company}, ${j.city||''}\n${j.text||''}`;try{await navigator.clipboard.writeText(t);b.textContent='İstem kopyalandı, Claude’a yapıştır'}catch{b.textContent='Kopyalanamadı'}}
});
$('dlg').addEventListener('change',e=>{if(e.target.id=='dst'){const v=e.target.value,o={status:v};if(v=='basvurdum'&&!st[open]?.appliedAt)o.appliedAt=today();save(open,o)}});
$('dlg').addEventListener('input',e=>{if(e.target.id=='dnote'||e.target.id=='dl'){clearTimeout(nt);nt=setTimeout(flush,900)}});
$('addf').onsubmit=e=>{e.preventDefault();const id='el-'+Date.now().toString(36),j={id,title:$('at').value.trim(),company:$('ac').value.trim(),url:$('au').value.trim(),source:'Kendin ekledin',region:'tr',manual:true,parts:{},firstSeen:today(),lastSeen:today()};own.push(j);jobs.push(j);Store.saveOwn(own);save(id,{status:'basvurdum',appliedAt:today()});e.target.reset();all()};
$('exp').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({v:1,state:st,own})],{type:'application/json'}));a.download='is-arama-yedek-'+today()+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1e4)};
$('imp').onchange=async e=>{try{const d=JSON.parse(await e.target.files[0].text());if(d.v!==1||typeof d.state!='object'||!Array.isArray(d.own))throw 0;st={...st,...d.state};const ids=new Set(own.map(j=>j.id));d.own.filter(j=>j&&j.id&&!ids.has(j.id)).forEach(j=>{own.push(j);jobs.push(j)});Store.saveState(st);Store.saveOwn(own);all();$('bmsg').textContent='Yedek yüklendi'}catch{$('bmsg').textContent='Bu dosya bir panel yedeği değil.'}e.target.value=''};
/* Bulut: Google hesabı açıksa durumlar Firestore'da, kullanıcının kendi kaydında birleşir. */
let C=null,user=null,pass='',lt=0,busy=false,again=false;const later=()=>{if(user){clearTimeout(lt);lt=setTimeout(syncNow,1500)}};
const smsg=t=>$('smsg').textContent=t;
async function syncNow(){if(!user||!got.jobs)return;if(busy){again=true;return}busy=true;clearTimeout(lt);smsg('Eşitleniyor');const pr=Store.p;
 try{const r=await C.sync(pr,o=>{const ids=new Set(o.own.map(j=>j.id));return{state:mergeState(o.state,st),own:[...o.own,...own.filter(j=>!ids.has(j.id))],name:myName(pr)||o.name}});
  st=mergeState(st,r.state);const ids=new Set(own.map(j=>j.id)),add=r.own.filter(j=>!ids.has(j.id));own.push(...add);jobs.push(...add);if(r.name&&!myName(pr))setName(pr,r.name);
  Store.saveState(st);Store.saveOwn(own);if(!open)all();smsg(`Eşitlendi ${new Date().toLocaleTimeString('tr-TR',{hour:'2-digit',minute:'2-digit'})}. Hesap: ${user.mail}`)}
 catch(e){smsg(e?.code=='permission-denied'?'Eşitlenemedi: Firestore kuralları eksik.':'Eşitlenemedi, değişikliklerin bu cihazda duruyor.')}
 busy=false;syncUI();if(again){again=false;later()}}
const syncUI=()=>{$('sin').hidden=!C||!!user;$('snow').hidden=$('soff').hidden=!user;if(!C)smsg('Google girişi henüz kurulmadı.');else if(!user)smsg('Kapalı')};
$('snow').onclick=syncNow;$('soff').onclick=async()=>{flush();await C.logout();location.reload()};
const AE={'auth/popup-closed-by-user':'Giriş penceresi kapandı.','auth/cancelled-popup-request':'Giriş penceresi kapandı.','auth/popup-blocked':'Tarayıcı giriş penceresini engelledi. Açılır pencereye izin ver.','auth/unauthorized-domain':'Bu site Firebase’de izinli alan adlarına eklenmemiş.','auth/operation-not-allowed':'Firebase’de Google girişi açılmamış.','auth/configuration-not-found':'Firebase’de Google girişi açılmamış.','auth/network-request-failed':'İnternet bağlantısı yok.'};
const enter=async say=>{say('Google penceresi açılıyor');try{await C.login()}catch(e){say(AE[e?.code]||'Google ile girilemedi. Siteyi Chrome veya Safari’de açıp yeniden dene.')}};
$('goog').onclick=()=>enter(t=>$('gmsg').textContent=t);$('sin').onclick=()=>enter(smsg);
setInterval(()=>{if(document.visibilityState=='visible')syncNow()},6e4);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState=='visible'){fresh();syncNow()}});
/* Açık sayfa yeni taramayı kendisi alır: sekmeye dönünce ve 10 dakikada bir bakar. */
let iv=null,seen=0;async function fresh(){if(!iv||document.visibilityState!='visible'||Date.now()-seen<3e4)return;seen=Date.now();const b=await Store.box();if(!b||b.iv==iv)return;try{const d=await Store.open(b,pass);iv=b.iv;jobs=[...d.jobs,...own];runs=d.runs;prof=d.profile;if(!open)all()}catch{$('last').textContent='Yeni veri var, sayfayı yenile'}}
setInterval(fresh,6e5);
/* Yetkinlik sözlüğü gelmezse yalnız Geliştir + bölümü etkilenir. */
fetch('beceri.json',{cache:'no-cache'}).then(r=>r.json()).then(d=>{Gelistir.load(d);if(got.jobs&&!open)mkV()}).catch(()=>{});
function start(d){own=Store.own();st=Store.state();jobs=[...d.jobs,...own];runs=d.runs;prof=d.profile;got={jobs:1,runs:1};$('gate').hidden=true;$('app').hidden=false;route();all();syncUI()}
document.querySelectorAll('[data-art]').forEach(e=>e.innerHTML=Pixel.svg(Pixel[e.dataset.art],e.closest('#who')?5:/man|step/.test(e.dataset.art)?3:e.tagName=='I'?2:4));
$('gb').innerHTML=[8,17,12,25,15,20,9].map((n,i)=>Pixel.tower(n,1+i%3,3)).join('');
const root=document.documentElement,dark=()=>root.dataset.theme?root.dataset.theme=='dark':matchMedia('(prefers-color-scheme:dark)').matches,temaV=()=>$('tema').textContent=dark()?'Gündüz yap':'Gece yap';
$('tema').onclick=()=>{root.dataset.theme=dark()?'light':'dark';try{localStorage.setItem('panel:tema',root.dataset.theme)}catch{}temaV()};temaV();
let rw=innerWidth<760;addEventListener('resize',()=>{if(rw!=innerWidth<760){rw=!rw;if(got.jobs)jobsV()}});
const PN={1:'Veri ve analiz',2:'Laboratuvar'},pname=p=>{try{return localStorage.getItem('panel:ad:'+p)||PN[p]}catch{return PN[p]}},setName=(p,v)=>{try{localStorage.setItem('panel:ad:'+p,v);return true}catch{return false}};
const myName=p=>pname(p)==PN[p]?'':pname(p);
const tiles=()=>document.querySelectorAll('[data-prof]').forEach(b=>b.querySelector('b').textContent=pname(+b.dataset.prof));tiles();
const choose=()=>{$('gh').textContent='Kim giriyor?';$('who').hidden=false;$('gform').hidden=true;$('gmsg').textContent=user?user.mail:'';$('goog').hidden=!C||!!user;$('pw').value=''};
let tok=0;async function pickP(p){const me=++tok;Store.p=p;$('gmsg').textContent='Yükleniyor';const box=await Store.box();if(me!=tok)return;
 if(!box){$('gmsg').textContent='Bu profilin verisi henüz yok. İlk tarama bitince açılır.';return}
 if(user){try{const d=await C.load(p);if(me!=tok)return;if(d?.name){setName(p,d.name);tiles()}if(d?.key&&await unlock(box,d.key,me))return}catch{/* bulut kapalıysa parola sorulur */}if(me!=tok)return}
 $('gh').textContent=pname(p);$('who').hidden=true;$('gu').value=p==1?'panel':'panel-'+p;$('goog').hidden=true;$('gmsg').textContent=user?'Bu profilin parolasını bir kez gir. Sonra bu Google hesabıyla her cihazda parolasız açılır.':'Veriler şifreli. Açmak için bu profilin parolasını gir.';$('gform').hidden=false;$('pw').focus()}
document.querySelectorAll('[data-prof]').forEach(b=>b.onclick=()=>pickP(+b.dataset.prof));$('gback').onclick=()=>{tok++;choose()};$('cik').onclick=()=>{flush();try{sessionStorage.setItem('panel:sec','1')}catch{}location.reload()};
$('adf').onsubmit=e=>{e.preventDefault();const v=$('ad').value.trim();$('admsg').textContent=v&&setName(Store.p,v)?'Kaydedildi':'Kaydedilemedi';later()};
async function unlock(box,p,me){let d;try{d=await Store.open(box,p)}catch{return false}if(me!=tok)return true;
 $('pw').value='';pass=p;iv=box.iv;seen=Date.now();const pr=Store.p;if(d.profile.name&&!myName(pr))setName(pr,d.profile.name);$('ad').value=myName(pr);
 $('m1').innerHTML=Pixel.svg(pr==2?Pixel.lab:Pixel.man,3);$('m2').innerHTML=Pixel.svg(pr==2?Pixel.labstep:Pixel.step,3);
 start(d);syncUI();syncNow();return true}
$('gform').onsubmit=async e=>{e.preventDefault();$('gmsg').textContent='Açılıyor';const me=++tok,p=$('pw').value,box=await Store.box();if(me!=tok)return;
 if(!box)$('gmsg').textContent='Veri okunamadı. İnternetini kontrol et.';else if(!await unlock(box,p,me))$('gmsg').textContent='Parola yanlış. Yeniden dene.';else if(user)try{await C.setKey(Store.p,p)}catch{smsg('Parola hesabına kaydedilemedi, bir dahaki girişte yine sorulur.')}};
/* Hesap açıksa ve tek profil bağlıysa doğrudan o profil açılır. "Profiller" düğmesinden gelince seçim gösterilir. */
(async()=>{let m;try{m=await import('./cloud.js')}catch{return}if(!m.ready)return;C=m;if($('gform').hidden)$('goog').hidden=false;syncUI();
 m.watch(async u=>{const was=user;user=u;syncUI();if(!u||was)return;$('goog').hidden=true;if(got.jobs){try{await C.setKey(Store.p,pass)}catch{/* sonra denenir */}return syncNow()}
  if(!$('gform').hidden)return;let ask=0;try{ask=sessionStorage.getItem('panel:sec');sessionStorage.removeItem('panel:sec')}catch{/* yok */}
  const me=tok;$('gmsg').textContent=u.mail;const l=await Promise.all([1,2].map(p=>C.load(p).catch(()=>null)));l.forEach((d,i)=>d?.name&&setName(i+1,d.name));tiles();
  const k=l.map((d,i)=>d?.key?i+1:0).filter(Boolean);if(me==tok&&!got.jobs&&!ask&&k.length==1)pickP(k[0])})})();
}
