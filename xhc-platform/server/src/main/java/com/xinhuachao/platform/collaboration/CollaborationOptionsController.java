package com.xinhuachao.platform.collaboration;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.models.ModelSchema.bad;

@RestController public class CollaborationOptionsController {
 final CollaborationSupport s;public CollaborationOptionsController(CollaborationSupport s){this.s=s;}
 @GetMapping({"/api/admin/collaboration/subjects","/api/documents/subjects"}) @PreAuthorize("hasAuthority('portals:manage') or hasAuthority('notices:manage') or hasAuthority('documents:write')") public Map<String,Object> subjects(@RequestParam String kind,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="50") int pageSize){String select,from,order;switch(kind){case "USER":select="username AS id,display_name AS label";from="FROM app_user WHERE enabled AND (:q='' OR strpos(lower(username||' '||display_name),lower(:q))>0)";order="display_name,username";break;case "ROLE":select="code AS id,name AS label";from="FROM app_role WHERE enabled AND (:q='' OR strpos(lower(name),lower(:q))>0)";order="name,code";break;case "POSITION":select="p.id,p.name||' · '||o.name AS label";from="FROM app_position p JOIN org_unit o ON o.id=p.org_id WHERE p.enabled AND o.enabled AND (:q='' OR strpos(lower(p.name||' '||o.name),lower(:q))>0)";order="p.name,p.id";break;case "DEPARTMENT","BRANCH":select="id,name AS label";from="FROM org_unit WHERE enabled AND (:q='' OR strpos(lower(name),lower(:q))>0)";order="name,id";break;default:throw bad("对象类型无效");}return Pages.query(s.db,select,from,order,Map.of("q",s.text(q,100,true)),page,pageSize);}
}
