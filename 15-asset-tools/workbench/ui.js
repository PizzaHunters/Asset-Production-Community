"use strict";
const $=id=>document.getElementById(id);
const icons={
 tag:'M3 3h9l9 9-9 9-9-9ZM9 8a1 1 0 1 1-2 0 1 1 0 1 1 2 0',
 home:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 history:'M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v5l3 2',
 task:'M9 5H5v16h14V5h-4M9 3h6v4H9zM8 14l3 3 5-6',
 box:'M12 2 2.5 7.2v10L12 22l9.5-4.8v-10ZM2.5 7.2 12 12l9.5-4.8M12 12v10M7 4.8l9.5 4.8',
 book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
 search:'M17.5 10.5a7 7 0 1 1-14 0 7 7 0 1 1 14 0M16 16l5 5',
 refresh:'M20 10a8 8 0 0 0-14-4L3 9M3 4v5h5M4 14a8 8 0 0 0 14 4l3-3M21 20v-5h-5',
 scan:'M8 3H3v5m13-5h5v5M3 16v5h5m8 0h5v-5M7.5 12l3.2 3.2 6.1-6.1',
 nodes:'M9 3h6v6H9zM2 15h6v6H2zM16 15h6v6h-6zM12 9v3M5 15v-3h14v3',
 folder:'M2 6a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2ZM2 10h20',
 play:'M6 4v16l13-8Z',arrow:'M3 12h18m-7-7 7 7-7 7',next:'m9 6 6 6-6 6',
 back:'M21 12H3m7-7-7 7 7 7', info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5M12 7v.4'
};
function el(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n}
function svg(k){return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[k]+'"/></svg>'}
function icon(k){const n=el('i');n.innerHTML=svg(k);return n}
document.querySelectorAll('[data-i]').forEach(n=>n.innerHTML=svg(n.dataset.i));
function btn(text,cls,fn,k){
 const n=el('button',cls,text);if(k)n.prepend(icon(k));n.onclick=fn;return n
}
function put(n,text){n.textContent=text}
const states={pass:'检查通过',fail:'未通过',review:'需复核',pending:'待实测',incomplete:'未完成',example:'示例'};
const stages={plan:'需求拆解',search:'资产检索',concept:'生成效果图',concept_review:'效果图确认',model:'模型制作',texture:'贴图制作',file_check:'资产质检',ue_import:'UE 导入',interaction:'配置交互',annotate:'语义标注',ue_check:'工程质检',final_review:'人工验收',publish:'入库',repair:'资产修复',done:'完成'};
const statusNames={ready:'待执行',blocked:'受阻',waiting:'待确认',completed:'已完成',running:'执行中',failed:'失败',waiting_review:'待评审'};
const pages={home:'检查工作台',names:'名称查重',reports:'检查记录',tasks:'生产任务',catalog:'资产检索',docs:'规范与说明'};
let data={reports:[],tasks:[],docs:[]},page='home',previous='home',mode='qc',filter='',docKey='',timer,busy=false;
const sources={},customs=new Map(),opened=new Map();
function toast(text){
 clearTimeout(timer);put($('toast'),text);$('toast').hidden=false;
 timer=setTimeout(()=>$('toast').hidden=true,3200)
}
async function api(action,args={}){
 let res;
 try{res=await fetch('api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-TongSIM':'desktop'},body:JSON.stringify(args)})}
 catch{put($('connection'),'已断开');throw Error('工作台连接已断开，请重新打开桌面快捷方式。')}
 const d=await res.json();if(!res.ok)throw Error(d.error||'操作失败，请重试。');
 put($('connection'),'本机运行');return d
}
const folder=r=>btn('打开文件夹','text',()=>api('folder',{key:r.key}).catch(e=>toast(e.message)),'folder');
function show(id){
 document.querySelectorAll('main>section').forEach(n=>n.hidden=n.id!==id);
 document.body.classList.toggle('view',id==='viewer');$('back').hidden=id!=='viewer';
 window.scrollTo(0,0)
}
function nav(id){
 if(id==='catalog'){
   if(!data.catalog)return toast('尚未建立本地索引，请查阅资产检索说明。');
   return view({...data.catalog,name:'TongSIM 资产检索',kind:'catalog'})
 }
 show(id);page=id;put($('title'),pages[id]);mark();
 if(id==='docs'&&!docKey&&data.docs.length)loadDoc(data.docs[0]);
}
function mark(){
 document.querySelectorAll('[data-nav]').forEach(n=>n.classList.toggle('active',n.dataset.nav===page));
 document.querySelectorAll('#opened button').forEach(n=>n.classList.toggle('active',n.dataset.key===page))
}
document.querySelectorAll('[data-nav]').forEach(n=>n.onclick=()=>nav(n.dataset.nav));
$('back').onclick=()=>nav(previous);$('goCatalog').onclick=()=>nav('catalog');
$('all').onclick=()=>{filter='';$('rquery').value='';records();nav('reports')};
function view(r){
 const cat=r.kind==='catalog';
 if(pages[page]&&page!=='catalog')previous=page;
 page=cat?'catalog':r.key;
 show('viewer');put($('title'),r.name);
 const info=cat?'本地索引 · '+r.date:(r.scope==='reference'?'仅供参考 · ':'')+r.detail;
 $('actions').replaceChildren(el('span','grow',info),folder(r));
 if(r.kind==='qc')repairButtons(r);
 if(!opened.has(r.key)){
   const frame=el('iframe');frame.title=r.name;
   frame.setAttribute('sandbox','allow-scripts allow-downloads allow-modals');
   frame.src='view/'+r.key+'/index.html';$('frames').append(frame);
   opened.set(r.key,frame);
   if(!cat){
     if(!$('opened').children.length)$('opened').append(el('div','section','已打开'));
     const b=btn('','',()=>view(r),r.kind==='bp'?'nodes':'scan');
     b.dataset.key=r.key;b.title=r.name+' · '+r.date;b.append(el('span','',r.name));$('opened').append(b)
   }
 }
 opened.forEach((f,k)=>f.hidden=k!==r.key);mark()
}
function reportList(node,list){
 node.replaceChildren();
 if(!list.length)node.append(el('div','emptylist',data.reports.length?'没有匹配的检查记录':'完成一次检查后，报告会出现在这里。'));
 list.forEach(r=>{
   const row=btn('','report',()=>view(r)),name=el('span','name '+r.kind);
   name.append(icon(r.kind==='bp'?'nodes':'scan'),el('b','',r.name));
   const detail=(r.scope==='reference'?'参考 · ':'')+r.detail;
   row.title=r.name+'  '+detail;row.append(name,el('span','',detail),el('span','badge '+r.state,states[r.state]||r.state),el('time','',r.date),icon('next'));node.append(row)
 })
}
function match(s,q){return q.toLowerCase().trim().split(/\s+/).every(t=>s.toLowerCase().includes(t))}
function records(){
 document.querySelectorAll('[data-filter]').forEach(n=>n.classList.toggle('active',filter===n.dataset.filter));
 reportList($('records'),data.reports.filter(r=>(!filter||r.kind===filter)&&match([r.name,r.detail,states[r.state],r.scope==='reference'?'参考':''].join(' '),$('rquery').value)))
}
document.querySelectorAll('[data-filter]').forEach(n=>n.onclick=()=>{filter=n.dataset.filter;records()});
$('rquery').oninput=records;
function useTask(t,kind){
 if(busy)return toast('当前操作结束后可切换任务。');
 $('task').value=t.key;selectMode(kind);nav('home')
}
function tasks(){
 const saved=$('task').value;
 nameTasks();
 $('task').replaceChildren(new Option('独立检查，不关联任务',''));
 $('tasklist').replaceChildren();
 if(!data.tasks.length)$('tasklist').append(el('div','panel emptylist','工作区还没有任务单。可以直接进行独立检查。'));
 data.tasks.forEach(t=>{
   $('task').add(new Option(t.name+'  /  '+t.id+'  ·  r'+t.revision,t.key));
   const item=el('div','panel taskpanel'),row=el('div','row'),buttons=el('div','line');
   row.append(el('h2','',t.name),el('span','badge',(stages[t.stage]||t.stage)+' · '+(statusNames[t.status]||t.status)));
   item.append(row,el('small','',t.id+'  ·  r'+t.revision),el('p','',t.summary));
   if(t.target)item.append(el('code','',t.target));
   buttons.append(btn('按任务质检','secondary',()=>useTask(t,'qc'),'scan'),btn('按任务验收','secondary',()=>useTask(t,'bp'),'nodes'),btn('名称查重','secondary taskNames',()=>checkTaskNames(t),'tag'),el('span','grow'),folder(t));
   item.append(buttons);$('tasklist').append(item)
 });
 customs.forEach((v,k)=>$('task').add(new Option(v,k)));
 if(saved&&[...$('task').options].some(o=>o.value===saved))$('task').value=saved;
 else if(saved)toast('原任务已移出工作区，请重新选择。')
}
// Only the proposed names are checked. These controls do not change the QC task.
let nameVersion=0;
function resetNames(){
 nameVersion++;
 $('nameResult').hidden=true;$('nameError').hidden=true;
 const fromTask=!!$('nameTask').value;
 $('nameEditor').hidden=fromTask;
 put($('nameHint'),fromTask?'从任务单提取拟新增名称':'Ctrl + Enter 快速查重');
 $('nameCheck').disabled=false;put($('nameCheck').lastElementChild,'开始查重')
}
function nameTasks(){
 const select=$('nameTask'),saved=select.value;
 select.replaceChildren(new Option('手动输入',''));
 for(const t of data.tasks)select.add(new Option(t.name+'  /  '+t.id+'  ·  r'+t.revision,t.key));
 if(saved&&data.tasks.some(t=>t.key===saved))select.value=saved;
 if(saved)resetNames()
}
function checkTaskNames(t){
 nav('names');$('nameTask').value=t.key;resetNames();
 if($('nameTask').value)runNames()
}
function displayNames({source,rows,message}){
 const live=source==='live',snapshot=source==='index';
 const list=$('nameRows'),origin=$('nameSource');
 const issues=rows.filter(r=>r.invalid||r.count>1||r.paths.length).length;
 list.replaceChildren();
 put($('nameSummary'),rows.length?rows.length+' 个名称 · '+issues+' 个问题名称':'没有拟新增名称');
 put(origin,live?'本机工程':snapshot?'离线索引':'未查工程');
 origin.className='badge'+(live?'':' review');
 put($('nameMessage'),message||(live?'按本机工程当前内容核对。':snapshot?'索引可能已过期，新增前请在工程中复核。':'当前仅检查本批名称。'));
 for(const r of rows){
   const row=el('div','name-item'),tags=el('div','name-status'),paths=el('div','name-paths');
   if(r.invalid)tags.append(el('span','badge fail','名称无效'));
   if(r.count>1)tags.append(el('span','badge fail','本批重复 × '+r.count));
   if(r.paths.length){
     tags.append(el('span','badge fail',snapshot?'索引重名':'工程重名'));
     paths.append(el('div','',r.paths[0]));
     if(r.paths.length>1){
       const more=el('details');more.append(el('summary','','另有 '+(r.paths.length-1)+' 个路径'));
       for(const path of r.paths.slice(1))more.append(el('div','',path));
       paths.append(more)
     }
   }else if(!r.invalid){
     if(!tags.childElementCount&&live)tags.append(el('span','badge pass','未发现重名'));
     if(!live)tags.append(el('span','badge review',snapshot?'索引未命中 · 待复核':'工程未核对'))
   }
   row.append(el('b','',r.name),tags,paths);list.append(row)
 }
 $('nameResult').hidden=false
}
async function runNames(){
 if($('nameCheck').disabled)return;
 resetNames();
 const version=nameVersion,task=$('nameTask').value,names=$('nameInput').value;
 $('nameCheck').disabled=true;put($('nameCheck').lastElementChild,'正在查重…');
 try{
   if(!task&&!names.trim())throw Error('请输入拟新增名称，或选择任务单。');
   const result=await api('name-check',task?{task}:{names});
   if(version===nameVersion)displayNames(result)
 }catch(e){
   if(version===nameVersion){put($('nameError'),e.message);$('nameError').hidden=false}
 }finally{
   if(version===nameVersion){$('nameCheck').disabled=false;put($('nameCheck').lastElementChild,'开始查重')}
 }
}
$('nameInput').oninput=$('nameTask').onchange=resetNames;
$('nameInput').onkeydown=e=>{if(e.ctrlKey&&e.key==='Enter'&&!e.isComposing){e.preventDefault();runNames()}};
$('nameCheck').onclick=runNames;
async function refresh(){
 data=await api('list');
 put($('rc'),data.reports.length);put($('tc'),data.tasks.length);
 reportList($('recent'),data.reports.slice(0,5));records();tasks();docs();
 if(data.catalog)$('catalogInfo').replaceChildren(el('strong','',data.catalog.count.toLocaleString('zh-CN')),' 条索引 · '+data.catalog.date.substring(5)+' 更新');
 else put($('catalogInfo'),'暂未建立本地索引');
 $('goCatalog').disabled=!data.catalog
}
$('refresh').onclick=()=>refresh().then(()=>toast('本地列表已刷新')).catch(e=>toast(e.message));
function selectMode(kind){
 mode=kind;const qc=mode==='qc',s=sources[mode];
 $('qc').classList.toggle('active',qc);$('bp').classList.toggle('active',!qc);
 put($('sourceTitle'),qc?'待检资产':'交互蓝图');put($('format'),qc?'FBX / 文件夹':'UE 蓝图 · .uasset');
 $('pickFolder').hidden=!qc;put($('pick'),qc?'选 FBX':'选蓝图');
 $('options').hidden=!qc;$('bpOptions').hidden=qc;
 $('file').classList.toggle('empty',!s);$('file').title=s?.path||'';
 put($('file').lastElementChild,s?.path||(qc?'请选择交付文件夹或单个模型':'请选择蓝图资产文件'));
 put($('run').lastElementChild,qc?'开始质检':'生成验收单');
 put($('hint'),qc?'检查贴图请选择文件夹。报告内可预览修复。':'只读取资产文件，不启动 UE。');
 $('error').hidden=true
}
$('qc').onclick=()=>selectMode('qc');$('bp').onclick=()=>selectMode('bp');
async function operate(fn){
 if(busy)return;
 busy=true;$('error').hidden=true;
 const inputs=document.querySelectorAll('.entry button,.entry input,.entry select');
 inputs.forEach(n=>n.disabled=true);
 try{await fn()}catch(e){put($('error'),e.message);$('error').hidden=false;if(page!=='home')toast(e.message)}
 finally{busy=false;inputs.forEach(n=>n.disabled=false);put($('run').lastElementChild,mode==='qc'?'开始质检':'生成验收单')}
}
function pick(kind){
 operate(async()=>{
   const result=await api('pick',{kind});if(!result.key)return;
   if(kind==='task'){
     const label=result.path.split(/[\\/]/).slice(-2).join(' / ');
     customs.set(result.key,label);$('task').add(new Option(label,result.key));$('task').value=result.key
   }else{
     sources[mode]={...result,kind};if(kind==='qc')$('pbr').checked=false;
     selectMode(mode)
   }
 })
}
$('pick').onclick=()=>pick(mode);$('pickFolder').onclick=()=>pick('folder');$('custom').onclick=()=>pick('task');
$('run').onclick=()=>operate(async()=>{
 const s=sources[mode],qc=mode==='qc';
 if(!s)throw Error(qc?'请先选择待检资产。':'请先选择要验收的蓝图。');
 if(qc&&!$('limit').checkValidity())throw Error('三角面上限请填写正整数，或留空。');
 if(qc&&s.kind==='qc'&&$('pbr').checked)throw Error('完整 PBR 检查需要选择交付文件夹。');
 put($('run').lastElementChild,qc?'正在质检…':'正在生成…');
 const result=await api('run',{kind:mode,key:s.key,task:$('task').value,limit:qc?$('limit').value:'',pbr:qc&&$('pbr').checked});
 await refresh();
 const report=data.reports.find(r=>r.key===result.key);
 if(!report)throw Error('已生成报告，暂未加入列表。位置为 '+result.path);
 if(page==='home')view(report);else toast('检查已完成，可在检查记录中查看。')
});

// Render project Markdown as text and a small set of DOM elements. Raw HTML is never trusted.
function docs(){
 const box=$('doclist');box.replaceChildren();let group='';
 data.docs.filter(d=>match(d.group+' '+d.name,$('dquery').value)).forEach(d=>{
   if(group!==d.group){group=d.group;box.append(el('div','section',group))}
   box.append(btn(d.name,d.key===docKey?'active':'',()=>loadDoc(d)))
 });
 if(!box.children.length)box.append(el('p','note','没有找到匹配的规范。'))
}
$('dquery').oninput=docs;
function inline(node,s,path){
 const rx=/(!?)\[([^\]]*)\]\(([^)]+)\)|\x60([^\x60]+)\x60|\*\*(.+?)\*\*/g;
 let start=0;
 for(const m of s.matchAll(rx)){
   node.append(s.slice(start,m.index));start=m.index+m[0].length;
   if(m[4])node.append(el('code','',m[4]));
   else if(m[5])node.append(el('b','',m[5]));
   else if(m[1]){
     const part=m[3].split('images/')[1];
     if(part&&part.split('/').every(x=>x&&x!=='..'&&x!=='.')){
       const img=el('img');img.loading='lazy';img.alt=m[2];
       img.src='image/'+part.split('/').map(encodeURIComponent).join('/');
       node.append(img)
     }else node.append(m[2])
   }else{
     const href=m[3].split('#')[0];
     const url=p=>new URL('file:///'+p.replaceAll('\\','/'));
     let target;
     try{const relative=new URL(href,url(path)).pathname;target=data.docs.find(d=>url(d.path).pathname===relative)}catch{}
     if(target)node.append(btn(m[2],'text',()=>loadDoc(target)));
     else if(/^https?:\/\//i.test(m[3])){
       const a=el('a','text',m[2]);a.target='_blank';a.rel='noopener noreferrer';a.href=m[3];node.append(a)
     }else node.append(m[2]+' ('+m[3]+')')
   }
 }
 node.append(s.slice(start));return node
}
function markdown(text,path){
 const frag=document.createDocumentFragment();
 let code=null,table=null,head=false;
 for(const raw of text.split(/\r?\n/)){
   const s=raw.trim();
   if(s.startsWith('\x60\x60\x60')){if(code){frag.append(code);code=null}else code=el('pre');continue}
   if(code){code.append(raw+'\n');continue}
   if(s.startsWith('|')){
     if(!table){table=el('table');frag.append(table);head=true}
     if(/^[| \-:]+$/.test(s))continue;
     const row=el('tr');for(const cell of s.replace(/^\||\|$/g,'').split('|'))row.append(inline(el(head?'th':'td'),cell.trim(),path));
     table.append(row);head=false;continue
   }
   table=null;
   if(!s||/^---+$/.test(s)||/^# /.test(s))continue;
   const part=/^(#{2,6})\s+/.exec(s);
   const block=el(part?part[1].length===2?'h2':'h3':'p');
   frag.append(inline(block,s.replace(/^#{2,6}\s+/,'').replace(/^[-*] /,'• ').replace(/^> /,''),path))
 }
 if(code)frag.append(code);
 return frag
}
async function loadDoc(d){
 docKey=d.key;docs();
 const bar=el('div','docbar');bar.append(el('h1','',d.name),folder(d));
 const article=$('doc');article.replaceChildren(bar);article.scrollTop=0;
 try{const file=await api('doc',{key:d.key});
   if(docKey===d.key)article.append(markdown(file.text,file.path))
 }catch(e){if(docKey===d.key)article.append(el('p','note',e.message))}
}
function search(){
 const box=$('results'),q=$('q').value;box.replaceChildren();
 function add(name,group,k,cb,terms=''){
   if(!match(name+' '+group+' '+terms,q))return;
   const b=btn(name,'',()=>{$('search').close();cb()},k);
   b.append(el('small','',group));box.append(b)
 }
 add('资产质检','工具','scan',()=>{nav('home');if(!busy)selectMode('qc')},'FBX PBR 自动修复');
 add('交互验收','工具','nodes',()=>{nav('home');if(!busy)selectMode('bp')},'蓝图 BP');
 add('名称查重','工具','tag',()=>nav('names'),'重名 命名 重复 BP SM');
 add('资产检索','工具','box',()=>nav('catalog'),'素材 资产库');
 data.reports.forEach(r=>add(r.name,'检查记录',r.kind==='bp'?'nodes':'scan',()=>view(r),r.detail));
 data.tasks.forEach(t=>add(t.name,'生产任务','task',()=>{nav('tasks');[...$('tasklist').children][data.tasks.indexOf(t)].scrollIntoView()},t.id));
 data.docs.forEach(d=>add(d.name,d.group,'book',()=>{$('dquery').value='';nav('docs');loadDoc(d)}));
 if(!box.children.length)box.append(el('div','emptylist','没有找到匹配项。'))
}
$('q').oninput=search;
$('q').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)$('results').querySelector('button')?.click()};
$('find').onclick=()=>{$('q').value='';search();$('search').showModal();$('q').focus()};
$('search').onclick=e=>{if(e.target===$('search'))$('search').close()};
document.addEventListener('keydown',e=>{
 if($('fixbox').open)return;
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();$('find').click()}
 if(e.key==='Escape'&&document.body.classList.contains('view')&&!$('search').open)nav(previous)
});
selectMode('qc');nav('home');
refresh().catch(e=>toast(e.message));
setInterval(()=>api('heartbeat').catch(e=>toast(e.message)),30000);

window.addEventListener('message',async e=>{
 if(!data.catalog||e.source!==opened.get(data.catalog.key)?.contentWindow||
   e.data?.type!=='useForReview'||typeof e.data.path!=='string'||page!=='catalog')return;
 if(busy)return toast('请等当前检查结束后再选择蓝图。');
 try{
   const bp=await api('catalog-bp',{key:data.catalog.key,path:e.data.path});
   sources.bp={...bp,kind:'bp'};selectMode('bp');nav('home')
 }catch(err){toast(err.message)}
});
