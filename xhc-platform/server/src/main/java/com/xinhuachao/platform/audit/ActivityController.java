package com.xinhuachao.platform.audit;

import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class ActivityController {
    private static final Set<String> PAGES=Set.of("notices","calendar","delegations","flow-operations","crm","browsers","messages","home","records","requests","assistant","applications","knowledge","workspace","portals","navigation","models","ledgers","integrations","settings","organization","permissions","forms","workflows","agent","audit","system-themes","mobile-preview","mobile-applications","modules","feishu","model-view","ledger","manage");
    private static final Set<String> ACTIONS=Set.of("navigate","click","change","preview","cancel");
    private static final Set<String> CONTROLS=Set.of("page","button","link","field","select","tab","preview","cancel","submit","save","reload","filter","history","detail","pagination","layout");
    public record Activity(@NotBlank @Size(max=30) String page,@NotBlank @Size(max=20) String action,@NotBlank @Size(max=30) String control) {}
    @PostMapping("/api/activity/events") public Map<String,Boolean> record(@Valid @RequestBody Activity input) {
        if(!PAGES.contains(input.page())||!ACTIONS.contains(input.action())||!CONTROLS.contains(input.control())) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"操作类型不受支持");
        var s=AuditContext.current();s.clientReported=true;
        s.operation=AuditCatalog.op("access","界面交互","ui:"+input.action(),switch(input.action()){case "navigate"->"访问工作页面";case "change"->"调整页面输入或筛选";case "preview"->"预览页面配置";case "cancel"->"取消界面操作";default->"点击界面控件";},"page",input.page());
        s.details.put("page",input.page());s.details.put("control",input.control());
        return Map.of("accepted",true);
    }
}
