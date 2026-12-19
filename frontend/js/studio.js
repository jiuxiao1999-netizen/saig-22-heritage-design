import { $, esc, icon, palettes, api, message, id, patterns, projectId, projectLink, linkProject, download, list } from './api.js'

const streets = {
  lihuangpi:['黎黄陂路','保留砖墙、拱窗与街巷尺度','M2 42H74M7 41V19L19 9L30 19V41M4 19L19 6L32 18H51L61 10L72 19M31 21H69V41M53 21V41M4 30H72M12 27v-5a3 3 0 0 1 6 0v5m3 0v-5a3 3 0 0 1 6 0v5M15 41v-5a4 4 0 0 1 8 0v5M35 24h5v3h-5Zm9 0h5v3h-5Zm14 0h6v3h-6ZM35 34v5m6-5v5m6-5v5m11-5v5m6-5v5'],
  bagong:['巴公房子','保留转角轮廓与连续红砖立面','M2 42H74M5 41V18L30 7Q38 4 46 7L71 18V41M3 16L30 4Q38 1 46 4L73 16M30 7V41M46 7V41M5 27L30 19H46L71 27M5 35L30 30H46L71 35M10 19v5m6-7v5m7-8v6m11-9v5m8-5v5m12-2v6m6-3v5m6-3v5M10 29v4m6-6v4m7-6v5m11-7v4m8-4v4m12-2v5m6-3v4m6-2v4M34 41v-4a4 4 0 0 1 8 0v4'],
  jianghanguan:['江汉关','保留钟楼、柱廊与对称中轴','M2 42H74M5 39H71M8 39V25H68V39M5 25L11 21H65L71 25M28 21V10H48V21M26 10L38 3L50 10ZM38 3V0M42 15.5a4 4 0 1 1-8 0 4 4 0 1 1 8 0M38 13v3h2M14 28v11m6-11v11m6-11v11m6-11v11m6-11v11m6-11v11m6-11v11m6-11v11m6-11v11']
}
const products = {postcard:'明信片',tote_bag:'帆布袋',magnet:'冰箱贴'}
const form = $('#compose'), custom = $('#custom'), guide = $('#guides')
let activeKey, palette, project, selected, product='postcard', guided=true, mockup=false
let projects=[], presets=[], revision=0
$('.controls').open = !matchMedia('(max-width: 800px)').matches
$('#streets').innerHTML = Object.entries(streets).map(([key,[name,,path]])=>`
  <button type="button" data-key="${key}"><svg viewBox="0 0 76 46" aria-hidden="true"><path d="${path}"/></svg>${name}</button>`).join('')
$('#palettes').innerHTML = Object.entries(palettes).map(([key,[name,...colors]])=>`
  <button type="button" data-color="${key}"><span>${colors.map(color=>`<b style="background:${color}"></b>`).join('')}</span>${name}</button>`).join('')
$('#products').innerHTML = Object.entries(products).map(([key,name])=>`
  <button type="button" data-product="${key}">${icon(key)}${name}</button>`).join('')

function press(attribute,value) {
  document.querySelectorAll('[data-'+attribute+']').forEach(button=>{
    button.setAttribute('aria-pressed',button.dataset[attribute]===value)
  })
}
function chooseColor(key) {
  palette = Object.hasOwn(palettes,key) ? key : 'terracotta'
  press('color', palette)
  $('#summary').textContent = palettes[palette][0]
}
function chooseStreet(key) {
  activeKey=Object.hasOwn(streets,key) ? key : null
  press('key',activeKey)
  const meta = presets.find(p=>(p.theme_key ?? p.key)===key)
  const era = meta?.era ?? meta?.year ?? meta?.period ?? meta?.built_year
  const note = meta?.heritage_note ?? meta?.respect_note ?? streets[activeKey]?.[1] ?? '以实地资料核对建筑年代和原貌'
  $('#heritage').textContent = [era,note].filter(Boolean).join(' · ')
}
function render(data) {
  project=data
  const p=data.project
  chooseStreet(p.theme_key)
  custom.value=activeKey ? '' : p.theme_name
  form.style_note.value=p.style_note || ''
  chooseColor(p.palette)
  $('#projectName').textContent=p.theme_name
  $('#galleryInfo').textContent=palettes[palette][0]+' · '+data.patterns.length+' 套图案'
  linkProject(p.project_id)
  history.replaceState(null,'',projectLink('index',p.project_id))
  $('#gallery').innerHTML=data.patterns.map((pattern,i)=>{
    const name=pattern.style_name
    const path=patterns(pattern)
    return `<article class="art sheet">
      <button type="button" data-art="${i}">
        <span class="print"><img src="${path}/thumb.jpg" alt="${esc(p.theme_name+' · '+name)}"><span class="tick">${icon('check')}</span></span>
        <strong>${esc(name)}</strong><span class="description">${esc(pattern.description)}</span>
      </button>
      <div class="actions">${download(path+'/preview.png','高清 PNG')}${download(path+'/bundle.zip','印刷包 ZIP')}</div>
    </article>`
  }).join('')
  $('#sourceSummary').innerHTML=`<div><strong>关联素材 · ${data.sources.length} 项</strong>
    <p>${data.sources.slice(0,3).map(s=>esc(s.name)).join('、')}</p></div>
    <a class="btn" href="${projectLink('provenance',p.project_id)}">素材来源表 ${icon('next')}</a>`
  select(0)
}
function select(index) {
  selected=project.patterns[index]
  press('art',String(index))
  $('#proof').hidden=false
  proof()
}
let proofRevision=0
function proof() {
  const current=++proofRevision
  press('product',product)
  const name=products[product]
  const spec=selected.print_specs[product]
  const rows=[
    ['成品尺寸',spec.width_mm+' × '+spec.height_mm+' mm'],
    ['四边出血',spec.bleed_mm+' mm'],
    ['含出血尺寸',spec.total_width_mm+' × '+spec.total_height_mm+' mm'],
    ['安全区','裁切线内 '+spec.safe_mm+' mm'],
    [spec.dpi+' DPI',spec.width_px+' × '+spec.height_px+' px'],
    ['印刷文件','300 DPI 图案 + 矢量裁切标'],
    ['材质与工艺',spec.craft],
    ['AI 标识',selected.ai_label?'显式图标 + 隐式元数据':'待核验']
  ]
  const path=patterns(selected), base=path+'/products/'+product
  $('#mockup').setAttribute('aria-pressed',mockup)
  guide.setAttribute('aria-checked',!mockup && guided)
  guide.textContent=mockup?'显示辅助线':guided?'显示辅助线':'纯净打样稿'
  $('.legend').style.visibility=!mockup && guided?'visible':'hidden'
  $('#sample').src=mockup ? base+'/sample.jpg' : base+'/screen.jpg?guides='+Number(guided)
  const photo=$('#photo')
  photo.hidden=!mockup
  if (mockup) {
    photo.textContent='正在用 Nano Banana 3 渲染商业实拍效果图…'
    api(base.slice(7)+'/render',{}).then(result=>{
      if(current!==proofRevision) return
      if(!result.ready) throw Error()
      $('#sample').src=base+'/photo.png'
      photo.innerHTML=download(base+'/photo.png','下载 AI 实拍效果图','primary')
    }).catch(()=>{
      if(current!==proofRevision) return
      photo.innerHTML='当前为本地样机 · <button type="button">重试 AI 实拍渲染</button>'
      photo.querySelector('button').onclick=proof
    })
  }
  $('#sample').alt=name+' · '+selected.style_name+' · '+(mockup?'实物效果':guide.textContent)
  $('#spec').innerHTML=`<h3>${name} <small>${esc(selected.style_name)}</small></h3>
    <dl>${rows.map(([k,v])=>`<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>
    ${download(base+'/print.pdf','下载带出血印刷 PDF','primary')}
    ${download(base+'/preview.png?guides=0','下载 300 DPI 打样 PNG')}
    ${download(path+'/bundle.zip','打包全套 3 产品 + 素材表 ZIP')}`
}
$('#mockup').onclick=()=>{ mockup=!mockup; proof() }
guide.onclick=()=>{ guided=mockup || !guided; mockup=false; proof() }
$('#zoom').onclick=()=>{
  $('#viewer img').src=$('#sample').src.replace('/screen.jpg?', '/preview.png?').replace('/sample.jpg','/mockup.png')
  $('#viewer').showModal()
}
$('#gallery').onclick=event=>{
  const button=event.target.closest('[data-art]')
  if (!button) return
  select(Number(button.dataset.art))
  $('#proof').scrollIntoView({block:'start'})
}
$('#products').onclick=event=>{
  const button=event.target.closest('[data-product]')
  if (button) { product=button.dataset.product; proof() }
}
$('#palettes').onclick=event=>{
  const button=event.target.closest('[data-color]')
  if (button) chooseColor(button.dataset.color)
}
custom.oninput=()=>{ revision++; chooseStreet(null); message(null,form.querySelector('.error')) }
async function openProject(key,requested) {
  const current=++revision
  message(null)
  message(null,form.querySelector('.error'))
  if (key) { custom.value=''; chooseStreet(key) }
  const preset=projects.find(p=>p.is_preset && p.theme_key===key)
  const target=requested || preset?.project_id
  if (!target) { $('#galleryInfo').textContent='选择色盘后生成图案'; return }
  try {
    const data=await api('/projects/'+id(target))
    if (revision===current) render(data)
  } catch (error) { if (revision===current) message(error) }
}
$('#streets').onclick=event=>{
  const button=event.target.closest('[data-key]')
  if (button) openProject(button.dataset.key)
}
form.onsubmit=async event=>{
  event.preventDefault()
  const errorBox=form.querySelector('.error')
  const name=custom.value.trim() || streets[activeKey]?.[0]
  if (!name) return message('请选择经典老街或输入主题名',errorBox)
  const current=++revision
  message(null,errorBox)
  message(null)
  for (const el of form.elements) el.disabled=true
  $('#generate').textContent='正在生成图案…'
  try {
    const data=await api('/projects/generate',{theme_name:name,theme_key:activeKey,palette,style_note:form.style_note.value.trim() || null})
    if (current!==revision) return
    render(data)
    const count=data.sources.filter(s=>s.source_origin.includes('实时生成')).length
    $('#galleryInfo').textContent=count===3?'Nano Banana 3 · 已生成 3 套':('实时生成 '+count+' 套 · 本地回退 '+(3-count)+' 套')
    if (matchMedia('(max-width: 800px)').matches) $('.controls').open=false
    $('#projectName').scrollIntoView({block:'nearest'})
  } catch (error) {
    message(error,errorBox)
    errorBox.scrollIntoView({block:'nearest'})
  } finally {
    for (const el of form.elements) el.disabled=false
    $('#generate').innerHTML=icon('spark')+'生成 3 套文创图案'
  }
}
chooseColor('terracotta')
chooseStreet('lihuangpi')
Promise.all([api('/projects'),api('/presets')]).then(([all,meta])=>{
  projects=list(all)
  const themes=meta.themes ?? meta.presets ?? meta.preset_themes ?? meta
  presets=Array.isArray(themes) ? themes : Object.entries(themes).map(([key,value])=>({key,...value}))
  if (!revision) openProject('lihuangpi',projectId())
}).catch(error=>message(error))
