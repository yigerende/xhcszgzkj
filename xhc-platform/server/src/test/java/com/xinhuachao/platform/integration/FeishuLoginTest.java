package com.xinhuachao.platform.integration;

import java.util.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.data.redis.core.*;
import org.springframework.mock.web.*;
import org.springframework.security.core.userdetails.*;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;
import com.xinhuachao.platform.identity.*;
import com.xinhuachao.platform.audit.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;
import static org.junit.jupiter.api.Assertions.*;

class FeishuLoginTest {
 final JdbcClient db=mock(JdbcClient.class,RETURNS_DEEP_STUBS);
 final AccessPolicy policy=mock(AccessPolicy.class);
 final SystemAddressService addresses=mock(SystemAddressService.class);
 final FeishuClient client=mock(FeishuClient.class);
 final ObjectMapper json=new ObjectMapper();
 final FeishuService s=spy(new FeishuService(db,policy,mock(AuditService.class),json,addresses,client));
 final StringRedisTemplate redis=mock(StringRedisTemplate.class);
 @SuppressWarnings("unchecked") final ValueOperations<String,String> values=mock(ValueOperations.class);
 final UserDetailsService users=mock(UserDetailsService.class);
 final MobileApplicationService modules=mock(MobileApplicationService.class);
 final FeishuLoginController controller=new FeishuLoginController(s,redis,users,modules,mock(MenuController.class));
 final UUID aid=UUID.randomUUID(),mid=UUID.randomUUID();
 final Map<String,Object> app=new HashMap<>(Map.of("id",aid,"version",1,"app_id","cli_fixture","tenant_key","fixture_tenant","enabled",true,"sso_enabled",true,"mobile_application_id","research"));
 final Map<String,Object> mapping=new HashMap<>(Map.of("id",mid,"version",1,"local_id","fixture_person","enabled",true,"confirmed",true));
 final Map<String,String> states=new HashMap<>();
 MockHttpServletRequest request;String state;
 @BeforeEach void setUp(){
  when(redis.opsForValue()).thenReturn(values);when(values.increment(anyString())).thenReturn(1L);
  doAnswer(i->{states.put(i.getArgument(0),i.getArgument(1));return null;}).when(values).set(anyString(),anyString(),any(java.time.Duration.class));
  when(values.getAndDelete(anyString())).thenAnswer(i->states.remove(i.getArgument(0)));
  doReturn(Map.of("login_enabled",true,"login_app_id",aid)).when(s).settings();doReturn(app).when(s).ready(aid);doReturn(mapping).when(s).mapping(mid);
  when(addresses.settings()).thenReturn(Map.of("version",1));when(addresses.required(eq("api"),anyString())).thenReturn("https://suite.example.test/api/auth/feishu/callback");when(addresses.required(eq("mobile"),anyString())).thenAnswer(i->"https://suite.example.test/m"+i.getArgument(1));
  when(client.login(anyMap(),anyString(),anyString(),anyString())).thenReturn(Map.of("tenant_key","fixture_tenant","user_id","fixture_external"));
  when(db.sql(startsWith("SELECT * FROM feishu_identity_mapping")).param(eq("t"),any()).param(eq("u"),any()).query().listOfRows()).thenReturn(List.of(mapping));
  when(users.loadUserByUsername("fixture_person")).thenReturn(User.withUsername("fixture_person").password("unneeded").authorities("workflow:read").build());
  when(policy.permissions("fixture_person")).thenReturn(Set.of("workflow:read"));when(policy.menus(anySet())).thenReturn(List.of());
  when(modules.require(eq("research"),anyString(),anySet(),anyList())).thenReturn(Map.of("id","research"));
  request=new MockHttpServletRequest();request.setSession(new MockHttpSession());
 }
 void begin()throws Exception{begin("/modules/research");}
 void begin(String destination)throws Exception{
  var response=new MockHttpServletResponse();controller.login("mobile",destination,request,response);
  var query=URI.create(response.getRedirectedUrl()).getRawQuery();var params=new HashMap<String,String>();for(var p:query.split("&")){var pair=p.split("=",2);params.put(pair[0],URLDecoder.decode(pair[1],StandardCharsets.UTF_8));}
  state=params.get("state");assertEquals("accounts.feishu.cn",URI.create(response.getRedirectedUrl()).getHost());
  var saved=json.readValue(states.get("xhc:feishu:state:"+FeishuService.hash(state)),Map.class);
  assertEquals(Base64.getUrlEncoder().withoutPadding().encodeToString(HexFormat.of().parseHex(FeishuService.hash((String)saved.get("verifier")))),params.get("code_challenge"));
  assertEquals("S256",params.get("code_challenge_method"));
 }
 @AfterEach void clear(){SecurityContextHolder.clearContext();}
 @Test void validLoginRotatesSessionAndConsumesState()throws Exception{
  begin();String before=request.getSession().getId();var response=new MockHttpServletResponse();controller.callback("fixture_code",state,null,request,response);
  assertNotEquals(before,request.getSession().getId());assertEquals("fixture_person",SecurityContextHolder.getContext().getAuthentication().getName());assertEquals("https://suite.example.test/m/modules/research",response.getRedirectedUrl());
  assertNotNull(request.getSession().getAttribute("XHC_FEISHU"));assertThrows(ResponseStatusException.class,()->controller.callback("fixture_code",state,null,request,new MockHttpServletResponse()));verify(client,times(1)).login(anyMap(),anyString(),anyString(),anyString());
 }
 @Test void homepageSelectsAuthorizedPrimaryDeskAndKeepsExplicitDestinations()throws Exception{
  app.remove("mobile_application_id");
  when(modules.available(eq("fixture_person"),anySet(),anyList())).thenReturn(List.of(
    Map.of("mode","WORKBENCH","path","/modules/self-service","employee",true),
    Map.of("mode","WORKBENCH","path","/modules/warehouse","positionMatch",true),
    Map.of("mode","WORKBENCH","path","/modules/finance","primaryPosition",true,"availability","PREPARING"),
    Map.of("mode","WORKBENCH","path","/modules/research","primaryPosition",true)));
  begin("/");var response=new MockHttpServletResponse();controller.callback("fixture_code",state,null,request,response);
  assertEquals("https://suite.example.test/m/modules/research",response.getRedirectedUrl());
  begin("/requests?run=fixture");response=new MockHttpServletResponse();controller.callback("fixture_code",state,null,request,response);
  assertEquals("https://suite.example.test/m/requests?run=fixture",response.getRedirectedUrl());
 }
 @Test void administratorHomepageOpensApplicationCatalog()throws Exception{
  app.remove("mobile_application_id");
  when(users.loadUserByUsername("fixture_person")).thenReturn(User.withUsername("fixture_person").password("fixture").authorities("ROLE_ADMIN").build());
  var catalog=mock(AccessPolicy.Resource.class);
  when(catalog.path()).thenReturn("/applications");
  when(policy.menus(anySet())).thenReturn(List.of(catalog));
  when(modules.available(anyString(),anySet(),anyList())).thenReturn(List.of(Map.of(
    "mode","WORKBENCH","path","/modules/research","primaryPosition",true)));
  begin("/");var response=new MockHttpServletResponse();controller.callback("fixture_code",state,null,request,response);
  assertEquals("https://suite.example.test/m/applications",response.getRedirectedUrl());
 }
 @Test void anotherBrowserCannotConsumeAuthorization()throws Exception{begin();var other=new MockHttpServletRequest();other.setSession(new MockHttpSession());assertThrows(ResponseStatusException.class,()->controller.callback("code",state,null,other,new MockHttpServletResponse()));verifyNoInteractions(client);assertTrue(states.isEmpty());}
 @Test void expiredOrUnknownStateDoesNotCallProvider(){assertThrows(ResponseStatusException.class,()->controller.callback("code","a".repeat(43),null,request,new MockHttpServletResponse()));verifyNoInteractions(client);}
 @Test void differentTenantCannotLogin()throws Exception{begin();when(client.login(anyMap(),anyString(),anyString(),anyString())).thenReturn(Map.of("tenant_key","other","user_id","fixture_external"));assertThrows(ResponseStatusException.class,()->controller.callback("code",state,null,request,new MockHttpServletResponse()));assertNull(SecurityContextHolder.getContext().getAuthentication());}
 @Test void disabledLocalAccountCannotLogin()throws Exception{begin();when(users.loadUserByUsername(anyString())).thenReturn(User.withUsername("fixture_person").password("x").disabled(true).authorities("workflow:read").build());assertThrows(ResponseStatusException.class,()->controller.callback("code",state,null,request,new MockHttpServletResponse()));}
 @Test void changedConfigInvalidatesPendingLogin()throws Exception{begin();app.put("version",2);assertThrows(ResponseStatusException.class,()->controller.callback("code",state,null,request,new MockHttpServletResponse()));verifyNoInteractions(client);}
 @Test void modulePermissionIsRequiredEvenForPcPortalEntry()throws Exception{begin();String key="xhc:feishu:state:"+FeishuService.hash(state);var saved=new HashMap<String,Object>(json.readValue(states.get(key),Map.class));saved.put("next","/?portal=hidden");saved.put("surface","pc");states.put(key,json.writeValueAsString(saved));when(modules.require(eq("research"),anyString(),anySet(),anyList())).thenThrow(FeishuService.bad("revoked"));assertThrows(ResponseStatusException.class,()->controller.callback("code",state,null,request,new MockHttpServletResponse()));assertNull(SecurityContextHolder.getContext().getAuthentication());}
 @Test void redirectsRejectExternalAndEncodedBypasses(){for(String path:List.of("https://evil.test","//evil.test","/\\evil.test","/%2f%2fevil","/api/admin","/manage/users","/ok\n"))assertThrows(ResponseStatusException.class,()->FeishuLoginController.safeNext(path));FeishuLoginController.safeNext("/modules/crm");}
 @Test void providerProjectionOmitsSensitiveFields(){var result=FeishuService.remoteFields(Map.of("user",Map.of("name","Fixture","mobile","fixture","gender",1,"custom_attrs",List.of("sensitive"))),"USER");assertEquals(Set.of("name","mobile"),result.keySet());assertThrows(ResponseStatusException.class,()->FeishuService.remoteFields(Map.of(),"USER"));}
}
