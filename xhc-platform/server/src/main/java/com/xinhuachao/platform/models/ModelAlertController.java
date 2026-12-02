package com.xinhuachao.platform.models;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
@RestController public class ModelAlertController {
 final ModelService s;final ModelAlertService alerts;
 public ModelAlertController(ModelService s,ModelAlertService alerts){this.s=s;this.alerts=alerts;}
 @GetMapping("/api/admin/models/{model}/alerts/status") @PreAuthorize("hasAuthority('models:read')") public Object status(@PathVariable String model){return Map.of("items",alerts.status(model));}
 @PostMapping("/api/admin/models/{model}/alerts/{rule}/check") @Transactional @PreAuthorize("hasAuthority('models:read') and hasAuthority('models:write')") public Object check(@PathVariable String model,@PathVariable String rule,Authentication actor){s.policy.lockUse();s.require(actor.getName(),"models:read","models:write");alerts.scan(model,rule,true);return Map.of("items",alerts.status(model));}
 @GetMapping("/api/models/{model}/alerts") @Transactional(readOnly=true) @PreAuthorize("hasAuthority('records:read')") public Object list(@PathVariable String model,@RequestParam(required=false) String record,@RequestParam(defaultValue="OPEN") String status,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize,Authentication actor){return alerts.list(model,actor.getName(),record,page,pageSize,status);}
 @PostMapping("/api/models/{model}/alerts/{id}/acknowledge") @Transactional @PreAuthorize("hasAuthority('records:read')") public Object acknowledge(@PathVariable String model,@PathVariable UUID id,Authentication actor){alerts.acknowledge(model,id,actor.getName());return Map.of("acknowledged",true);}
}
