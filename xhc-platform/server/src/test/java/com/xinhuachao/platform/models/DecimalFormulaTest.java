package com.xinhuachao.platform.models;

import java.math.BigDecimal;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;

class DecimalFormulaTest {
 Map<String,Object> field(String key,Map<String,Object> calculation){var f=new LinkedHashMap<String,Object>(Map.of("key",key,"label",key,"type","number","required",false,"width",1,"options",List.of()));if(calculation!=null)f.put("calculation",calculation);return f;}
 Map<String,Object> expr(String text){return Map.of("op","EXPRESSION","expression",text,"scale",2);}
 Map<String,Object> schema(Map<String,Object>...fields){var all=new ArrayList<Map<String,Object>>(List.of(fields));all.add(Map.of("key","title","label","标题","type","text","required",true,"width",1,"options",List.of()));return Map.of("titleField","title","fields",all);}
 BigDecimal result(Map<String,Object> schema,Map<String,Object> data,String key){ModelSchema.validate(schema);return (BigDecimal)ModelSchema.data(schema,data,true).get(key);}
 @Test void exactDecimalAndDependencyOrder(){var s=schema(field("net",expr("MAX(0, gross - deduction)")),field("deduction",null),field("gross",expr("base * 0.1 + base * 0.2")),field("base",null));assertEquals(new BigDecimal("0.29"),result(s,Map.of("base",1,"deduction",new BigDecimal("0.01")),"net"));}
 @Test void roundAndDivision(){var s=schema(field("a",null),field("b",null),field("v",expr("ROUND(a / b, 2) + ABS(-0.005)")));assertEquals(new BigDecimal("3.34"),result(s,Map.of("a",10,"b",3),"v"));assertThrows(ResponseStatusException.class,()->result(s,Map.of("a",1,"b",0),"v"));}
 @Test void bracketsAtBoundary(){var last=new LinkedHashMap<String,Object>();last.put("max",null);last.put("rate",new BigDecimal("0.1"));last.put("deduction",2520);var c=Map.<String,Object>of("op","BRACKETS","input","taxable","bands",List.of(Map.of("max",36000,"rate",new BigDecimal("0.03"),"deduction",0),last),"scale",2);var s=schema(field("taxable",null),field("tax",c));assertEquals(new BigDecimal("1080.00"),result(s,Map.of("taxable",36000),"tax"));assertEquals(new BigDecimal("1080.10"),result(s,Map.of("taxable",36001),"tax"));}
 @Test void rejectsCyclesAndUnknownFields(){assertThrows(ResponseStatusException.class,()->ModelSchema.validate(schema(field("a",expr("b + 1")),field("b",expr("a + 1")))));assertThrows(ResponseStatusException.class,()->ModelSchema.validate(schema(field("a",expr("unknown + 1")))));}
 @Test void rejectsExecutableSyntaxAndUnboundedExpressions(){for(String value:List.of("fetch('url')","a.constructor", "1;exit()", "1e999", "((((((((((((((((((a))))))))))))))))))"))assertThrows(ResponseStatusException.class,()->ModelSchema.validate(schema(field("a",null),field("b",expr(value)))));}
 @Test void preservesExistingMultiplyAndSubtableSum(){var s=schema(field("a",null),field("square",Map.of("op","MULTIPLY","left","a","right","a","scale",2)));assertEquals(new BigDecimal("2.25"),result(s,Map.of("a",new BigDecimal("1.5")),"square"));}
}
