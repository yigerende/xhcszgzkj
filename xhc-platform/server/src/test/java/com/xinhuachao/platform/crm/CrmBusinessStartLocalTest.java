package com.xinhuachao.platform.crm;

import java.util.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.transaction.annotation.Transactional;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(properties={"xhc.bootstrap.enabled=false"})
@EnabledIfEnvironmentVariable(named="XHC_LOCAL_CRM_ROLLBACK_TEST", matches="1")
@Transactional
class CrmBusinessStartLocalTest {
 @Autowired JdbcClient db;
 @Autowired com.xinhuachao.platform.workflow.WorkflowMonitor monitor;
 @Autowired CrmService crm;
 @Autowired CrmApprovalService approvals;

 UUID create(String kind,UUID customer,Map<String,Object> data) {
  return UUID.fromString(crm.create(kind,new CrmService.Write(UUID.randomUUID(),null,"TEMP 交易来源回归",customer,0,data),"admin").get("id").toString());
 }
 @Test @WithMockUser(username="admin",authorities={"workflow:start","workflow:read","records:read","flows:monitor"})
 void configuredBusinessOriginsStartOnlyFromTheirSource() throws Exception {
  try(var audit=com.xinhuachao.platform.audit.AuditContext.system("system:local-regression","admin")) {
   exerciseSources();
  }
 }
 private void exerciseSources() {
  assertEquals("xhc_enterprise:15432",db.sql("SELECT current_database()||':'||inet_server_port()").query(String.class).single());
  String operator="fixture_"+UUID.randomUUID().toString().substring(0,8);
  // Both the identity and the role membership exist only within the rolled-back test transaction.
  db.sql("INSERT INTO app_user(username,display_name,password_hash,org_id,enabled) SELECT :u,'临时审批验收','!',org_id,true FROM app_user WHERE username='admin'").param("u",operator).update();
  db.sql("INSERT INTO user_role(username,role_code) VALUES (:u,'MK_MANAGER'),(:u,'ADMIN')").param("u",operator).update();
  UUID c=create("customers",null,Map.of("level","B 重点客户"));
  UUID p=create("products",null,Map.of("sku","TEMP-"+operator,"unit","片","price",10,"currency","CNY"));
  UUID partner=create("partners",null,Map.of("type","经销商"));
  var line=List.of(Map.of("product",p.toString(),"quantity",1,"price",10));
  Map<String,Map<String,Object>> inputs=new LinkedHashMap<>();
  inputs.put("quotes",Map.of("currency","CNY","valid_until","2027-12-31","items",line));
  inputs.put("samples",Map.of("product",p.toString(),"quantity",1));
  inputs.put("contracts",Map.of("amount",10,"currency","CNY"));
  inputs.put("orders",Map.of("items",line,"currency","CNY"));
  inputs.put("invoices",Map.of("title","临时测试","amount",10,"currency","CNY"));
  inputs.put("registrations",Map.of("partner",partner.toString(),"protect_until","2027-12-31","requirement","临时来源验证"));
  for(var item:inputs.entrySet()){
   String kind=item.getKey();UUID source=create(kind,c,item.getValue()),key=UUID.randomUUID();
   var auth=SecurityContextHolder.getContext().getAuthentication();
   var submitted=approvals.submit(kind,source,1,key,"TEMP 本地事务验收",auth);
   assertEquals("待审批",submitted.get("status"),kind);
   approvals.submit(kind,source,1,key,"TEMP 本地事务验收",auth);
   if(kind.equals("quotes"))checkMonitor(source,auth);
   assertEquals(1,db.sql("SELECT count(*) FROM crm_approval a JOIN workflow_run r ON r.id=a.run_id WHERE a.record_id=:id AND r.workflow_id=:flow AND r.record_id=a.model_record_id AND r.status='PENDING'").param("id",source).param("flow","mk_trade_"+kind).query(Integer.class).single(),kind);
  }
 }
 private void checkMonitor(UUID source,org.springframework.security.core.Authentication auth){
  var row=db.sql("SELECT run_id,model_record_id FROM crm_approval WHERE record_id=:id").param("id",source).query().singleRow();
  UUID run=(UUID)row.get("run_id"),record=(UUID)row.get("model_record_id"),job=UUID.randomUUID(),execution=UUID.randomUUID();
  String key="temp_"+run.toString().substring(0,8);
  db.sql("INSERT INTO integration_connector(id,name,definition,updated_by) VALUES (:k,'TEMP','{}','admin')").param("k",key).update();
  db.sql("INSERT INTO integration_connector_release(connector_id,version,name,definition,published_by) VALUES (:k,1,'TEMP','{}','admin')").param("k",key).update();
  db.sql("INSERT INTO business_action(id,model_id,model_version,name,definition,updated_by) SELECT :k,model_id,schema_version,'TEMP','{}','admin' FROM model_record WHERE id=:r").param("k",key).param("r",record).update();
  db.sql("INSERT INTO business_action_release(action_id,version,name,definition,published_by) VALUES (:k,1,'TEMP','{}','admin')").param("k",key).update();
  db.sql("INSERT INTO business_action_execution(id,action_id,action_version,record_id,actor,request_key,outcome) VALUES (:e,:k,1,:r,'admin',:request,'FAILED')").param("e",execution).param("k",key).param("r",record).param("request","exit:"+run+":temp").update();
  db.sql("INSERT INTO integration_job(id,connector_id,connector_version,execution_id,actor,record_id,action_id,payload,status) VALUES (:j,:k,1,:e,'admin',:r,:k,'{}','FAILED')").param("j",job).param("k",key).param("e",execution).param("r",record).update();
  var query=Map.of("workflowId","mk_trade_quotes","issue","INTERFACE","q",run.toString());
  assertEquals(1,((Number)monitor.list(query,1,10,auth).get("total")).intValue());
  db.sql("UPDATE integration_job SET status='SUCCESS' WHERE id=:id").param("id",job).update();
  assertEquals(0,((Number)monitor.list(query,1,10,auth).get("total")).intValue());
 }
}
