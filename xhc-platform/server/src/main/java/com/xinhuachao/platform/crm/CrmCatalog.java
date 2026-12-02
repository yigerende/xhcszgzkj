package com.xinhuachao.platform.crm;

import java.util.*;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;
import tools.jackson.databind.ObjectMapper;
import static com.xinhuachao.platform.models.ModelSchema.bad;

@Component
public class CrmCatalog {
 private final Map<String,Map<String,Object>> objects=new LinkedHashMap<>();
 @SuppressWarnings("unchecked") public CrmCatalog(ObjectMapper json)throws Exception{
  var list=json.readValue(new ClassPathResource("crm/catalog.json").getInputStream(),List.class);
  for(Object raw:list){var value=(Map<String,Object>)raw;objects.put((String)value.get("key"),value);}
 }
 public Map<String,Object> get(String kind){var value=objects.get(kind);if(value==null)throw bad("CRM 业务类型无效");return value;}
 public Set<String> kinds(){return objects.keySet();}
 @SuppressWarnings("unchecked") public List<Map<String,Object>> fields(String kind){return (List<Map<String,Object>>)get(kind).get("fields");}
 @SuppressWarnings("unchecked") public List<String> states(String kind){return (List<String>)get(kind).get("states");}
 public boolean financial(Map<String,Object> f){return (Boolean.TRUE.equals(f.get("sensitive"))||"money".equals(f.get("type")))&&!Set.of("phone","email").contains(f.get("key"));}
 public String fieldPermission(Map<String,Object> f,String op){return !Boolean.TRUE.equals(f.get("sensitive"))&&!"money".equals(f.get("type"))?null:"crm:"+(financial(f)?"financial":"contact")+":"+op;}
}
