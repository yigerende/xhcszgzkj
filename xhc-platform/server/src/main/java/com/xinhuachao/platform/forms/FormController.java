package com.xinhuachao.platform.forms;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import tools.jackson.databind.ObjectMapper;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import com.xinhuachao.platform.audit.AuditService;
import static com.xinhuachao.platform.audit.AuditCatalog.op;
import static com.xinhuachao.platform.audit.AuditService.change;

@RestController
@RequestMapping("/api/admin/forms")
@org.springframework.security.access.prepost.PreAuthorize("hasAuthority('forms:write')")
public class FormController {
    private final JdbcClient db;
    private final ObjectMapper json;
    private final AuditService audit;
    private final com.xinhuachao.platform.identity.AccessPolicy policy;
    public FormController(JdbcClient db,ObjectMapper json,AuditService audit,com.xinhuachao.platform.identity.AccessPolicy policy) {this.db=db;this.json=json;this.audit=audit;this.policy=policy;}
    public record Save(@NotBlank @Size(max=100) String name,@NotNull List<Map<String,Object>> rules,@NotNull Map<String,Object> options,@Min(0) int version) {}
    @GetMapping public List<Map<String,Object>> list() {
        return db.sql("SELECT id,name,version,updated_by,updated_at FROM form_definition ORDER BY updated_at DESC").query().listOfRows();
    }
    @GetMapping("/{id}") public Map<String,Object> get(@PathVariable String id) {
        var row=db.sql("SELECT id,name,rules::text,options::text,version FROM form_definition WHERE id=:id").param("id",id).query().listOfRows().stream().findFirst();
        if(row.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND,"表单尚未保存");
        var result=new LinkedHashMap<>(row.get());
        result.put("rules",json.readValue((String)result.get("rules"),List.class));
        result.put("options",json.readValue((String)result.get("options"),Map.class));
        return result;
    }
    @PutMapping("/{id}") @Transactional @org.springframework.security.access.prepost.PreAuthorize("hasAuthority('forms:write')")
    public Map<String,Object> save(@PathVariable String id,@Valid @RequestBody Save input,Authentication auth) {
        policy.lockChanges();if(!policy.permissions(auth.getName()).contains("forms:write"))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"没有表单设计权限");
        if(!id.matches("[a-zA-Z0-9_-]{1,64}")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"表单标识格式不正确");
        var rules=json.writeValueAsString(input.rules());var options=json.writeValueAsString(input.options());
        if(rules.length()+options.length()>500000) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"表单配置过大");
        var previous=db.sql("SELECT name,version,jsonb_array_length(rules) AS field_count,(rules=CAST(:rules AS jsonb) AND options=CAST(:options AS jsonb)) AS same_schema FROM form_definition WHERE id=:id FOR UPDATE").param("id",id).param("rules",rules).param("options",options).query().listOfRows();
        Map<String,Object> before=previous.isEmpty()?Map.of():previous.getFirst();
        int changed;
        if(input.version()==0) {
            changed=db.sql("INSERT INTO form_definition(id,name,rules,options,updated_by) VALUES (:id,:name,CAST(:rules AS jsonb),CAST(:options AS jsonb),:user) ON CONFLICT(id) DO NOTHING")
                .param("id",id).param("name",input.name()).param("rules",rules).param("options",options).param("user",auth.getName()).update();
        } else {
            changed=db.sql("UPDATE form_definition SET name=:name,rules=CAST(:rules AS jsonb),options=CAST(:options AS jsonb),version=version+1,updated_by=:user,updated_at=now() WHERE id=:id AND version=:version")
                .param("name",input.name()).param("rules",rules).param("options",options).param("user",auth.getName()).param("id",id).param("version",input.version()).update();
        }
        if(changed!=1) throw new ResponseStatusException(HttpStatus.CONFLICT,"配置已被其他人修改，请重新加载");
        audit.record(op("config","表单设计","form:save","保存表单草稿","form",id),input.name(),
            List.of(change("name","表单名称",before.get("name"),input.name()),change("version","草稿版本",before.get("version"),input.version()+1),
                change("fieldCount","顶层组件数量",before.get("field_count"),input.rules().size())),Map.of("schemaContentOmitted",true,"schemaChanged",!Boolean.TRUE.equals(before.get("same_schema"))));
        return Map.of("id",id,"version",input.version()+1);
    }
}
