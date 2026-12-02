ALTER TABLE document_office_save ADD COLUMN request_id uuid;
CREATE INDEX document_office_save_receipt ON document_office_save(session_id,request_id) WHERE request_id IS NOT NULL;
INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source)
 VALUES('system:migration','documents:save-receipts','documents-v37','config','文档中心','关联 Office 保存请求与已提交文件回执','configuration','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system');
