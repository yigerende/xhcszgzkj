package com.xinhuachao.platform.models;
import java.util.*;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** File references inherit the top-level field's authorization, including detail rows. */
public final class ModelAttachments {
 private ModelAttachments(){}
 public static Map<String,Set<String>> collect(Map<String,Object> schema,Map<String,Object> data){var out=new LinkedHashMap<String,Set<String>>();collect(schema,data,null,out);return out;}
 private static void collect(Map<String,Object> schema,Map<String,Object> data,String parent,Map<String,Set<String>> out){for(var f:fields(schema)){String key=(String)f.get("key"),top=parent==null?key:parent;Object value=data.get(key);if("attachment".equals(f.get("type"))&&value instanceof List<?> list)for(Object raw:list)if(raw instanceof Map<?,?> m&&m.get("id") instanceof String id)out.computeIfAbsent(top,k->new LinkedHashSet<>()).add(id);if("subtable".equals(f.get("type"))&&value instanceof List<?> rows)for(Object raw:rows)if(raw instanceof Map<?,?>)collect(config(f),cast(raw),top,out);}}
 public static boolean contains(Map<String,Object> schema,Map<String,Object> data,String file){return collect(schema,data).values().stream().anyMatch(ids->ids.contains(file));}
}
