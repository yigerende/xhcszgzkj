package com.xinhuachao.platform.collaboration;

import java.util.*;
import org.springframework.stereotype.Service;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Optional organizational slice, always intersected with the viewer's normal data policy. */
@Service
public class PortalSubjectScope {
 final CollaborationSupport s;
 public PortalSubjectScope(CollaborationSupport s){this.s=s;}
 public record Selection(String organization,String person,String position){public boolean selected(){return !organization.isBlank()||!person.isBlank()||!position.isBlank();}}
 public static final Selection ALL=new Selection("","","");
 public Selection select(String organization,String person,String position,String actor){
  if(organization.length()>64||person.length()>100||position.length()>64)throw bad("部门、人员或岗位标识过长");
  var selection=new Selection(organization,person,position);if(!selection.selected())return selection;
  s.require(actor,"directory:read");
  if(!organization.isBlank()&&s.db.sql(PortalDirectoryController.ACTIVE+"SELECT count(*) FROM active_org WHERE id=:id").param("id",organization).query(Integer.class).single()!=1)throw bad("部门不存在或已停用");
  if(!person.isBlank()&&s.db.sql("SELECT count(*) FROM app_user u JOIN ("+PortalDirectoryController.ACTIVE+"SELECT * FROM active_org) o ON o.id=u.org_id WHERE u.enabled AND u.username=:id").param("id",person).query(Integer.class).single()!=1)throw bad("人员不存在或已停用");
  if(!position.isBlank()&&s.db.sql("SELECT count(*) FROM app_position p JOIN ("+PortalDirectoryController.ACTIVE+"SELECT * FROM active_org) o ON o.id=p.org_id WHERE p.enabled AND p.id=:id").param("id",position).query(Integer.class).single()!=1)throw bad("岗位不存在或已停用");
  com.xinhuachao.platform.audit.AuditContext.current().details.putAll(Map.of("analysisOrganization",organization,"analysisPerson",person,"analysisPosition",position));
  return selection;
 }
 public String field(Map<String,Object> metric,Selection scope){
  String person=Objects.toString(metric.get("scopePersonField"),""),department=Objects.toString(metric.get("scopeDepartmentField"),"");
  return !scope.person().isBlank()||!scope.position().isBlank()?person:!department.isBlank()?department:person;
 }
 public Set<String> dependencies(Map<String,Object> metric,Selection scope){
  var keys=new HashSet<String>();if(!scope.selected())return keys;
  String person=Objects.toString(metric.get("scopePersonField"),""),department=Objects.toString(metric.get("scopeDepartmentField"),"");
  if(!scope.person().isBlank()||!scope.position().isBlank())keys.add(person);
  if(!scope.organization().isBlank())keys.add(!department.isBlank()?department:person);
  keys.removeIf(k->k.isBlank()||k.startsWith("@"));return keys;
 }
 public static String organizations(String param){return "WITH RECURSIVE selected_org AS (SELECT id FROM org_unit WHERE enabled AND id=:"+param+" UNION SELECT o.id FROM org_unit o JOIN selected_org p ON o.parent_id=p.id WHERE o.enabled) SELECT id FROM selected_org";}
 String identity(String key,String parameter,Map<String,Object> params){params.put(parameter,key);return key.equals("@owner")?"r.owner":"r.data->:"+parameter+"->>'id'";}
 public String condition(Map<String,Object> metric,Selection scope,Map<String,Object> params){
  if(!scope.selected())return "true";
  String key=field(metric,scope);if(key.isBlank())return null;
  String person=Objects.toString(metric.get("scopePersonField"),""),department=Objects.toString(metric.get("scopeDepartmentField"),"");var clauses=new ArrayList<String>();
  if(!scope.person().isBlank()){params.put("subjectPerson",scope.person());clauses.add(identity(person,"subjectPersonField",params)+"=:subjectPerson");}
  if(!scope.position().isBlank()){params.put("subjectPosition",scope.position());clauses.add(identity(person,"subjectPersonField",params)+" IN (SELECT up.username FROM user_position up WHERE up.position_id=:subjectPosition)");}
  if(!scope.organization().isBlank()){
   params.put("subjectOrganization",scope.organization());String orgs=organizations("subjectOrganization");
   clauses.add(!department.isBlank()?identity(department,"subjectDepartmentField",params)+" IN ("+orgs+")":identity(person,"subjectPersonField",params)+" IN (SELECT u.username FROM app_user u WHERE u.org_id IN ("+orgs+"))");
  }
  return "("+String.join(" AND ",clauses)+")";
 }
}
