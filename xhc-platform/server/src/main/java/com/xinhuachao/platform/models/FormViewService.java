package com.xinhuachao.platform.models;

import java.util.*;
import org.springframework.stereotype.Service;
import static com.xinhuachao.platform.models.ModelSchema.*;

@Service public class FormViewService {
 final ModelService s;public FormViewService(ModelService s){this.s=s;}
 public Map<String,Object> resolve(Map<String,Object> schema,Object raw,String model,int version){
  var base=schema.get("presentation") instanceof Map<?,?>?cast(schema.get("presentation")):Map.<String,Object>of();if(raw==null)return base;
  if(!(raw instanceof Map<?,?>))throw bad("节点模板绑定无效");var binding=cast(raw);String mode=String.valueOf(binding.get("mode"));
  if(mode.equals("INHERIT")&&binding.keySet().equals(Set.of("mode")))return base;
  if(mode.equals("CUSTOM")&&binding.keySet().equals(Set.of("mode","config"))&&binding.get("config") instanceof Map<?,?>){var config=cast(binding.get("config"));FormPresentation.validate(config,schema);return config;}
  if(!mode.equals("TEMPLATE")||!binding.keySet().equals(Set.of("mode","id","version"))||!(binding.get("id") instanceof String id)||!(binding.get("version") instanceof Number n)||n.intValue()<1||n.doubleValue()!=n.intValue())throw bad("请选择继承、独立配置或已发布模板版本");
  var row=s.db.sql("SELECT t.model_id,t.model_version,r.definition::text AS definition_json FROM form_view_template t JOIN form_view_release r ON r.template_id=t.id WHERE t.id=:id AND r.version=:v").param("id",id).param("v",n.intValue()).query().listOfRows().stream().findFirst().orElseThrow(ModelService::missing);
  if(!model.equals(row.get("model_id"))||ModelService.integer(row,"model_version")!=version)throw bad("模板与流程绑定的模型版本不一致");return s.parse(row.get("definition_json"));
 }
 public Map<String,Object> apply(Map<String,Object> schema,Map<String,Object> presentation){var out=new LinkedHashMap<>(schema);out.put("presentation",presentation);return out;}
}
