package com.xinhuachao.platform.workflow;
import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;

@RestController @RequestMapping("/api/admin/flow-designs/tests")
@PreAuthorize("hasAuthority('flows:read') and hasAuthority('flows:write')")
@Transactional
public class FlowTestController {
 private final FlowTestService tests;
 public FlowTestController(FlowTestService tests){this.tests=tests;}
 public record Create(@NotBlank @Size(max=40) String flow,@Pattern(regexp="draft|active|version:[1-9][0-9]{0,7}") @NotNull String source,@NotBlank @Size(max=64) String applicant){}
 public record Command(@Min(1) int version,@NotBlank String action,@NotNull @Size(max=80) String taskId,@NotBlank @Size(max=64) String actor,@NotNull @Size(max=256) Map<String,Object> data,@NotNull @Size(max=1000) String comment){}
 @GetMapping public Map<String,Object> list(Authentication a,@RequestParam String flow,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="10") int pageSize){return tests.list(a.getName(),flow,page,pageSize);}
 @PostMapping public Map<String,Object> create(Authentication a,@Valid @RequestBody Create in){return tests.create(a.getName(),in.flow(),in.source(),in.applicant());}
 @GetMapping("/{id}") public Map<String,Object> get(Authentication a,@PathVariable String id,@RequestParam(defaultValue="") String taskId,@RequestParam(defaultValue="") String actor){return tests.get(a.getName(),id,taskId,actor);}
 @PostMapping("/{id}/commands") public Map<String,Object> command(Authentication a,@PathVariable String id,@Valid @RequestBody Command in){return tests.command(a.getName(),id,in.version(),in.action(),in.taskId(),in.actor(),in.data(),in.comment());}
 @DeleteMapping("/{id}") public void delete(Authentication a,@PathVariable String id){tests.delete(a.getName(),id);}
}
