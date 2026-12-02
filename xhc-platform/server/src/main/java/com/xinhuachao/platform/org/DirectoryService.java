package com.xinhuachao.platform.org;

import java.util.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.flowable.engine.TaskService;

@Service
public class DirectoryService {
    private final JdbcClient db;
    private final TaskService tasks;
    public DirectoryService(JdbcClient db,TaskService tasks) {this.db=db;this.tasks=tasks;}
    public boolean exists(String sql,String id) {return db.sql(sql).param("id",id).query(Long.class).single()>0;}
    public void activeOrg(String id) {
        if(!exists("SELECT count(*) FROM org_unit WHERE id=:id AND enabled",id)) throw invalid("所属组织不存在或已停用");
    }
    public void memberships(String org,List<String> roles,List<String> positions) {
        activeOrg(org);
        for(var id:roles) if(!exists("SELECT count(*) FROM app_role WHERE code=:id AND enabled",id)) throw invalid("角色不存在或已停用，请重新选择");
        for(var id:positions) if(!exists("SELECT count(*) FROM app_position p JOIN org_unit o ON o.id=p.org_id WHERE p.id=:id AND p.enabled AND o.enabled",id)) throw invalid("岗位不存在或已停用，请重新选择");
    }
    public void replaceMemberships(String user,List<String> roles,List<String> positions) {
        db.sql("DELETE FROM user_role WHERE username=:u").param("u",user).update();
        for(var id:new TreeSet<>(roles)) db.sql("INSERT INTO user_role(username,role_code) VALUES (:u,:id)").param("u",user).param("id",id).update();
        db.sql("DELETE FROM user_position WHERE username=:u").param("u",user).update();
        for(var id:new LinkedHashSet<>(positions)) db.sql("INSERT INTO user_position(username,position_id,is_primary) VALUES (:u,:id,:main)").param("u",user).param("id",id).param("main",id.equals(positions.getFirst())).update();
    }
    public List<String> roles(String user) {return db.sql("SELECT role_code FROM user_role WHERE username=:u ORDER BY role_code").param("u",user).query(String.class).list();}
    public List<String> positions(String user) {return db.sql("SELECT position_id FROM user_position WHERE username=:u ORDER BY is_primary DESC,position_id").param("u",user).query(String.class).list();}
    public Map<String,Object> user(String user) {
        var rows=db.sql("SELECT username,display_name,org_id,security_level,enabled,access_version FROM app_user WHERE username=:u AND deleted_at IS NULL FOR UPDATE").param("u",user).query().listOfRows();
        if(rows.isEmpty()) throw missing();return rows.getFirst();
    }
    public Map<String,Object> userImpact(String user) {
        if(!exists("SELECT count(*) FROM app_user WHERE username=:id",user)) throw missing();
        long assigned=tasks.createTaskQuery().taskAssignee(user).count();
        long candidate=tasks.createTaskQuery().taskCandidateUser(user).count();
        long requests=db.sql("SELECT (SELECT count(*) FROM business_request WHERE applicant=:u AND status='PENDING') + (SELECT count(*) FROM workflow_run WHERE applicant=:u AND status IN ('PENDING','RETURNED'))").param("u",user).query(Long.class).single();
        long approvals=db.sql("SELECT count(*) FROM business_request WHERE approver=:u AND status='PENDING'").param("u",user).query(Long.class).single();
        return Map.of("assignedTasks",assigned,"candidateTasks",candidate,"pendingRequests",requests,"pendingApprovals",approvals,"blocked",assigned+candidate+requests+approvals>0);
    }
    public static void version(Map<String,Object> row,String field,int expected) {
        if(((Number)row.get(field)).intValue()!=expected) throw conflict("记录已被其他管理员更新，请重新加载后再保存");
    }
    public static ResponseStatusException invalid(String reason) {return new ResponseStatusException(HttpStatus.BAD_REQUEST,reason);}
    public static ResponseStatusException conflict(String reason) {return new ResponseStatusException(HttpStatus.CONFLICT,reason);}
    public static ResponseStatusException missing() {return new ResponseStatusException(HttpStatus.NOT_FOUND,"管理对象不存在");}
}
