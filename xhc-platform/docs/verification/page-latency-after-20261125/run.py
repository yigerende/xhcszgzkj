import sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'docs/verification/page-latency-20261125'))
import measure,focus,clicks
from playwright.sync_api import sync_playwright
measure.OUT=Path.cwd()/'docs/verification/page-latency-after-20261125'
measure.OUT.mkdir(exist_ok=True)
s=measure.login('admin');u=s.get('http://127.0.0.1:18080/api/auth/me').json()
with sync_playwright() as w:
 b=w.chromium.launch()
 focus.focus(b,s,u)
 for kind in ('PC','后台','H5'):clicks.run(b,s,kind)
 measure.routes(b,s,u)
 measure.routes(b,s,u,True)
 measure.cold(b,s)
 b.close()