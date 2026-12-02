const fs=require('fs'),ts=require('typescript'),vm=require('vm'),assert=require('assert');
const cache={};
function load(file){if(cache[file])return cache[file];const module={exports:{}};const code=ts.transpileModule(fs.readFileSync(file,'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;vm.runInNewContext(code,{module,exports:module.exports,require:p=>load('packages/shared/'+p.slice(2)+'.ts'),console,BigInt,Map,Set});return cache[file]=module.exports}
const {calculate}=load('packages/shared/model-calculations.ts');const {compile,decimal,asNumber}=load('packages/shared/decimal-expression.ts');const manifest=JSON.parse(fs.readFileSync('configurations/people-finance/manifest.json','utf8'));const schema=manifest.models.find(m=>m.id==='pay_calculation').schema;
const r=calculate(schema,{base:10000,post:1000,allowance:300,social_self:800,fund_self:500,social_company:1500,fund_company:500,exemption:5000,special_deduct:1000,prior_taxable:0,prior_tax:0});
assert.equal(r.gross,11300);assert.equal(r.tax,120);assert.equal(r.net,9880);assert.equal(r.company_cost,13300);
for(const [expr,want] of [['ROUND(1.005, 2)',1.01],['ROUND(-1.005,2)',-1.01],['0.1+0.2',.3],['MAX(0, 2 - 3)',0],['ABS(-2)',2],['ROUND(100 / 3, 2)',33.33]])assert.equal(asNumber(compile(expr).run(()=>decimal(0))),want);
for(const expr of ['eval(1)','fetch(1)','1/0','constructor'])assert.throws(()=>compile(expr).run(()=>decimal(0)));
console.log('PASS: exact browser-preview formula arithmetic, payroll values and unsafe grammar rejection');
