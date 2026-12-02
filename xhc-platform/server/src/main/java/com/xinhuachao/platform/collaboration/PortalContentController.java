package com.xinhuachao.platform.collaboration;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.http.*;
import com.xinhuachao.platform.common.Pages;
import static com.xinhuachao.platform.collaboration.CollaborationSupport.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;
import static com.xinhuachao.platform.models.ModelService.missing;

@RestController
public class PortalContentController {
 final CollaborationSupport s;final PortalController portals;
 public PortalContentController(CollaborationSupport s,PortalController portals){this.s=s;this.portals=portals;}
 @GetMapping("/api/admin/portals/sources") @PreAuthorize("hasAuthority('portals:manage')")
 public Map<String,Object> sources(@RequestParam(defaultValue="") String ids,@RequestParam String kind,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize){
  String from=switch(kind){case "FLOW_CATEGORY"->"FROM engine_category WHERE deleted_at IS NULL AND kind='flows'";case "MODEL"->"FROM business_model WHERE deleted_at IS NULL AND published_version IS NOT NULL";case "NOTICE_CATEGORY"->"FROM notice_category WHERE deleted_at IS NULL";case "MENU"->"FROM access_resource WHERE kind IN ('TOP_MENU','SIDE_MENU') AND deleted_at IS NULL AND path IS NOT NULL";default->throw bad("门户数据源类型无效");};
  var parameters=new HashMap<String,Object>();parameters.put("q",s.text(q,100,true));
  if(!ids.isBlank()){var selected=Arrays.asList(ids.split(",",-1));if(selected.size()>50||selected.stream().anyMatch(v->v.isBlank()||v.length()>100))throw bad("菜单选择范围无效");from+=" AND id::text IN (:ids)";parameters.put("ids",selected);}
  return Pages.query(s.db,kind.equals("MENU")?"id,name,icon,path":"id,name",from+" AND (:q='' OR strpos(lower(name),lower(:q))>0)","name,id",parameters,page,pageSize);
 }
 @GetMapping("/api/portal/files/{id}") @PreAuthorize("hasAuthority('portals:read')")
 public ResponseEntity<byte[]> image(@PathVariable UUID id,Authentication auth){if(!portals.canReadImage(id,auth.getName()))throw missing();return bytes(id);}
 @GetMapping("/api/admin/portals/files/{id}") @PreAuthorize("hasAuthority('portals:manage')")
 public ResponseEntity<byte[]> preview(@PathVariable UUID id,Authentication auth){boolean own=s.db.sql("SELECT EXISTS(SELECT 1 FROM business_file WHERE purpose='BUSINESS' AND id=:id AND owner=:u)").param("id",id).param("u",auth.getName()).query(Boolean.class).single();if(!own&&!s.db.sql("SELECT EXISTS(SELECT 1 FROM portal_template p CROSS JOIN LATERAL jsonb_array_elements(p.draft->'widgets') w WHERE p.deleted_at IS NULL AND (w->>'imageId'=:id OR EXISTS(SELECT 1 FROM jsonb_array_elements(coalesce(w->'slides','[]'::jsonb)) slide WHERE slide->>'imageId'=:id)))").param("id",id.toString()).query(Boolean.class).single())throw missing();return bytes(id);}
 ResponseEntity<byte[]> bytes(UUID id){byte[] data=s.db.sql("SELECT content FROM business_file WHERE purpose='BUSINESS' AND id=:id").param("id",id).query(byte[].class).optional().orElseThrow(()->missing());return ResponseEntity.ok().header("Cache-Control","no-store").header("X-Content-Type-Options","nosniff").header("Content-Security-Policy","default-src 'none'; sandbox").contentType(MediaType.parseMediaType(PortalSchema.imageType(data))).body(data);}
}
