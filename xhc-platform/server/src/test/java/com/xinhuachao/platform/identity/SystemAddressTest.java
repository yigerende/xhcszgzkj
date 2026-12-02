package com.xinhuachao.platform.identity;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;
class SystemAddressTest {
 @Test void retainsBlankAndSupportsHttpsSubpaths(){assertEquals("",SystemAddressService.validate("",false));assertEquals("https://suite.example.test/m",SystemAddressService.validate("https://suite.example.test/m/",false));assertEquals("http://127.0.0.1:15175/m",SystemAddressService.validate("http://127.0.0.1:15175/m/",false));}
 @Test void rejectsUnsafeAddresses(){for(String v:List.of("http://example.test","https://a@b.test","https://example.test?next=bad","https://example.test/#token","https://example.test/%2f%2f","javascript:alert(1)","//example.test"))assertThrows(ResponseStatusException.class,()->SystemAddressService.validate(v,false));assertThrows(ResponseStatusException.class,()->SystemAddressService.validate("https://suite.example.test/api",true));}
}
