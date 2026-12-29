'use strict'
function scope14(){
 return `<div class="scope14 space"><b>重点评价阶段</b><p class="sub">留空按资料识别。更改后会更新各专题研究问题。</p>${['前期选址','施工','运行','改扩建','退役'].map(s=>`<label><input type="checkbox" value="${s}" ${P.scope?.includes(s)?'checked':''}> ${s}</label>`).join('')}</div>`
}
function need14(n){
 const parts=P.plan.filter(g=>g.topic===n.name)
 const name=parts.map(g=>g.code).join('、')||n.name
 if(n.status==='已定位')return '<small>可分析 · 仍须确认数据口径</small>'
 const important=/评价标准|敏感目标|影响分析|风险|规模|预测/.test(n.name)
 return `<p>${important?'影响关键判断':'需补证'} · ${e(name)}</p><p class="sub">建议提供《${e(n.name)}》Excel，首行示例　${e(n.fields.join(' ｜ '))}。<br>用于核对　${e(H.topics[n.name].method)}</p>`
}
function decisionSummary(data){
 const count=a=>Object.entries(a).map(([k,v])=>e(k)+' '+v).join('　')
 const paths=Object.entries(P.study).sort((a,b)=>b[1].priority-a[1].priority)
 return `<details class="study14"><summary>研判依据　${count(data.risks)} · ${Object.keys(data.links).length} 个跨表对象</summary>
 <p>按风险分配复核。关键专题先独立质疑，其他专题先核对方法边界。点击节号回到正文。</p>
 <p>按列核对单位　${count(P.quality.units15.counts)}</p>
 <small>以明确标出单位的列为准。同值不能证明对象一致，换算、汇总或未标单位的列需另查。</small>
 ${P.quality.units15.review.map(v=>`<p><a href="#projects/${P.id}/read/${e(v.code)}">${e(v.code)}　${e(v.measure)}</a>　${e(v.line)}<br>${v.candidates.map(x=>anchor(x.k,x.subject+' · 第 '+x.row+' 行第 '+x.col+' 列（'+x.unit+'）',x.row)).join('　')}</p>`).join('')}
 <p>逐句分类　${count(data.roles)} <small>根据文字线索归类，仅供筛查。</small></p>
 <p>同业公开案例 ${data.cases.length} 份，导入案例 ${data.imported} 份，审核经验 ${data.experience} 条。只参考结构和方法。</p>
 ${data.cases.map(c=>`<p>${external(c)}　${e(c.steps.join(' → '))}</p>`).join('')}
 <p><a href="#library/logic">查阅行文逻辑 ↗</a></p>
 ${paths.map(([k,m])=>`<p><a href="#projects/${P.id}/read/${e(k)}">${e(k)}　${e(m.title)}</a>　${pill(m.risk)} ${e(m.route)}<br>${e(m.objectives[0])}</p>`).join('')}</details>`
}
function studyCard(g){
 const m=P.study?.[g.code]||P.quality?.mandates?.[g.code]
 if(!m)return ''
 if(m.route)return `<details class="study14"><summary>${e(m.risk)}专题 · ${e(m.route)}　查看研究问题与原表</summary>
 <p><b>${e(m.objectives[0])}</b></p><p>${e(m.objectives[1])}</p>
 <p>需核实　${e(m.conditions[0])}</p><p>判断边界　${e(m.counter[0])}</p>
 ${m.independent&&m.risk==='关键'?`<p>先验质疑　${e(m.independent.risk)}</p><p>查证办法　${e(m.independent.test)}</p>`:''}
 <small>${m.tests.length} 项复算 · ${m.pack.length} 条候选依据 · 同名对象仍需核对工况</small>
 ${m.pack.map(v=>`<p>${anchor(v.k,v.subject+' · 第 '+v.row+' 行',v.row)}　${e(v.tags.join('、'))}<br>${e(v.text)}</p>`).join('')}</details>`
 return `<details class="study14"><summary>研究问题与需要核实的依据</summary>
 ${m.objectives.map((v,i)=>`<p>${e(v)}<br><small>核查　${e(m.conditions[i])}</small></p>`).join('')}
 <p class="sub">反向核查　${e(m.counter.join(' '))}</p>
 ${m.independent?`<p>先验质疑　${e(m.independent.risk)}</p><p>查证办法　${e(m.independent.test)}</p>`:''}
 <small>${m.tests.length} 项核算 · ${m.depends.length} 份候选关联资料</small></details>`
}
function history14(){
 const a=P.receipts
 if(!a)return ''
 return `<details class="study14"><summary>编制记录　${a.stages.length} 个阶段 · ${a.roles.length} 类职责 · ${a.fresh?'独立新建':'原表修订'} · ${a.failures.length} 次中断</summary>
 <p>27B 模型按 ${a.gpuLayers} 层配置，单路运行。下列记录为最后一次执行，任务完成仅表示已产出结果。审查意见仍需核对。</p>
 ${a.failures.map(x=>`<p>${e(x.role)} · ${e(x.key)}　${e(x.reason)}</p>`).join('')}
 ${a.stages.map((s,i)=>`<details><summary>${i+1}　${e(s.name)} · ${s.records.length} 项</summary>
 <p>${s.roles.map(e).join('、')}</p>
 ${s.records.map(t=>`<div class="event14"><b>${e(t.role)}</b><span>${e(t.tool)} · ${e(t.key)}</span><small>${e(t.state)}　${e(t.seconds)} 秒</small></div>`).join('')}</details>`).join('')}</details>`
}
function flowCard(s){
 const a=s.activity
 if(!a)return ''
 const tasks=a.recent.filter(t=>t.state!=='执行中').slice(-5).reverse()
 return `<details open class="panel pad space"><summary>任务记录　${a.count} 项已执行</summary><p class="sub">执行记录只说明任务进度，争议和依据见质量复核。</p>
 ${tasks.map(t=>`<div class="event14"><b>${e(t.role)}</b><span>${e(t.tool)} · ${e(t.key)}</span><small>${t.state==='失败'?e(t.reason):e(t.seconds)+' 秒'}</small></div>`).join('')}</details>`
}
function evidence14(list){
 return list.map(s=>s.policy?external(s):`<div class="citation14">${sourceButtons({...s,columns:s.columns||s.cols})}
 ${s.formula?`<p>${e(s.formula)}</p>`:s.calc==null?'':`<p class="sub">${e(P.stats[s.k][s.calc].formula||P.stats[s.k][s.calc].method)}</p>`}</div>`).join('')
}
function proof14(code){
 const idx=P.quality.mandates?.[code]
 if(!idx)return ''
 return studyCard({code})
}
function issueDesk(){
 const q=P.quality
 const rows=[...(q.pendingReview||[]),...q.issues].map((v,i)=>({...v,number:i,kind:v.match||'需复核',done:v.claim&&q.manual[v.claim]?.action==='保留并说明'}))
 const unresolved=new Set((q.disputes||[]).filter(a=>a.initial==='冲突').flatMap(a=>a.published))
 const risk=v=>unresolved.has(v.claim)||/矛盾|相反|不符|误用|错误|无依据|冲突|未对应|待查论证/.test(v.reason)
 rows.sort((a,b)=>Number(risk(b))-Number(risk(a)))
 $('#log').innerHTML=`<div class="tools"><input type="search" id="iTerm" aria-label="检索原句" placeholder="节号、对象或核查原因"><select id="iKind" aria-label="证据类型">${opt('','全部线索')+opt('risk','优先核对')+opt('record','已记录意见')+[...new Set(rows.map(v=>v.kind))].map(k=>opt(k,k)).join('')}</select><small id="iCount"></small></div>
 <div class="desk14"><div class="list14"></div><section id="claimText"></section><section id="evidence14"></section></div>`
 let version=0
 const show=async v=>{
  const request=++version
  const note=q.manual[v.claim]
  const actions=q.arbitrations.filter(z=>z.line===v.line)
  const proposal=actions.find(z=>z.result==='待核'&&z.suggestion)
  const node=P.nodes.find(n=>n.code===v.code)
  $('#claimText').innerHTML=`<h3>${node?btn('locate:'+v.code,v.code,'link'):e(v.code)}　${e(node?.title)}</h3>
   <p class="claim14">${e(v.line)}</p><p class="warn14">${e(v.reason)}</p>
   ${proposal?`<h3>备选措辞</h3><p>${e(proposal.suggestion)}</p>${node.edited||node.proof?'':btn('rule:'+v.claim+':'+proposal.code,'采纳并锁定本节')}`:''}
   ${note?`<div class="hint">${e(note.action)}　${e(note.note)}</div>`:''}
   ${v.claim?`<textarea id="memo14" aria-label="复核说明" rows="3" maxlength="500" placeholder="写明保留理由或需要补查的依据"></textarea><div class="tools">${btn('keep:'+v.claim,'保留并说明','primary')}${btn('backcheck:'+v.claim,'退回补证')}${btn('findall:'+v.claim,'全项目回查')}</div>`:''}`
  $('#evidence14').innerHTML='<h3>查证依据</h3>'
  const claim=v.claim?(await api('claims/'+P.id+'?code='+v.code+'&revision='+P.revision))[v.claim]:null
  if(request!==version||!$('#evidence14'))return
  const refs=note?.action==='重新定位'?note.sources:claim?.sources||[]
  $('#evidence14').innerHTML+=`<p class="sub">${e(claim?.kind||'请结合原表复核')}。候选行仅供核对，需另查对象和时段。</p>${evidence14(refs)}
  ${actions.map(x=>`<p>${e(x.why)}</p>${x.lookup?`<details><summary>查阅复审依据</summary><p class="boxtext">${e(x.lookup)}</p></details>`:''}`).join('')}
  ${node?.ids.length?`<details open><summary>本节资料</summary>${chips(node.ids)}</details>`:''}`
 }
 const paint=()=>{
  const key=$('#iKind').value,word=$('#iTerm').value.trim()
  const set=rows.filter(v=>(!key||(key==='risk'?risk(v):key==='record'?q.manual[v.claim]:v.kind===key))&&[v.line,v.code,v.reason].join(' ').includes(word))
  $('#iCount').textContent=set.length+' 项'
  $('.list14').innerHTML=set.map((v,i)=>`<button data-i="${i}"><b>${e(v.code)} · ${e(q.manual[v.claim]?.action||v.kind)}</b><span>${e(v.line.slice(0,64))}</span></button>`).join('')||no('没有匹配项')
  $('.list14').onclick=ev=>{
   const item=ev.target.closest('[data-i]')
   if(!item)return
   $('.list14 .selected')?.classList.remove('selected')
   item.classList.add('selected')
   show(set[Number(item.dataset.i)]).catch(err=>message(err.message))
  }
  $('#claimText').innerHTML=$('#evidence14').innerHTML=''
  version++
  $('.list14 button')?.click()
 }
 $('#iTerm').oninput=paint
 $('#iKind').onchange=paint
 paint()
}
function changeLog(){
 const q=P.quality
 $('#log').innerHTML=`<div class="between"><div><h3>修订与待办</h3><p class="sub">接受或保存修订后，该节进入人工锁定。更正原值会新建项目，旧稿仍可下载。</p></div>${btn('branch','更正原表')}${btn('teach','提炼核查经验')}</div>
 ${q.revisit.map(v=>`<div>${btn('locate:'+v.code,v.code,'link')}　${e(v.reason)}<p>${e(v.proposal?.join(' '))}</p></div>`).join('')}
 ${q.history.slice().reverse().map(v=>`<div><b>${e(v.action)}　${e(v.code||'')}</b> <small>${e(v.time)}</small><p>${e(v.note||'')}</p>${v.before?`<details><summary>查看修改前后</summary><del>${e(v.before.join(' '))}</del><p>${e(v.after.join(' '))}</p></details>`:''}
 ${v.affected?`<small>关联专题　${e(v.affected.join('、'))}</small>`:''}</div>`).join('')||no('尚无人工修订')}`
}
function verdicts(){
 const q=P.quality
 const info=(q.disputes||[]).map(x=>`<div class="space"><b>${e(x.origin)} · ${e(x.kind)} · ${e(x.state)}</b><p>${e(x.line)}</p><p class="sub">${e(x.initial)}初判　${e(x.why)}</p>${[...x.published,...x.revisedAt].map(u=>btn('locate:'+u.split('/')[0],'查看入稿段落 '+u.split('/')[0],'link')).join('')}</div>`).join('')
 $('#log').innerHTML=`<details class="pad"><summary>全部初审争议与终稿去向（${q.disputes?.length||0}）</summary>${info}</details>`+q.arbitrations.map(x=>`<div><b>${e(x.code)} · ${e(x.result)}</b><p>${e(x.line)}</p><p class="sub">${e(x.why)}</p>
 ${x.replacement?'<p>改为　'+e(x.replacement)+'</p>':''}${evidence14(x.evidence)}
 ${x.lookup?`<details><summary>定向回查原行</summary><p class="boxtext">${e(x.lookup)}</p></details>`:''}</div>`).join('')||no('无单独裁决项')
}
async function methodDesk(){
 const data=await api('experience')
 popup('核查经验 · 人工审核',`<p class="hint">请核实已去除项目名称、原始数值和个案判断。发布后仅用于同业同专题新任务，撤销不修改旧稿。</p>
 ${data.rows.slice().reverse().map(x=>`<div class="space">${pill(x.state)}　${e(H.profiles[x.profile].label)} · ${e(x.topic)}<p>${e(x.body)}</p><p class="sub">${e(x.note)}</p>
 ${x.state==='撤销'?'':`<input id="reason${x.id}" placeholder="填写审核或撤销理由">${x.state==='候选'?btn('approve:'+x.id,'审核发布'):''}${btn('retire:'+x.id,'撤销')}`}</div>`).join('')||no('暂无经验。可在项目的质量复核中提炼。')}`,true)
}
function difference14(x){
 if(x.kind!=='table'||x.grid.length<3)return ''
 const columns=x.grid[0].map((s,i)=>i&&/（[^）]+）$/.test(s)?opt(i+1,s):'').join('')
 if(!columns)return ''
 return `<details class="meaning"><summary>核算两行差值</summary>
 <p class="sub">选择首列可唯一区分的两个对象。需自行核对其工况与时段是否可比。</p>
 <div class="tools"><select id="metric14">${columns}</select><label>第 <input type="number" min="2" value="2" id="left14"> 行</label> 减 <label>第 <input type="number" min="2" value="3" id="right14"> 行</label>${btn('difference:'+x.id,'复算')}</div><p id="result14" role="status"></p></details>`
}
async function action14(op,id,row){
 if(op==='difference'){
  const result=$('#result14')
  result.textContent=''
  const query=new URLSearchParams({k:id,col:$('#metric14').value,left:$('#left14').value,right:$('#right14').value})
  try{
   const x=await api('difference/'+P.id+'?'+query)
   result.textContent=x.label+'　'+x.left+' − '+x.right+'　'+x.inputs.map(v=>v.value).join(' − ')+' = '+x.result+' '+x.unit
  }catch(err){result.textContent=err.message}
  return
 }
 if(op==='library14')return methodDesk()
 if(['approve','retire'].includes(op)){
  await api('experience',{id,action:op==='approve'?'发布':'撤销',note:$('#reason'+id).value})
  return methodDesk()
 }
 if(op==='teach')return popup('提炼核查经验',`<p class="sub">只提交通用的核查方法和适用条件，严禁录入项目名称、人员或实测数据。</p>
 <select id="lesson">${[...new Set(P.plan.map(g=>g.topic))].map(t=>opt(t,t)).join('')}</select>
 <textarea id="lessonText" maxlength="160" rows="4" placeholder="需要核查的口径、常见误判和查证方法"></textarea>${btn('sendlesson','提交到专业方法待审区','primary')}`)
 if(op==='sendlesson'){
  await api('propose/'+P.id,{topic:$('#lesson').value,body:$('#lessonText').value})
  modal.close();message('已记录，审核发布后才可用于新任务');return
 }
 if(op==='lineage'){
  const data=await api('claims/'+P.id+'?code='+id+'&revision='+P.revision)
  return popup('本节证据 · '+id,Object.values(data).map(x=>`<div class="space">${pill(x.kind)}　${e(x.status)}<p>${e(x.line)}</p>${evidence14(x.sources)}</div>`).join('')||no('结构标题，请查看下级小节'),true)
 }
 if(op==='branch'){
  popup('更正原表并创建修订项目',`<p class="sub">选择一处原始数值。系统会重算关联专题并核查全文，原稿和人工锁定内容保留。</p>
  <select id="source14">${P.items.filter(x=>x.kind==='table').map(x=>opt(x.id,x.title,id)).join('')}</select>
  <div class="space tools"><label>行 <input id="r14" type="number" min="2" value="2"></label><label>列 <input id="c14" type="number" min="1" value="1"></label></div>
  <p id="old14" class="hint space"></p><p><input id="new14" placeholder="更正后的单元格内容"></p>${btn('fork14','保存为新项目','primary')}`)
  const preview=async()=>{
   const k=$('#source14').value,x=await api('item/'+P.id+'/'+k)
   const i=Number($('#r14').value),j=Number($('#c14').value)
   $('#old14').textContent='原值　'+(x.grid[i-1]?.[j-1]??'超出范围')+'　·　关联专题 '+Object.entries(P.quality.mandates).filter(([,m])=>[...m.ids,...m.depends].includes(k)).map(([c])=>c).join('、')
  }
  for(const sel of ['#source14','#r14','#c14'])$(sel).onchange=()=>preview().catch(x=>message(x.message))
  return preview()
 }
 if(op==='fork14'){
  const a=await api('fork/'+P.id,{revision:P.revision,k:$('#source14').value,row:$('#r14').value,col:$('#c14').value,value:$('#new14').value})
  modal.close();location.hash='projects/'+a.id+'/plan';return
 }
 await api('decide/'+P.id,{revision:P.revision,claim:id,action:{keep:'保留并说明',backcheck:'退回补证',findall:'重新定位',rule:'采纳'}[op],origin:row,note:$('#memo14')?.value||''})
 modal.close();await route()
}
