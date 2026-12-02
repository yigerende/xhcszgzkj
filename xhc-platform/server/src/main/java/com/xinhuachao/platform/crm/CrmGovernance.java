package com.xinhuachao.platform.crm;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.models.ModelSchema;
import static com.xinhuachao.platform.crm.CrmService.*;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

@Service public class CrmGovernance {
 final CrmService s;public CrmGovernance(CrmService s){this.s=s;}
 public record Merge(UUID source,int sourceVersion,UUID target,int targetVersion,UUID requestId){}
 @Transactional public Object merge(Merge in,String actor){
  s.policy.lockChanges();s.require(actor,"crm:merge");if(in.source()==null||in.target()==null||in.source().equals(in.target())||in.requestId()==null)throw bad("请选择不同的源客户与保留客户");String fp=s.fingerprint(in);UUID replay=s.replay(actor,in.requestId(),"merge",fp);if(replay!=null)return Map.of("id",replay,"replayed",true);
  var src=s.record("customers",in.source(),actor,true,true);var dst=s.record("customers",in.target(),actor,true,true);if(integer(src,"version")!=in.sourceVersion()||integer(dst,"version")!=in.targetVersion())throw stale();
  if(Boolean.TRUE.equals(src.get("archived"))||Boolean.TRUE.equals(dst.get("archived"))||src.get("pool_id")!=null||dst.get("pool_id")!=null)throw conflict("只能合并有效、已分配的客户");
  if(!Objects.equals(src.get("owner"),dst.get("owner")))throw conflict("请先将两个客户交接给同一负责人，再合并");
  if(s.db.sql("SELECT EXISTS(SELECT 1 FROM crm_record r JOIN crm_approval a ON a.record_id=r.id JOIN workflow_run w ON w.id=a.run_id WHERE (r.id IN (:ids) OR r.customer_id IN (:ids)) AND w.status IN ('PENDING','RETURNED'))").param("ids",List.of(in.source(),in.target())).query(Boolean.class).single())throw conflict("有关联审批未结束，暂不可合并");
  // Keep target business values; source retains all original data and an immutable audit trail.
  var dstData=s.parse(dst.get("data_json"));s.parentCycle(in.source(),dstData);s.parentCycle(in.target(),s.parse(src.get("data_json")));if(Objects.equals(dstData.get("parent_customer"),in.source().toString()))throw conflict("集团上下级客户不能直接合并，请先调整关系");
  int maxLevel=Math.max(integer(src,"security_level"),integer(dst,"security_level"));
  s.db.sql("UPDATE crm_record SET customer_id=:target,version=version+1,updated_at=now() WHERE customer_id=:source").param("target",in.target()).param("source",in.source()).update();
  var refs=s.db.sql("SELECT x.record_id,x.field_key,r.kind,r.data::text AS data_json FROM crm_reference x JOIN crm_record r ON r.id=x.record_id WHERE x.target_id=:source AND r.id<>:source").param("source",in.source()).query().listOfRows();
  for(var ref:refs){var data=s.parse(ref.get("data_json"));data.put(ref.get("field_key").toString(),in.target().toString());if(ref.get("record_id").equals(in.target()))throw conflict("合并会造成集团循环");s.db.sql("UPDATE crm_record SET data=CAST(:d AS jsonb),version=version+1,updated_at=now() WHERE id=:id").param("d",s.json.writeValueAsString(data)).param("id",ref.get("record_id")).update();s.references((UUID)ref.get("record_id"),(String)ref.get("kind"),data);}
  s.db.sql("UPDATE crm_record SET archived=true,merged_into=:target,version=version+1,updated_at=now() WHERE id=:source").param("target",in.target()).param("source",in.source()).update();
  s.db.sql("UPDATE crm_record SET security_level=:level,version=version+1,updated_at=now() WHERE id=:id").param("level",maxLevel).param("id",in.target()).update();
  // Membership is intentionally not unioned: merging never grants a new person access to the target.
  s.remember(actor,in.requestId(),"merge",fp,in.target());s.event("merge-source",in.source(),in.sourceVersion(),in.sourceVersion()+1,Map.of("targetId",in.target().toString()));s.event("merge-target",in.target(),in.targetVersion(),in.targetVersion()+1,Map.of("sourceId",in.source().toString()));return Map.of("id",in.target());
 }
 public Object quality(String actor){s.require(actor,"crm:manage");var scope=s.scope(actor,false,"r",false);return s.db.sql("SELECT count(*) AS customers,count(*) FILTER(WHERE coalesce(data->>'credit_code','')='') AS missing_identity,count(*) FILTER(WHERE coalesce(data->>'contact','')='') AS missing_contact,count(*) FILTER(WHERE coalesce(last_follow_at,created_at)<now()-interval '30 days') AS stale FROM crm_record r WHERE kind='customers' AND NOT archived AND "+scope.sql()).params(scope.params()).query().singleRow();}
}
