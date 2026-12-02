const fs = require('node:fs');
const path = require('node:path');
const base = __dirname;
const read = file => fs.readFileSync(path.join(base, file), 'utf8');
const result = read('src/page.html').replace('/* INLINE_STYLE */', () => read('src/style.css')).replace('/* INLINE_SCRIPT */', () => read('src/app.js'));
fs.writeFileSync(path.join(base, 'index.html'), result, 'utf8');
console.log('Built standalone index.html (' + Buffer.byteLength(result) + ' bytes)');
