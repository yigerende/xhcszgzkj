package com.xinhuachao.platform.models;
import java.net.http.*;
import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import tools.jackson.databind.ObjectMapper;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class AmapAddressClientTest {
 @SuppressWarnings("unchecked") private HttpResponse<String> reply(String body){HttpResponse<String> r=mock(HttpResponse.class);when(r.statusCode()).thenReturn(200);when(r.body()).thenReturn(body);return r;}
 @Test void convertsGpsBeforeLookupAndReturnsOnlyAddress()throws Exception{
  HttpClient http=mock(HttpClient.class);when(http.send(any(),any(HttpResponse.BodyHandler.class))).thenAnswer(invocation->reply("{\"status\":\"1\",\"locations\":\"116.4037,39.9101\"}")).thenAnswer(invocation->reply("{\"status\":\"1\",\"regeocode\":{\"formatted_address\":\"北京市东城区测试地址\"}}"));
  assertEquals("北京市东城区测试地址",new AmapAddressClient(new ObjectMapper(),http).resolve("TEST_KEY_NOT_REAL",39.9087,116.3975));
  var requests=ArgumentCaptor.forClass(HttpRequest.class);verify(http,times(2)).send(requests.capture(),any(HttpResponse.BodyHandler.class));
  var first=requests.getAllValues().get(0);var second=requests.getAllValues().get(1);
  assertEquals("restapi.amap.com",first.uri().getHost());assertTrue(first.uri().getQuery().contains("coordsys=gps&locations=116.397500,39.908700"));assertTrue(second.uri().getQuery().contains("location=116.4037,39.9101"));assertEquals(4,second.timeout().orElseThrow().toSeconds());
 }
 @Test void providerFailureDoesNotEchoKeyOrProviderText()throws Exception{
  HttpClient http=mock(HttpClient.class);when(http.send(any(),any(HttpResponse.BodyHandler.class))).thenAnswer(invocation->reply("{\"status\":\"0\",\"infocode\":\"10001\",\"info\":\"PRIVATE_PROVIDER_PAYLOAD\"}"));
  var e=assertThrows(ResponseStatusException.class,()->new AmapAddressClient(new ObjectMapper(),http).resolve("TEST_SECRET",22,114));assertEquals(503,e.getStatusCode().value());assertFalse(e.getMessage().contains("PRIVATE_PROVIDER_PAYLOAD"));assertFalse(e.getMessage().contains("TEST_SECRET"));verify(http,times(1)).send(any(),any(HttpResponse.BodyHandler.class));
 }
 @Test void invalidConvertedCoordinateCannotBecomeAnInjectedUrl()throws Exception{
  HttpClient http=mock(HttpClient.class);when(http.send(any(),any(HttpResponse.BodyHandler.class))).thenAnswer(invocation->reply("{\"status\":\"1\",\"locations\":\"114,22&key=other\"}"));
  assertThrows(ResponseStatusException.class,()->new AmapAddressClient(new ObjectMapper(),http).resolve("TEST_SECRET",22,114));verify(http,times(1)).send(any(),any(HttpResponse.BodyHandler.class));
 }
 @Test void networkFailureNeverLeaksUri()throws Exception{
  HttpClient http=mock(HttpClient.class);when(http.send(any(),any(HttpResponse.BodyHandler.class))).thenThrow(new IOException("url?key=TEST_SECRET&locations=PRIVATE"));
  var e=assertThrows(ResponseStatusException.class,()->new AmapAddressClient(new ObjectMapper(),http).resolve("TEST_SECRET",22,114));assertFalse(e.getMessage().contains("TEST_SECRET"));assertFalse(e.getMessage().contains("PRIVATE"));
 }
}
