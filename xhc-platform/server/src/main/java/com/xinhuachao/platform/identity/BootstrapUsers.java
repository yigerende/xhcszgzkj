package com.xinhuachao.platform.identity;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
@ConditionalOnProperty(name="xhc.bootstrap.enabled", havingValue="true")
public class BootstrapUsers implements ApplicationRunner {
    private final JdbcClient db;
    private final PasswordEncoder encoder;
    @Value("${xhc.bootstrap.admin-password}") private String adminPassword;
    @Value("${xhc.bootstrap.employee-password}") private String employeePassword;
    public BootstrapUsers(JdbcClient db, PasswordEncoder encoder) { this.db=db;this.encoder=encoder; }
    @Override @Transactional public void run(ApplicationArguments args) {
        if (db.sql("SELECT count(*) FROM app_user").query(Long.class).single() > 0) return;
        if (adminPassword.length()<16 || employeePassword.length()<16) throw new IllegalStateException("Initial account passwords must contain at least 16 characters");
        db.sql("INSERT INTO org_unit(id,parent_id,name,kind) VALUES ('company',NULL,'芯华超','COMPANY'),('example','company','示例业务部门','DEPARTMENT')").update();
        db.sql("INSERT INTO app_role(code,name) VALUES ('ADMIN','平台管理员'),('EMPLOYEE','员工')").update();
        create("admin","平台管理员",adminPassword,"company","ADMIN");
        create("employee","体验员工",employeePassword,"example","EMPLOYEE");
        for (String p : new String[]{"org:read","org:write","users:write","roles:write","forms:write","workflow:start","workflow:approve","platform:read","audit:read","audit:detail"}) {
            db.sql("INSERT INTO role_permission(role_code,permission) VALUES ('ADMIN',:p)").param("p",p).update();
        }
        db.sql("INSERT INTO role_permission(role_code,permission) VALUES ('EMPLOYEE','workflow:start')").update();
        db.sql("UPDATE app_user SET security_level=100 WHERE username='admin'").update();
        db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id) SELECT p.permission,'ROLE',p.role_code FROM role_permission p JOIN access_resource r ON r.id=p.permission").update();
        db.sql("INSERT INTO access_rule(resource_id,subject_type,subject_id) VALUES ('permissions:read','ROLE','ADMIN'),('permissions:write','ROLE','ADMIN')").update();
        db.sql("INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source) VALUES ('system:bootstrap','identity:initialize','initial-users','config','组织人员','初始化组织、开发账号及基础角色权限','identity','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system')").update();
    }
    private void create(String username,String name,String password,String org,String role) {
        db.sql("INSERT INTO app_user(username,display_name,password_hash,org_id) VALUES (:u,:n,:p,:o)")
            .param("u",username).param("n",name).param("p",encoder.encode(password)).param("o",org).update();
        db.sql("INSERT INTO user_role(username,role_code) VALUES (:u,:r)").param("u",username).param("r",role).update();
    }
}
