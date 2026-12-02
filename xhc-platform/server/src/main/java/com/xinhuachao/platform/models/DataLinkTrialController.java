package com.xinhuachao.platform.models;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import static com.xinhuachao.platform.models.ModelSchema.*;
/** Read-only configuration trial. Source access stays identical to real linkage. */
@RestController public class DataLinkTrialController {
 final ModelService s;final DataLinkService links;
 public DataLinkTrialController(ModelService s,DataLinkService links){this.s=s;this.links=links;}
 public record Trial(Map<String,Object> schema,Map<String,Object> data,String rule){}
 @PostMapping("/api/admin/models/linkage-trial") @PreAuthorize("hasAuthority('models:read') or hasAuthority('flows:read')") @Transactional(readOnly=true)
 public Object trial(@RequestBody Trial in,Authentication auth){
  if(in.schema()==null||in.data()==null||in.data().size()>256||s.json.writeValueAsString(in.schema()).length()>500000||s.json.writeValueAsString(in.data()).length()>100000)throw bad("试算内容超出范围");
  ModelSchema.validate(in.schema());var selected=DataLinkService.links(in.schema()).stream().filter(l->Objects.equals(l.get("id"),in.rule())).findFirst().orElseThrow(()->bad("请选择试算规则"));
  var schema=new LinkedHashMap<>(in.schema());schema.put("presentation",Map.of("dataLinks",List.of(selected)));links.validate(schema);
  var input=data(schema,in.data(),true);var watched=new HashSet<String>();watched.add((String)selected.get("trigger"));for(var m:(List<?>)selected.get("matches"))watched.add((String)cast(m).get("field"));
  var counts=new HashMap<String,Long>();var result=links.apply(schema,input,Map.of(),auth.getName(),watched,counts);var outputs=new LinkedHashMap<String,Object>();for(var raw:(List<?>)selected.get("mappings")){String target=(String)cast(raw).get("target");String main=target.split("\\.")[0];outputs.put(main,result.data().get(main));}
  boolean matched=((List<?>)selected.get("conditions")).isEmpty()||("ANY".equals(selected.get("match"))?((List<?>)selected.get("conditions")).stream().anyMatch(c->FormPresentation.matches(cast(c),input)):((List<?>)selected.get("conditions")).stream().allMatch(c->FormPresentation.matches(cast(c),input)));
  com.xinhuachao.platform.audit.AuditContext.detail("valuesOmitted",true);return Map.of("matchedCount",counts.getOrDefault(in.rule(),0L),"conditionsMet",matched,"outputs",outputs,"persisted",false,"note","仅试算当前规则；不修改表单、台账或流程，不执行接口与脚本");
 }
}
