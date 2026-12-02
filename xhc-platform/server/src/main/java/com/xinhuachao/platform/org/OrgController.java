package com.xinhuachao.platform.org;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.core.Authentication;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import com.xinhuachao.platform.audit.AuditService;
import static com.xinhuachao.platform.audit.AuditCatalog.op;
import static com.xinhuachao.platform.audit.AuditService.change;

@RestController
@RequestMapping("/api/admin/org")
public class OrgController {
    private final OrgMapper mapper;
    private final JdbcClient db;
    private final AuditService audit;
    private final com.xinhuachao.platform.identity.AccessPolicy policy;
    private final DirectoryService directory;
    public OrgController(OrgMapper mapper,JdbcClient db,AuditService audit,com.xinhuachao.platform.identity.AccessPolicy policy,DirectoryService directory) {this.mapper=mapper;this.db=db;this.audit=audit;this.policy=policy;this.directory=directory;}
    @GetMapping @PreAuthorize("hasAuthority('org:read')") public List<OrgMapper.Unit> list() {return mapper.list();}
    public record Create(@NotBlank @Size(max=100) String name, @NotBlank @Size(max=64) String parentId,@Pattern(regexp="BRANCH|DEPARTMENT") String kind) {}
    @PostMapping @PreAuthorize("hasAuthority('org:write')") @Transactional
    public Map<String,String> create(@Valid @RequestBody Create input,Authentication auth) {
        policy.lockChanges();directory.activeOrg(input.parentId());
        if(db.sql("SELECT count(*) FROM org_unit WHERE parent_id=:parent AND name=:name").param("parent",input.parentId()).param("name",input.name().trim()).query(Long.class).single()>0)throw DirectoryService.conflict("同一上级下已存在同名组织");
        var id=UUID.randomUUID().toString();
        var kind=input.kind()==null?"DEPARTMENT":input.kind();
        if(kind.equals("BRANCH") && db.sql("SELECT count(*) FROM org_unit WHERE id=:id AND kind IN ('COMPANY','BRANCH')").param("id",input.parentId()).query(Long.class).single()==0)
            throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.BAD_REQUEST,"分部必须建立在公司或分部下");
        db.sql("INSERT INTO org_unit(id,parent_id,name,kind) VALUES (:id,:parent,:name,:kind)").param("id",id).param("parent",input.parentId()).param("name",input.name().trim()).param("kind",kind).update();
        audit.record(op("config","组织人员","org:create","新增组织部门","org",id),input.name().trim(),
            List.of(change("name","组织名称",null,input.name().trim()),change("parentId","上级组织",null,input.parentId()),change("kind","组织类型",null,kind)),Map.of());
        return Map.of("id",id);
    }
}
