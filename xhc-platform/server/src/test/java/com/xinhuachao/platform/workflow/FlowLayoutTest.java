package com.xinhuachao.platform.workflow;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FlowLayoutTest {
 @Test void visualLayoutCannotAlterRouting(){
  var f=new FlowConnectionsTest();var d=f.graph(List.of(f.edge("e1","napplication","narchive",null)),List.of());
  var converter=new org.flowable.bpmn.converter.BpmnXMLConverter();
  var before=converter.convertToXML(FlowDefinition.bpmn("layout","Layout",d));
  d.put("layout",Map.of("nodes",Map.of("napplication",Map.of("x",180,"y",80)),"edges",Map.of("e1",Map.of("x",510,"y",220)),"anchors",Map.of("e1",Map.of("from",Map.of("side","right","offset",.2),"to",Map.of("side","left","offset",.8)))));
  assertDoesNotThrow(()->FlowDefinition.validate(d,f.schema()));
  assertArrayEquals(before,converter.convertToXML(FlowDefinition.bpmn("layout","Layout",d)));
 }
 @Test void invalidAndUnboundedCoordinatesRejected(){
  for(Object value:Arrays.asList(-1,16001,Double.NaN,Double.POSITIVE_INFINITY,"120",null)){
   var point=new HashMap<String,Object>();point.put("x",value);point.put("y",20);
   assertThrows(RuntimeException.class,()->FlowLayout.validate(Map.of("layout",Map.of("nodes",Map.of("n1",point),"edges",Map.of()))));
  }
  assertThrows(RuntimeException.class,()->FlowLayout.validate(Map.of("layout",Map.of("nodes",Map.of(),"edges",Map.of(),"script","bad"))));
 }
 @Test void anchorsMustBeBoundedVisualMetadata(){
  for(String side:List.of("top","right","bottom","left"))assertDoesNotThrow(()->FlowLayout.validate(Map.of("layout",Map.of("nodes",Map.of(),"edges",Map.of(),"anchors",Map.of("e1",Map.of("to",Map.of("side",side,"offset",.75)))))));
  for(Object offset:List.of(-.1,1.1,Double.NaN,".5"))assertThrows(RuntimeException.class,()->FlowLayout.validate(Map.of("layout",Map.of("nodes",Map.of(),"edges",Map.of(),"anchors",Map.of("e1",Map.of("to",Map.of("side","top","offset",offset)))))));
  assertThrows(RuntimeException.class,()->FlowLayout.validate(Map.of("layout",Map.of("nodes",Map.of(),"edges",Map.of(),"anchors",Map.of("e1",Map.of("to",Map.of("side","middle","offset",.5)))))));
 }
}
