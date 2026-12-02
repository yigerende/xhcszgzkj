package com.xinhuachao.platform.documents;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import com.xinhuachao.platform.models.*;
import com.xinhuachao.platform.workflow.FlowService;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.models.ModelService.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

@RestController @RequestMapping("/api/documents/{id}/links") @PreAuthorize("hasAuthority('documents:read')")
public class DocumentLinkController {
 final DocumentService ds;final ModelAccessService records;final FlowService flows;
 public DocumentLinkController(DocumentService ds,ModelAccessService records,FlowService flows){this.ds=ds;this.records=records;this.flows=flows;}
 Map<String,Object> target(String kind,UUID target,String actor){
  if(kind.equals("FLOW")){flows.detail(target,actor);return Map.of("path","/requests?run="+target,"label","关联审批流程");}
  if(!kind.equals("RECORD"))throw bad("关联类型无效");String model=ds.s.db.sql("SELECT model_id FROM model_record WHERE id=:id").param("id",target).query(String.class).optional().orElseThrow(ModelService::missing);var r=records.record(model,target,actor,false,false);String path=ds.s.db.sql("SELECT path FROM access_resource WHERE page_key=:key AND kind IN ('TOP_MENU','SIDE_MENU') AND enabled AND deleted_at IS NULL").param("key","model:"+model).query(String.class).optional().orElse("/records?model="+model);return Map.of("path",path+(path.contains("?")?"&":"?")+"record="+target,"label","台账记录 "+r.get("number"));
 }
 @GetMapping public Map<String,Object> list(@PathVariable UUID id,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication auth){var d=ds.row(id,auth.getName(),false,false);ds.allowedRevision(d,auth.getName(),null);var result=Pages.query(ds.s.db,"id,kind,target_id,created_at","FROM document_link WHERE document_id=:id AND deleted_at IS NULL","created_at DESC,id",Map.of("id",id),page,pageSize);var safe=new ArrayList<Map<String,Object>>();for(Object raw:(List<?>)result.get("items")){var row=ModelSchema.cast(raw);var item=new LinkedHashMap<String,Object>();item.put("id",row.get("id"));item.put("kind",row.get("kind"));try{item.putAll(target((String)row.get("kind"),(UUID)row.get("target_id"),auth.getName()));item.put("available",true);}catch(org.springframework.web.server.ResponseStatusException denied){item.put("label","关联业务当前不可访问");item.put("available",false);}safe.add(item);}result.put("items",safe);return result;}
 @PostMapping @Transactional @PreAuthorize("hasAuthority('documents:write')") public Map<String,Object> add(@PathVariable UUID id,@RequestBody Map<String,Object> b,Authentication auth){var s=ds.s;s.write(auth.getName(),"documents:write",false);var d=ds.row(id,auth.getName(),true,true);s.version(d,s.number(b.get("version"),1,Integer.MAX_VALUE));if(Boolean.TRUE.equals(d.get("archived")))throw bad("回收站文档不能关联业务");String kind=s.text(b.get("kind"),10,false);UUID target=ds.uuid(b.get("targetId"));target(kind,target,auth.getName());UUID link=UUID.randomUUID();s.db.sql("INSERT INTO document_link(id,document_id,kind,target_id,created_by) VALUES(:id,:d,:k,:t,:u) ON CONFLICT DO NOTHING").param("id",link).param("d",id).param("k",kind).param("t",target).param("u",auth.getName()).update();s.db.sql("UPDATE enterprise_document SET version=version+1 WHERE id=:id").param("id",id).update();ds.event(id,auth.getName(),"link",integer(d,"current_revision"));return ds.detail(id,auth.getName(),null);}
 @DeleteMapping("/{link}") @Transactional @PreAuthorize("hasAuthority('documents:write')") public Map<String,Object> remove(@PathVariable UUID id,@PathVariable UUID link,@RequestParam int version,Authentication auth){var s=ds.s;s.write(auth.getName(),"documents:write",false);var d=ds.row(id,auth.getName(),true,true);s.version(d,version);if(s.db.sql("UPDATE document_link SET deleted_at=now() WHERE id=:l AND document_id=:id AND deleted_at IS NULL").param("l",link).param("id",id).update()!=1)throw missing();s.db.sql("UPDATE enterprise_document SET version=version+1 WHERE id=:id").param("id",id).update();ds.event(id,auth.getName(),"unlink",integer(d,"current_revision"));return ds.detail(id,auth.getName(),null);}
}
