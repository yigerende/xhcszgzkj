package com.xinhuachao.platform.models;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import org.springframework.web.server.ResponseStatusException;
class ScanAndMetricsTest {
 Map<String,Object> field(Map<String,Object> scan){return new LinkedHashMap<>(Map.of("key","code","label","编码","type","text","required",false,"width",1,"options",List.of(),"scan",scan));}
 @Test void supportedModesAndBoundedPayloadConfiguration(){
  assertDoesNotThrow(()->ScanConfiguration.validate(field(Map.of("formats",List.of("QR_CODE","CODE_128"),"mode","TEXT"))));
  for(String mode:List.of("JSON","URL_PARAM"))assertDoesNotThrow(()->ScanConfiguration.validate(field(Map.of("formats",List.of("QR_CODE"),"mode",mode,"key","code","prefix","MAT:"))));
  for(var scan:List.of(Map.<String,Object>of("formats",List.of(),"mode","TEXT"),Map.<String,Object>of("formats",List.of("QR_CODE","QR_CODE"),"mode","TEXT"),Map.<String,Object>of("formats",List.of("QR_CODE"),"mode","JSON","key","constructor"),Map.<String,Object>of("formats",List.of("QR_CODE"),"mode","TEXT","submit",true)))assertThrows(ResponseStatusException.class,()->ScanConfiguration.validate(field(scan)));
  var f=field(Map.of("formats",List.of("QR_CODE"),"mode","TEXT"));f.put("type","reference");assertThrows(ResponseStatusException.class,()->ScanConfiguration.validate(f));
 }
 @Test void metricsRowsRejectMalformedValues(){
  var schema=Map.<String,Object>of("fields",List.of());
  assertDoesNotThrow(()->WorkspacePresentation.validate(schema,Map.of("appearance",Map.of("metricRows",2,"mobileMetricRows",3,"metricsVisible",false))));
  for(Object invalid:List.of(0,13,1.2,"2"))assertThrows(ResponseStatusException.class,()->WorkspacePresentation.validate(schema,Map.of("appearance",Map.of("metricRows",invalid))));
  assertThrows(ResponseStatusException.class,()->WorkspacePresentation.validate(schema,Map.of("appearance",Map.of("metricsVisible","yes"))));
 }
}
