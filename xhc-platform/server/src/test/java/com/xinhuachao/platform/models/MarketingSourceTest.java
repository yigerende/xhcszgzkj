package com.xinhuachao.platform.models;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class MarketingSourceTest {
 @Test void quarterBoundariesAndLeapYear(){
  assertEquals("2026-10-01",RecordSourceService.transform("2026-Q4","PERIOD_START"));
  assertEquals("2026-12-31",RecordSourceService.transform("2026-Q4","PERIOD_END"));
  assertEquals("2024-02-29",RecordSourceService.transform("2024-02","PERIOD_END"));
  assertThrows(RuntimeException.class,()->RecordSourceService.transform("2026-Q5","PERIOD_END"));
 }
 @Test void snapshotRetainsItemsAndAttachmentsWithoutBreakingFieldLimit() throws Exception {
  var catalog=new com.xinhuachao.platform.crm.CrmCatalog(new tools.jackson.databind.ObjectMapper());
  var schema=com.xinhuachao.platform.crm.CrmSnapshotMapping.schema(catalog);
  assertTrue(ModelSchema.fields(schema).size()<=40);
  var fields=ModelSchema.fields(schema);
  var items=fields.stream().filter(f->"items".equals(f.get("key"))).findFirst().orElseThrow();
  assertEquals("subtable",items.get("type"));
  var children=ModelSchema.fields(ModelSchema.config(items));
  assertTrue(children.stream().map(f->f.get("key")).toList().containsAll(java.util.List.of("product","quantity","price","discount","tax","total")));
  assertEquals("attachment",fields.stream().filter(f->"files".equals(f.get("key"))).findFirst().orElseThrow().get("type"));
 }
}
