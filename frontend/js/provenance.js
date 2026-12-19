import { $, esc, api, message, id, sources, projectId, projectLink, linkProject, shortDate, download, list } from './api.js'

const select=$('#project'), form=$('#register'), errorBox=form.querySelector('.error')
let version=0
function row(s) {
  const values=[
    esc(s.source_no || s.source_id),esc(s.name),esc(s.category),esc(s.source_origin),
    `<span class="badge">${esc(s.license_type)}</span>`,
    (s.architecture_respected?'已核验 · ':'待核验 · ')+esc(s.architecture_respect_note),
    s.ai_generated ? (s.ai_labeled?'已标识':'待核验') : '非 AI 素材'
  ]
  const headings=['编号','名称','类别','来源出处','许可证','历史原貌核验','AI 标识']
  return '<tr>'+values.map((v,i)=>`<td data-title="${headings[i]}"><div>${v}</div></td>`).join('')+'</tr>'
}
async function load() {
  const current=++version
  const pid=select.value
  message(null)
  message(null,errorBox)
  $('#saved').textContent=''
  $('#entries').replaceChildren()
  $('#exports').replaceChildren()
  $('#total').textContent='正在读取…'
  form.querySelector('button').disabled=true
  try {
    const data=await api('/projects/'+id(pid))
    if (current!==version) return
    history.replaceState(null,'',projectLink('provenance',pid))
    linkProject(pid)
    $('#total').textContent='登记素材 · '+data.sources.length+' 项'
    $('#entries').innerHTML=data.sources.map(row).join('')
    $('#exports').innerHTML=Object.entries({csv:'CSV（Excel 直开）',md:'Markdown',pdf:'PDF'}).map(
      ([ext,name])=>download(sources(pid)+'/export.'+ext,'导出 '+name)).join('')
    form.querySelector('button').disabled=false
  } catch (error) { if (current===version) message(error) }
}
async function audits() {
  try {
    const data=await api('/audits')
    const rows=Array.isArray(data)?data:data.audits ?? data.items
    $('#audit').innerHTML=rows.slice(0,8).map(a=>`<li>
      <span class="badge ${a.passed?'':'blocked'}">${a.passed?'通过':'拦截'}</span>
      ${a.action==='generate'?'生成图案':'登记素材'}<time>${esc(shortDate(a.created_at))}</time>
      <p>${esc(a.detail)}</p></li>`).join('') || '暂无记录'
  } catch (error) { message(error) }
}
select.onchange=()=>{ form.reset(); load() }
form.oninput=()=>{
  $('#saved').textContent=''
  message(form.license_type.value==='未授权' ? '红线拦截 · 未授权第三方素材不能登记。' : null,errorBox)
}
form.onsubmit=async event=>{
  event.preventDefault()
  const data=Object.fromEntries(new FormData(form))
  data.ai_generated=data.ai_generated==='true'
  if (data.ai_generated && data.license_type!=='未授权') data.license_type='AI辅助生成(已加标识)'
  select.disabled=form.querySelector('button').disabled=true
  try {
    await api('/projects/'+id(select.value)+'/sources',data)
    form.reset()
    await load()
    $('#saved').textContent='素材已登记'
  } catch (error) { message(error,errorBox) }
  finally { select.disabled=form.querySelector('button').disabled=false }
  await audits()
}
api('/projects').then(result=>{
  const projects=list(result)
  if (!projects.length) throw Error('暂无项目，请先到文创工坊生成图案。')
  select.innerHTML=projects.map(p=>`<option value="${esc(p.project_id)}">${esc(p.theme_name)} · ${esc(shortDate(p.created_at))}</option>`).join('')
  if (projectId()) {
    select.value=projectId()
    if (!select.value) throw Error('该项目不存在，请重新选择。')
  }
  load()
}).catch(error=>message(error))
audits()
