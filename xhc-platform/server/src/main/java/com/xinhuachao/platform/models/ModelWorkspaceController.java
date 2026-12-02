package com.xinhuachao.platform.models;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;

@org.springframework.transaction.annotation.Transactional(readOnly=true)
@RestController @RequestMapping("/api/models/{model}") @PreAuthorize("hasAuthority('records:read')")
public class ModelWorkspaceController {
 final ModelWorkspaceService workspaces;
 public ModelWorkspaceController(ModelWorkspaceService workspaces){this.workspaces=workspaces;}
 @GetMapping("/workspaces/{view}") public Map<String,Object> definition(@PathVariable String model,@PathVariable String view,Authentication actor){return workspaces.definition(model,view,actor.getName());}
 @GetMapping("/workspaces/{view}/page") public Map<String,Object> page(@PathVariable String model,@PathVariable String view,Authentication actor){return workspaces.page(model,view,actor.getName());}
 @GetMapping("/workspaces/{view}/records") public Map<String,Object> records(@PathVariable String model,@PathVariable String view,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="{}") String filters,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){return workspaces.records(model,view,actor.getName(),q,filters,page,pageSize);}
 @GetMapping("/workspaces/{view}/groups") public Map<String,Object> groups(@PathVariable String model,@PathVariable String view,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="{}") String filters,Authentication actor){return workspaces.groups(model,view,actor.getName(),q,filters);}
 @GetMapping("/workspaces/{view}/group-records") public Map<String,Object> groupRecords(@PathVariable String model,@PathVariable String view,@RequestParam String group,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="{}") String filters,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){return workspaces.groupedRecords(model,view,actor.getName(),q,filters,group,page,pageSize);}
 @GetMapping("/workspaces/{view}/schedule") public Map<String,Object> schedule(@PathVariable String model,@PathVariable String view,@RequestParam String from,@RequestParam String to,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="{}") String filters,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){return workspaces.scheduledRecords(model,view,actor.getName(),q,filters,from,to,page,pageSize);}
 @GetMapping("/workspaces/{view}/tabs") public Map<String,Object> tabs(@PathVariable String model,@PathVariable String view,Authentication actor){return workspaces.tabs(model,view,actor.getName());}
 @GetMapping("/workspaces/{view}/metrics") public Map<String,Object> metrics(@PathVariable String model,@PathVariable String view,Authentication actor){return workspaces.metrics(model,view,null,actor.getName());}
 @GetMapping("/records/{record}/relations/{relation}") public Map<String,Object> children(@PathVariable String model,@PathVariable UUID record,@PathVariable String relation,@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){return workspaces.children(model,record,relation,actor.getName(),page,pageSize,q);}
 @GetMapping("/records/{record}/metrics") public Map<String,Object> detailMetrics(@PathVariable String model,@PathVariable UUID record,Authentication actor){return workspaces.metrics(model,null,record,actor.getName());}
}
