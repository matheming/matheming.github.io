from pathlib import Path
import re,subprocess,json,sys,tempfile,concurrent.futures
import shutil
from atlas import PAGE
s=PAGE.read_text()
test=r"""
<script>
let checks=[];
function report(msg){
 if(parent!==window)parent.postMessage(msg,'*');
 document.documentElement.dataset.result=msg;
}
function check(test,s){if(!test)throw Error(s);checks.push(s)}
try{
 check(nodes.length>=863 && edges.length>=5790,'data')
 $('en').click();check(document.documentElement.lang==='en' && $('topic').options[1].textContent.includes('Classical') && $('listTab').innerText.trim()==='Papers','English')
 check(!/[一-龥]/.test(typeName(current)) && !/[一-龥]/.test(typeName(DB.find(p=>p.pre))),'type labels')
 check(document.documentElement.scrollWidth<=innerWidth,'width '+innerWidth+'/'+document.documentElement.scrollWidth)
 let qt=$('query');qt.value='Hong 2021';qt.oninput()
 const saved=current;check(current.t==='Review on ranking and selection: A new perspective','search')
 $('listTab').click();$('zh').click();check(current===saved&&qt.value==='Hong 2021'&&$('list').innerText.includes('图谱内'),'state')
 $('reset').click();$('en').click();$('scope').value='cn';applyScope()
 check($('list').innerText.includes('Chinese journal')&&/[一-龥]/.test(current.t)&&/[一-龥]/.test(current.j),'Chinese original')
 $('reset').click();$('mapTab').click();$('jOpen').click();check($('jr').open&&$('jRank').innerText.includes('Operations Research')&&$('jInfo').innerText.includes('journals'),'journals')
 $('jLang').value='zh';recalcJ();check(jTotal>0&&/[一-龥]/.test($('jRank').innerText),'Chinese journals')
 $('jrClose').click();$('export').click();check($('summary').innerText.includes('papers'),'export');$('download').close()
 $('about').click();check($('help').innerText.includes('Reading the atlas'),'guide');$('help').close()
 $('editGS').click();check($('gsForm').innerText.includes('Save count'),'Scholar');$('gsForm').close()
 check(!/[一-龥]/.test($('help').textContent.replace('中文','')),'translated guide')
 check($('aiNote').innerText.includes('AI')&&$('aiNote').querySelector('a').href.startsWith('mailto:'),'correction')
 check(DB.filter(p=>notes[p.id]).length===21&&DB.filter(p=>p.ax).length>=205,'notes and versions')
 for(const scope of ['mf','read','conf','main','adj','ax','pre']){
   $('scope').value=scope;applyScope()
   check(nodes.length>0&&nodes.length<DB.length,scope)
 }
 check(!jData.some(p=>p.pre||p.chapter||p.conf||isThesis(p)),'journal scope')
 $('zh').click();check($('jOpen').innerText.trim()==='期刊分布'&&$('total').innerText.includes('条库内引用'),'return')
 report('OK '+checks.join(' '))
}catch(e){report('FAIL '+e.message+' '+e.stack.slice(0,200))}
</script>"""
work=tempfile.TemporaryDirectory()
path=Path(work.name,'validate.html').resolve()
path.write_text(s.replace('</html>',test+'</html>'))
def run(w):
 with tempfile.TemporaryDirectory(dir=work.name) as tmp:
  target=path
  if w<500:
   target=path.parent / 'mobile.html'
   target.write_text('<script>onmessage=e=>document.documentElement.dataset.result=e.data</script><iframe width="390" height="820" src="validate.html"></iframe>')
  cmd=[shutil.which('google-chrome') or '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','--headless','--no-first-run','--disable-sync','--disable-background-networking','--disable-component-update','--disable-gpu','--user-data-dir='+str(Path(tmp).resolve()),'--window-size='+str(w)+',870','--virtual-time-budget=1500','--dump-dom',target.as_uri()]
  r=subprocess.run(cmd,capture_output=True,timeout=85)
  m=re.search('data-result="([^"]+)"',r.stdout[:3000].decode(errors='ignore'))
  print(w,m[1] if m else r.stderr[-240:])
  return m and m[1].startswith('OK')
with concurrent.futures.ThreadPoolExecutor(2) as ex:
 results=list(ex.map(run,[1360,390]))
work.cleanup()
sys.exit(not all(results))
