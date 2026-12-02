/** Immutable style identifiers. They change presentation only, never model structure or logic. */
export const formStyleTemplates = [
  {id:'enterprise',name:'企业蓝 · 标准',tag:'通用办公',description:'清晰标题、蓝色重点与均衡留白，适合日常业务申请。',accent:'#2463eb',reference:'Ant Design',url:'https://ant.design/docs/spec/research-form'},
  {id:'minimal',name:'纯白 · 极简',tag:'轻量录入',description:'去除多余装饰，用细线与字重建立层次，适合简洁登记。',accent:'#475569',reference:'Fluent 2',url:'https://fluent2.microsoft.design/components/web/react/core/field/usage'},
  {id:'cards',name:'云端 · 卡片',tag:'综合业务',description:'浅灰底色与独立字段卡片，长表单也能快速辨识。',accent:'#5c55c7',reference:'Ant Design',url:'https://ant.design/docs/spec/research-form'},
  {id:'precision',name:'精密 · 工业',tag:'研发工程',description:'直角轮廓、等距栅格与技术蓝，强调参数录入的秩序。',accent:'#087e8b',reference:'Carbon',url:'https://carbondesignsystem.com/patterns/forms-pattern/'},
  {id:'ledger',name:'账页 · 严谨',tag:'财务单据',description:'连续表格边线与淡色标签区，适合金额和多字段核对。',accent:'#137b62',reference:'Ant Design',url:'https://ant.design/docs/spec/research-form'},
  {id:'soft',name:'柔光 · 亲和',tag:'人事服务',description:'柔和背景、圆角输入框与低对比装饰，填写体验更轻松。',accent:'#7262c4',reference:'Fluent 2',url:'https://fluent2.microsoft.design/components/web/react/core/field/usage'},
  {id:'executive',name:'深蓝 · 商务',tag:'正式审批',description:'深蓝标题区搭配克制金色细节，内容区保持清晰明亮。',accent:'#a58043',reference:'Ant Design',url:'https://ant.design/docs/spec/research-form'},
  {id:'paper',name:'纸感 · 公文',tag:'制度档案',description:'居中标题、双线分隔和纸面排版，适合正式业务文书。',accent:'#526580',reference:'Carbon',url:'https://carbondesignsystem.com/patterns/forms-pattern/'},
  {id:'compact',name:'高效 · 密集',tag:'高频操作',description:'更紧凑的字段间距与简洁标题，适合熟练员工快速录单。',accent:'#3158a5',reference:'GitLab Pajamas',url:'https://design.gitlab.com/patterns/forms/'},
  {id:'editorial',name:'留白 · 分栏',tag:'项目立项',description:'侧边强调线与较强标题层次，让复杂信息更易阅读。',accent:'#276c9b',reference:'Carbon',url:'https://carbondesignsystem.com/patterns/forms-pattern/'},
  {id:'mono',name:'墨白 · 极简',tag:'通用办公',description:'黑白层次、轻边界和细腻输入框，适合简洁现代的业务申请。',accent:'#27272a',reference:'shadcn/ui · Field',url:'https://ui.shadcn.com/docs/components/base/field'},
  {id:'aurora',name:'雾白 · 轻盈',tag:'人事服务',description:'雾灰底色、柔和字段面板与蓝色重点，适合员工服务和日常登记。',accent:'#465fff',reference:'TailAdmin · Form Layout',url:'https://demo.tailadmin.com/form-layout'},
  {id:'filled',name:'云灰 · 填充',tag:'综合业务',description:'低对比填充输入框、明确标题和轻量分隔，适合字段较多的申请单。',accent:'#1677ff',reference:'Ant Design Pro · 高级表单',url:'https://preview.pro.ant.design/form/advanced-form/'},
  {id:'contract',name:'清蓝 · 合同',tag:'合同审批',description:'端正的标题、精简蓝色线条与规整字段，适合合同和采购审批。',accent:'#0052d9',reference:'TDesign Starter · 基础表单',url:'https://tdesign.tencent.com/starter/vue-next/form/base'},
  {id:'outline',name:'细框 · 精确',tag:'高频操作',description:'紧凑细框、淡色标题与对齐数值，适合仓储、采购和工程录单。',accent:'#206bc4',reference:'Tabler · Form Elements',url:'https://preview.tabler.io/form-elements.html'},
  {id:'mint',name:'青绿 · 清新',tag:'通用办公',description:'青绿强调、柔和轮廓和清爽白底，适合日常申请与行政服务。',accent:'#087f5b',reference:'PrimeVue Sakai · Form Layout',url:'https://sakai.primevue.org/uikit/formlayout'},
  {id:'ruled',name:'横线 · 秩序',tag:'制度档案',description:'以细分隔线组织字段，弱化卡片边框，适合制度、档案和资料维护。',accent:'#3f3f46',reference:'Catalyst · Settings',url:'https://catalyst-demo.tailwindui.com/settings'},
  {id:'studio',name:'工坊 · 参数',tag:'研发工程',description:'浅灰参数面板、明确标签与蓝色细节，适合研发参数和项目记录。',accent:'#165dff',reference:'Arco Design Pro · 分组表单',url:'https://vue-pro.arco.design/form/group'},
] as const
export type FormStyleTemplateId = typeof formStyleTemplates[number]['id']
export const newFormStyleIds:ReadonlySet<string>=new Set(['mono','aurora','filled','contract','outline','mint','ruled','studio'])
export const formStyleName=(id?:string)=>formStyleTemplates.find(t=>t.id===id)?.name||'原有样式'
