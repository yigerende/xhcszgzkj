ALTER TABLE workflow_decision ADD COLUMN actor_snapshot jsonb;
CREATE INDEX workflow_decision_actor_page_idx ON workflow_decision(actor,created_at DESC,id DESC) WHERE decision IN ('APPROVE','RETURN','REJECT');
CREATE INDEX workflow_transfer_actor_page_idx ON workflow_transfer(from_user,created_at DESC,id DESC);
CREATE INDEX workflow_copy_user_page_idx ON workflow_copy(username,created_at DESC,run_id);
CREATE INDEX access_resource_parent_page_idx ON access_resource(parent_id,sort_order,id) WHERE deleted_at IS NULL;
INSERT INTO access_resource(id,name,kind,parent_id,page_key,path,icon,sort_order,description)
SELECT 'menu:handled','我的已办',CASE WHEN parent_id IS NULL THEN 'TOP_MENU' ELSE 'SIDE_MENU' END,parent_id,'handled','/requests/handled','check',25,'查看本人实际办理的审批记录'
FROM access_resource WHERE page_key='tasks' AND kind IN ('TOP_MENU','SIDE_MENU') AND deleted_at IS NULL;
INSERT INTO access_rule(resource_id,subject_type,subject_id,include_descendants,min_level,max_level)
SELECT 'menu:handled',g.subject_type,g.subject_id,g.include_descendants,g.min_level,g.max_level FROM access_rule g JOIN access_resource r ON r.id=g.resource_id
WHERE r.page_key='tasks' AND r.kind IN ('TOP_MENU','SIDE_MENU') AND r.deleted_at IS NULL AND EXISTS(SELECT 1 FROM access_resource WHERE id='menu:handled');
INSERT INTO access_resource(id,name,kind,page_key,sort_order) VALUES ('workflow:handled','查看本人已办','FUNCTION','handled',153);
INSERT INTO access_rule(resource_id,subject_type,subject_id,include_descendants,min_level,max_level)
SELECT 'workflow:handled',subject_type,subject_id,include_descendants,min_level,max_level FROM access_rule WHERE resource_id='workflow:tasks';
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
VALUES ('system:migration','workflow:center-initialize','workflow-v23','config','流程中心','增加本人已办及办理快照、分页索引；菜单支持多级结构','workflow','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');

CREATE INDEX business_request_approver_page_idx ON business_request(approver,created_at DESC,id);
