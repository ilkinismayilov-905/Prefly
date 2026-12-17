let timer
function toast(t){clearTimeout(timer);$('#toast').textContent=t;timer=setTimeout(()=>$('#toast').textContent='',3500)}
function dlg(t,html,action,label,cl='btn primary'){
 modal.classList.remove('large')
 modal.innerHTML=`<div class="bar"><h2 id="dlgTitle">${t}</h2>${ib('close','Bağla','X')}</div><div class="pad stack">${html}<p id="error" class="danger" role="alert" hidden></p>${action?`<div class="tools">${btn('close','Ləğv et')}${btn(action,label,'',cl)}</div>`:''}</div>`
 if(!modal.open)modal.showModal()
 modal.scrollTop=0
}
function error(t){$('#error').hidden=false;$('#error').textContent=t}
function profile(){dlg('Hesab seçimi',users()+btn('logout','Çıxış','LogOut','plain'),'enter','Daxil ol')}
function fileInput(t,id){return `<label>${t}<input type="file" id="${id}"></label>`}
function search(){
 const text=$('#query').value.trim().toLocaleLowerCase('az')
 const results=db.filter(x=>[x.id,x.po,clients[x.c]].join(' ').toLocaleLowerCase('az').includes(text))
 $('#hits').innerHTML=results.slice(0,9).map(x=>btn('open:'+x.k,`<span class="grow">${x.id} · v${x.v}<small>${clients[x.c]} ${x.po}</small></span>${money(x)}`,'','choice')).join('')||empty('Paket tapılmadı','')
}
function confirmDemo(title,body,label='Davam et'){dlg(title,body+note('Prototip','Əməliyyat yalnız nümunə kimi göstərilir. Serverə məlumat ötürülmür.','neutral'),'sim',label)}
function reset(){previewState=false;pg=0;sortKey='';filters={};selected=null;taskOwner='';taskFilter=0;actor='';client=0;tab=0}
function roleStart(){reset();user=chosen;page=0;q=manager()?3:0;document.body.classList.remove('open');render(true)}
function exportCSV(){
 const rows=[['Vaxt','İstifadəçi','Hadisə','Kod','Paket','Versiya'],...events().map(([d,u,t,e,k])=>[d,names[u],t,e,db[k].id,db[k].v])]
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.map(s=>'"'+String(s).replaceAll('"','""')+'"').join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}))
 a.download='Prefly-demo-audit.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}

function closeDlg(){if(modal.open)modal.close()}
function act(raw){
 const [a,p,j]=raw.split(':'),i=Number(p),x=selected,t=tasks.find(t=>t[0]===i)
 if(!['menu','collapse'].includes(a))document.body.classList.remove('open')
 if(isView()&&['new','upload','more','match','correct','assign','advance','cancelTask','approve','export','ruleSave'].includes(a))return
 switch(a){
 case 'close':return closeDlg()
 case 'menu':return document.body.classList.toggle('open')
 case 'collapse':return document.body.classList.toggle(innerWidth<=1000?'open':'fold')
 case 'theme':document.documentElement.classList.toggle('dark');break
 case 'nav':previewState=false;closeDlg();reset();page=i;q=manager()?3:0;return render(true)
 case 'profile':chosen=user;return profile()
 case 'logout':closeDlg();reset();chosen=user;page=-1;return render(true)
 case 'choose':chosen=i;return page===-1?render():profile()
 case 'enter':closeDlg();return roleStart()
 case 'queue':q=i;pg=0;sortKey='';if(i>2)delete filters.r;break
 case 'sort':dir=sortKey===p?-dir:1;sortKey=p;pg=0;break
 case 'prev':pg--;break
 case 'next':pg++;break
 case 'clear':case 'resetfilters':closeDlg();filters={};pg=0;break
 case 'filters':return dlg('Paket filtrləri','<label>Müştəri'+customerSelect(true)+'</label>'+(page?'<label>Status'+select('fs','Bütün statuslar',opts(state,1),filters.s)+'</label>':'')+'<label>Problem'+ruleSelect(true)+'</label><label>Məsul şəxs'+select('u','Bütün məsul şəxslər',persons,filters.u)+'</label><label>Tarixdən<input id="from" type="date" value="'+(filters.from||'')+'"></label><label>Tarixədək<input id="to" type="date" value="'+(filters.to||'')+'"></label>'+btn('resetfilters','Hamısını təmizlə','','link'),'apply','Tətbiq et')
 case 'apply':{
 const f={};modal.querySelectorAll('select,input').forEach(el=>f[({fc:'c',fs:'s',fr:'r'})[el.id]||el.id]=el.value)
 if(f.from&&f.to&&f.from>f.to)return error('Başlanğıc tarixi son tarixdən gec ola bilməz.')
 closeDlg();filters=f;pg=0;break}
 case 'open':previewState=false;closeDlg();selected=db[i];tab=source=field=0;return render(true)
 case 'back':selected=null;return render(true)
 case 'tab':tab=i;break
 case 'cell':field=i;source=+j;render();if(innerWidth<=1200)$('#proof').scrollIntoView({block:'nearest'});return
 case 'doc':source=i;field=0;return dlg(docNames[i],paper(x))
 case 'zoom':dlg('Mənbə sübutu',paper(x));modal.classList.add('large');return
 case 'search':dlg('Paket axtar','<input type="search" aria-label="Paket axtar" placeholder="Faktura, müştəri və ya PO" id="query"><div id="hits"></div>');$('#query').focus();return search()
 case 'notify':return dlg('Bildirişlər',btn('open:13','INV-1038 · Təsdiq gözləyir','Clock3','choice')+btn('open:1','INV-1043 · PO uyğunluğu','CircleAlert','choice'))
 case 'road':return dlg('Planlaşdırılan funksiyalar',note('ERP inteqrasiyası','Hazırda aktiv deyil.','neutral','Plug')+note('Müqavilə çıxarışı','Hazırda aktiv deyil.','neutral','FileScan'))
 case 'tt':taskFilter=i;break
 case 'task':return dlg('T-'+i+' · '+taskStates[t[4]],'<p>'+t[6]+'</p><p>'+names[t[3]]+' · '+code(t[2])+'</p>'+btn('nav:2','Tapşırıqlara keç','ArrowUpRight','link'))
 case 'advance':t[4]++;toast('Demo · '+taskStates[t[4]]);break
 case 'cancelTask':return dlg('T-'+i+' ləğv edilsin?',t[6],'cancelOK:'+i,'Tapşırığı ləğv et','btn danger')
 case 'cancelOK':if(isView())return;closeDlg();t[4]=6;break
 case 'client':client=i;break
 case 'clientPk':{const c=client;page=1;reset();filters.c=String(c);break}
 case 'csv':return exportCSV()
 case 'sim':closeDlg();toast('Nümunə tamamlandı. Serverdə dəyişiklik edilmədi.');return
 default:return forms(a,p,i,x)
 }
 render()
}

function forms(a,p,i,x){
 switch(a){
 case 'new':return dlg('Yeni faktura paketi','<label>Müştəri'+select('pick','Seçin',opts(clients))+'</label>'+fileInput('Faktura · məcburi','bill')+fileInput('Sifariş · istəyə bağlı','order')+fileInput('Təhvil sənədi · istəyə bağlı','ship')+'<label>Məsul şəxs'+select('person','Seçin',persons,user)+'</label><small>Bu prototip faylları serverə göndərmir.</small>','create','Paketi yarat və emal et')
 case 'create':if(!$('#pick').value||!$('#bill').files.length||!$('#person').value)return error('Müştəri, faktura və məsul şəxs seçin.');return act('sim')
 case 'more':return dlg('Paket əməliyyatları',btn('upload','Sənəd yüklə','Upload','choice')+btn('recheck','Yenidən yoxla','RefreshCw','choice')+(manager()?'':btn('delete','Paketi sil','X','choice danger')))
 case 'delete':return confirmDemo('Paketi silmək istəyirsiniz?',x.id+' · v'+x.v,'Sil')
 case 'recheck':return confirmDemo('Yenidən yoxla',x.id+' · v'+x.v,'Yoxla')
 case 'upload':return dlg('Sənəd yüklə','<label>Sənəd növü'+select('docType','Seçin',opts(docNames),p??0)+'</label>'+fileInput('Yeni versiya','file')+note('Yeni versiya yenidən yoxlanacaq.','Prototipdə fayl ötürülmür.','neutral'),'fileOK','Yüklə')
 case 'fileOK':if(!$('#file').files.length||!$('#docType').value)return error('Sənəd növü və fayl seçin.');return act('sim')
 case 'correct':return dlg('Çıxarışı düzəlt',note('Faktura · '+evidence(x)[field][0],'Orijinal sənəd dəyişmir. Səbəb auditə yazılır.','neutral')+'<label>Düzgün dəyər<input id="val"></label><label>Səbəb<textarea id="reason"></textarea></label>','fix','Düzəlişi saxla')
 case 'fix':if(!$('#val').value.trim()||!$('#reason').value.trim())return error('Dəyəri və səbəbi qeyd edin.');return act('sim')
 case 'assign':return dlg('Tapşırıq yarat','<b>'+x.id+' · '+code(i)+' · '+issues[i]+'</b><label>Məsul şəxs'+select('person','Seçin',persons,4)+'</label><label>Tələb olunan addım<textarea id="step">'+issues[i]+' üzrə sənədi yoxlayın.</textarea></label><label>Son tarix<input id="due" type="date" value="2026-12-19"></label><label>Daxili şərh · istəyə bağlı<textarea></textarea></label>','assignOK','Tapşırığı yarat')
 case 'assignOK':if(!$('#person').value||!$('#step').value.trim()||!$('#due').value)return error('Məsul şəxsi, addımı və tarixi qeyd edin.');return act('sim')
 case 'match':return confirmDemo('Sifarişi uyğunlaşdır',note('PO-381 · '+clients[x.c],'Sifariş əlaqəsi ayrıca təsdiqlənir. Paket hələ bloklanıb.'),'Əlaqəni təsdiqlə')
 case 'report':return dlg('Daxili yoxlama hesabatı','<h3>'+x.id+' · v'+x.v+'</h3><div>'+clients[x.c]+' · '+money(x)+'</div><div>'+badge(x.s)+'</div>'+note(x.rs.length+' bloklayan problem',x.rs.map(r=>code(r)+' '+issues[r]).join(' · '),'neutral')+historyList(x))
 case 'approve':if(manager()&&x.s===3&&!x.rs.length)return confirmDemo('Paketin hazırlığını təsdiqlə','<h3>'+x.id+' · v'+x.v+'</h3><div>'+clients[x.c]+' · '+money(x)+'</div>'+note('9 yoxlama · 0 bloklayan','Təsdiq yalnız sənəd paketinin hazırlığına aiddir. Ödəniş həyata keçirilmir.'),'Təsdiqlə');return
 case 'export':if(manager()&&x.s===4)return confirmDemo('Xarici paket',note(x.id+' · v'+x.v,'Faktura, sifariş və təhvil sənədi. Daxili qeydlər daxil edilmir.'),'İxrac et');return
 case 'ruleSave':{
 if(!manager())return
 const old=sets[client],changes=['po','dispatch','sign','tol'].map((k,i)=>{
 let next=i===3?$('#tol').value.trim():$('#'+k).checked
 return old[k]===next?'':'<div>'+['Sifariş №','Təhvil','İmza','Tolerans'][i]+' · '+(i===3?esc(old[k])+' → '+esc(next):next?'Tələb olunur':'İstəyə bağlı')+'</div>'}).join('')
 if(!changes||!$('#reason').value.trim()||!/^\d+([.,]\d{1,2})?$/.test($('#tol').value.trim()))return toast('Dəyişikliyi, toleransı və səbəbi yoxlayın.')
 return confirmDemo('Yeni qayda dəsti · v'+(old.v+1),changes+note('Əvvəlki təsdiqlər qüvvədən düşəcək.','İxrac edilməmiş paketlər yenidən yoxlanacaq.','alert'),'Yeni versiya kimi təsdiqlə')}
 }
}
document.addEventListener('click',e=>{const b=e.target.closest('[data-do]');if(b&&!b.disabled)act(b.dataset.do)})
document.addEventListener('input',e=>{if(e.target.id==='query')search()})
document.addEventListener('change',e=>{if(modal.open)return;const {id,value}=e.target;if(['r','s','c'].includes(id)){filters[id]=value;pg=0}else if(id==='owner')taskOwner=value;else if(id==='actor')actor=value;else return;render()})
document.addEventListener('keydown',e=>{if(e.key==='Escape')document.body.classList.remove('open');if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!modal.open&&page!==-1){e.preventDefault();act('search')}})
db.forEach(x=>x.updated=x.k>=8&&x.k<=12?'2026-12-14':({1036:'2026-12-14',1038:'2026-10-31',1035:'2026-11-06',1033:'2026-10-24',1031:'2026-10-21'}[x.no]||x.date))
function statesView(){
 return title('İnterfeys vəziyyətləri','Nümunə ekranları',btn('nav:0','İcmala qayıt','ArrowLeft'))+
 '<div class="stack"><div class="panel"><div class="bar"><h2>Paketlər yüklənir…</h2></div>'+Array(3).fill('<div class="item row" aria-hidden="true"><div class="stub"></div><div class="stub"></div><div class="stub"></div></div>').join('')+'</div><div class="panel">'+empty('Bu filtrlərə uyğun paket tapılmadı','nav:0')+'</div>'+note('Sənəd açıla bilmədi','Mənbə sitatı · Faktura, səh. 1 · Sifariş № PO-328','alert','FileText')+'<div>'+btn('open:1','Yenidən cəhd et','RefreshCw')+'</div>'+note('Paketin versiyası dəyişib','Təsdiqdən əvvəl son versiyanı yenidən yoxlayın.','neutral','FileClock')+'</div>'
}
const startKey=location.hash.slice(1)
if(startKey==='states')previewState=true
if(startKey==='login')page=-1
if(startKey==='viewer')user=chosen=1
if(startKey==='approver'){user=chosen=2;q=3}
if(startKey==='detail')selected=db[1]
render()
