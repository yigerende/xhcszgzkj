package com.xinhuachao.platform.models;
import java.util.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import org.springframework.web.server.ResponseStatusException;
class TableMatchConstraintTest {
 Map<String,Object> rule(){return Map.of("type","TABLE_MATCH","rows","scores","targetRows","basis","field","code","mappings",Map.of("weight","weight","name","name"),"message","目标必须完整且权重不能改变");}
 Map<String,Object> row(String code,Object weight){return Map.of("code",code,"name","质量","weight",weight,"score",90);}
 void check(List<?> rows,List<?> basis,boolean draft){TableMatchConstraint.enforce(rule(),Map.of("scores",rows,"basis",basis),draft);}
 @Test void reorderAndNumericEquivalence(){assertDoesNotThrow(()->check(List.of(row("b",40),row("a",new BigDecimal("60.00"))),List.of(row("a",60),row("b",40)),false));}
 @Test void rejectsOmissionInsertionDuplicatesAndAlteredWeights(){var basis=List.of(row("a",60),row("b",40));for(var rows:List.of(List.of(row("a",60)),List.of(row("a",60),row("b",40),row("c",10)),List.of(row("a",60),row("a",40)),List.of(row("a",90),row("b",10))))assertThrows(ResponseStatusException.class,()->check(rows,basis,false));}
 @Test void draftAllowsIncompleteButNeverTampering(){assertDoesNotThrow(()->check(List.of(),List.of(row("a",100)),true));assertThrows(ResponseStatusException.class,()->check(List.of(row("a",50)),List.of(row("a",100)),true));assertThrows(ResponseStatusException.class,()->check(List.of(),List.of(),false));}
 @Test void rejectsInvalidSchema(){assertThrows(ResponseStatusException.class,()->TableMatchConstraint.validate(Map.of("fields",List.of()),rule()));}
}
