package com.xinhuachao.platform.integration;

import java.util.*;
import org.junit.jupiter.api.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.identity.*;
import com.xinhuachao.platform.audit.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;
import static org.junit.jupiter.api.Assertions.*;

class FeishuBatchTest {
 final JdbcClient db=mock(JdbcClient.class);final AccessPolicy access=mock(AccessPolicy.class);
 final FeishuClient client=mock(FeishuClient.class);final ObjectMapper json=new ObjectMapper();
 final FeishuService s=spy(new FeishuService(db,access,mock(AuditService.class),json,mock(SystemAddressService.class),client));
 final FeishuBatchSync service=spy(new FeishuBatchSync(s));
 final UUID appId=UUID.randomUUID(),batchId=UUID.randomUUID();final List<Map<String,Object>> writes=new ArrayList<>();
 final Map<String,Object> policy=new HashMap<>(Map.of("version",1,"target_root","0","include_users",true,"create_missing",true,"auto_changes",true));
 final Map<String,Object> cfg=new HashMap<>(Map.of("version",1,"sync_enabled",true,"directory_app_id",appId));
 final Map<String,Object> app=new HashMap<>(Map.of("id",appId,"version",1,"tenant_key","test"));
 final Map<String,Object> batch=new HashMap<>();final List<Map<String,Object>> planned=new ArrayList<>();
 @BeforeEach void setup(){
  when(access.permissions("admin")).thenReturn(Set.of("feishu:sync","feishu:write"));doReturn(policy).when(service).policy();doReturn(cfg).when(s).settings();doReturn(app).when(s).ready(appId);doReturn(planned).when(service).plan(policy,app);doReturn(batch).when(service).batch(batchId,"admin");
  batch.putAll(Map.of("status","PREVIEW","expired",false,"policy_version",1,"settings_version",1,"app_id",appId,"app_version",1));
  when(db.sql(anyString())).thenAnswer(invocation->{String sql=invocation.getArgument(0);var params=new HashMap<String,Object>();params.put("sql",sql);var statement=mock(JdbcClient.StatementSpec.class,RETURNS_SELF);
   when(statement.param(anyString(),nullable(Object.class))).thenAnswer(i->{params.put(i.getArgument(0),i.getArgument(1));return statement;});
   when(statement.update()).thenAnswer(i->{writes.add(params);return 1;});
   @SuppressWarnings("unchecked") var count=(JdbcClient.MappedQuerySpec<Long>)mock(JdbcClient.MappedQuerySpec.class);when(count.single()).thenReturn(0L);when(statement.query(Long.class)).thenReturn(count);return statement;});
 }
 static Map<String,Object> source(String id,String parent){var row=new HashMap<String,Object>(Map.of("id",id,"name",id,"version",1,"enabled",true));row.put("parent_id",parent);row.put("deleted_at",null);return row;}
 void freeze(){batch.put("source_hash",FeishuService.hash(json.writeValueAsString(planned)));batch.put("plan",json.writeValueAsString(planned));}
 Map<String,Object> item(String kind,String id,String parent){var src=source(id,parent);if(kind.equals("USER"))src.put("email","fixture@example.test");return service.item(kind,src,policy,Map.of(),Set.of("company","department"));}
 @Test void fullAndSubtreeOrderingPreservesHierarchy(){var data=List.of(source("leaf","department"),source("department","company"),source("company",null));assertEquals(List.of("company","department","leaf"),FeishuBatchSync.ordered(data,"").stream().map(d->d.get("id")).toList());assertEquals(List.of("department","leaf"),FeishuBatchSync.ordered(data,"department").stream().map(d->d.get("id")).toList());}
 @Test void brokenOrCyclicOrganizationStopsBeforeQueuing(){assertThrows(ResponseStatusException.class,()->FeishuBatchSync.ordered(List.of(source("a","b"),source("b","a")),""));assertThrows(ResponseStatusException.class,()->FeishuBatchSync.ordered(List.of(source("a","missing")),""));}
 @Test void accountWithoutOrganizationIsNotCreatedAsEmployee(){assertEquals("SKIP",item("USER","system",null).get("action"));assertEquals("SKIP",item("USER","admin","company").get("action"));}
 @Test void creatingEmployeeRequiresContactButNeverMatchesByName(){assertEquals("BLOCKED",service.item("USER",source("staff","department"),policy,Map.of(),Set.of("department")).get("action"));var result=item("USER","staff","department");assertEquals("CREATE",result.get("action"));assertTrue(result.get("externalId").toString().startsWith("xhc_"));verifyNoInteractions(client);}
 @Test void nonManagedMappingAndRootArePreserved(){var mapping=Map.<String,Object>of("id",UUID.randomUUID(),"version",2,"external_id","external","enabled",true,"confirmed",true,"managed",false);assertEquals("SKIP",service.item("DEPARTMENT",source("company",null),policy,Map.of("DEPARTMENT:company",mapping),Set.of("company")).get("action"));}
 @Test void sourceDigestIsStableAcrossMapOrderButDetectsChangedValues(){var one=source("a",null);var two=new LinkedHashMap<String,Object>();one.entrySet().stream().sorted(Map.Entry.<String,Object>comparingByKey().reversed()).forEach(e->two.put(e.getKey(),e.getValue()));assertEquals(FeishuBatchSync.sourceDigest(one),FeishuBatchSync.sourceDigest(two));two.put("name","changed");assertNotEquals(FeishuBatchSync.sourceDigest(one),FeishuBatchSync.sourceDigest(two));}
 @Test void executionQueuesParentDependenciesAndNeverCallsRemote(){planned.add(item("DEPARTMENT","company",null));planned.add(item("DEPARTMENT","department","company"));planned.add(item("USER","employee","department"));freeze();assertEquals(3,service.execute(batchId,"admin").get("count"));var jobs=writes.stream().filter(w->w.get("sql").toString().startsWith("INSERT INTO feishu_sync_job")).toList();assertEquals(3,jobs.size());assertNull(jobs.get(0).get("d"));assertEquals(jobs.get(0).get("id"),jobs.get(1).get("d"));assertEquals(jobs.get(1).get("id"),jobs.get(2).get("d"));assertTrue(jobs.stream().allMatch(j->j.get("b").equals(batchId)&&j.get("mv").equals(1)));verifyNoInteractions(client);}
 @Test void changedSourceOrConfigAndExpiredPreviewCannotExecute(){planned.add(item("DEPARTMENT","company",null));freeze();policy.put("version",2);assertThrows(ResponseStatusException.class,()->service.execute(batchId,"admin"));policy.put("version",1);planned.add(item("DEPARTMENT","department","company"));assertThrows(ResponseStatusException.class,()->service.execute(batchId,"admin"));batch.put("expired",true);assertThrows(ResponseStatusException.class,()->service.execute(batchId,"admin"));assertTrue(writes.isEmpty());verifyNoInteractions(client);}
 @Test void missingCredentialsOrPermissionCannotCreateJobs(){planned.add(item("DEPARTMENT","company",null));freeze();doThrow(FeishuService.bad("unconfigured")).when(s).ready(appId);assertThrows(ResponseStatusException.class,()->service.execute(batchId,"admin"));when(access.permissions("admin")).thenReturn(Set.of());assertThrows(ResponseStatusException.class,()->service.execute(batchId,"admin"));assertTrue(writes.isEmpty());}
 @Test void duplicateExecuteReturnsOriginalBatchWithoutNewJobs(){batch.put("status","QUEUED");assertEquals(true,service.execute(batchId,"admin").get("reused"));assertTrue(writes.isEmpty());verifyNoInteractions(client);}
 @Test void blockedPreviewNeverPartiallyQueues(){planned.add(item("DEPARTMENT","company",null));var blocked=item("USER","staff","department");blocked.put("action","BLOCKED");planned.add(blocked);freeze();assertThrows(ResponseStatusException.class,()->service.execute(batchId,"admin"));assertTrue(writes.isEmpty());}
}
