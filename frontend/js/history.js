import { $, esc, api, message, id, projectLink, list, shortDate, palettes, icon, download } from './api.js'

api('/projects').then(result=>{
  let featured=false
  $('#featured').onclick=()=>{
    featured=!featured
    $('#featured').setAttribute('aria-pressed',featured)
    $('#featured').textContent=featured?'查看全部':'仅看精选'
    render()
  }
  function render(){
  const projects=list(result).filter(p=>!featured || p.is_preset)
  $('#count').textContent='共 '+projects.length+' 个项目'
  $('#archive').innerHTML=projects.map(p=>`<article class="sheet record">
    <div class="cover"><img loading="lazy" src="/api/v1/patterns/${id(p.project_id)}-linework/thumb.jpg" alt="${esc(p.theme_name)}线描"></div>
    <div class="sectionTitle"><h2>${esc(p.theme_name)}</h2><span class="badge ${p.compliance_passed?'':'blocked'}">${p.compliance_passed?'合规通过':'待核验'}</span></div>
    <time>${esc(shortDate(p.created_at))}</time>
    <p>${esc(palettes[p.palette]?.[0])} · ${esc(p.pattern_count)} 套图案 · ${esc(p.source_count)} 项素材</p>
    <div class="actions"><a class="btn primary" href="${projectLink('index',p.project_id)}">进入打样工作台 ${icon('next')}</a>
    <a class="btn" href="${projectLink('provenance',p.project_id)}">素材来源表</a>
    ${download('/api/v1/patterns/'+id(p.project_id)+'-linework/bundle.zip','线描 ZIP')}</div>
  </article>`).join('') || '<a class="btn" href="index.html">前往工坊创作</a>'
  }
  render()
}).catch(error=>message(error))
