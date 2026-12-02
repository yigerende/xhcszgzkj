package com.xinhuachao.platform.models;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class SubtableSelectionTest {
 Map<String,Object> field(String key,String type){return new LinkedHashMap<>(Map.of("key",key,"label",key,"type",type,"required",true,"width",1,"options",List.of()));}
 Map<String,Object> schema(){var option=field("kind","select");option.put("options",List.of("原理图","Layout"));var detail=field("tasks","subtable");detail.put("config",Map.of("fields",List.of(field("name","text"),option),"selectionField","kind","selectionTitle","name"));return Map.of("titleField","title","fields",List.of(field("title","text"),detail));}
 @Test void selectedOptionsProduceDistinctRowsAndCannotBeForged(){var s=schema();ModelSchema.validate(s);var a=Map.of("name","原理图","kind","原理图");var b=Map.of("name","Layout","kind","Layout");assertEquals(2,((List<?>)ModelSchema.data(s,Map.of("title","验证","tasks",List.of(a,b))).get("tasks")).size());assertThrows(RuntimeException.class,()->ModelSchema.data(s,Map.of("title","验证","tasks",List.of(a,a))));assertThrows(RuntimeException.class,()->ModelSchema.data(s,Map.of("title","验证","tasks",List.of(Map.of("name","伪造","kind","不存在")))));assertThrows(RuntimeException.class,()->ModelSchema.data(s,Map.of("title","验证","tasks",List.of())));}
 @Test void choiceSourceMustBeASelectColumn(){var s=schema();var detail=ModelSchema.fields(s).get(1);detail.put("config",Map.of("fields",ModelSchema.config(detail).get("fields"),"selectionField","name"));assertThrows(RuntimeException.class,()->ModelSchema.validate(s));}
}
