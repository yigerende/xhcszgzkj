package com.xinhuachao.platform.identity;

import java.util.*;
import org.springframework.core.io.ClassPathResource;
import tools.jackson.databind.json.JsonMapper;

/** Closed page/endpoint catalogue shared with the clients. Menu grants never grant domain actions. */
public final class ManagementPages {
    public record Page(String key,String name,String view,String adminPath,List<String> permissions,List<String> api,List<String> readApi) {
        public String pageKey(){return "management:"+key;}
        public String path(){return "/manage/"+key;}
        public boolean granted(Set<String> grants){return permissions.stream().anyMatch(grants::contains);}
    }
    public static final List<Page> ALL=load();
    private static List<Page> load(){
        try(var input=new ClassPathResource("management/pages.json").getInputStream()){
            return List.of(JsonMapper.builder().build().readValue(input,Page[].class));
        }catch(Exception ex){throw new IllegalStateException("Management page registry is unavailable",ex);}
    }
    public static Optional<Page> byKey(String key){return ALL.stream().filter(p->p.pageKey().equals(key)).findFirst();}
    public static boolean visible(String key,Set<String> grants){return byKey(key).map(p->p.granted(grants)).orElse(false);}
    private static boolean matches(String path,String prefix){return path.equals(prefix)||path.startsWith(prefix+"/");}
    public static boolean apiAllowed(String uri,String method,Set<String> grants,List<AccessPolicy.Resource> menus){
        if(!uri.startsWith("/api/admin/"))return false;
        String path=uri.substring("/api/admin/".length());boolean read=method.equals("GET")||method.equals("HEAD");
        return menus.stream().filter(m->grants.contains(m.id())).map(m->byKey(m.pageKey()).orElse(null))
            .filter(Objects::nonNull).filter(p->p.granted(grants))
            .anyMatch(p->p.api().stream().anyMatch(prefix->matches(path,prefix)) || read&&p.readApi().stream().anyMatch(prefix->matches(path,prefix)));
    }
    private ManagementPages(){}
}
