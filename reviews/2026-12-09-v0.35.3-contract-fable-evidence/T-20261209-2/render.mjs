// Render a Markdown file with micromark (CommonMark, + GFM if available), HTML passed through, as GitHub's cmark-gfm would structure it.
import {readFileSync} from 'node:fs'
const base = '/workspace/web/img-website/node_modules/'
const {micromark} = await import(base + 'micromark/index.js')
let ext = [], hext = []
try { const g = await import(base + 'micromark-extension-gfm/index.js'); ext=[g.gfm()]; hext=[g.gfmHtml()] } catch (e) {}
const src = readFileSync(process.argv[2], 'utf8')
console.log(micromark(src, {allowDangerousHtml: true, extensions: ext, htmlExtensions: hext}))
