#!/usr/bin/env python3
"""Verify publication parity, link scope, and retired-content removal."""
from pathlib import Path
from html.parser import HTMLParser
import json,re
from pypdf import PdfReader
ROOT=Path(__file__).resolve().parents[1]
data=json.loads((ROOT/'catalog/prompts.json').read_text())
class Page(HTMLParser):
 def __init__(self):super().__init__();self.current=None;self.in_text=False;self.card_texts={};self.prompts={};self.ids=[];self.links=[];self.texts=[]
 def handle_starttag(self,t,a):
  a=dict(a)
  if a.get('id'):self.ids.append(a['id'])
  if t=='a':self.links.append(a.get('href',''))
  if t=='details' and 'prompt-card' in (a.get('class') or ''):self.current=a.get('id');self.prompts[self.current]='';self.card_texts[self.current]=''
  if t=='p' and a.get('class')=='prompt-text':self.in_text=True
 def handle_endtag(self,t):
  if t=='p':self.in_text=False
  if t=='details':self.current=None
 def handle_data(self,s):
  self.texts.append(s)
  if self.current:self.card_texts[self.current]+=s
  if self.in_text and self.current:self.prompts[self.current]+=s
APPROVED={'https://github.com/1102tools-dev/federal-contracting-mcps','https://tango.makegov.com/','https://tango.makegov.com/subscriptions/pricing/','https://kthq.org/','https://www.youtube.com/@WhatAmericaBuysTV','https://www.youtube.com/@WhatAmericaBuysTV/shorts','https://www.youtube.com/shorts/4BIOd2eQ87I','https://www.youtube.com/shorts/XVEnGz1Z5MU','https://www.youtube.com/shorts/TK3ydatqaIk','https://www.youtube.com/shorts/1WANBgXzxDo','https://www.war.gov/News/Contracts/'}
# The prompt library lives at /prompts (site/prompts.html) since Dec 12, 2026; the homepage keeps the MCP cards and the PDF guide.
home_html=(ROOT/'site/index.html').read_text();prompts_html=(ROOT/'site/prompts.html').read_text()
page=Page();page.feed(home_html)
lib=Page();lib.feed(prompts_html)
assert len(page.ids)==len(set(page.ids)),'duplicate HTML IDs'
assert len(lib.ids)==len(set(lib.ids)),'duplicate HTML IDs on /prompts'
assert not page.prompts,'prompt cards belong on /prompts, not the homepage'
assert len(lib.prompts)==len(data['prompts'])
for p in data['prompts']:assert lib.prompts[p['id']]==p['text'],p['id']
for sec in data['sections']:assert sec['id'] in lib.ids,sec['id']
# Old homepage links (/#prompts) forward to /prompts; the homepage has no prompts section.
assert '<section id="guide"' not in home_html and 'id="prompts"' not in home_html,'homepage must not hold a prompts or guide section'
assert "if(h==='prompts'){location.replace('/prompts')" in home_html,'homepage must forward #prompts to /prompts'
# The nav's PDF guide link (#guide) lands on the hero's PDF strip.
assert re.search(r'<a class="bulk-dl-strip guide-strip" id="guide" href="/downloads/1102tools-prompt-guide\.pdf',home_html),'hero PDF strip must carry id="guide"'
# Old /#<prompt or task id> links forward to /prompts: the homepage script lists every id, each exists on /prompts and none on the homepage.
anchors=json.loads(re.search(r'var ids=(\[.*?\]);',home_html).group(1))
assert set(anchors)=={p['id'] for p in data['prompts']}|{sec['id'] for sec in data['sections']},'redirect list out of date'
for a in anchors:assert a in lib.ids and a not in page.ids,a
assert "location.replace('/prompts'+location.hash)" in home_html
def ld(html):return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',html,re.S).group(1))
structured=ld(home_html)
items=next(x for x in structured['@graph'] if x['@type']=='CollectionPage')['mainEntity']['itemListElement']
for x in items:assert x['item']['url'].startswith('https://1102tools.com/prompts#') and x['item']['url'].split('#')[-1] in lib.ids,x['item']['url']
for x in ld(prompts_html)['mainEntity']['itemListElement']:assert x['url'].startswith('https://1102tools.com/prompts#') and x['url'].split('#')[-1] in lib.ids,x['url']
assert len(ld(prompts_html)['mainEntity']['itemListElement'])==len(data['prompts'])
descriptions={x['item']['url'].split('#')[-1]:x['item']['description'] for x in items}
assert set(descriptions)=={p['id'] for p in data['prompts']}
for p in data['prompts']:
 if p.get('requires_local_full_sam'):
  label='This prompt needs the Local full SAM.gov edition for live API or detailed certification/integrity fields.'
  assert label in lib.card_texts[p['id']] and label in descriptions[p['id']],p['id']
 if p.get('sam_edition_note'):
  assert p['sam_edition_note'] in lib.card_texts[p['id']] and p['sam_edition_note'] in descriptions[p['id']],p['id']
 assert p['text'] in descriptions[p['id']],p['id']
def check_site_link(name,link,here):
 # Same-site links must land on an id that exists: #x on this page, /#x on the homepage, /prompts#x on the library.
 if link.startswith('#'):assert link[1:] in here.ids,(name,link)
 if link.startswith('/#'):assert link[2:] in page.ids,(name,link)
 if link.startswith('/prompts'):assert link.split('#')[0]=='/prompts' and ('#' not in link or link.split('#')[1] in lib.ids),(name,link)
for name,pg in (('index.html',page),('prompts.html',lib)):
 for link in pg.links:
  check_site_link(name,link,pg)
  if link.startswith('https://'):assert link in APPROVED or link in {url for s in data['servers'] for url in s.get('directories',{}).values() if url} or link in {s['demo'] for s in data['servers'] if s.get('demo')} or link.startswith(('https://github.com/1102tools-dev/federal-contracting-prompts','https://github.com/1102tools-dev/federal-contracting-mcps')),(name,link)
  else:assert link.startswith(('#','/')),(name,link)
# The homepage no longer links to /prompts (James's call, Dec 12, 2026); the page is reached from server pages and GitHub.
# One page per server under /mcp/, each linked from its card.
server_files=sorted((ROOT/'site/mcp').glob('*.html'))
assert len(server_files)==len(data['servers']),'one page per server'
directory_urls={url for s in data['servers'] for url in s.get('directories',{}).values() if url}
server_texts=[]
for f in server_files:
 sp=Page();sp.feed(f.read_text());server_texts.append(''.join(sp.texts))
 assert len(sp.ids)==len(set(sp.ids)),f.name
 for link in sp.links:
  if link.startswith('https://'):assert link in APPROVED or link in directory_urls or re.fullmatch(r'https://[a-z-]+\.1102tools\.com/privacy',link) or link.startswith(('https://github.com/1102tools-dev/federal-contracting-prompts','https://github.com/1102tools-dev/federal-contracting-mcps')),(f.name,link)
  else:assert link.startswith(('#','/')),(f.name,link)
  check_site_link(f.name,link,sp)
  if link.startswith('/mcp/'):assert (ROOT/'site'/(link[1:]+'.html')).exists(),(f.name,link)
for link in page.links+lib.links:
 if link.startswith('/mcp/'):assert (ROOT/'site'/(link.split('#')[0][1:]+'.html')).exists(),link
assert len({l.split('#')[0] for l in page.links if l.startswith('/mcp/')})==len(data['servers']),'each card links to its server page'
normalize=lambda s:re.sub(r'\s+','',s)
readme=(ROOT/'readme.md').read_text()
blocks=re.findall(r'```text\n(.*?)```',readme,re.S)
assert len(blocks)==len(data['prompts'])
for p,b in zip(data['prompts'],blocks):assert normalize(p['text'])==normalize(b),p['id']
assert '(https://1102tools.com/prompts)' in readme and 'https://1102tools.com/#prompts' not in readme
# llms.txt points AIs at the library and the homepage; every 1102tools.com anchor it uses must exist.
llms=(ROOT/'site/llms.txt').read_text()
assert '[Prompt library](https://1102tools.com/prompts)' in llms
for target,anchor in re.findall(r'https://1102tools\.com(/prompts|/)#([A-Za-z0-9-]+)',llms):assert anchor in (lib.ids if target=='/prompts' else page.ids),(target,anchor)
assert '<loc>https://1102tools.com/prompts</loc>' in (ROOT/'site/sitemap.xml').read_text()
assert '/prompts' in json.loads((ROOT/'catalog/lastmod.json').read_text())
redirects=(ROOT/'site/_redirects').read_text()
assert '/examples /prompts 302' in redirects and '/examples.html /prompts 302' in redirects and '/#prompts' not in redirects
pdf=PdfReader(ROOT/'docs/1102tools-mcp-prompt-guide.pdf')
text='\n'.join(p.extract_text() for p in pdf.pages)
for p in data['prompts']:
 if p['in_pdf']:assert normalize(p['text']) in normalize(text),'PDF missing '+p['id']
 else:assert p['title'] not in text,'online-only prompt in print'
for page_ in pdf.pages:
 for annotation in page_.get('/Annots',[]):
  action=annotation.get_object().get('/A')
  if action and action.get('/URI'):
   url=str(action['/URI']);assert url == 'https://1102tools.com/#mcps' or url.startswith(('https://github.com/1102tools-dev/federal-contracting-prompts','https://github.com/1102tools-dev/federal-contracting-mcps')),url
for forbidden in ['universal-setup','agent-setup','federal-contracting-agents','federal-contracting-skills','August 2026','124 TOOLS','every pattern run live','plain English','one click','recommended']:
 assert forbidden.lower() not in (text+'\n'+readme+'\n'+''.join(page.texts)+'\n'+''.join(lib.texts)+'\n'+''.join(server_texts)).lower(),forbidden
assert data==json.loads((ROOT/'site/prompts.json').read_text())
assert (ROOT/'docs/1102tools-mcp-prompt-guide.pdf').read_bytes()==(ROOT/'site/downloads/1102tools-prompt-guide.pdf').read_bytes()
print(f'PASS: {len(data["prompts"])} README/web prompts (/prompts); {sum(p["in_pdf"] for p in data["prompts"])} complete PDF prompts; approved links; no retired offerings; duplicate-free anchors;',len(pdf.pages),'PDF pages.')
