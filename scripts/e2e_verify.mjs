import { browser, root } from './build_pdf.mjs'
import { mkdir, readFile } from 'node:fs/promises'
import assert from 'node:assert/strict'
import path from 'node:path'

const target=new URL(process.env.E2E_URL || 'http://127.0.0.1:8763')
const out=process.env.E2E_SCREENSHOTS || path.join(root,'deliverables/screenshots')
const errors=[]
async function verify(chrome,mobile) {
  const context=await chrome.newContext({
    viewport: mobile ? {width:390,height:844} : {width:1440,height:900},
    deviceScaleFactor:mobile?3:2,isMobile:mobile,hasTouch:mobile,
    acceptDownloads:true,locale:'zh-CN',serviceWorkers:'block'
  })
  const page=await context.newPage()
  page.setDefaultTimeout(45000)
  const $=selector=>page.locator(selector)
  const waitFor=async selector=>$(selector).first().waitFor()
  const isBlock=response=>response.status()===400 && response.request().method()==='POST'
    && /\/(generate|sources)$/.test(response.url())
  page.on('pageerror',error=>errors.push(error.message))
  page.on('console',event=>{
    if (event.type()==='error' && !(/Failed to load resource.*400/.test(event.text())
        && /\/(generate|sources)$/.test(event.location().url))) errors.push(event.text())
  })
  page.on('response',response=>{
    if (response.status()>=400 && !isBlock(response)) errors.push(response.status()+' '+response.url())
  })
  await context.route('**/*',route=>{
    const url=new URL(route.request().url())
    if (url.origin===target.origin || url.protocol==='data:') return route.continue()
    errors.push('站外请求 '+url.origin)
    return route.abort()
  })
  async function validate() {
    const problems=await page.evaluate(async()=>{
      await document.fonts.ready
      const issues=[]
      for (const img of document.images) {
        if (!img.hasAttribute('src') && !img.getClientRects().length) continue
        img.loading='eager'
        if (!img.complete) {
          await new Promise(resolve=>{
            const done=()=>{ img.removeEventListener('load',done); img.removeEventListener('error',done); resolve() }
            img.addEventListener('load',done,{once:true})
            img.addEventListener('error',done,{once:true})
            setTimeout(done,20000)
          })
        }
        try { await img.decode() } catch { issues.push('破图 '+img.src) }
        if(!img.naturalWidth) issues.push('空图 '+img.src)
      }
      if (document.documentElement.scrollWidth>innerWidth) issues.push('页面溢出')
      for(const el of document.querySelectorAll('button,a,select,input,textarea,summary')) {
        const r=el.getBoundingClientRect()
        if (!r.width && !r.height) continue
        if (r.width<44 || r.height<44 || r.left<-.5 || r.right>innerWidth+.5)
          issues.push(el.outerHTML.slice(0,95)+' '+[r.x,r.width,r.height])
        if(el.href && new URL(el.href).origin!==location.origin) issues.push('外链 '+el.href)
      }
      return issues
    })
    assert.deepEqual(problems,[])
    assert.deepEqual(errors,[])
  }
  async function shot(name,fullPage=false) {
    await validate()
    await page.screenshot({path:path.join(out,name+'.png'),fullPage,animations:'disabled'})
  }
  async function download(selector) {
    const [file]=await Promise.all([page.waitForEvent('download'),$(selector).click()])
    assert.equal(await file.failure(),null)
    return readFile(await file.path())
  }
  async function blocked(selector,form) {
    const [result]=await Promise.all([page.waitForResponse(isBlock),$(selector).click()])
    assert.equal(result.status(),400)
    await waitFor(form+' .error:not([hidden])')
    assert.match(await $(form+' .error').textContent(),/红线拦截.*400/)
  }
  const details='#compose'
  const open=async()=>{ if (!(await $(details).isVisible())) await $('.controls summary').click() }
  const ready=async()=>{
    await waitFor('#gallery .art')
    assert.equal(await $('.art').count(),3)
    await waitFor('#health.badge')
  }
  await page.goto(new URL('index.html',target).href)
  await ready()
  await shot(mobile?'05-mobile-studio':'01-studio-light',mobile)
  await $('#theme').click()
  await page.reload()
  await ready()
  assert.equal(await $('html').getAttribute('data-theme'),'dark')
  if (!mobile) await shot('02-studio-dark')
  await $('#theme').click()
  await open()
  for (const [key,name] of [['bagong','巴公房子'],['jianghanguan','江汉关'],['lihuangpi','黎黄陂路']]) {
    await $('[data-key="'+key+'"]').click()
    await page.waitForFunction(name=>document.querySelector('#projectName').textContent===name,name)
    assert.equal(await $('.art').count(),3)
    await validate()
  }
  const name=mobile?'平和打包厂':'咸安坊'
  await $('#custom').fill(name)
  await $('[data-color="celadon"]').click()
  await $('textarea').fill('恶搞历史建筑')
  await blocked('#generate',details)
  await $('textarea').fill('保留砖墙与拱窗')
  const [created]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/generate')),$('#generate').click()])
  assert.equal(created.status(),201)
  const pid=(await created.json()).project.project_id
  await page.waitForURL('**/index.html?project='+pid)
  await ready()
  assert.equal(await $('#projectName').textContent(),name)
  await validate()
  const art=await download('.art:first-child a[download]:first-child')
  assert.equal(art.toString('ascii',1,4),'PNG')
  for(const i of [1,2,0]) {
    await $('[data-art="'+i+'"]').click()
    assert.equal(await $('[data-art="'+i+'"]').getAttribute('aria-pressed'),'true')
    await validate()
  }
  for (const [key,w,h] of [['postcard',154,106],['tote_bag',330,370],['magnet',76,56]]) {
    await $('[data-product="'+key+'"]').click()
    await validate()
    assert((await $('#spec').innerText()).includes(w+' × '+h+' mm'))
    if(!mobile && key==='postcard') {
      await $('#proof').evaluate(el=>el.scrollIntoView())
      await shot('03-prepress-bleed')
    }
    const guided=await $('#sample').screenshot()
    for (const state of [0,1]) {
      await $('#guides').click()
      await validate()
      assert((await $('#sample').getAttribute('src')).endsWith('/'+key+'/preview.png?guides='+state))
      if (!state) assert(!guided.equals(await $('#sample').screenshot()),'辅助线未变化')
    }
    await $('#mockup').click()
    await validate()
    await $('#mockup').click()
    const pdf=(await download('#spec a[href$=".pdf"]')).toString('latin1')
    assert(pdf.startsWith('%PDF-') && pdf.includes('%%EOF'))
    const bleed=key==='tote_bag'?5:3
    for (const [box,inset] of [['MediaBox',-10],['BleedBox',0],['TrimBox',bleed]]) {
      const raw=pdf.split('/'+box)[1]?.match(/^\s*\[([\d. ]+)\]/)
      assert(raw,box)
      const [left,bottom,right,top]=raw[1].trim().split(/\s+/).map(v=>Number(v)*25.4/72)
      assert(Math.abs(right-left-w+2*inset)<=.1 && Math.abs(top-bottom-h+2*inset)<=.1,box)
    }
    assert(pdf.includes('/AI-Generated (true)'))
    const png=await download('#spec a[href$="guides=0"]')
    assert.equal(png.readUInt32BE(16),Math.round(w*300/25.4))
    assert.equal(png.readUInt32BE(20),Math.round(h*300/25.4))
    assert(png.includes('tEXt'))
  }
  const zip=await download('#spec a[href$=".zip"]')
  assert.equal(zip.readUInt32LE(0),0x04034b50)
  for (const product of ['postcard','tote_bag','magnet']) {
    for (const name of ['preview.png','print.pdf']) assert(zip.includes(product+'/'+name))
  }
  for (const fmt of ['csv','md','pdf']) assert(zip.includes('sources.'+fmt))
  await $('#sourceSummary a').click()
  await waitFor('tbody tr')
  await waitFor('#audit li')
  assert.equal(await $('#project').inputValue(),pid)
  if(!mobile) await shot('04-provenance',true)
  await validate()
  for(const fmt of ['csv','md','pdf']) {
    const file=await download('#exports a[href$=".'+fmt+'"]')
    assert(file.length>100)
    if(fmt==='csv') assert.equal(file.subarray(0,3).toString('hex'),'efbbbf')
    if(fmt==='pdf') assert(file.toString('latin1').startsWith('%PDF-'))
    if(fmt==='md') assert(file.toString().includes('|'))
  }
  const count=await $('tbody tr').count()
  for(const [field,value] of Object.entries({name:'拱窗草稿',category:'自绘线稿',source_origin:'工作室自绘',architecture_respect_note:'按原有窗格比例绘制'}))
    await $('[name="'+field+'"]').fill(value)
  await $('[name=license_type]').selectOption('未授权')
  await blocked('#register button','#register')
  assert.equal(await $('tbody tr').count(),count)
  await $('[name=license_type]').selectOption('自有原创')
  await $('#register button').click()
  await waitFor('#saved:not(:empty)')
  assert.equal(await $('tbody tr').count(),count+1)
  await validate()
  await $('[data-page=history]').click()
  await waitFor('#archive article')
  if(!mobile) await shot('06-history')
  await validate()
  await $('#archive a[href="index.html?project='+pid+'"]').click()
  await ready()
  assert.equal(await $('#projectName').textContent(),name)
  await validate()
  await context.close()
  console.log('PASS',mobile?'390×844':'1440×900')
}
await mkdir(out,{recursive:true})
const chrome=await browser()
try {
  for (const mobile of [false,true]) await verify(chrome,mobile)
  assert.deepEqual(errors,[])
} finally {await chrome.close()}
