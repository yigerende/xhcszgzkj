import type {FormRule} from './form-presentation'
import type {DataLink} from './form-data-links'
import {api} from './api'
import type {FormCondition} from './form-presentation'
import type {FormViewBinding} from './form-presentation'
import type {ModelSchema,RecordData} from './model-api'
export type FieldAccess='HIDDEN'|'READ'|'EDIT'|'REQUIRED'
export const approverLabels:Record<string,string>={UNASSIGNED:'待配置办理人',EVERYONE:'所有人',USER:'指定员工',ROLE:'角色成员',POSITION:'岗位成员',DEPARTMENT:'部门成员',APPLICANT:'发起人',MANAGER:'发起人上级',DEPARTMENT_HEAD:'发起部门负责人',PARENT_DEPARTMENT_HEAD:'上级部门负责人',FORM_PERSON:'表单人员',FORM_PERSON_MANAGER:'表单人员上级',FORM_PERSON_DEPARTMENT_HEAD:'表单人员部门负责人',FORM_DEPARTMENT_HEAD:'表单部门负责人',FORM_DEPARTMENT_POSITION:'表单部门岗位',PREVIOUS_HANDLER:'历史节点实际办理人',PREVIOUS_HANDLER_MANAGER:'历史办理人的上级',RELATED_OWNER:'关联台账负责人',MATRIX:'条件审批矩阵',REGISTERED:'登记解析器'}
export type OperatorProcessingMode='ANY'|'ALL'|'SEQUENTIAL'|'COPY'|'COPY_ACK'
export interface ApproverSource {processingMode?:OperatorProcessingMode;batch?:number;condition?:ConnectionCondition|null;note?:string;type:string;id:string;includeDescendants:boolean;field?:string;level?:number;ownerField?:string;historyMode?:string;position?:string;rows?:{conditions:{field:string;op:string;value:unknown}[];source:ApproverSource}[]}
export interface OperatorGroup {id:string;name:string;condition:ConnectionCondition|null;sources:ApproverSource[]}
export interface ApproverPolicy {groups?:OperatorGroup[];additionalSources?:ApproverSource[];self?:'ALLOW'|'EXCLUDE'|'MANAGER';repeat?:'ALLOW'|'EXCLUDE';fallback?:ApproverSource|null;minLevel?:number;maxLevel?:number;department?:string;includeDescendants?:boolean}
export interface ParticipantPreview {users:string[];evidence:{type:string;count:number}[];fallbackUsed:boolean;blocked:boolean;previewOnly:boolean}
export interface OpinionSettings {required:"OPTIONAL"|"NEGATIVE"|"ALL";hideHistory:boolean;visibleNodes:string[];hidePeer:boolean;placeholder:string;phrases:string[]}
export const defaultOpinion=():OpinionSettings=>({required:"NEGATIVE",hideHistory:false,visibleNodes:[],hidePeer:false,placeholder:"请填写签字意见",phrases:[]})
export interface NodeAssignment {target:string;source?:string;value?:string|number|boolean|null}
export interface FlowNode {reclaim?:{beforeRead?:boolean;afterRead?:boolean};assignments?:{before?:NodeAssignment[];after?:NodeAssignment[]};opinion?:OpinionSettings;kind?:'APPROVAL'|'COPY'|'HANDLE'|'COPY_ACK';hooks?:{before?:{id:string;version:number}[];after?:{id:string;version:number}[]};formView?:FormViewBinding;id:string;name:string;approver:ApproverSource;approvalMode?:'ANY'|'ALL'|'SEQUENTIAL';approverPolicy?:ApproverPolicy;condition:null|{field:string;op:'GE'|'GT'|'LE'|'LT'|'EQ';value:number};fields:Record<string,FieldAccess>;before:string[];after:string[]}
export interface RouteBranch {id:string;name:string;conditions:FormCondition[];match:'ALL'|'ANY';default:boolean;steps:RouteStep[]}
export type RouteStep={node:string}|{id:string;type:'CONDITION'|'PARALLEL';branches:RouteBranch[]}
export interface FlowConnection {hooks?:{id:string;version:number}[];id:string;name:string;from:string;to:string;condition:ConnectionCondition|null}
export type ConnectionCondition={pending:string}|{match:'ALL'|'ANY';conditions:ConnectionCondition[]}|{field:string;op:string;value:string|number|boolean|null|(string|number|boolean)[]}
export interface FlowAnchor {side:'top'|'right'|'bottom'|'left';offset:number}
export interface FlowEdgeAnchors {from?:FlowAnchor;to?:FlowAnchor}
export interface FlowLayout {anchors?:Record<string,FlowEdgeAnchors>;nodes:Record<string,{x:number;y:number}>;edges:Record<string,{x:number;y:number}>}
export interface FlowFormLogic {rules:FormRule[];dataLinks:DataLink[]}
export interface WithdrawalSettings {operatorNodes:string[];targetNodes:string[];allTargets:boolean;allowNotify:boolean;executeBefore:boolean;opinionRequired:boolean}
export interface FlowDefinition {startMode?:'MANUAL'|'BUSINESS';withdrawal?:WithdrawalSettings;features?:Record<string,boolean>;formLogic?:FlowFormLogic;layout?:FlowLayout;connections?:FlowConnection[];preparation?:{id:string;detail:string;resolved:boolean}[];routing?:RouteStep[];application?:FlowNode;archive?:FlowNode;modelId:string;modelVersion:number;nodes:FlowNode[];beforeSubmit:string[];afterComplete:string[]}
export interface FlowDesign {category_id:string;category_name?:string;id:string;name:string;version:number;published_version:number;definition:FlowDefinition;updated_at:string}
export interface FlowOption {preferred?:boolean;id:string;name:string;version?:number;revision?:number}
export interface FlowOptions {users:FlowOption[];roles:FlowOption[];positions:FlowOption[];departments:FlowOption[];models:FlowOption[]}
export interface FlowRun {canReclaim?:boolean;reclaimNode?:string;reclaimViewed?:boolean;withdrawOpinionRequired?:boolean;withdrawAllowNotify?:boolean;features?:Record<string,boolean>;paused_at?:string|null;delegation?:{id:string;principal:string}|null;crmPath?:string;routeSnapshot?:any;handled?:boolean;legacySnapshot?:boolean;decisionId?:number;handled_at?:string;handledDecision?:string;decision?:string;handledAt?:string;opinion?:OpinionSettings;nodeKind?:'APPROVAL'|'HANDLE'|'COPY'|'COPY_ACK';activeTasks?:{taskId:string;nodeName:string;assignee:string;canApprove:boolean}[];id:string;name:string;workflow_id:string;workflow_version:number;workflow_revision:number;record_id:string;record_number?:number;recordNumber?:number;modelId:string;modelVersion:number;applicant:string;status:string;version:number;recordVersion:number;created_at:string;taskId?:string;nodeName?:string;canWithdraw?:boolean;copied?:boolean;copyReason?:string;operations?:{actor:string;action:string;reason:string;created_at:string}[];transfers?:{from_user:string;to_user:string;reason:string;created_at:string}[];canApprove:boolean;canResubmit:boolean;schema:ModelSchema;data:RecordData;history:{id:number;node_name:string;actor:string;delegated_by?:string;delegation_id?:string;decision:string;comment:string;commentHidden?:boolean;created_at:string}[];actions:{node_id:string;action:string;phase:string;outcome:string;created_at:string}[]}
export interface FlowModelUpdatePreview {version:number;modelId:string;modelName:string;fromVersion:number;targetVersion:number;compatible:boolean;blockers:string[];changes:{kind:string;key:string;label:string;summary:string}[];nodes:{name:string;mode:string;effect:string}[]}
const post=(body:unknown)=>({method:'POST',body:JSON.stringify(body)})
export const flowAdmin={
 updateCurrent:(f:FlowDesign,targetVersion:number)=>api<FlowDesign>('/admin/flow-designs/'+f.id+'/current-config',post({version:f.version,targetVersion,activeVersion:f.published_version,name:f.name,definition:f.definition})),
 newVersion:(f:FlowDesign,sourceVersion:number)=>api<FlowDesign>('/admin/flow-designs/'+f.id+'/new-version',post({version:f.version,sourceVersion,activeVersion:f.published_version})),
 modelUpdates:(id:string)=>api<{modelId:string;currentVersion:number;versions:{version:number;name:string;published_at:string}[]}>('/admin/flow-designs/'+id+'/model-updates'),
 modelUpdatePreview:(f:FlowDesign,targetVersion:number,workflowVersion=0)=>api<FlowModelUpdatePreview>('/admin/flow-designs/'+f.id+'/model-update-preview',post({version:f.version,targetVersion,workflowVersion})),
 updateModel:(f:FlowDesign,targetVersion:number,workflowVersion=0)=>api<FlowDesign>('/admin/flow-designs/'+f.id+'/model-update',post({version:f.version,targetVersion,workflowVersion})),
 preview:(definition:FlowDefinition,nodeId:string,applicant:string,data:Record<string,unknown>,recordId?:string)=>api<ParticipantPreview>('/admin/flow-designs/participant-preview',post({definition,nodeId,applicant,data,recordId})),
 list:()=>api<FlowDesign[]>('/admin/flow-designs'),options:(signal?:AbortSignal)=>api<FlowOptions>('/admin/flow-designs/options',{signal}),
 schema:(id:string,v:number,signal?:AbortSignal)=>api<{name:string;schema:ModelSchema}>('/admin/flow-designs/model-schema/'+id+'/'+v,{signal}),
 get:(id:string,signal?:AbortSignal)=>api<FlowDesign>('/admin/flow-designs/'+id,{signal}),
 create:(id:string,name:string,definition:FlowDefinition,categoryId:string)=>api<FlowDesign>('/admin/flow-designs',post({id,name,definition,categoryId})),
 save:(f:FlowDesign)=>api<FlowDesign>('/admin/flow-designs/'+f.id,{method:'PUT',body:JSON.stringify({name:f.name,version:f.version,definition:f.definition})}),
 validate:(id:string,version?:number)=>api('/admin/flow-designs/'+id+'/validate'+(version?'?targetVersion='+version:''),post({})),
 activate:(f:FlowDesign,targetVersion:number,reason:string)=>api<FlowDesign>('/admin/flow-designs/'+f.id+'/activate',post({version:f.version,targetVersion,reason})),
 publish:(f:FlowDesign)=>api<FlowDesign>('/admin/flow-designs/'+f.id+'/publish',post({version:f.version})),
 revisionPreview:(f:FlowDesign,targetVersion:number)=>api<RevisionPreview>('/admin/flow-designs/'+f.id+'/revision-preview',post({version:f.version,targetVersion})),
 revise:(f:FlowDesign,targetVersion:number,token:string,reason:string)=>api<FlowDesign>('/admin/flow-designs/'+f.id+'/revise',post({version:f.version,targetVersion,token,reason})),
 release:(id:string,version:number,signal?:AbortSignal)=>api<{name:string;definition:FlowDefinition}>('/admin/flow-designs/'+id+'/versions/'+version,{signal}),
 revisions:(id:string)=>api<{version:number;revision:number;name:string;published_by:string;published_at:string;reason:string}[]>('/admin/flow-designs/'+id+'/revisions'),
 versions:(id:string)=>api<{version:number;revision:number;name:string;published_by:string;published_at:string}[]>('/admin/flow-designs/'+id+'/versions'),
}
export const flowApi={
 catalog:(modelId:string,modelVersion:number)=>api<FlowOption[]>('/flows/catalog?'+new URLSearchParams({modelId,modelVersion:String(modelVersion)})),
 copies:()=>api<FlowRun[]>('/flows/copies'),recipients:(approval=false)=>api<{id:string;label:string}[]>('/flows/recipients?approval='+approval),
 operation:(r:FlowRun,action:string,reason:string,recipient?:string,notifyRecipients=false)=>api('/flows/runs/'+r.id+'/'+action,post({version:r.version,recordVersion:r.recordVersion,reason,recipient,notifyRecipients,taskId:r.taskId})),
 mine:()=>api<FlowRun[]>('/flows/runs'),tasks:()=>api<FlowRun[]>('/flows/tasks'),detail:(id:string,taskId?:string)=>api<FlowRun>('/flows/runs/'+id+(taskId?'?taskId='+encodeURIComponent(taskId):'')),
 byRecord:(id:string)=>api<FlowRun|Record<string,never>>('/flows/records/'+id),
 start:(workflowId:string,workflowVersion:number,recordId:string,recordVersion:number,requestId:string,workflowRevision=0,comment="")=>api<FlowRun>('/flows/runs',post({workflowId,workflowVersion,recordId,recordVersion,requestId,workflowRevision,comment})),
 resubmit:(r:FlowRun,comment="")=>api<FlowRun>('/flows/runs/'+r.id+'/resubmit',post({version:r.version,recordVersion:r.recordVersion,comment})),
 decide:(r:FlowRun,decision:'APPROVE'|'RETURN'|'REJECT',comment:string,patch:RecordData)=>api('/flows/runs/'+r.id+'/decision',post({version:r.version,recordVersion:r.recordVersion,taskId:r.taskId,decision,comment,patch})),
}
export const approvalText=(s:string)=>({DRAFT:'待发起',PENDING:'审批中',RETURNED:'退回修改',APPROVED:'已通过',REJECTED:'已拒绝',WITHDRAWN:'已撤回',TERMINATED:'已终止',PAUSED:'已暂停'}[s]||s)
export const actionText=(s:string)=>({VALIDATE_FORM:'校验表单',WRITE_STATUS:'回写审批结果',RECORD_CHECKPOINT:'记录节点完成'}[s]||s)
export function makeNode(schema:ModelSchema,index:number):FlowNode{return {id:'n'+crypto.randomUUID().replaceAll('-','').slice(0,12),name:index===0?'业务负责人审批':'审批节点 '+(index+1),approver:{type:'USER',id:'admin',includeDescendants:false},condition:null,fields:Object.fromEntries(schema.fields.map(f=>[f.key,'READ'])),before:['VALIDATE_FORM'],after:['RECORD_CHECKPOINT']}}

export interface RevisionPreview {token:string;targetVersion:number;currentRevision:number;nextRevision:number;affectedCount:number;compatible:boolean;blockers:string[];instances:{id:string;nodeName:string;status:string;compatible:boolean;issue:string}[]}
