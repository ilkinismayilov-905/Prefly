const $=s=>document.querySelector(s),app=$('#app'),modal=$('#modal')
const icon=n=>n?`<svg aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><use href="#i${n}"/></svg>`:''
const brand=`<div class="brand"><svg viewBox="0 0 100 100" aria-hidden="true"><path fill="var(--logo-ink)" fill-rule="evenodd" d="M26 8H62.5A25.5 28.1 0 0 1 62.5 64.2H51.5V92L44.9 86.5 38.3 92 31.7 86.5 25.2 92 18.6 86.5 12 92V22A14 14 0 0 1 26 8ZM51 24.5H57.4A10.6 10.6 0 0 1 57.4 45.7H51Z"/><g fill="var(--logo-line)"><rect x="18" y="31.2" width="25.5" height="5.8" rx="2.9"/><rect x="18" y="41.8" width="13.4" height="5.8" rx="2.9"/><rect x="18" y="52.8" width="20.9" height="5.8" rx="2.9"/><rect x="18" y="63.9" width="16.1" height="5.8" rx="2.9"/></g><rect x="41.5" y="52.9" width="6" height="6" rx="1" fill="var(--logo-accent)"/></svg>Prefly</div>`
const esc=v=>String(v??'').replace(/[&<>"']/g,s=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[s]))
const btn=(a,t,i='',cl='btn',dis=false)=>`<button type="button" data-do="${a}" class="${cl}" ${dis?'disabled':''}>${icon(i)}${t}</button>`
const ib=(a,t,i,cl='',dis=false)=>`<button type="button" data-do="${a}" class="icon ${cl}" title="${t}" aria-label="${t}" ${dis?'disabled':''}>${icon(i)}</button>`
const names=['Aygün Məmmədova','Kamran Babayev','Rəşad Əliyev','Səbinə Quliyeva','Leyla Rzayeva','Elvin Qasımov','Nigar Hüseynova','Sistem'],roles=['Operator','Yalnız baxış','Təsdiqçi','Operator'],jobs=['Maliyyə əməkdaşı','Daxili auditor','Maliyyə direktoru','Maliyyə əməkdaşı']
const clients=['B Mağazalar Şəbəkəsi','C Restoran Qrupu'],pages=['İcmal','Faktura paketləri','Tapşırıqlar','Müştəri qaydaları','Audit tarixçəsi'],navIcons=['LayoutGrid','Files','ListChecks','Scale','History']
const state=['Açıq problemlər','Düzəliş tələb edir','Yoxlama tələb edir','Təsdiq gözləyir','Göndərilməyə hazır','Emal olunur','İxrac edilib'],short=['Açıq problemlər','Düzəliş','Yoxlama','Təsdiq gözləyir','Göndərilməyə hazır','Emal olunur','İxrac edilib'],symbols=['Inbox','CircleX','CircleHelp','Clock3','Send','CircleDashed','CheckCheck']
const issues=['','PO çatışmır','PO uyğunluğu','Tərəf fərqi','Valyuta / vahid','Qiymət fərqi','Miqdar fərqi','Təhvil sənədi','İmza yoxlaması','Cəm fərqi']
const rules=['','Sifariş nömrəsi (PO)','Sifarişlə uyğunluq','Tərəflərin uyğunluğu','Valyuta və ölçü vahidi','Vahid qiymət','Miqdar','Təhvil sənədi','İmzanın vizual yoxlanması','Cəmlərin uyğunluğu']
const code=n=>'R-00'+n
const db=[
[1042,0,2,[1,2,7],12000,44,0,'','11-03'],[1043,0,1,[2],1920,43,0,328,'11-04'],[1044,0,1,[5],6900,43,0,388,'11-04'],[1045,1,1,[6],2484,42,3,390,'11-05'],[1046,0,1,[3,7],1800,42,0,386,'11-05'],[1047,1,2,[1],2730,41,3,'','11-06'],[1048,0,2,[1,2],1872,41,0,'','11-06'],[1049,1,2,[4],1800,40,3,393,'11-07'],[1051,1,2,[1,2,3,9],null,3,0,'','11-07'],[1051,0,2,[1,2,7,9],null,3,3,'','11-07'],[null,1,2,[],null,null,0,'','',2],[null,0,2,[],null,null,0,'',''],[null,1,2,[],null,null,0,'',''],[1038,0,3,[],4860,null,0,377,'10-30'],[1036,0,4,[],6200,null,0,336,'10-27',3],[1050,1,5,[],null,null,3,'','11-08'],[1035,1,6,[],3100,null,3,375,'10-25'],[1033,0,6,[],4500,null,0,371,'10-21'],[1031,1,6,[],3240,null,3,368,'10-18']
].map(([no,c,s,rs,sum,age,u,po,d,v=1],k)=>({no,c,s,rs,sum,age,u,po:po?'PO-'+po:'',date:d?'2026-'+d:'',v,k,id:no?'INV-'+no:'Nömrə oxunmayıb',unit:no===1049?'USD':'AZN'}))
const tasks=[[121,5,1,3,2,8,'Skan edilmiş fakturada PO sahəsini yoxlayın.'],[119,1,2,4,1,9,'Sifariş nömrəsini PO-382 kimi düzəldib yeni faktura yükləyin.'],[123,6,2,0,1,9,'Uyğun sifarişi seçin.'],[118,2,5,4,2,10,'Qiyməti sifarişlə tutuşdurun.'],[120,3,6,5,1,10,'Təhvil miqdarını dəqiqləşdirin.'],[122,7,4,3,2,11,'Valyutanı sifarişlə müqayisə edin.'],[117,14,8,0,4,3,'İmzanı yoxlayın.'],[116,13,7,5,4,2,'Təhvil sənədini əlavə edin.'],[115,16,5,4,4,1,'Qiyməti dəqiqləşdirin.']]
let previewState=false
let user=0,page=0,q=0,selected=null,tab=0,field=0,source=0,sortKey='',dir=1,pg=0,filters={},client=0,taskFilter=0,taskOwner='',actor='',chosen=0
const isView=()=>user===1,manager=()=>user===2,active=()=>tasks.filter(t=>t[4]<4).length
const avatar=i=>`<span class="avatar a${i%4}">${names[i].split(' ').map(t=>t[0]).join('')}</span>`,person=i=>`<span class="person row">${avatar(i)}<span>${names[i].split(' ')[0]} ${names[i].split(' ')[1]?.slice(0,1)||''}.</span></span>`
const money=x=>x.sum==null?'<span class="thin">Oxunmayıb</span>':`<span class="amount now">${x.sum.toLocaleString('de-DE',{minimumFractionDigits:2,maximumFractionDigits:2})}<span class="unit">${x.unit}</span></span>`
const date=d=>d?d.split('-').reverse().join('.'):'—',age=x=>x.age?x.age+' gün':'—'
const badge=s=>`<span class="badge s${s}">${icon(symbols[s])}${state[s]}</span>`
const title=(name,desc,tools='')=>`<div class="title"><div><h1>${name}</h1>${desc?`<p>${desc}</p>`:''}</div><div class="tools">${tools}</div></div>`
const select=(id,lab,values,cur='',cls='')=>`<select aria-label="${lab}" id="${id}" class="${cls}"><option value="">${lab}</option>${values.map(([i,t])=>`<option value="${i}" ${String(cur)===String(i)?'selected':''}>${t}</option>`).join('')}</select>`
const opts=(l,start=0)=>l.map((v,i)=>[i,v]).slice(start),persons=opts(names).filter(([i])=>i!==1&&i!==7)
const customerSelect=(modalFilter=false)=>select(modalFilter?'fc':'c','Bütün müştərilər',opts(clients),filters.c,'short')
const ruleSelect=(modalFilter=false)=>select(modalFilter?'fr':'r','Problem növü',issues.map((a,i)=>[i,code(i)+' · '+a]).slice(1),filters.r,'short')
const empty=(t,act='clear')=>`<div class="empty">${icon('Inbox')}<h3>${t}</h3>${act?btn(act,'Filtrləri təmizlə','','link'):''}</div>`
function render(top=false){
 if(page===-1){app.innerHTML=loginView();return}
 const links=pages.map((p,i)=>`<button title="${p}" aria-label="${p}" data-do="nav:${i}" ${(selected?1:page)===i?'class="active" aria-current="page"':''}>${icon(navIcons[i])}<span>${p}</span>${i===2?`<span class="count">${active()}</span>`:''}</button>`)
 if(selected)links[0]=links[0].replace('class="active" aria-current="page"','')
 app.innerHTML=`<a class="skip" href="#work">Məzmuna keç</a><div class="scrim" data-do="menu"></div><aside class="sidebar"><div class="head spread">${brand}${ib('collapse','Menyunu yığ və ya aç','PanelLeft')}</div>
 <nav aria-label="Əsas menyu"><div class="label">İş sahəsi</div>${links.slice(0,3).join('')}<div class="label">İdarəetmə</div>${links.slice(3).join('')}</nav><div class="grow"></div>
 ${btn('road','<span>İnteqrasiyalar</span>','Plug','sidebtn')}
 ${btn('theme','<span>'+(document.documentElement.classList.contains('dark')?'Açıq rejim':'Tünd rejim')+'</span>',document.documentElement.classList.contains('dark')?'Sun':'Moon','sidebtn')}
 <button class="profile" data-do="profile" title="Hesab və rol seçimi">${avatar(user)}<span class="grow">${names[user]}<small>${roles[user]}</small></span>${icon('ChevronsUpDown')}</button></aside>
 <div class="shell"><header class="top">${ib('menu','Menyu','Menu','mobile')}<div class="org row">${icon('Building2')}A Distribusiya MMC <span class="demo">Demo</span></div><div class="grow"></div>
 <button class="search" aria-label="Paket axtar" data-do="search">${icon('Search')}<span>Faktura, müştəri və ya PO axtar</span><kbd>⌘ K</kbd></button>${ib('notify','Bildirişlər','Bell','bell')}</header>
 <main id="work" tabindex="-1">${previewState?statesView():selected?detail():[ledger,ledger,taskView,ruleView,auditView][page]()}</main></div>`
 if(top)window.scrollTo(0,0)
 document.title='Prefly · '+(selected?selected.id:pages[page])
}
function queue(x,n){return n===0?[1,2].includes(x.s):x.s===n}
const problem=x=>x.rs.length?`${issues[x.rs[0]]}<small>${code(x.rs[0])}${x.rs.length>1?' · +'+(x.rs.length-1)+' əlavə':''}</small>`:`<span class="muted">${x.s===5||!x.no?'Gözlənilir':'Yoxdur'}</span>`
const idCell=x=>`${btn('open:'+x.k,x.id,'','id')}<small>v${x.v}${x.po?' · '+x.po:''}</small>`
function ledger(){
 const visible=db.filter(x=>(page||queue(x,q))&&Object.entries(filters).every(([k,v])=>!v||(k==='r'?x.rs.includes(+v):k==='from'?x.date&&x.date>=v:k==='to'?x.date&&x.date<=v:x[k]===+v)))
 if(page&&!sortKey)visible.sort((a,b)=>b.updated.localeCompare(a.updated))
 if(sortKey)visible.sort((a,b)=>a[sortKey]==null?1:b[sortKey]==null?-1:dir*String(a[sortKey]).localeCompare(String(b[sortKey]),'az',{numeric:true}))
 const queues=`<nav aria-label="Növbələr" class="metrics">${state.slice(0,6).map((s,i)=>`<button class="metric ${q===i?'active':''}" data-do="queue:${i}" aria-label="${s}" aria-pressed="${q===i}"><span class="row">${icon(symbols[i])}${short[i]}</span><strong>${db.filter(x=>queue(x,i)).length}</strong></button>`).join('')}</nav>`
 const n=visible.length,size=8,start=pg*size,rows=visible.slice(start,start+size),filterCount=Object.values(filters).filter(Boolean).length
 const head=(k,t,cl='')=>`<th class="${cl}" ${sortKey===k?`aria-sort="${dir>0?'ascending':'descending'}"`:''}><button data-do="sort:${k}">${t}${icon(sortKey===k?(dir===1?'ArrowUp':'ArrowDown'):'ArrowUpDown')}</button></th>`
 return title(pages[page],page?'Bütün statuslar üzrə '+db.length+' paket':'17 dekabr 2026, cümə axşamı',isView()?`<span class="badge s6">${icon('Eye')}Yalnız baxış</span>`:btn('new','Yeni paket','Plus','btn primary'))+(page?'':queues)+
 `<section class="panel"><div class="bar"><h2>${page?'Paketlər':state[q]} <span class="sub">(${n})</span></h2><div class="tools">${customerSelect()}${page?select('s','Bütün statuslar',opts(state,1),filters.s,'short'):q<=2?ruleSelect():''}${btn('filters','Filtrlər'+(filterCount?' · '+filterCount:''),'SlidersHorizontal')}${filterCount?ib('clear','Təmizlə','X'):''}</div></div>`+
 (n?`<div class="scroller"><table class="ledger"><thead><tr>${head('no','Faktura')}${head('c','Müştəri')}${head('s','Status')}<th>Problem</th>${head('sum','Məbləğ','num')}${page?head('date','Tarix'):head('age','Gözləyir','num')}${head('u','Məsul','owner who')}${page?'<th class="owner">Yenilənib</th>':''}</tr></thead>
 <tbody>${rows.map(x=>`<tr data-do="open:${x.k}"><td>${idCell(x)}</td><td>${clients[x.c]}</td><td>${badge(x.s)}</td><td>${problem(x)}</td><td class="num">${money(x)}</td><td class="num">${page?date(x.date):age(x)}</td><td class="owner who" title="${names[x.u]}">${person(x.u)}</td>${page?`<td class="owner">${date(x.updated||x.date)}</td>`:''}</tr>`).join('')}</tbody></table></div>
 <div class="cards">${rows.map(x=>`<button class="card" data-do="open:${x.k}"><span class="spread"><b>${x.id} · v${x.v}</b>${money(x)}</span><span class="spread">${clients[x.c]}<span class="thin">${page?date(x.date):age(x)}</span></span><span class="spread wrap">${badge(x.s)}<span class="thin">${x.rs.length?issues[x.rs[0]]:''}</span></span></button>`).join('')}</div>
 <div class="spread foot"><span>${start+1}–${Math.min(n,start+size)} / ${n} paket</span><div class="row">${ib('prev','Əvvəlki səhifə','ChevronLeft','',!pg)}${pg+1} / ${Math.ceil(n/size)}${ib('next','Növbəti səhifə','ChevronRight','',start+size>=n)}</div></div>`:empty('Bu seçimdə paket yoxdur',filterCount?'clear':''))+'</section>'
}

const tabs=(words,now,a)=>`<div class="tabs">${words.map((w,i)=>`<button class="tab ${i===now?'active':''}" aria-pressed="${i===now}" data-do="${a}:${i}">${w}</button>`).join('')}</div>`
const facts=arr=>`<div class="facts">${arr.map(([a,b])=>`<div class="fact"><small>${a}</small>${b}</div>`).join('')}</div>`
const note=(t,p='',style='',i='Info')=>`<div class="notice ${style}">${icon(i)}<div><b>${t}</b>${p?`<p>${p}</p>`:''}</div></div>`
const docNames=['Faktura','Sifariş','Təhvil']
function evidence(x){
 const po=x.no===1043?'PO-382':x.po||(x.no===1042?'PO-381':'—'),missing=x.rs.includes(7)
 const rows=[['Sifariş №',x.po||'Oxunmayıb',po,po],['Alıcı',clients[x.c],clients[x.rs.includes(3)?1-x.c:x.c],clients[x.c]],['Valyuta',x.unit,x.rs.includes(4)?'AZN':x.unit,'—']]
 if(x.no===1043)rows.push(['Miqdar, banka','600','600','600'],['Vahid qiymət','3,20','3,20','—'])
 if(x.no===1038)rows.push(['Şəkər tozu, ədəd','1.200','1.200','1.200'],['Vahid qiymət','2,05','2,05','—'],['Qara çay, qutu','300','300','300'],['Vahid qiymət','8,00','8,00','—'])
 if(x.no===1044)rows.push(['Vahid qiymət','6,90','6,80','—'])
 if(x.no===1045)rows.push(['Miqdar, ədəd','230','230','220'])
 rows.push(['Yekun',money(x),x.rs.includes(9)?'—':money(x),'—'])
 if(missing)rows.forEach(r=>r[3]='—')
 return rows
}
function paper(x){
 const rows=evidence(x),val=rows[field][source+1]
 return `<div class="doc"><div class="sheet"><div class="sub">A Distribusiya MMC · v${x.v}</div><h3>${docNames[source]} ${source===0&&x.no?x.id:''}</h3><div class="sub">${date(x.date)} · Səhifə 1</div><div class="gap"></div>${rows.map((r,i)=>`<div class="spread ${i===field?'hi':''}"><span>${r[0]}</span><b>${r[source+1]}</b></div>`).join('')}</div><small>Nümunə çıxarış · ${rows[field][0]} · ${val}</small></div>`
}
function events(x){
 const log=[['14.12.2026, 20:13',7,'Sənəddən sahələr çıxarıldı','document.extracted',12],['14.12.2026, 20:13',0,'Təhvil sənədi yükləndi','document.uploaded',12],['14.12.2026, 19:51',2,'Paketin hazırlığı təsdiqləndi','package.approved',14],['06.11.2026, 11:40',3,'T-121 yaradıldı','task.created',5],['04.11.2026, 11:10',0,'T-119 yaradıldı','task.created',1],['04.11.2026, 10:24',0,'PO-382 sifarişi təsdiqləndi','order.confirmed',1],['04.11.2026, 10:23',7,'Qayda dəsti v2 ilə yoxlanıldı','package.checked',1],['04.11.2026, 10:20',0,'Faktura yükləndi','document.uploaded',1]]
 return x?log.filter(a=>a[4]===x.k):log.filter(a=>actor===''||a[1]===+actor)
}
function historyList(x){
 const list=events(x)
 return list.length?`<div class="timeline">${list.map(([d,u,t,event,k])=>`<div class="event">${icon(u===7?'Monitor':'UserRound')}<div class="grow"><b>${t}</b><small>${names[u]} · ${d} · v${db[k].v}</small><small>${event}</small></div>${x?'':btn('open:'+k,db[k].no?db[k].id:'Paket','ArrowUpRight','link')}</div>`).join('')}</div>`:empty('Nümunədə hadisə yoxdur','')
}
function detail(){
 const x=selected,blocked=x.rs.length,ready=x.s===3,write=!isView(),rows=evidence(x),need=x.s===5||!x.no
 const msg=blocked?note(`${blocked} problem təsdiqə mane olur`,'Məcburi yoxlamalar keçdikdən sonra paket təsdiqə açılacaq.','alert','CircleAlert'):ready?note('Məcburi yoxlamalar keçib','Təsdiq yalnız sənəd paketinin hazırlığına aiddir.','', 'CircleCheck'):need?note('Yoxlama tamamlanmayıb','Çatışmayan məlumatları sənəd üzərindən yoxlayın.','neutral'):note(state[x.s],'Bu status ödənişə zəmanət vermir.','','CheckCheck')
 const actions=btn('report','Daxili hesabat','FileText')+(write&&x.s!==6?ib('more','Paket əməliyyatları','Ellipsis'):'')+(manager()&&(ready||blocked)?btn('approve','Təsdiqlə','Check','btn primary',!!blocked):manager()&&x.s===4?btn('export','İxrac et','Download','btn primary'):write&&blocked?btn('upload','Sənəd yüklə','Upload','btn primary'):'')
 let head=btn('back',pages[page],'ArrowLeft','link back')+title(x.id,`${clients[x.c]} · Paket v${x.v}`,actions)+`<div class="panel">${facts([['Status',badge(x.s)],['Məbləğ',money(x)],['Faktura tarixi',date(x.date)],['Qayda dəsti','v'+(x.c?1:2)],['Məsul şəxs',names[x.u]]])}${msg}</div>${isView()?'<div class="gap"></div>'+note('Yalnız baxış','Sənədləri və daxili hesabatı nəzərdən keçirə bilərsiniz.','neutral','Eye'):''}<div class="gap"></div>${tabs(['Yoxlama','Sənədlər və versiyalar','Fəaliyyət tarixçəsi'],tab,'tab')}`
 if(tab===2)return head+`<div class="panel">${historyList(x)}</div>`
 if(tab===1)return head+`<div class="panel"><div class="bar"><h2>Sənədlər</h2>${write&&x.s!==6?btn('upload','Sənəd yüklə','Upload'):''}</div>${docNames.map((n,i)=>`<div class="item spread wrap"><div class="row">${icon('FileText')}<div><b>${n}</b><small>${i===2&&x.rs.includes(7)?'Çatışmır':`v${i===0?x.v:1} · ${date(x.date)} · ${names[x.u]}`}</small></div></div><div class="tools">${i===2&&x.rs.includes(7)?'':btn('doc:'+i,'Bax','Eye')}${write&&i!==1&&x.s!==6?btn('upload:'+i,'Yeni versiya','Upload'):''}</div></div>`).join('')}</div>`
 const desc=['','Fakturada sifariş nömrəsi yoxdur və ya oxunmur.',x.no===1043?'Fakturada PO-328 göstərilib. Sifariş və təhvil sənədində PO-382 qeyd olunub.':'Sifariş əlaqəsini sənədlər əsasında yoxlayın.','Alıcının məlumatları fərqlənir.','Valyuta və ölçü vahidini yoxlayın.','Fakturadakı qiymət sifarişdən fərqlənir.','Təhvil verilən miqdar faktura ilə uyğun gəlmir.','Təhvil sənədi paketdə yoxdur.','İmzanın mövcudluğunu sənəd üzərində yoxlayın.','Sətirlərin cəmini yoxlayın.']
 let findings=x.rs.map(r=>{const t=tasks.find(a=>a[1]===x.k&&a[2]===r&&a[4]<4)
 return `<div class="issue"><h3>${code(r)} · ${issues[r]}</h3><p>${desc[r]}</p><div class="tools">${write?btn('upload:'+(r===7?2:0),r===7?'Təhvil sənədi yüklə':'Yeni faktura versiyası','Upload'):''}${t?btn('task:'+t[0],'T-'+t[0]+' · '+names[t[3]],'ArrowUpRight','link'):write?btn('assign:'+r,'Tapşırıq yarat','Plus','link'):''}${r===2&&x.no===1042&&write?btn('match','PO-381 ilə tutuşdur','FileSearch','link'):''}</div></div>`}).join('')
 const compare=`<section class="panel"><div class="bar"><h2>Müqayisə</h2>${write&&x.s!==6?btn('correct','Çıxarışı düzəlt','Pencil','link'):''}</div><div class="scroller"><table class="compare"><thead><tr><th>Sahə</th>${docNames.map(n=>`<th>${n}</th>`).join('')}</tr></thead><tbody>${rows.map(([label,...vs],i)=>`<tr><td>${label}</td>${vs.map((v,j)=>`<td class="${i===field&&j===source?'sel':''} ${v!=='—'&&v!==vs[1]&&vs[1]!=='—'?'mismatch':''}">${v==='—'?v:btn('cell:'+i+':'+j,v,'','')}</td>`).join('')}</tr>`).join('')}</tbody></table></div></section>`
 return head+`<div class="split"><div class="stack"><section class="panel"><div class="bar"><h2>${blocked?'Uyğunsuzluqlar':'Yoxlama nəticələri'}</h2><span class="sub">${blocked} bloklayan</span></div>${findings}<details class="line" ${ready?'open':''}><summary>9 yoxlamanın nəticələri</summary>${rules.slice(1).map((s,i)=>`<div class="item spread"><span>${code(i+1)} · ${s}</span>${x.rs.includes(i+1)?'<span class="danger">Yoxlayın</span>':need||blocked&&x.no!==1043?'<span class="thin">—</span>':`<span class="result">${icon('Check')} ${i===7&&x.c?'Tətbiq olunmur':'Keçdi'}</span>`}</div>`).join('')}</details></section>${compare}</div>
 <section class="panel pin" id="proof"><div class="bar"><h2>Mənbə sübutu</h2>${ib('zoom','Böyüt','ExternalLink')}</div>${paper(x)}</section></div>`
}

const taskStates=['Aktiv','Açıq','İcrada','Yenidən yoxlamada','Həll edilib','Hamısı','Ləğv edilib']
function taskView(){
 const list=tasks.filter(t=>taskOwner===''||t[3]===+taskOwner),pick=i=>list.filter(t=>i===0?t[4]<4:i===5||t[4]===i)
 const optsT=taskStates.slice(0,6).map((v,i)=>`${v} <em>${pick(i).length}</em>`)
 return title('Tapşırıqlar','Əlaqəli yoxlama keçəndə tapşırıq avtomatik bağlanır.',select('owner','Bütün məsul şəxslər',persons,taskOwner))+tabs(optsT,taskFilter,'tt')+`<section class="panel">${pick(taskFilter).map(([id,k,r,u,s,d,desc])=>`<div class="item spread wrap"><div style="flex:1 1 300px"><div class="row wrap"><b>T-${id}</b>${btn('open:'+k,db[k].id,'ArrowUpRight','link')}<span class="sub">${code(r)} · ${issues[r]}</span></div><p style="margin-top:6px">${desc}</p><small>${names[u]} · ${String(d).padStart(2,'0')}.11.2026 ${s<4?'<span class="danger">· Gecikir</span>':''}</small></div><div class="tools"><span class="badge s${[0,5,3,2,4,6,6][s]}">${taskStates[s]}</span>${!isView()&&s<4?(s<3?btn('advance:'+id,s===1?'İcraya götür':'Yoxlamaya göndər'):'')+ib('cancelTask:'+id,'Tapşırığı ləğv et','X'):''}</div></div>`).join('')||empty('Bu bölmədə tapşırıq yoxdur','')}</section>`
}
const sets=[{v:2,po:true,dispatch:true,sign:true,tol:'0,01'},{v:1,po:true,dispatch:true,sign:false,tol:'0,01'}]
function ruleView(){
 const a=sets[client]
 return title('Müştəri qaydaları','Qüvvədə olan qayda dəstləri və versiyalar')+`<div class="split leftlist"><div class="panel closeup">${clients.map((n,i)=>btn('client:'+i,`<span>${n}<small>v${sets[i].v} · ±${sets[i].tol}</small></span>`,'','choice '+(i===client?'active':''))).join('')}</div>
 <div class="panel"><div class="bar"><div><h2>${clients[client]}</h2><small>Qayda dəsti v${a.v} · ${names[2]}</small></div>${btn('clientPk','Paketlər','ArrowUpRight','link')}</div>
 <div class="pad line stack"><h3>Tələb olunan sənədlər</h3>${[['req','Faktura','R-003, R-005, R-006, R-009'],['po','Sifariş nömrəsi (PO)','R-001'],['dispatch','Təhvil sənədi','R-007'],['sign','Təhvil aktında imza','R-008 · Vizual yoxlama']].map(([key,t,r])=>`<div class="spread"><div>${t}<small>${r}</small></div>${manager()&&key!=='req'?`<input type="checkbox" aria-label="${t}" id="${key}" ${a[key]?'checked':''}>`:`<span class="sub">${a[key]||key==='req'?'Məcburi':'İstəyə bağlı'}</span>`}</div>`).join('')}</div><div class="pad line stack"><label>Cəm fərqi üçün tolerans (AZN / USD)${manager()?`<input id="tol" value="${a.tol}" inputmode="decimal">`:`<b>±${a.tol}</b>`}</label>
 ${manager()?`<label>Dəyişikliyin əsaslandırılması<textarea rows="2" id="reason"></textarea></label>${note('Yeni versiyanın təsiri','İxrac edilməmiş paketlər yenidən yoxlanacaq və əvvəlki təsdiqlər qüvvədən düşəcək.','alert')}${btn('ruleSave','Dəyişiklikləri yoxla','ArrowRight','btn primary')}`:note('Yalnız təsdiqçi qaydaları dəyişə bilər.','','neutral','LockKeyhole')}</div>
 <details class="line"><summary>Versiya tarixçəsi</summary>${Array.from({length:a.v},(_,j)=>`<div class="item">v${a.v-j} · ${j?'Əvvəlki':'Qüvvədədir'}</div>`).join('')}</details></div></div>`
}
function auditView(){return title('Audit tarixçəsi','Daxili qeydlər xarici ixrac paketinə daxil edilmir.',btn('csv','CSV yüklə','Download'))+`<div class="panel"><div class="bar"><h2>Hadisələr</h2>${select('actor','Bütün istifadəçilər',opts(names),actor)}</div><div class="line">${historyList()}</div></div>`}
const users=()=>roles.map((r,i)=>btn('choose:'+i,avatar(i)+`<span class="grow">${names[i]}<small>${jobs[i]} · ${r}</small></span>${i===chosen?icon('CircleCheck'):''}`,'','choice '+(i===chosen?'active':''))).join('')
function loginView(){return `<div class="auth"><div class="intro">${brand}<h1>Faktura paketlərinin hazırlığı və təsdiqi</h1><p>Sintetik məlumatlarla demo. Real bank, e-poçt və ERP əməliyyatı aparılmır.</p></div><section class="stack"><div><h2>Demo hesabını seçin</h2><p class="muted">Giriş üçün parol tələb olunmur.</p></div>${users()}${btn('enter','Daxil ol','ArrowRight','btn primary')}</section></div>`}
