'use strict'
let shelfSerial=0
async function library(selected=''){
 const [,mode,pin]=location.hash.split('/'), names={projects:'项目事实',policy:'政策法规',books:'专业报告案例',logic:'行文逻辑',methods:'专业方法',reviews:'专家审查经验'}
 const scope=Object.hasOwn(names,mode)?mode:'projects'
 const notes={logic:'从论证任务选择写法。导入文献显示同段相邻语句的作用与出现次数。公开案例的结构由改述提取。',methods:'按行业查询分析方法、常见反例和需要补充的依据。通用方法适用于多个行业。',reviews:'只有审核发布的经验可以参与新项目。各项目的退回原句仅供复盘。',projects:'按项目检索说明、表格、图件及最新稿。图片文字仅供定位。',books:'公开案例为行文改述，点击标题可查原件。导入的文献可检索全文和调整用途。',policy:'编制时核验过的政府网页按内容归并。点击文件名可访问原网站。'}
 const docs=scope==='projects',books=scope==='books'
 const roles=[['example','报告范本'],['guide','技术方法'],['case','工程案例']]
 main.innerHTML=`<div class="between"><h1>全文知识库</h1>${H.agents&&scope==='reviews'?btn('library14','审核经验'):''}${btn('book','导入参考文献','primary','upload')}</div>
 <div class="tabs">${Object.entries(names).map(([k,l])=>`<a class="${k===scope?'on':''}" href="#library/${k}">${l}</a>`).join('')}</div>
 <form class="tools finder"><div class="searchwrap">${ic('search')}<input id="term" type="search" placeholder="输入关键词，多个词用空格分开" aria-label="关键词" maxlength="120"></div>
 <select id="category" aria-label="行业">${profiles('')}</select>
 ${docs?`<select id="kind" aria-label="资料范围"><option value="">全部资料</option><option value="raw">上传资料</option><option value="report">报告正文</option></select>`:scope==='policy'?`<select aria-label="按项目" id="scopeProject">${opt('','全部项目')+H.projects.map(p=>opt(p.id,p.name,pin)).join('')}</select>`:''}
 ${books||scope==='policy'?`<select id="kind" aria-label="资料类型">${opt('',books?'全部导入文献':'全部类型')+(books?[["examples","公开案例"],...roles]:[['tech','导则与标准'],['law','政策与规划']]).map(z=>opt(...z)).join('')}</select>`:''}
 <button class="primary">检索</button></form>
 <p class="sub bottom">${notes[scope]}</p>
 ${books?'<div class="tools bottom"><button class="btn tiny" type="button" id="examples">公开案例</button><button class="btn tiny" type="button" id="imports">导入文献</button></div>':''}
 <div id="bookshelf" class="split"><div class="panel pad">正在读取索引…</div></div>`
 const dest=$('#bookshelf')
 if(books){
  if(!selected)$('#kind').value='examples'
  $('#examples').onclick=()=>{$('#kind').value='examples';reset()}
  $('#imports').onclick=()=>{$('#kind').value='';reset()}
 }
 let active=selected||(docs?pin:'')||'', query='', page=0, focus=0, back
 function render(a){
  const doc=a.docs.find(x=>x.id===a.doc)
  const activeIndex=a.docs.findIndex(x=>x.id===a.doc)
  const where=scope==='reviews'?'组记录':scope==='logic'?'组写法':scope==='methods'?'组方法':books?'份文献':docs?'个项目':'份文件'
  const count=a.docs.reduce((n,d)=>n+d.hits,0)
  const title=x=>x.name+(x.edition?' · V'+x.edition:'')
  const list=a.docs.map((x,i)=>`<button class="bookrow ${i===activeIndex?'current':''}" data-index="${i}"><b>${e(title(x))}</b><small>${e(H.profiles[x.industry]?.label||x.agency)}　${x.hits.toLocaleString()} ${query?'处匹配':'条'}</small></button>`).join('')
  const jump=x=>{
   if(docs&&x.k)return `<a href="#projects/${doc.id}/${x.kind==='report'?'read':'data'}/${e(x.k)}/${x.position}">${x.kind==='report'?'查看正文':x.kind==='image'?'查看图件':'查看原表'} ↗</a>`
   return ''
  }
  const highlight=s=>{
   if(!query)return e(s)
   const terms=query.split(/\s+/).map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'))
   return s.split(new RegExp('('+terms.join('|')+')','gi')).map((w,i)=>i%2?`<mark>${e(w)}</mark>`:e(w)).join('')
  }
  const row=x=>`<article id="hit${x.seq}" class="hit ${x.seq===focus?'focus':''}">
   <div class="between"><strong>${highlight(x.section)}${['chart','table'].includes(x.kind)?' · 第 '+x.position+' 行':x.kind==='image'?' · 图件':''}</strong><div class="tools">${query?`<button class="link" data-context="${x.seq}">上下文</button>`:''}${jump(x)}</div></div>
   <p>${highlight(x.body)}</p></article>`
  dest.innerHTML=`<select id="docPicker" aria-label="选择资料">${a.docs.map(x=>opt(x.id,title(x)+' · '+x.hits+' 条',a.doc)).join('')}</select><div class="panel catalog"><h3>${a.docs.length} ${where} · ${count.toLocaleString()} 条</h3>${list}</div>
  <div class="panel view">${!doc?no('当前分类暂无资料'):`<header><div class="between"><h2>${doc.url?external(doc):e(title(doc))}</h2>
   ${books&&!doc.excerpt?`<div class="tools"><select aria-label="文献分类" id="tag">${Object.entries(H.profiles).map(([k,x])=>opt(k,x.label,doc.industry)).join('')}</select><select aria-label="文献用途" id="role">${roles.map(z=>opt(...z,doc.role)).join('')}</select><button class="btn" id="saveTag">保存分类</button></div>`:docs||doc.project?`<a href="#projects/${doc.project||doc.id}">进入项目 ↗</a>`:''}</div>
   ${doc.excerpt?'<small>公开案例 · 改述，仅参考行文结构</small>':doc.url?`<small>${e(doc.date)} · ${e(doc.projects.join('、'))}</small>`:''}
   <div class="between"><small>${a.total?'第 '+(a.start+1)+' – '+(a.start+a.rows.length)+' 条，共 '+a.total+' 条':'未检索到记录'}</small><div class="tools">
   ${back?'<button class="link" id="revert">返回检索结果</button>':''}<button class="btn tiny" data-turn="-1" ${a.start?'':'disabled'}>上一页</button>
   <button class="btn tiny" data-turn="1" ${a.start+a.rows.length<a.total?'':'disabled'}>下一页</button></div></div></header>
   <div class="hits">${a.rows.map(row).join('')||no('当前资料无匹配内容')}</div>`}</div>`
  $('#docPicker').onchange=ev=>{
   active=ev.target.value;page=0;back=null;focus=0
   fetchRows().catch(error=>message(error.message))
  }
  const item=dest.querySelector('.current')
  if(item)item.parentNode.scrollTop=item.offsetTop-110
  if(focus)document.getElementById('hit'+focus)?.scrollIntoView({block:'center'})
  dest.onclick=async ev=>{
   const b=ev.target.closest('button')
   if(!b)return
   try{
    focus=0
    if(b.hasAttribute('data-index')){
     active=a.docs[+b.dataset.index].id;page=0;back=null
    }else if(b.dataset.turn)page=a.start+(+b.dataset.turn)*a.size
    else if(b.dataset.context){
     back={page:a.start,query,kind:$('#kind')?.value};focus=+b.dataset.context
     query='';$('#term').value='';if($('#kind'))$('#kind').value=''
     page=Math.max(0,focus-6)
    }else if(b.id==='revert'){
     page=back.page;query=back.query;$('#term').value=query;if($('#kind'))$('#kind').value=back.kind;back=null
    }else if(b.id==='saveTag'){
     await api('tag',{id:doc.id,industry:$('#tag').value,role:$('#role').value})
     $('#category').value='';message('文献分类已保存')
    }else return
    await fetchRows()
   }catch(error){message(error.message)}
  }
 }
 async function fetchRows(){
  const seq=++shelfSerial
  const q=new URLSearchParams({scope:books&&$('#kind').value==='examples'?'examples':scope,q:query,doc:active,industry:$('#category').value,start:page,kind:$('#kind')?.value||'',project:$('#scopeProject')?.value||''})
  const a=await api('shelf?'+q)
  if(dest.isConnected&&seq===shelfSerial){active=a.doc;render(a)}
 }
 function reset(ev){
  ev?.preventDefault()
  query=$('#term').value.trim();active='';page=0;back=null;focus=0;fetchRows().catch(x=>message(x.message))
 }
 $('.finder').onsubmit=reset
 $('.finder').querySelectorAll('select').forEach(x=>x.onchange=reset)
 await fetchRows()
}
