package com.xinhuachao.platform.identity;
import java.util.*;
import java.io.*;
import java.awt.image.BufferedImage;
import javax.imageio.ImageIO;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import org.springframework.web.server.ResponseStatusException;

class BrandingTest {
 private Map<String,Object> config(){return new LinkedHashMap<>(Map.of("assistantName","芯华超助手","assistantMark","CHIP","assistantTheme","OCEAN","assistantMotion",true,"faviconMark","MONOGRAM","faviconTheme","OCEAN"));}
 @Test void configurationRejectsArbitraryAssetPointersAndInvalidPalette(){
  var d=config();d.put("assistantImageHash","borrowed");assertThrows(ResponseStatusException.class,()->BrandingController.validate(d));
  d.remove("assistantImageHash");d.put("assistantTheme","javascript:alert(1)");assertThrows(ResponseStatusException.class,()->BrandingController.validate(d));
  d.put("assistantTheme",null);assertThrows(ResponseStatusException.class,()->BrandingController.validate(d));
 }
 @Test void uploadedMarkupAndOversizedHeadersAreRejected()throws Exception{
  assertThrows(ResponseStatusException.class,()->BrandingController.normalizeImage("data:image/svg+xml;base64,"+Base64.getEncoder().encodeToString("<svg onload='alert(1)'/>".getBytes())));
  assertThrows(ResponseStatusException.class,()->BrandingController.normalizeImage("data:image/png;base64,"+Base64.getEncoder().encodeToString("<svg/>".getBytes())));
  var image=new BufferedImage(1025,1,BufferedImage.TYPE_INT_ARGB);var out=new ByteArrayOutputStream();ImageIO.write(image,"png",out);
  assertThrows(ResponseStatusException.class,()->BrandingController.normalizeImage("data:image/png;base64,"+Base64.getEncoder().encodeToString(out.toByteArray())));
 }
 @Test void uploadBecomesBoundedSquarePng()throws Exception{
  var source=new BufferedImage(100,50,BufferedImage.TYPE_INT_ARGB);source.setRGB(50,25,0xff12abcd);var out=new ByteArrayOutputStream();ImageIO.write(source,"png",out);
  byte[] bytes=BrandingController.normalizeImage("data:image/png;base64,"+Base64.getEncoder().encodeToString(out.toByteArray()));var result=ImageIO.read(new ByteArrayInputStream(bytes));
  assertEquals(256,result.getWidth());assertEquals(256,result.getHeight());assertEquals(0,result.getRGB(0,0));assertTrue(bytes.length<300000);
 }
}
