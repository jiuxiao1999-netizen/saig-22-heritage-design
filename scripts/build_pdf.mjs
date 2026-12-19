import { createRequire } from 'node:module'
import { existsSync, readdirSync } from 'node:fs'
import { mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import assert from 'node:assert/strict'

export const root = fileURLToPath(new URL('../', import.meta.url))
export async function browser() {
  const require = createRequire(import.meta.url)
  const parent = path.dirname(root)
  const paths = [root, ...readdirSync(parent, {withFileTypes:true})
    .filter(entry=>entry.isDirectory() && !entry.name.startsWith('.')).map(entry=>path.join(parent,entry.name))]
  const { chromium } = require(require.resolve('playwright-core',{paths}))
  const executablePath = [process.env.CHROME_BIN,chromium.executablePath(),
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/google-chrome','/usr/bin/chromium']
    .find(item=>item && existsSync(item))
  return chromium.launch({headless:true,executablePath})
}

export async function render() {
  const chrome=await browser()
  try {
    const page=await chrome.newPage()
    await page.goto(pathToFileURL(path.join(root,'docs/DELIVERY_ONEPAGER.html')).href)
    await page.emulateMedia({media:'print'})
    await page.evaluate(()=>document.fonts.ready)
    const pdf=await page.pdf({format:'A4',printBackground:true,preferCSSPageSize:true})
    const doc=pdf.toString('latin1')
    assert.equal(doc.match(/\/Type\s*\/Page\b/g)?.length,1,'必须恰好一页')
    const box=doc.match(/\/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)/)
    assert(box && Math.abs(+box[1]-595.28)<1 && Math.abs(+box[2]-841.89)<1,'必须为 A4')
    return pdf
  } finally { await chrome.close() }
}
if (process.argv[1] && path.resolve(process.argv[1])===fileURLToPath(import.meta.url)) {
  const pdf=await render()
  const dest=path.join(root,'deliverables')
  await mkdir(dest,{recursive:true})
  await writeFile(path.join(dest,'SAIG_22_一页交付说明.pdf'),pdf)
  console.log('PASS · 1 页 A4 ·',pdf.length,'bytes')
}
