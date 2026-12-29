'use strict'
const $=s=>document.querySelector(s), main=$('#main'), modal=$('#modal')
const escapeText=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])), e=escapeText
const symbols={home:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',book:'M12 6Q5 2 2 5v14q5-3 10 0 5-3 10 0V5q-5-2-10 1v13',skill:'M12 2 2 7l10 5 10-5z M2 12l10 5 10-5 M2 17l10 5 10-5',folder:'M2 6a2 2 0 0 1 2-2h6l2 3h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2z',back:'M20 12H4m6 6-6-6 6-6',add:'M12 4v16M4 12h16',download:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',upload:'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',channel:'M2 7q2-3 5 0t5 0 5 0 5 0M2 12q2-3 5 0t5 0 5 0 5 0M2 17q2-3 5 0t5 0 5 0 5 0',reservoir:'M2 15 9 4l7 11M13 10l4-5 5 10M2 19q2-3 5 0t5 0 5 0 5 0',road:'M3 20 8 4M21 20 16 4M12 4v3m0 4v2m0 4v3',industry:'M3 21V4h4l1 10 6-5v5l7-5v12H3M7 17h1m4 0h1m4 0h1',solar:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',close:'M5 5l14 14M5 19 19 5',arrow:'M4 12h16m-6-6 6 6-6 6',file:'M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h5',search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0M15 15l6 6',clock:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 6v6l4 2'}
const ic=(s,n=18)=>`<svg width="${n}" height="${n}" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7" aria-hidden="true"><path d="${symbols[s]||symbols.file}"/></svg>`
const icon=k=>`<span class="iconbox ${e(k)}">${ic(k,22)}</span>`
const btn=(a,label,c='btn',i='')=>`<button type="button" class="${c}" data-do="${e(a)}">${i?ic(i,16):''}${e(label)}</button>`
const kv=(label,value)=>`<div><div class="stat">${e(value)}</div><small>${e(label)}</small></div>`
const opt=(v,label,current)=>`<option value="${e(v)}" ${current===v?'selected':''}>${e(label)}</option>`
const pill=(label,c='')=>`<span class="pill ${c}">${e(label)}</span>`
const states={running:'编制中',draft:'待确认',error:'需处理',ready:'已出稿'}
const badge=s=>pill(states[s.phase],s.phase)
const stamp=t=>new Date(1000*t).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'})
const duration=t=>Math.floor(t/60)+' 分 '+Math.floor(t%60)+' 秒'
const docs=(id,v)=>'/ten/word/'+id+'/'+v+'.docx'
const logo='<svg width="41" height="41" viewBox="0 0 44 44" fill="none"><path d="M3 27 15 7l8 14L30 9l11 18" stroke="#91dfc3" stroke-width="3.6" stroke-linejoin="round"/><path d="M3 30Q10 22 22 29T41 28M4 37Q12 29 22 36T40 35" stroke="white" stroke-width="3.3" stroke-linecap="round"/></svg>'
let H,P,A={},lastRows="",timer,tab='',tick=0,reader='0',serial=0
const navNames={projects:'项目工作台',library:'全文知识库'}
const tabs={data:'资料核对',plan:'章节方案',policy:'政策依据',progress:'编制进度',read:'全文审阅',review:'质量复核'}
async function api(path,data){
 const res=await fetch(path.startsWith('/')?path:'/ten/'+path,data?{method:'POST',body:data instanceof FormData?data:JSON.stringify(data)}:{})
 const obj=await res.json()
 if(!res.ok||obj.error)throw Error(obj.error||'服务暂不可用')
 return obj
}
function reasoning(item){
 if(!item.checks)return ''
 const missing=Object.keys(item.checks).filter(k=>!item.checks[k])
 const route=item.edge
 return `<div class="proofTags">${Object.entries(item.checks).map(([k,v])=>pill(k+(v?' · 有线索':' · 需复核'),v?'ready':'draft')).join('')}</div>
 ${missing.length?`<p class="sub">核实${e(missing.join('、'))}时，建议对照${e(item.cards[0].request)}。</p>`:''}
 ${route?`<p class="sub">候选关联　${e(route.object)} · ${e(route.path.join('、'))} ${e(route.cautions.join('、'))}</p>`:''}
 <details><summary>逐表分析重点 · ${item.ids.length} 张</summary>
 ${item.ids.map(k=>`<p>${btn('item:'+k,A[k].title,'link')}<br><small>${e(item.allocation[k].granted.join('　/　'))}</small></p>`).join('')}</details>`
}
function message(s){
 if(modal.open){$('#problem').textContent=s;return}
 $('#toast').textContent=s;clearTimeout(tick);tick=setTimeout(()=>$('#toast').textContent='',6000)
}
function popup(title,content,wide=false){
 modal.className=wide?'wide':''
 modal.innerHTML=`<div class="between bottom"><h2>${e(title)}</h2>${btn('close','关闭','link','close')}</div>${content}<p id="problem" class="space errorText"></p>`
 if(!modal.open)modal.showModal()
}
function frame(k){
 const nav=(key,i)=>`<a class="${k===key?'on':''}" href="#${key}">${ic(i,19)}${navNames[key]}</a>`
 const recent=H.projects.slice().sort((a,b)=>(b.status.phase==='running')-(a.status.phase==='running')||b.time-a.time).slice(0,5)
 $('#side').innerHTML=`<a class="brand" href="#projects">${logo}<b>环境影响报告<span>智能编制平台</span></b></a>
 <nav>${nav('projects','home')}${nav('library','book')}</nav>
 ${recent.length?`<div class="recent"><h3>最近项目</h3>${recent.map(x=>`<a class="${P?.id===x.id?'currentProject':''}" title="${e(x.name)}" href="#projects/${x.id}">${ic(x.profile,16)}<span>${e(x.name)}</span></a>`).join('')}</div>`:''}
 <div class="foot">${btn('guide','上传指南与样例','link','file')}</div>`
 $('#bar').innerHTML=P?`<a href="#projects">${ic('back',15)} 全部项目</a><span>/</span><b>${e(P.industry)}</b><a class="shelfJump" href="#library/projects/${P.id}">${ic('search',15)} 检索本项目</a>`:`<b>${navNames[k]}</b><span class="online">本地服务已连接</span>`
 $('#bar').classList.toggle('crumb',!!P)
}
const no=s=>`<div class="empty">${e(s)}</div>`
const profiles=(v,first='全部类型')=>opt('',first,v)+Object.entries(H.profiles).map(([k,x])=>opt(k,x.label,v)).join('')
const example=()=>`<div class="examples">${H.samples.map(k=>`<a class="panel" download="${H.profiles[k].label}-测试资料.zip" href="/ten/sample/${k}.zip">${icon(k)}<strong>${H.profiles[k].label}</strong><small>${k==='channel'?'荆江 · 原始资料':k==='reservoir'?'英武 · 选取原表':'模拟资料'}　${ic('download',15)}</small></a>`).join('')}</div>`
function progressBar(s,mini=false){
 const active=s.phase==='running'
 const phase=s.count>0
 const value=phase?s.current-1:s.done
 const limit=phase?s.count:s.total
 const busy=['独立审查','审后补写','跨章核对'].includes(s.stage)&&!phase
 const attr=active&&limit&&!busy?'max="'+limit+'" value="'+value+'"':''
 return active?'<progress aria-label="'+e(s.stage)+'" class="'+(mini?'mini':'')+'" '+attr+'></progress>':''
}
function home(){
 main.innerHTML=`<section class="hero"><h1>环境影响报告编制</h1><p>导入项目说明、数据表和图件，按工程类型规划章节。</p>
 <div class="tools">${btn('new','新建项目','primary','add')}${btn('guide','资料样例','btn','folder')}</div></section>
 <div class="between filterbar"><div class="line"><h2>我的项目</h2><span class="pill">${H.projects.length}</span></div>
 <div class="tools"><div class="searchwrap">${ic('search',16)}<input type="search" id="query" placeholder="搜索项目名称" aria-label="搜索项目名称"></div>
 <select id="filter" aria-label="项目状态">${opt('','全部状态')+Object.entries(states).map(([k,v])=>opt(k,v)).join('')}</select></div></div>
 <section class="panel projects scroll" id="results"></section>`
 $('#query').oninput=projectList
 $('#filter').onchange=projectList
 projectList()
}
function projectList(){
 const projectPhase=$('#filter').value
 const a=H.projects.filter(x=>x.name.includes($('#query').value.trim())&&(!projectPhase||x.status.phase===projectPhase)).sort((x,y)=>(y.status.phase==='running')-(x.status.phase==='running'))
 const mark=JSON.stringify(a)
 if(mark===lastRows&&$('#results').childElementCount)return
 lastRows=mark
 $('#results').innerHTML=a.length?`<table><thead><tr><th>项目名称</th><th>资料规模</th><th>编制方案</th><th>状态</th><th>操作</th></tr></thead><tbody>${a.map(x=>{
 const s=x.status,link='#projects/'+x.id
 return `<tr><td><div class="line proj">${icon(x.profile)}<div><a href="${link}">${e(x.name)}</a><small>${x.industry}　·　V${x.edition}　·　${stamp(x.time)}</small></div></div></td><td class="nowrap">${x.count.table} 张表 · ${(x.count.chart||0)+(x.count.image||0)} 图</td><td class="nowrap">${x.sections} 章 · ${x.topics} 专题</td><td>${badge(s)}${s.phase==='running'?`${progressBar(s,true)}<small>${e(s.stage)}</small>`:''}</td><td><a class="nowrap" href="${link}">${({ready:'审阅报告',draft:'核对资料',error:'查看问题',running:'查看进度'})[s.phase]} ${ic('arrow',14)}</a></td></tr>`
 }).join('')}</tbody></table>`:no('暂无匹配项目')
}
const guide=`<ul class="rules"><li><b>项目说明　必需</b><p class="sub">上传 TXT 或纯文字 DOCX，合计不超过 3,000 字。第一行写项目全名，再写所在地、建设阶段、主要工序和敏感对象。</p></li><li><b>数据表　至少一张</b><p class="sub">使用 XLSX 或 UTF-8 CSV，每个工作表对应一张表，表名用业务名称，表头注明单位。公式先粘贴为数值，缺测留空。</p></li><li><b>图片与图表　按需</b><p class="sub">PNG、JPG 用图名命名。绘图数据首行 A1 写“图名”，B1 写标题，第二行放类别与序列名，下方填写数值。</p></li></ul>`
function samples(){
 popup('上传指南与样例',`<div class="grid"><div>${guide}</div><div><h3 class="bottom">专项资料清单</h3><select id="industry" aria-label="工程类型">${profiles(H.samples[0],'选择工程类型')}</select><div id="guide" class="space"></div></div></div><h3 class="space bottom">下载后可原包上传</h3>${example()}<div class="between space">${btn('new','新建项目','primary','add')}</div>`,true)
 $('#industry').onchange=()=>{$('#guide').innerHTML=(H.profiles[$('#industry').value]?.topics||[]).map(t=>`<h3 class="space">${e(t)}</h3><p class="sub">${e(H.topics[t].fields.join('、'))}</p>`).join('')||'先提供项目组成、选址、现状监测、影响预测、保护措施和监测计划，上传后可逐项核对。'}
 $('#industry').onchange()
}
function upload(mode){
 const add=mode==='append',book=mode==='book'
 popup(book?'导入参考文献':add?'补充数据和图件':'新建项目',`<label class="drop">${ic('upload',30)}<strong>拖动文件到这里，或点击选择</strong><span class="sub">${book?'单份 DOCX 或 TXT，限 120 MB':add?'XLSX、CSV、JPG、PNG 或 ZIP':'支持多选或 ZIP 资料包，合计不超过 60 MB'}</span><br><input type="file" id="files" ${book?'':'multiple'}></label>${add||book?'':guide}<div class="between space"><small id="picked">未选择文件</small>${btn('submit:'+mode,book?'建立索引':add?'补充并重新规划':'上传并规划目录','primary','arrow')}</div>`)
 const drop=$('.drop'),files=$('#files')
 files.onchange=()=>$('#picked').textContent='共 '+files.files.length+' 个文件'
 drop.ondragover=ev=>{ev.preventDefault();drop.classList.add('over')}
 drop.ondragleave=()=>drop.classList.remove('over')
 drop.ondrop=ev=>{ev.preventDefault();files.files=ev.dataTransfer.files;files.onchange();drop.classList.remove('over')}
}
async function submit(mode){
 const list=$('#files').files;if(!list.length)throw Error('请选择资料')
 const data=new FormData()
 for(const f of list)data.append('file',f)
 const r=await api(mode==='book'?'/atlas/book-import':mode==='append'?'append/'+P.id:'upload',data)
 modal.close()
 if(mode==='book'){location.hash='library/books';return library(r.id)}
 if(mode==='append')return route()
 location.hash='projects/'+r.id+'/data'
}
const external=x=>`<a target="_blank" rel="noopener noreferrer" href="${e(x.url)}">${e(x.name)} ↗</a>`
const link=(key,label)=>`<a class="${key===tab?'on':''}" href="#projects/${P.id}/${key}">${e(label)}</a>`
const anchor=(k,label,row='')=>btn('item:'+k+':'+row,label||A[k].title,'link')
const chips=ids=>`<div class="tagset">${ids.map(k=>btn('item:'+k,A[k].title,'btn tiny',A[k].kind==='table'?'file':'skill')).join('')}</div>`
const draft=()=>P.status.phase==='draft'
function project(){
 const s=P.status
 main.innerHTML=`<div class="between"><div><div class="line bottom">${link('data',P.industry)}${badge(s)}<small>V${P.edition}　·　${P.items.length} 项资料　·　${P.plan.length} 个专题</small></div><h1>${e(P.name)}</h1></div><div class="tools">${P.comparison?'<a class="btn" target="_blank" href="/ten/compare/'+P.id+'">四稿对照</a>':''}${s.phase==='ready'?`<a class="primary" href="${docs(P.id,P.revision)}">${ic('download')}下载 Word · R${P.revision}</a>`:draft()?(P.branch?'':btn('append','补充资料','btn','upload'))+btn('start','开始编制','primary','arrow'):s.phase==='error'?btn('resume','核对后续跑','primary'):pill(s.stage,'running')}</div></div><div class="tabs">${Object.entries(tabs).filter(([k])=>s.phase==='ready'?k!=='progress':!['read','review'].includes(k)&&(k!=='policy'||P.online)).map(v=>link(...v)).join('')}</div><div id="work"></div>`
 const work=$('#work')
 if(P.branch)work.insertAdjacentHTML('beforebegin',`<div class="hint bottom">原表更正 · ${e(A[P.branch.change.k].title)} 第 ${P.branch.change.row} 行第 ${P.branch.change.col} 列，${e(P.branch.change.old)} → ${e(P.branch.change.value)}。关联 ${P.branch.affected.length} 个专题，政策及范围变化时重新核查。 <a href="#projects/${P.branch.parent}/read">查看原稿</a></div>`)
 if(tab==='data'){
  const rest=P.needs.filter(n=>n.status!=='已定位')
  work.innerHTML=`<div class="split"><div class="stack"><div class="panel pad"><div class="between bottom"><h2>工程识别</h2>${pill(P.choice==='auto'?'自动识别':'已确认','ok')}</div><h3>${e(P.industry)}</h3><p class="sub">${e(P.locations.join('、')||'未识别省份')} · ${e(P.stages.join('、')||'阶段待核实')}</p><div class="tagset">${P.actions.map(a=>pill(a)).join('')}</div><p class="sub space boxtext">${e(P.brief)}</p>${P.related.length?'<p>关联行业　'+P.related.map(k=>H.profiles[k].label).join('、')+'</p>':''}<details class="space"><summary>查看识别依据</summary>${P.ranking.map(r=>`<p class="sub">${H.profiles[r.key].label} · ${r.score} 分<br>${e([...new Set([...r.title,...r.brief,...r.data])].join('、'))}</p>`).join('')}</details>${!P.branch&&draft()?`<div class="space"><select id="choice">${profiles(P.choice,'自动判断')}</select>${P.edition>=14?scope14():''}<div class="space">${btn('configure','确认类型并重排')}</div></div>`:''}</div><div class="panel pad"><h3>已上传文件</h3><div class="space boxtext scroll" style="max-height:300px">${P.sources.map(e).join('<br>')}</div></div></div>
  <div class="stack">${P.confirm||P.pending.length?`<div class="hint warning">${P.confirm?'识别结果不确定，请手动选定工程类型。':''}${P.pending.length?'有 '+P.pending.length+' 张表需要在章节方案中指定专题。':''}</div>`:''}<div class="panel pad"><div class="meter">${kv('已定位资料',P.needs.length-rest.length)}${kv('缺资料',rest.filter(x=>x.status==='缺资料').length)}${kv('字段或适用性待核',rest.filter(x=>x.status!=='缺资料').length)}</div></div><div class="panel list"><div><h2>资料清单</h2><p class="sub">按表名、字段和非空记录定位。点击表名可展开完整数据，缺项需结合工程范围确认。</p></div>${[...rest,...P.needs.filter(n=>n.status==='已定位')].map(n=>`<div><div class="between"><h3>${e(n.name)}</h3>${pill(n.status,n.status==='已定位'?'ok':'warning')}</div><p class="sub">${n.missing.length?'待核字段　'+e(n.missing.join('、')):'已找到　'+e(n.fields.join('、'))}</p>${P.edition>=14?need14(n):''}${chips(n.ids)}</div>`).join('')}</div></div></div>`
 }else if(tab==='plan'){
  work.innerHTML=`<div class="split"><nav class="panel pad sticky"><h2 class="bottom">目录 · ${P.outline.length+2} 章</h2>${P.pending.length?btn('jump:pending','待归类 '+P.pending.length,'outline'):''}${btn('jump:c0','0　概述','outline')}${P.outline.map(c=>btn('jump:c'+c.number,c.number+'　'+c.title,'outline')).join('')}${btn('jump:last',(P.outline.length+1)+'　综合评价结论','outline')}</nav><div class="stack">${P.pending.length?`<div id="pending" class="panel pad"><h2>待归类</h2>${P.pending.map(itemRow).join('')}</div>`:''}
  <div id="c0" class="panel pad"><h2>0　概述</h2><p class="sub">政策规划、工程背景、评价重点与技术依据</p></div>${P.outline.map(c=>`<div class="panel list" id="c${c.number}"><div><h2>${c.number}　${c.title}</h2></div>${P.plan.filter(g=>g.chapter===c.number).map(g=>`<section><h3>${e(g.code+'　'+g.title)}</h3><p class="sub">${e(H.topics[g.topic].method)}</p>${P.study?studyCard(g):''}${g.ids.map(itemRow).join('')}</section>`).join('')}</div>`).join('')}<div class="panel pad" id="last"><h2>${P.outline.length+1}　综合评价结论</h2><p class="sub">综合研判、评价边界及后续工作</p></div></div></div>`
 }else if(tab==='policy'){
  const a=P.online
  work.innerHTML=!a?no('开始编制后自动检索政府网站，核对标题、关键条款和适用日期。'):`<div class="panel pad bottom"><div class="meter">${kv('检索截止日期',a.cutoff)}${kv('已核验页面',a.sources.length)}${kv('目录线索',a.leads.length)}${kv('访问或核验失败',a.errors.length)}</div><p class="sub">检索词　${e(a.terms.join('、'))}</p></div><div class="panel list"><div><h2>核验来源</h2><p class="sub">仅表示页面标题和内容锚点通过匹配，法律效力、适用范围及地方要求仍需确认。</p></div>${a.sources.map((v,i)=>`<section><h3>〔${i+1}〕${external(v)}</h3><p class="sub">${e([v.agency,v.number,v.date,v.place].join('　'))}</p><p>${e(v.meaning)}</p><small>检索关联专题　${e(Object.entries(P.matches||{}).filter(([k,list])=>list.some(x=>x.key===v.id)).map(x=>x[0]).join('、')||'未匹配')}</small></section>`).join('')}</div>
  ${P.quality?.researchLog?.length?`<details class="panel pad space"><summary>二次追查与适用性筛选</summary>${P.quality.researchLog.map(x=>`<p>${e(x.code)} ${e(x.title)}　${e(x.state)} ${e(x.reason)}</p>`).join('')}</details>`:''}${['errors','excluded','leads'].map((key,i)=>`<details class="panel pad space"><summary>${['未通过核验','按日期排除','目录发现 · 不直接作为事实'][i]}（${a[key].length}）</summary>${a[key].map(v=>`<p class="space">${v.url?external(v):e(v.name)}　${e(v.reason||v.error||v.status)}</p>`).join('')}</details>`).join('')}`
 }else if(tab==='progress'){
  work.innerHTML=`<section class="panel pad"><div class="between bottom"><h2>${e(s.stage)}</h2>${badge(s)}</div>${progressBar(s)}<div class="between space"><span class="boxtext">${e(s.message)}</span><b>${s.count?'本阶段第 '+s.current+' / '+s.count+' 项':s.stage==='独立审查'||s.stage==='审后补写'||s.stage==='跨章核对'?'':s.done+' / '+s.total+' 项'}</b></div><p class="sub">${s.started?'开始于 '+stamp(s.started)+'　用时 '+duration(s.elapsed||Date.now()/1000-s.started):'确认资料和目录后开始编制'}</p></section>
  ${s.activity?flowCard(s):''}<div class="grid space"><div class="panel pad"><h3>政策检索及行业知识库</h3><p class="sub">${s.index?e(s.index.state)+' · '+s.index.paragraphs+' 个候选段落 · '+Object.keys(s.index.books).length+' 份同业范本':'待检索'}</p></div><div class="panel pad"><h3>本地分时编制</h3><p class="sub">逐行复算原始数据，按专题取证。对需要深入比较的问题单独论证，审查后只补写缺失的论点。</p></div></div>`
 }else if(!P.nodes){work.innerHTML=no('编制完成后可在此查看。')+link('progress','查看编制进度')}
 else if(tab==='read')readPage()
 else review()
}
function itemRow(k){
 const x=A[k]
 return `<div class="between space"><span>${anchor(k)} <small>${x.rows} 行</small></span>${!P.branch&&draft()?btn('assign:'+k,'调整专题','link'):''}</div>${chips(x.media)}`
}
function readPage(){
 let ch=P.nodes.filter(n=>n.level===1)
 if(!ch.some(x=>x.code===reader))reader='0'
 $('#work').innerHTML=`<div class="split"><nav class="panel pad sticky"><h2>原文审阅</h2><p class="sub bottom">正文修订会另存新版本</p>${ch.map(n=>btn('read:'+n.code,n.code+'　'+n.title,'outline '+(n.code===reader?'active':''))).join('')}<details class="space"><summary>历史稿下载</summary>${Array.from({length:P.revision},(_,i)=>`<p><a href="${docs(P.id,i+1)}">修订稿 R${i+1} · Word</a></p>`).join('')}</details></nav><div class="panel paper">${P.nodes.filter(n=>n.code.split('.')[0]===reader).map(n=>`<article id="s${n.code}"><div class="between"><h3>${e(n.code+'　'+n.title)}</h3><div>${P.study?btn('lineage:'+n.code,'查证','link'):''} ${n.proof?'':btn('edit:'+n.code,n.edited?'人工锁定 · 修订':'修订','link')}</div></div>${n.body.map((s,i)=>{const ref=n.citations?.find(a=>a.index===i);return `<p class="prose">${e(s)} ${ref?ref.keys.map((k,j)=>anchor(k,ref.labels[j],ref.rows[j])).join(' '):''}</p>`}).join('')}${n.assets.length?chips(n.assets):''}${n.ids.length||n.refs.length?`<details class="space"><summary>查看依据</summary>${chips(n.ids)}${P.online.sources.filter(v=>n.refs.includes(v.id)).map(v=>`<p>${external(v)}</p>`).join('')}</details>`:''}</article>`).join('')}</div></div>`
}
function sourceButtons(item){
 const rows=[...new Set(item.rows||[item.row])].filter(Boolean)
 const title=A[item.k]?.title||'原表'
 return `<div class="sourceRows">${anchor(item.k,title,rows[0])}
 <small>${rows.length} 行依据${item.columns?.length?' · 列 '+e(item.columns.join('、')):''}</small>
 ${rows.length>1?`<select aria-label="定位依据行">${rows.map(row=>opt(row,'第 '+row+' 行',rows[0])).join('')}</select><button class="link" data-row-source="${e(item.k)}">定位</button>`:''}</div>`
}
function focusPanel(key){
 const q=P.quality,w=q.work
 if(!w)return ''
 return `<div class="focusSummary"><span>全量核对 <b>${w.rows.toLocaleString()}</b> 行</span><span>直接分析 <b>${w.direct}</b> 张表</span><span>长表取证 <b>${w.batches}</b> 批</span><span>独立深化 <b>${q.decisions.filter(x=>x.completed).length}</b> 个专题</span></div>`
}
function casePanel(item){
 return `<div><div class="between"><h3>${btn('locate:'+item.code,item.code,'link')}　${e(item.title)}</h3>
 ${item.recheck?pill('修订后待复核','draft'):item.completed?pill('独立深化','ready'):pill('专题研判')}</div>
 <p class="boxtext">${e(item.question)}</p>
 ${reasoning(item)}${P.study?proof14(item.code):''}
 ${item.signals.map(v=>`<div class="signal"><b>${e(v.method)}</b><p>${e(v.text)}</p>${sourceButtons(v)}</div>`).join('')}
 <details><summary>分析方法与适用范围</summary>${item.cards.map(c=>`<p><b>${e(c.title)}</b>　${e(c.ask)}<br><small>${e(c.limit)}</small></p>`).join('')}${chips(item.ids)}</details></div>`
}
function advancedLog(key,rows){
 const log=$('#log')
 const paint=()=>{
  const term=$('#needle').value.trim()
  const filter=$('#narrow').value
  const list=rows.filter(v=>(!term||JSON.stringify(v).includes(term))&&(!filter||(filter==='gap'?
   v.recheck||Object.values(v.checks).includes(false):filter===(key==='decisions'?(v.completed?'deep':'basic'):v.status))))
  $('#matchCount').textContent=list.length+' 项'
  $('#selection').innerHTML=list.map(x=>key==='decisions'?casePanel(x):
  `<div><div class="between"><b>${P.nodes.some(v=>v.code===x.code)?btn('locate:'+x.code,x.code,'link'):e(x.code)}</b>${pill(x.status,x.status==='待核'?'draft':x.status==='保留'?'ready':'error')}</div>
  <p class="boxtext">${e(x.line)}</p><p class="sub boxtext">${e(x.why)}</p>${x.quote?`<details><summary>模型提出的对照摘录</summary><p class="boxtext">${e(x.quote)}</p></details>`:''}</div>`).join('')||no('没有匹配的项目')
 }
 const choices=key==='decisions'?[['deep','独立深化'],['basic','专题研判'],...(P.quality.semantics?[['gap','论证需复核']]:[])]:[['待核','待核'],['冲突','冲突'],['保留','保留']]
 log.innerHTML=`<div class="tools"><input type="search" id="needle" placeholder="输入关键词筛选" aria-label="检索复核记录"><select id="narrow" aria-label="筛选结果">${opt('','全部')+choices.map(z=>opt(...z)).join('')}</select><small id="matchCount"></small></div><section id="selection"></section>`
 $('#needle').oninput=paint
 $('#narrow').onchange=paint
 paint()
}
document.addEventListener('click',async ev=>{
 const a=ev.target.closest('[data-row-source]')
 if(a)try{await showItem(a.dataset.rowSource,a.parentNode.querySelector('select').value)}catch(err){message(err.message)}
})
function review(){
 const q=P.quality,retained=q.repairs.filter(x=>x.retained).length
 $('#work').innerHTML=`<div class="panel meter pad">${kv('待核提示',q.issues.length+(q.pendingReview?.length||0))}${kv('专题会审',q.reviewed)}${kv('跨章论证',q.links.length)}${kv('完整补写 / 触发',retained+' / '+q.repairs.length)}${kv('分项复算',q.checks)}</div>
 ${P.quality?.decision15?decisionSummary(P.quality.decision15):''}${P.receipts?history14():''}${focusPanel()}<div class="tabs" id="checks"></div><p class="sub bottom" id="auditTitle"></p><div class="panel list" id="log"></div>`
 auditList(P.study?'desk':q.decisions?'decisions':'issues')
}
function auditList(key){
 const labels={...(P.study?{desk:'争议处理',verdicts:'定向复核',changes:'修订与待办'}:{}),...(P.quality.decisions?{decisions:'专题依据',audits:'审查意见'}:{}),issues:'待核原句',links:'跨章证据',repairs:'审后补写',facets:'论证检查',stats:'复算',questions:'审查建议',trace:'原表定位',veto:'剔除记录'}
 const hints={desk:'先看可能影响结论的原句。保留说明会记录意见，不会清除原提示。',verdicts:'改写仅表示通过本轮复审，请以最新正文为准。',decisions:P.quality.semantics?'标签提示正文是否出现相关表述，不能代替专业审查。点击节号看正文，展开逐表分析可查列含义和原值。':'从专题问题查看实际采用的计算、原表行列和判断边界。',audits:'仅展示审查模型返回的意见。待核不等于错误，模型摘录请与原表核对。',issues:'以下原句需要人工确认。点击节号回到正文。',links:'点选两端表名核对原始行。同名对象仍须核对工况和时间。',repairs:'根据论证缺口回查原始记录。独立审查和入稿检查均通过后才标记为已入稿。',facets:'按文本线索检查各专题的论证环节，不代表结论正确。',stats:'点击表名查看计算依据。',trace:'数值命中原始行仍须核对对象、单位及时间。',veto:'保留首稿审查意见，修订时请对照原文。'}
 $('#checks').innerHTML=Object.entries(labels).map(([k,v])=>`<a data-do="audit:${k}" class="${k===key?'on':''}">${v}</a>`).join('')
 $('#auditTitle').textContent=hints[key]||''
 if(key==='desk')return issueDesk()
 if(key==='verdicts')return verdicts()
 if(key==='changes')return changeLog()
 const rows=key==='stats'?Object.entries(P.stats).flatMap(([k,v])=>v.map(x=>({...x,k}))):P[key]||P.quality[key]
 if(['decisions','audits'].includes(key))return advancedLog(key,rows)
 $('#log').innerHTML=rows.map(x=>`<div><div class="between"><div class="line">${x.code&&P.nodes.some(n=>n.code===x.code)?btn('locate:'+x.code,x.code,'link'):e(x.code)}<b>${e(x.object||'')}</b></div>${key==='repairs'?pill(x.retained?'已入稿':x.partial?'部分入稿':x.accepted?'未保留':'退回待核',x.retained?'ready':'draft'):''}<small>${e(x.reason||x.method||'')}</small></div>
 <p class="boxtext">${e(x.line||x.text||x.published||x.body||x.question)}</p>
 ${x.facets?Object.entries(x.facets).map(([l,t])=>pill(l+(t?'':'待核'),t?'ready':'draft')).join(' '):''}
 ${x.ends?`<div class="evidence">${x.ends.map(z=>anchor(z.k,'第 '+A[z.k].chapter+' 章 · '+A[z.k].title+'　行 '+z.row+' 列 '+z.col,z.row)).join(ic('arrow',16))}</div>`:''}
 ${x.cuts?.length?`<details><summary>查看退回原因</summary>${x.cuts.map(y=>`<p>${e(y.reason)}　${e(y.text)}</p>`).join('')}</details>`:''}
 ${x.k?sourceButtons(x):''}${x.links?chips(x.links.map(s=>s.k)):x.ids?chips(x.ids):''}</div>`).join('')||no('无此类记录')
}
async function showItem(id,row){
 const x=await api('item/'+P.id+'/'+id)
 const meta=P.quality?.semantics?.[id]
 const meanings=meta?`<details class="meaning"><summary>列含义与比较口径 · ${e(meta.domains.join('、')||'按原表核对')}</summary>
 <div class="scroll"><table><thead><tr><th>列</th><th>表头</th><th>识别用途</th><th>单位线索</th><th>数值行数</th></tr></thead>
 <tbody>${meta.columns.map(c=>`<tr><td>${c.column}</td><td>${e(c.name)}</td><td>${e(c.role)} ${e(c.denominator)}</td><td>${e(c.unit||'—')}</td><td>${c.numeric}</td></tr>`).join('')}</tbody></table></div></details>`:''
 popup(x.title,meanings+(P.edition>=14?difference14(x):'')+`<p class="sub bottom">${e(x.source)}　${e(x.topic)}　${x.anchor?'自动关联至 '+e(A[x.anchor].title):''}</p>`+(x.grid?`<div class="scroll" style="max-height:65vh"><table class="cells">${x.grid.map((v,i)=>`<tr class="${i+1===Number(row)?'mark':''}"><th>${i+1}</th>${v.map(c=>`<td>${e(c)}</td>`).join('')}</tr>`).join('')}</table></div>`:`<img class="pic" src="/ten/image/${P.id}/${id}" alt="${e(x.title)}"><p class="sub boxtext">${e(x.ocr||'')}</p>`),true)
 modal.querySelector('.mark')?.scrollIntoView({block:'center'})
}
async function execute(op,id,row){
 if(['keep','backcheck','findall','rule','library14','teach','sendlesson','approve','retire','lineage','branch','fork14','difference'].includes(op))return action14(op,id,row)
 if(op==='guide')return samples()
 if(op==='close')return modal.close()
 if(['new','append','book'].includes(op))return upload(op)
 if(op==='submit')return submit(id)
 if(op==='item')return showItem(id,row)
 if(op==='jump')return document.getElementById(id).scrollIntoView({block:'start'})
 if(op==='read'||op==='locate'){
  history.replaceState(null,'','#projects/'+P.id+'/read/'+id)
  reader=id.split('.')[0]
  if(!P.nodes.some(n=>n.code===reader))reader='0'
  if(tab!=='read'){tab='read';project()}else readPage()
  document.getElementById('s'+id)?.scrollIntoView({block:'start'})
  return
 }
 if(op==='audit')return auditList(id)
 if(op==='assign')return popup('调整专题',`<p class="bottom">${e(A[id].title)}</p><select id="assign">${Object.keys(H.topics).map(k=>opt(k,k,A[id].topic)).join('')}</select> ${btn('configure:'+id,'保存并重排','primary')}`)
 if(op==='configure'){
  const moves={...P.moves}
  if(id)moves[id]=$('#assign').value
  await api('configure/'+P.id,{choice:id?P.choice:$('#choice').value||'auto',moves,scope:id?P.scope:[...document.querySelectorAll('.scope14 input:checked')].map(t=>t.value)})
 }else if(op==='start'){
  if(P.confirm||P.pending.length)throw Error('请先核对工程类型及待归类的表格')
  const gaps=P.needs.filter(n=>n.status!=='已定位')
  return popup('确认编制范围',`<h3>${e(P.name)}</h3><p>${P.items.length} 项资料，${P.plan.length} 个专题。启动后锁定本次输入。</p><p class="hint warning space bottom">${gaps.length} 项资料或字段待核。缺失的证据不能用作结论。${e(gaps.map(n=>n.name).join('、'))}</p><label>政策截止日　<input type="date" id="day" value="${P.cutoff||H.today}" max="${H.today}"></label><div class="space">${btn('begin','联网核验并开始编制','primary','arrow')}</div>`)
 }else if(['begin','resume'].includes(op)){
  await api('start/'+P.id,{cutoff:$('#day')?.value||P.cutoff});modal.close()
  if(tab!=='progress'){location.hash='projects/'+P.id+'/progress';return}
 }else if(op==='edit'){
  const n=P.nodes.find(x=>x.code===id)
  return popup(n.code+'　'+n.title,`<textarea id="body" rows="13">${e(n.body.join('\n'))}</textarea><p class="sub bottom">保留来源、单位和条件，新增数值需要原始依据。</p>${btn('save:'+id,'保存修订','primary')}`,true)
 }else if(op==='save'){
  await api('edit/'+P.id,{code:id,body:$('#body').value,revision:P.revision})
 }
 modal.close();await route()
 if(op==='save')document.getElementById('s'+id)?.scrollIntoView({block:'start'})
}
document.addEventListener('click',async ev=>{
 const b=ev.target.closest('[data-do]');if(!b)return
 b.disabled=true
 try{await execute(...b.dataset.do.split(':'))}catch(err){message(err.message)}finally{b.disabled=false}
})
async function route(){
 const version=++serial
 clearTimeout(timer);modal.close()
 const [k='projects',id,key]=location.hash.slice(1).split('/')
 if(!['projects','library'].includes(k)){location.replace('#projects');return}
 const mode=navNames[k]?k:'projects'
 try{
 const [nextHome,nextProject]=await Promise.all([api('home'),mode==='projects'&&id?api('view/'+id):null])
 if(version!==serial)return
 H=nextHome
 P=nextProject
 frame(mode)
 if(P){
  A=Object.fromEntries(P.items.map(x=>[x.id,x]))
  tab=tabs[key]?key:({running:'progress',error:'progress',ready:'read',draft:'data'})[P.status.phase]
  if(tab==='read'&&location.hash.split('/')[3])reader=location.hash.split('/')[3].split('.')[0]
  project()
  const [, , ,at,line]=location.hash.split('/')
  if(tab==='read'&&at)document.getElementById('s'+at)?.scrollIntoView()
  if(tab==='data'&&at&&A[at])await showItem(at,line)
 }else await ({projects:home,library})[mode]()
 if(mode==='projects'&&(!P||P.status.phase==='running'))scheduleRefresh()
 }catch(err){main.innerHTML=no(err.message)+'<a href="#projects">返回项目工作台</a>'}
}
function scheduleRefresh(){
 timer=setTimeout(refresh,P||H.projects.some(x=>x.status.phase==='running')?5000:15000)
}
async function refresh(){
 const v=serial
 try{
 if(P){
  const s=await api('status/'+P.id)
  if(v!==serial)return
  if(P.status.phase!==s.phase||tab==='policy'&&!P.online&&s.index)return route()
  P.status=s;if(tab==='progress'&&!modal.open)project()
 }else{
  const next=await api('home')
  if(v!==serial)return
  if(JSON.stringify(H.projects)!==JSON.stringify(next.projects)){
   H=next
   frame('projects')
   $('.filterbar .pill').textContent=H.projects.length
  }
  if($('#results'))projectList()
 }
 scheduleRefresh()
 }catch(err){if(v===serial){message(err.message);scheduleRefresh()}}
}
window.addEventListener('hashchange',()=>{scrollTo(0,0);reader='0';route()})
route()
