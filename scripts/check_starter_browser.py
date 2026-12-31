"""Run the self-contained starter with Chrome on the hosted Linux CI runner."""
from pathlib import Path
import subprocess
import tempfile

source = (Path(__file__).resolve().parents[1] / 'docs/starter.html').read_text(encoding='utf-8')
probe = """
<script>
window.onerror=message=>parent.postMessage(String(message),'*');
let selected;
HTMLAnchorElement.prototype.click=function(){selected=this.download;};
el('make').click();
if(!el('result').hidden) throw Error('Empty input');
for(const kind of ['web','win']){
  el('name').value='見本 <b>';
  el('goal').value='記録します。';
  el('kind').value=kind;
  el('kind').dispatchEvent(new Event('input'));
  if(!el('result').hidden) throw Error('Stale files');
  el('make').click();
  if(el('files').options.length!==5 || el('result').hidden) throw Error('Missing files');
  for(const opt of el('files').options){
    el('files').value=opt.value;
    el('files').dispatchEvent(new Event('change'));
    el('save').click();
    if(selected!==opt.value) throw Error('Download');
    if(!el('preview').value || el('preview').value!==pack[opt.value]) throw Error('Bad preview');
  }
  if(kind==='web' && !pack['index.html'].includes('&lt;b&gt;')) throw Error('HTML');
  if(kind==='win' && !pack['main.py'].includes('root.mainloop()')) throw Error('Python');
  if(document.documentElement.scrollWidth>window.innerWidth) throw Error('Overflow');
}
parent.postMessage('passed-'+window.innerWidth,'*');
</script>
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / 'check.html'
    path.write_text(source.rsplit('</html>', 1)[0] + probe + '</html>', encoding='utf-8')
    for width in [320, 390, 1280]:
        host = Path(tmp) / 'host.html'
        host.write_text(f'<body><script>onmessage=e=>document.body.dataset.test=e.data</script><iframe width="{width}" height="800" src="check.html"></iframe></body>')
        result = subprocess.run(['google-chrome', '--headless', '--no-sandbox', '--disable-gpu',
                                 '--user-data-dir='+tmp+'/profile', '--window-size='+str(width)+',850',
                                 '--virtual-time-budget=1500','--dump-dom', host.as_uri()], check=True, stdout=subprocess.PIPE, timeout=45)
        if f'data-test="passed-{width}"'.encode() not in result.stdout:
            print(result.stdout[:500])
            raise RuntimeError(f'Starter failed at {width}px')
        print(f'{width}px OK')
