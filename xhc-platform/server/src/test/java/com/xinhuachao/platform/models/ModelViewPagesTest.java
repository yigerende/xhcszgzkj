package com.xinhuachao.platform.models;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;
class ModelViewPagesTest {
 Map<String,Object> page(Object content){return Map.of("type","PAGE","content",content);}
 @Test void acceptsRegisteredKeysAndExplicitOpenMode(){
  for(String key:List.of("model:rd_task","model-view:rd_task:mine","portal:ffa1d6fc-8f91-4aa1-a165-47483d07f2c7","crm-customers","management:models"))
   for(String mode:List.of("INLINE","NEW_WINDOW"))assertDoesNotThrow(()->ModelViewPages.validateContent(page(Map.of("pageKey",key,"openMode",mode))));
 }
 @Test void rejectsExecutableUrlsAndUnrecognizedPayload(){
  for(String key:List.of("javascript:alert(1)","https://example.com","//example.com","/ledger/a?record=new","<script>",""))
   assertThrows(ResponseStatusException.class,()->ModelViewPages.validateContent(page(Map.of("pageKey",key,"openMode","INLINE"))));
  assertThrows(ResponseStatusException.class,()->ModelViewPages.validateContent(page(Map.of("pageKey","documents","openMode","INLINE","html","<b>test</b>"))));
 }
 @Test void pageMustDeclareCompleteContent(){
  for(Object content:List.of("documents",Map.of(),Map.of("pageKey","documents"),Map.of("pageKey","documents","openMode","script")))assertThrows(ResponseStatusException.class,()->ModelViewPages.validateContent(page(content)));
  assertThrows(ResponseStatusException.class,()->ModelViewPages.validateContent(Map.of("type","PAGE")));
 }
 @Test void localViewCannotSilentlyCarryPageContent(){
  assertDoesNotThrow(()->ModelViewPages.validateContent(Map.of("type","LIST")));
  assertThrows(ResponseStatusException.class,()->ModelViewPages.validateContent(Map.of("type","LIST","content",Map.of("pageKey","documents","openMode","INLINE"))));
 }
}
