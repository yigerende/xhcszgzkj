from pathlib import Path

root = Path(__file__).resolve().parent
css = (root / 'style.css').read_text(encoding='utf-8')
js = (root / 'app.js').read_text(encoding='utf-8')
for mode, name in [('employee', '员工工作台'), ('admin', '管理后台')]:
    html = f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>芯华超 · CRM {name}预览</title><style>{css}</style></head>
<body data-mode="{mode}"><div id="app"></div><div id="overlay" hidden></div><div id="toast" role="status" aria-live="polite"></div>
<script>{js}</script></body></html>'''
    target = root.parent / f'芯华超-CRM-{name}预览.html'
    target.write_text(html, encoding='utf-8')
    print(f'{target.name}: {target.stat().st_size:,} bytes')
