import {computed} from 'vue'
import {systemUrl} from './system-addresses'
export const applications = [
 {id:'documents',name:'文档中心',icon:'file',color:'blue',description:'分类、版本、预览与授权业务文档',path:'/documents',ready:true},
 {id:'records',name:'业务台账',icon:'layers',color:'teal',description:'填写已发布的业务表单，管理授权范围内的记录',path:'/records',ready:true},
 {id:'workflow',name:'流程审批',icon:'flow',color:'blue',description:'发起申请、处理待办与跟踪进度',path:'/requests',ready:true},
 {id:'sales',name:'客户与报价',icon:'briefcase',color:'indigo',description:'客户档案、报价及销售协同',path:'/crm/overview',ready:true},
 {id:'research',name:'研发项目',icon:'layers',color:'teal',description:'项目管理、样机与研发协作',path:'/applications',ready:false},
 {id:'analytics',name:'经营分析',icon:'chart',color:'orange',description:'经营指标、业务分析与决策',path:'/applications',ready:false},
 {id:'knowledge',name:'知识中心',icon:'file',color:'cyan',description:'企业制度、产品知识与经验沉淀',path:'/knowledge',ready:false},
 {id:'assistant',name:'业务助手',icon:'sparkles',color:'purple',description:'统一助手入口与业务专家协作',path:'/assistant',ready:false},
 {id:'contacts',name:'企业通讯录',icon:'users',color:'teal',description:'查询部门、岗位与协作人员',path:'/applications',ready:false},
 {id:'calendar',name:'会议日程',icon:'calendar',color:'orange',description:'个人日程、会议安排与提醒',path:'/calendar',ready:true},
]
export const templates = [
 {id:'executive',name:'经营管理门户',theme:'slate',description:'经营指标、重点项目与决策事项'},
 {id:'sales',name:'销售协同门户',theme:'blue',description:'客户跟进、报价审批与回款协作'},
 {id:'research',name:'研发项目门户',theme:'teal',description:'研发项目、阶段评审与样机协作'},
 {id:'employee',name:'员工服务门户',theme:'blue',description:'个人待办、常用应用与企业资讯'},
]
export const adminGroups=[
 {name:'管理控制台',items:[{path:'/',name:'管理总览',icon:'grid'}]},
 {name:'体验与内容',items:[{path:'/portals',name:'门户配置',icon:'monitor'},{path:'/system-themes',name:'系统主题套装',icon:'layers'},{path:'/mobile-applications',name:'移动应用管理',icon:'grid'},{path:'/mobile-preview',name:'移动端预览',icon:'monitor'},{path:'/navigation',name:'应用与菜单',icon:'table'}]},
 {name:'组织与访问',items:[{path:'/organization',name:'组织与人员',icon:'users'},{path:'/permissions',name:'角色与权限',icon:'shield'}]},
 {name:'业务模块',items:[{path:'/crm',name:'CRM 管理',icon:'briefcase'},{path:'/documents',name:'文档管理',icon:'file'}]},
 {name:'业务配置',items:[{path:'/flow-operations',name:'流程运营',icon:'clock'},{path:'/workflows',name:'流程管理',icon:'flow'},{path:'/models',name:'建模管理',icon:'form'},{path:'/ledgers',name:'台账管理',icon:'table'},{path:'/browsers',name:'浏览框管理',icon:'table'},{path:'/messages',name:'消息中心',icon:'bell'}]},
 {name:'平台设置',items:[{path:'/integrations',name:'集成与连接',icon:'layers'},{path:'/feishu',name:'飞书',icon:'send',parentPath:'/integrations'},{path:'/agent',name:'Agent 管理',icon:'sparkles'},{path:'/audit',name:'审计中心',icon:'clock'},{path:'/settings',name:'基础设置',icon:'settings'}]},
]
export const portalUrl=computed(()=>systemUrl('pc'))
export const adminUrl=computed(()=>systemUrl('admin'))
