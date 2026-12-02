const fs = require('fs');
const path = require('path');
const base = __dirname;
const template = fs.readFileSync(path.join(base, 'page.html'), 'utf8');
const css = ['style.css','assistant.css','enterprise.css'].map(file => fs.readFileSync(path.join(base,file),'utf8')).join('\n');
const assistant = fs.readFileSync(path.join(base, 'assistant.js'), 'utf8');
const enterprise = fs.readFileSync(path.join(base,'enterprise.js'),'utf8');
const js = fs.readFileSync(path.join(base, 'app.js'), 'utf8').replace('/* ASSISTANT_WORKSPACE */', () => assistant).replace("window.addEventListener('hashchange',", () => enterprise + "\nwindow.addEventListener('hashchange',");
for (const [mode,name,title] of [['portal','芯华超-企业协同平台-产品原型.html','芯华超 · 员工工作门户'],['admin','芯华超-企业协同平台-后台管理.html','芯华超 · 管理控制台']]) {
  const out=path.join(base,'..',name);
  const html=template.replace('/* STYLES */',()=>css).replace('/* SCRIPT */',()=>js).replace('<body>',`<body data-surface="${mode}">`).replace('<title>芯华超 · 企业协同平台</title>',`<title>${title}</title>`);
  fs.writeFileSync(out,html,'utf8');console.log(out);
}
