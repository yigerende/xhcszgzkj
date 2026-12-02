package com.xinhuachao.platform.common;
import org.junit.jupiter.api.*;
import static org.junit.jupiter.api.Assertions.*;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.*;
import java.util.concurrent.atomic.AtomicInteger;
class ReadRequestMemoTest {
 void request(String method){RequestContextHolder.setRequestAttributes(new ServletRequestAttributes(new MockHttpServletRequest(method,"/test")));}
 @AfterEach void clear(){RequestContextHolder.resetRequestAttributes();}
 @Test void neverSharesAcrossRequests(){var n=new AtomicInteger();request("GET");assertEquals(1,ReadRequestMemo.get("actor:model",n::incrementAndGet));assertEquals(1,ReadRequestMemo.get("actor:model",n::incrementAndGet));request("GET");assertEquals(2,ReadRequestMemo.get("actor:model",n::incrementAndGet));}
 @Test void mutationNeverReuses(){var n=new AtomicInteger();request("POST");ReadRequestMemo.get("a",n::incrementAndGet);ReadRequestMemo.get("a",n::incrementAndGet);assertEquals(2,n.get());}
 @Test void lockInvalidationRemainsDisabled(){var n=new AtomicInteger();request("GET");ReadRequestMemo.get("a",n::incrementAndGet);ReadRequestMemo.disable();assertEquals(2,ReadRequestMemo.get("a",n::incrementAndGet));assertEquals(3,ReadRequestMemo.get("a",n::incrementAndGet));}
}
