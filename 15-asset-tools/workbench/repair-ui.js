"use strict";
// Repairs always start from a registered QC report. Paths are never taken from the browser.
const repairButtons=(()=>{
 const box=$('fixbox'),apply=$('fix-apply'),err=$('fix-error');
 const names={layout:'目录整理',rename:'规范命名',loose:'清理孤立点',orm:'合并 ORM',rgb:'灰度转 RGB'};
 let record,plan,source,locked=false,checks=[];
 function error(message=''){put(err,message);err.hidden=!message}
 function sync(){
   const picked=checks.filter(c=>c.input.checked);
   const paths=new Map(picked.filter(c=>['layout','rename'].includes(c.a.kind)).map(c=>[c.a.inputs[0],c.a.target]));
   checks.forEach(c=>{
     c.row.classList.toggle('checked',c.input.checked);
     put(c.target,paths.get(c.a.target)||c.a.target)
   });
   const confirm=picked.filter(c=>c.a.confirm).length;
   put($('fix-count'),'已选 '+picked.length+' / '+checks.length+' 项'+(confirm?' · 手动确认 '+confirm+' 项':''));
   apply.disabled=locked||!picked.length||!(plan.source||source);
 }
 function lock(on){
   locked=on;
   for(const n of box.querySelectorAll('input,button'))n.disabled=on;
   sync()
 }
 function sourceRow(){
   const row=$('fix-original'),path=source?.path||plan.source;row.replaceChildren();
   if(path){
     const text=el('span','grow',path);text.title=path;row.append(icon('folder'),text);
     if(!plan.source)row.append(btn('重新选择','text',()=>chooseOriginal('folder')))
   }else if(checks.length){
     row.append(el('div','grow',record.state==='example'?'示例仅含报告，执行需选择对应原件。':'请重新选择送检原件，将核对文件清单和内容。'));
     row.append(btn('选文件夹','secondary',()=>chooseOriginal('folder')));
     if(plan.count===1)row.append(btn('选 FBX','secondary',()=>chooseOriginal('qc')))
   }
   row.hidden=!row.children.length
 }
 async function chooseOriginal(kind){
   error();lock(true);
   try{
     const result=await api('pick',{kind});
     if(result.key){source=result;sourceRow()}
   }catch(e){error(e.message)}finally{lock(false)}
 }
 async function preview(r,button){
   if(locked||busy)return toast('请稍候，其他操作正在进行。');
   // Each visit creates a new button, including when reopening the same report.
   const current=()=>page===r.key&&button.isConnected&&!box.open;
   button.disabled=true;put(button,'读取中…');
   try{
     const result=await api('repair-preview',{key:r.key});
     if(!current())return;
     record=r;plan=result;source=null;checks=[];error();
     const boxList=$('fix-list'),manual=$('fix-manual');
     boxList.replaceChildren();manual.replaceChildren();
     put($('fix-sub'),r.name+' · '+plan.count+' 个参检文件'+(plan.skipped?' · 已排除 '+plan.skipped+' 项':''));
     if(!plan.actions.length){
       boxList.append(el('p','no-fix',plan.manual.length?'当前问题需要人工处理。':'未发现可自动修复的项目。'))
     }else{
       boxList.append(el('p','fix-tip','勾选即确认该项处理。涉及贴图用途、通道或几何的操作默认不勾选。'))
     }
     for(const a of plan.actions){
       const row=el('label','fix-row'),input=el('input'),info=el('div','fix-info');
       input.type='checkbox';input.checked=!a.confirm;input.onchange=()=>{error();sync()};
       const heading=el('div','fix-kind',names[a.kind]);
       heading.append(a.confirm?badge('review','需确认'):el('span','','可直接处理'));
       const before=el('div','before'),target=el('div','after');
       a.inputs.forEach((path,i)=>before.append(el('div','',(a.kind==='orm'?['R ← ','G ← ','B ← '][i]:'')+path)));
       info.append(heading,before,target,el('small','',a.note));
       row.append(input,info);boxList.append(row);checks.push({input,row,a,target});
     }
     if(plan.manual.length){
       const details=el('details');details.open=!checks.length;
       details.append(el('summary','','人工核对 · '+plan.manual.length+' 项'));
       for(const text of plan.manual)details.append(el('p','',text));
       manual.append(details)
     }
     sourceRow();sync();
     apply.hidden=!checks.length;put($('fix-cancel'),checks.length?'取消':'关闭');
     box.showModal();box.querySelector('.fix-body').scrollTop=0
   }catch(e){if(current())toast(e.message)}
   finally{button.disabled=false;put(button,'修复预览')}
 }
 apply.onclick=async()=>{
   if(locked||apply.disabled)return;
   const selected=checks.filter(c=>c.input.checked).map(c=>c.a.id);
   error();lock(true);put(apply,'修复和复检中…');
   try{
     const res=await api('repair-apply',{key:record.key,version:plan.version,selected,source:source?.key||''});
     await refresh();
     const r=data.reports.find(x=>x.key===res.key);
     if(!r)throw Error('已生成复检报告，请刷新检查记录。文件位置为 '+res.path);
     box.close();view(r);
     toast('已生成副本 · '+states[r.state]+' · 不符合项 '+res.summary.before.errors+' → '+res.summary.after.errors)
   }catch(e){error(e.message)}finally{put(apply,'生成副本并复检');lock(false)}
 };
 box.oncancel=e=>{if(locked)e.preventDefault()};
 $('fix-close').onclick=$('fix-cancel').onclick=()=>{if(!locked)box.close()};
 return r=>{
   const actions=$('actions');
   if(r.repaired)actions.append(btn('打开交付副本','text',()=>api('delivery',{key:r.key}).catch(e=>toast(e.message)),'box'));
   const b=btn('修复预览','primary',()=>preview(r,b));b.id='repair-preview';actions.append(b)
 }
})();
