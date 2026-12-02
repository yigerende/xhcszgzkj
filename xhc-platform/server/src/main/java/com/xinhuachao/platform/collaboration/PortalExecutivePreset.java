package com.xinhuachao.platform.collaboration;

import java.util.*;
import org.springframework.stereotype.Component;
import org.springframework.core.io.ClassPathResource;

/** Suggested layout only. Existing drafts/releases are never overwritten on startup. */
@Component
public class PortalExecutivePreset {
 final CollaborationSupport s;final String configuration;
 public PortalExecutivePreset(CollaborationSupport s)throws Exception{this.s=s;try(var in=new ClassPathResource("portal/executive-dashboard.json").getInputStream()){configuration=new String(in.readAllBytes(),java.nio.charset.StandardCharsets.UTF_8);}}
 public Map<String,Object> configuration(String actor){var c=s.parse(configuration);c.put("audience",List.of(Map.of("type","USER","id",actor,"minLevel",0,"maxLevel",100,"descendants",false)));return c;}
}
