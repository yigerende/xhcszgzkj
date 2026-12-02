package com.xinhuachao.platform.models;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;

@org.springframework.transaction.annotation.Transactional(readOnly=true)
@RestController @RequestMapping("/api/model-references") @PreAuthorize("hasAuthority('records:read')")
public class ModelReferenceController {
 final ModelReferenceService references;final ModelEntryService entries;
 public ModelReferenceController(ModelReferenceService references,ModelEntryService entries){this.references=references;this.entries=entries;}
 @GetMapping("/entries") public Map<String,Object> entries(@RequestParam String source,@RequestParam String target,@RequestParam UUID id,Authentication actor){return entries.entries(source,target,id,actor.getName());}
 @GetMapping("/initial") public Map<String,Object> initial(@RequestParam String model,@RequestParam String view,@RequestParam String field,@RequestParam UUID id,Authentication actor){return entries.initial(model,view,field,id,actor.getName());}
 @GetMapping public Map<String,Object> options(@RequestParam String source,@RequestParam String target,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){return references.options(source,target,q,page,pageSize,actor.getName());}
}
