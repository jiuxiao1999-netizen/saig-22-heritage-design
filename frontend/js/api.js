export const $ = selector => document.querySelector(selector)
export const esc = value => String(value ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';')
export const id = encodeURIComponent
export const projectId = () => new URLSearchParams(location.search).get('project')
export const shortDate = value => {
  const date = new Date(value)
  return Number.isNaN(+date) ? '—' : date.toLocaleString('zh-CN', { hour12:false, dateStyle:'medium', timeStyle:'short' })
}
export const patterns = pattern => '/api/v1/patterns/' + id(pattern.pattern_id)
export const sources = project => '/api/v1/projects/' + id(project) + '/sources'
export const projectLink = (page, project) => page + '.html?project=' + id(project)
export const list = result => Array.isArray(result) ? result : result.projects ?? result.items ?? []
export const palettes = {
  terracotta: ['红砖赤陶','#c44f32','#f4b654','#fff1d5','#193d42'],
  celadon: ['晨雾青瓷','#327669','#89b696','#fff2d3','#103d40'],
  indigo: ['江城靛蓝','#182f50','#285887','#96b7c5','#fcf0d6'],
  ochre: ['民国赭金','#ac592d','#eaa02d','#fff1cd','#42322e']
}
const shapes = {
  sun:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
  moon:'M21 14A9.5 9.5 0 0 1 10 3a9.5 9.5 0 1 0 11 11Z',
  tools:'M3 7h4m4 0h10M3 17h10m4 0h4M7 4h4v6H7ZM13 14h4v6h-4Z',
  spark:'M10 4Q10 12 2 13Q10 14 10 22Q11 14 19 13Q11 12 10 4ZM18 2v6m-3-3h6',
  shield:'M12 2l8 3v6q0 7-8 11-8-4-8-11V5ZM8 12l3 3 5-6',
  crop:'M6 2v16h16M2 6h16v16M10 10h4v4h-4Z',
  zoom:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6M7 10h6m-3-3v6',
  plus:'M5 12h14m-7-7v14',
  down:'M12 2v13m-5-5 5 5 5-5M4 15v5h16v-5',
  box:'M3 7l9-5 9 5v10l-9 5-9-5ZM3 7l9 5 9-5m-9 5v10M7.5 4.5l9 5',
  check:'M4 12l5 5L20 6',
  next:'M4 12h16m-6-6 6 6-6 6',
  postcard:'M2 5h20v14H2ZM13 8v8M5 11h5m-5 3h4M16 8h3v3h-3Z',
  tote_bag:'M4 7h16l1 14H3ZM8 10V6a4 4 0 0 1 8 0v4',
  magnet:'M4 4h5v10a3 3 0 0 0 6 0V4h5v10a8 8 0 0 1-16 0ZM4 9h5m6 0h5'
}
export const icon = name => `<svg class="icon" aria-hidden="true" viewBox="0 0 24 24"><path d="${shapes[name]}"/></svg>`
export const download = (href, label, klass='') => `<a class="btn ${klass}" download href="${href}">${icon(href.endsWith('zip') ? 'box':'down')}${label}</a>`
export function message(error, target=$('#warning')) {
  target.hidden = !error
  target.textContent = error?.message ?? error ?? ''
}
export async function api(path, data) {
  const response = await fetch('/api/v1'+path, {
    ...(data ? {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)} : {}),
    signal:AbortSignal.timeout(data ? 95000 : 50000)
  })
  const result = await response.json().catch(()=>({}))
  if (!response.ok) {
    const reason = result.detail?.detail ?? result.detail ?? result.message
    throw new Error((response.status===400 ? '红线拦截 · ' : '') + response.status + '  ' +
      (typeof reason==='string' ? reason : '请检查输入或稍后重试'))
  }
  return result
}
const pages = {index:'文创工坊',provenance:'素材来源表',history:'历史方案库'}
const current = location.pathname.split('/').pop().split('.')[0] || 'index'
$('#mast').innerHTML = `<div class="wrap">
<a href="index.html" class="brand"><svg viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="6" fill="currentColor"/><g stroke="var(--stamp)" fill="none" stroke-width="1.7"><path d="M6 6H34V34H6ZM10 10h9v6h-9ZM14.5 10v10m-5 0H20m-10 3h1m2 0h1m2 0h1m2 0h1m-6 2v5m-4-3h9m-10 3h11M23 10v14l4-3M26 11l2 4M31 10v7q0 9-9 13m6-7 3 7"/></g></svg>墨以 · 老街文创</a>
<nav>${Object.entries(pages).map(([page,name])=>`<a data-page="${page}" href="${page}.html" ${current===page?'aria-current="page"':''}>${name}</a>`).join('')}</nav>
<div class="utilities"><span id="health">连接中</span><button id="theme"></button></div></div>`
export function linkProject(project) {
  for (const page of ['index','provenance']) {
    document.querySelector('[data-page="'+page+'"]').href = projectLink(page,project)
  }
}
document.querySelectorAll('[data-icon]').forEach(node=>node.outerHTML=icon(node.dataset.icon))
const theme = $('#theme'), root = document.documentElement
function refresh() {
  const dark = root.dataset.theme === 'dark'
  theme.title = theme.ariaLabel = dark ? '切换至纸墨工坊 Light' : '切换至暗夜画室 Dark'
  theme.innerHTML = icon(dark?'sun':'moon') + '<span>'+(dark?'暗夜画室':'纸墨工坊')+'</span>'
}
refresh()
theme.onclick = () => {
  root.dataset.theme = root.dataset.theme==='dark' ? 'light' : 'dark'
  try { localStorage.setItem('moyi.theme',root.dataset.theme) } catch {}
  refresh()
}
api('/health').then(result=>{
  if (result.status!=='ok' || !result.db_ready) throw Error()
  $('#health').textContent=result.ai_ready?'Nano Banana 3 · 实时生图就绪':'离线精选引擎'
  $('#health').className='badge'
}).catch(()=>$('#health').textContent='服务离线')
