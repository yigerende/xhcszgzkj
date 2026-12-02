package com.xinhuachao.platform.crm;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.crm.CrmService.*;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Explicit domain conversions preserve a verifiable source chain and original approved records. */
@Service public class CrmTransactions {
 final CrmService s;public CrmTransactions(CrmService s){this.s=s;}
 @Transactional public Map<String,Object> generate(String kind,UUID id,String target,int version,UUID request,String actor){
  s.policy.lockUse();s.allow(kind,actor,"read");s.allow(target,actor,"create");if(request==null)throw bad("缺少幂等标识");String fp=s.fingerprint(List.of(kind,id,target,version));UUID replay=s.replay(actor,request,"generate:"+target,fp);if(replay!=null)return s.detail(target,replay,actor);
  var r=s.record(kind,id,actor,false,true);if(integer(r,"version")!=version||Boolean.TRUE.equals(r.get("archived")))throw stale();var src=s.parse(r.get("data_json"));var data=new LinkedHashMap<String,Object>();String state=(String)r.get("status");
  if(kind.equals("quotes")&&target.equals("contracts")){if(!state.equals("已确认"))throw conflict("请先确认已审批报价");data.put("quote",id.toString());for(String key:List.of("amount","currency","payment_terms","delivery_terms"))data.put(key,src.get(key));}
  else if(kind.equals("contracts")&&target.equals("orders")){if(!Set.of("履行中","已完成").contains(state))throw conflict("请先完成合同审批与签署");if(src.get("quote")==null)throw conflict("合同未关联报价，请在销售订单中手工选择明细");var quote=s.record("quotes",uuid(src.get("quote")),actor,false,false);var q=s.parse(quote.get("data_json"));data.put("contract",id.toString());data.put("items",q.get("items"));data.put("currency",src.get("currency"));data.put("delivery_terms",src.get("delivery_terms"));}
  else if(kind.equals("orders")&&Set.of("receivables","invoices").contains(target)){if(!Set.of("已通过","待交付","部分交付","已交付").contains(state))throw conflict("请先通过订单审批");data.put("order",id.toString());data.put("amount",src.get("amount"));data.put("currency",src.get("currency"));if(target.equals("receivables"))data.put("due_date",src.get("expected_date")==null?java.time.LocalDate.now().plusDays(30).toString():src.get("expected_date"));else data.put("title",s.record("customers",(UUID)r.get("customer_id"),actor,false,false).get("name"));}
  else throw bad("不支持的业务转换");
  if(s.db.sql("SELECT EXISTS(SELECT 1 FROM crm_record WHERE source_id=:id AND kind=:kind AND NOT archived AND status NOT IN ('已取消','已拒绝'))").param("id",id).param("kind",target).query(Boolean.class).single())throw conflict("已生成此类后续单据，请打开已有单据办理");
  String name=text(r.get("name"),180,true);if(name.length()>135)name=name.substring(0,135);var created=s.create(target,new Write(UUID.nameUUIDFromBytes((request+":generated").getBytes(java.nio.charset.StandardCharsets.UTF_8)),null,name+" · "+s.catalog.get(target).get("name"),(UUID)r.get("customer_id"),integer(r,"security_level"),data),actor);UUID next=uuid(created.get("id"));s.db.sql("UPDATE crm_record SET source_id=:source WHERE id=:id").param("source",id).param("id",next).update();s.remember(actor,request,"generate:"+target,fp,next);s.event("generate",next,0,1,Map.of("sourceId",id.toString(),"sourceKind",kind,"targetKind",target));return s.detail(target,next,actor);
 }
}
