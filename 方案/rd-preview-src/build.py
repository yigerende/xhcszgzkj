from pathlib import Path
root = Path(__file__).resolve().parent
css = (root / 'style.css').read_text('utf8')
js = (root / 'app.js').read_text('utf8')
for mode, name in [('employee', '员工工作台'), ('admin', '流程与建模配置')]:
    target = root.parent / f'芯华超-研发项目管理-{name}预览.html'
    target.write_text(f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>芯华超 · 研发项目管理 · {name}</title><style>{css}</style></head><body data-mode="{mode}"><div id="app"></div><dialog id="dialog"></dialog><div id="toast" role="status" aria-live="polite"></div><script>{js}</script></body></html>''', 'utf8')
    print(target)
