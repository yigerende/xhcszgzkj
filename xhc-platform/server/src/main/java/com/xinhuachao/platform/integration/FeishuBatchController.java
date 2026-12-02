package com.xinhuachao.platform.integration;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
@RestController @RequestMapping("/api/admin/feishu/sync") @PreAuthorize("hasAuthority('feishu:read')")
public class FeishuBatchController {
 private final FeishuBatchSync service;
 public FeishuBatchController(FeishuBatchSync service){this.service=service;}
 @GetMapping("/policy") public Map<String,Object> policy(){return service.policy();}
 @PutMapping("/policy") @PreAuthorize("hasAuthority('feishu:write')") public Map<String,Object> save(@RequestBody Map<String,Object> body,Authentication auth){return service.save(body,auth.getName());}
 @PostMapping("/batches/preview") @PreAuthorize("hasAuthority('feishu:sync')") public Map<String,Object> preview(Authentication auth){return service.preview(auth.getName());}
 @GetMapping("/batches/{id}") public Map<String,Object> batch(@PathVariable UUID id,Authentication auth){return service.overview(id,auth.getName());}
 @GetMapping("/batches/{id}/items") public Map<String,Object> items(@PathVariable UUID id,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,@RequestParam(defaultValue="ALL") String action,Authentication auth){return service.page(id,auth.getName(),page,pageSize,action);}
 @PostMapping("/batches/{id}/execute") @PreAuthorize("hasAuthority('feishu:sync')") public Map<String,Object> execute(@PathVariable UUID id,Authentication auth){return service.execute(id,auth.getName());}
}
