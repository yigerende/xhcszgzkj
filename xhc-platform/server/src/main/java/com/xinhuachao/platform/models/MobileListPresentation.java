package com.xinhuachao.platform.models;

import java.util.*;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Display-only mobile cards. Field grants remain authoritative for both list and detail. */
public final class MobileListPresentation {
    private MobileListPresentation() {}

    public static void validate(Map<String,Object> schema, Map<String,Object> view) {
        if (!view.containsKey("mobile")) return;
        if (!(view.get("mobile") instanceof Map<?,?> raw)) throw bad("手机列表配置无效");
        var config = cast(raw);
        if (!Set.of("fields", "statusField", "showNumber", "showUpdatedAt", "showApproval", "showActions").containsAll(config.keySet()))
            throw bad("手机列表包含不支持的属性");
        var allowed = fields(schema).stream().filter(f -> !Set.of("section", "subtable", "attachment", "location").contains(f.get("type"))).map(f -> f.get("key")).toList();
        if (config.containsKey("fields") && (!(config.get("fields") instanceof List<?> list) || list.size() > 6 || new HashSet<>(list).size() != list.size() || !allowed.containsAll(list)))
            throw bad("手机摘要最多选择 6 个有效字段，不可重复");
        if (config.containsKey("statusField") && (!(config.get("statusField") instanceof String key) || !key.isEmpty() && fields(schema).stream().noneMatch(f -> key.equals(f.get("key")) && Set.of("select", "boolean").contains(f.get("type")))))
            throw bad("手机状态请选择下拉或是否字段");
        for (String key : List.of("showNumber", "showUpdatedAt", "showApproval", "showActions"))
            if (config.containsKey(key) && !(config.get(key) instanceof Boolean)) throw bad("手机列表显示开关无效");
    }

    public static Map<String,Object> visible(Map<String,Object> config, Map<String,String> rights) {
        var out = new LinkedHashMap<>(config);
        if (out.get("fields") instanceof List<?> list) out.put("fields", list.stream().filter(k -> !"HIDDEN".equals(rights.get(k))).toList());
        if ("HIDDEN".equals(rights.get(out.get("statusField")))) out.put("statusField", "");
        return out;
    }
}
