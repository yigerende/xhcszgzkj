"""Rejected visual attempt, 2026-11-10. Historical source only; never replace current portal artwork."""
import sys,json,threading,http.server,urllib.request
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
import flow_start_catalog_browser as browser
SOURCE=ROOT/'design/company-carousel-20261110-v2';CACHE=ROOT/'.local/carousel-render';CACHE.mkdir(exist_ok=True)
ASSETS=SOURCE/'images';ASSETS.mkdir(exist_ok=True)
class Handler(http.server.BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  name=self.path.split('?')[0].lstrip('/') or 'index.html';p=(SOURCE if name in ['index.html','render.js'] else CACHE)/name
  if name not in ['index.html','render.js','three.module.js','three.core.js'] or not p.exists():self.send_error(404);return
  self.send_response(200);self.send_header('Content-Type','text/html' if name.endswith('.html') else 'text/javascript');self.end_headers();self.wfile.write(p.read_bytes())
def main():
 for f in ['three.module.js','three.core.js']:
  if not(CACHE/f).exists():urllib.request.urlretrieve('https://cdn.jsdelivr.net/npm/three@0.180.0/build/'+f,CACHE/f)
 server=http.server.ThreadingHTTPServer(('127.0.0.1',18772),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
 browser.session='xhc_original_carousel_art'
 try:
  for i,name in enumerate(['power-chip','power-applications','research-collaboration','business-network'],1):
   if '--scene' in sys.argv and i!=int(sys.argv[sys.argv.index('--scene')+1]):continue
   browser.b(['set','viewport','2000','1200'],['open','http://127.0.0.1:18772/?scene='+str(i)],['wait','--fn','window.__sceneReady===true'],['screenshot',str(ASSETS/(name+'.png'))])
   Image.open(ASSETS/(name+'.png')).convert('RGB').save(ASSETS/(name+'.jpg'),quality=91,optimize=True,progressive=True)
   print(name,(ASSETS/(name+'.jpg')).stat().st_size,flush=True)
 finally:
  browser.b(['close']);server.shutdown()
if __name__=='__main__':main()
