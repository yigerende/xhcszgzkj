package com.xinhuachao.platform.models;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.*;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

/** A closed, declarative schema shared by desktop and mobile. No executable expressions or HTML. */
public final class ModelSchema {
    private ModelSchema() {}
    private static final int MAX_COLUMNS=40;
    private static final Set<String> TYPES=Set.of("text","textarea","number","money","date","datetime","time","month","select","multiselect","boolean","person","department","attachment","section","subtable","browser","location","reference");
    public static Map<String,Object> validate(Map<String,Object> schema) {
        if(schema==null || !schema.keySet().containsAll(Set.of("titleField","fields")) || !Set.of("titleField","fields","columns","view","presentation","workspace","constraints","recordSources","serialization","alerts").containsAll(schema.keySet())) throw bad("表单配置仅支持每行列数、标题字段和字段列表");
        int columns=2;
        if(schema.containsKey("columns")) {
            Object raw=schema.get("columns");
            if(!(raw instanceof Number n) || n.intValue()<1 || n.intValue()>MAX_COLUMNS || n.doubleValue()!=n.intValue()) throw bad("每行列数须为 1–"+MAX_COLUMNS+" 的整数");
            columns=((Number)raw).intValue();
        }
        if(!(schema.get("fields") instanceof List<?> fields) || fields.isEmpty() || fields.size()>256) throw bad("请配置 1–256 个字段");
        if(fields.stream().anyMatch(f->!(f instanceof Map<?,?>)))throw bad("字段配置格式无效");
        var keys=new HashSet<String>();
        for(Object raw:fields) {
            if(!(raw instanceof Map<?,?> f) || (!f.keySet().containsAll(Set.of("key","label","type","required","width","options")) || !Set.of("key","label","type","required","width","options","config","calculation","scan").containsAll(f.keySet()))) throw bad("字段包含不支持的配置；不允许 HTML、脚本或远程接口");
            String key=text(f.get("key"),40),label=text(f.get("label"),50),type=text(f.get("type"),20);
            if(!key.matches("[a-z][a-z0-9_]{0,39}") || !keys.add(key) || Set.of("constructor","prototype","__proto__").contains(key)) throw bad("字段标识需为小写英文开头的唯一标识");
            if(!TYPES.contains(type)|| !(f.get("required") instanceof Boolean) || !(f.get("width") instanceof Number width) || width.intValue()<1 || width.intValue()>columns || width.doubleValue()!=width.intValue()) throw bad("字段类型不受支持，或字段宽度不是 1 到每行列数之间的整数");
            if(!(f.get("options") instanceof List<?> options) || options.size()>200) throw bad("选项数量不能超过 200");
            if(Set.of("select","multiselect").contains(type) && options.isEmpty()&&!Boolean.TRUE.equals(config(cast(f)).get("unbound"))) throw bad("下拉字段至少需要一个选项");
            if(!Set.of("select","multiselect").contains(type)&&!options.isEmpty()) throw bad("仅下拉字段支持选项");
            var unique=new HashSet<String>();
            for(var option:options) if(!unique.add(text(option,80))) throw bad("下拉选项不能重复");
        }
        for(Object raw:fields)validateExtra(cast(raw),fields);
        String title=text(schema.get("titleField"),40);
        if(fields.stream().noneMatch(o->{var f=(Map<?,?>)o;return title.equals(f.get("key"))&&"text".equals(f.get("type"))&&Boolean.TRUE.equals(f.get("required"));})) throw bad("标题字段须选择一个必填的单行文本字段");
        ModelAlerts.validate(schema);RecordSources.validate(schema);DecimalFormula.validateDependencies(schema);ModelWorkspaceSchema.validate(schema);ModelConstraints.validate(schema);validateView(schema);if(schema.containsKey("presentation")){if(!(schema.get("presentation") instanceof Map<?,?>))throw bad("表单视图无效");FormPresentation.validate(cast(schema.get("presentation")),schema);}
        return schema;
    }
    @SuppressWarnings("unchecked")
    public static List<Map<String,Object>> fields(Map<String,Object> schema) {return (List<Map<String,Object>>)schema.get("fields");}
    public static Map<String,Object> data(Map<String,Object> schema,Map<String,Object> input) {return data(schema,input,false);}
    public static Map<String,Object> data(Map<String,Object> schema,Map<String,Object> input,boolean draft) {
        if(input==null) throw bad("请填写表单");
        var fields=fields(schema);var allowed=new HashSet<String>();fields.forEach(f->allowed.add((String)f.get("key")));
        if(!allowed.containsAll(input.keySet())) throw bad("提交内容包含未定义字段");
        var result=new LinkedHashMap<String,Object>();
        for(var f:fields) {
            String key=(String)f.get("key"),label=(String)f.get("label"),type=(String)f.get("type");Object value=input.get(key);
            if(type.equals("section"))continue;
            if(f.containsKey("calculation")){result.put(key,null);continue;}
            if(value==null || value instanceof String s && s.isBlank()) {
                if(!draft&&Boolean.TRUE.equals(f.get("required"))) throw bad("请填写："+label);
                result.put(key,null);continue;
            }
            switch(type) {
                case "text","textarea" -> {if(!(value instanceof String s) || s.length()>(type.equals("text")?200:4000)) throw bad(label+"的格式或长度不正确");value=((String)value).trim();}
                case "select" -> {if(!(value instanceof String)||!((List<?>)f.get("options")).contains(value))throw bad(label+"的选项无效");}
                case "multiselect" -> {if(!(value instanceof List<?> list)||list.size()>200||new HashSet<>(list).size()!=list.size()||!((List<?>)f.get("options")).containsAll(list))throw bad(label+"的多选值无效");if(!draft&&Boolean.TRUE.equals(f.get("required"))&&list.isEmpty())throw bad("请填写："+label);}
                case "datetime","time","month" -> {try {if(!(value instanceof String))throw new IllegalArgumentException();String v=(String)value;switch(type){case "datetime"->{if(!v.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2})?"))throw new IllegalArgumentException();java.time.LocalDateTime.parse(v);}case "time"->{if(!v.matches("[0-9]{2}:[0-9]{2}(:[0-9]{2})?"))throw new IllegalArgumentException();java.time.LocalTime.parse(v);}default->{if(!v.matches("[0-9]{4}-[0-9]{2}"))throw new IllegalArgumentException();java.time.YearMonth.parse(v);}}}catch(Exception e){throw bad(label+"的日期或时间无效");}}
                case "boolean" -> {if(!(value instanceof Boolean))throw bad(label+"须为是或否");}
                case "date" -> {try {if(!(value instanceof String s)||!s.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}"))throw new IllegalArgumentException();LocalDate.parse((String)value);}catch(Exception e){throw bad(label+"的日期无效");}}
                case "number","money" -> {
                    try {if(!(value instanceof Number))throw new IllegalArgumentException();var n=new BigDecimal(value.toString()).stripTrailingZeros();
                        if(n.abs().compareTo(new BigDecimal("999999999999.99"))>0 || n.scale()>(type.equals("money")?2:6) || type.equals("money")&&n.signum()<0)throw new IllegalArgumentException();value=n;
                    }catch(Exception e){throw bad(label+"的数值超出范围或精度限制");}
                }
                case "location" -> {if(!(value instanceof Map<?,?> m)||!m.keySet().equals(Set.of("latitude","longitude","accuracy","capturedAt","address"))||!(m.get("latitude") instanceof Number lat)||!Double.isFinite(lat.doubleValue())||lat.doubleValue()<-90||lat.doubleValue()>90||!(m.get("longitude") instanceof Number lon)||!Double.isFinite(lon.doubleValue())||lon.doubleValue()<-180||lon.doubleValue()>180||!(m.get("accuracy") instanceof Number acc)||!Double.isFinite(acc.doubleValue())||acc.doubleValue()<0||acc.doubleValue()>100000||!(m.get("address") instanceof String address)||address.length()>300)throw bad(label+"定位内容无效");try{java.time.Instant.parse((String)m.get("capturedAt"));}catch(Exception e){throw bad(label+"定位时间无效");}}
                case "reference" -> {if(!(value instanceof Map<?,?> m)||!m.keySet().containsAll(Set.of("id","label"))||!Set.of("id","label","revision").containsAll(m.keySet())||!(m.get("id") instanceof String id)||!(m.get("label") instanceof String labelValue)||labelValue.length()>200)throw bad(label+"请选择有效关联记录");try{UUID.fromString(id);}catch(Exception e){throw bad(label+"关联标识无效");}boolean doc="DOCUMENT".equals(config(f).get("source"));if(doc&&(!(m.get("revision") instanceof Number rev)||rev.intValue()<1||rev.doubleValue()!=rev.intValue())||!doc&&m.containsKey("revision"))throw bad(label+"关联版本无效");}
                case "person","department" -> {if(!(value instanceof Map<?,?> m)||!m.keySet().equals(Set.of("id","label"))||!(m.get("id") instanceof String id)||id.isBlank()||id.length()>64||!(m.get("label") instanceof String labelValue)||labelValue.length()>200)throw bad(label+"请选择有效对象");}
                case "browser","attachment" -> {
                    int max=type.equals("attachment")?10:Boolean.TRUE.equals(config(f).get("multiple"))?20:1;
                    if(!(value instanceof List<?> list)||list.size()>max)throw bad(label+"选择数量超出限制");
                    if(type.equals("browser")&&Boolean.TRUE.equals(config(f).get("unbound"))&&!list.isEmpty())throw bad(label+"尚未配置浏览来源，不能录入引用");
                    var ids=new HashSet<String>();for(var item:(List<?>)value){if(!(item instanceof Map<?,?> m)||!m.keySet().containsAll(Set.of("id","label"))||!Set.of("id","label","revision").containsAll(m.keySet())||m.containsKey("revision")&&(!(m.get("revision") instanceof Number rv)||rv.intValue()<1||rv.doubleValue()!=rv.intValue()||type.equals("attachment"))||!(m.get("id") instanceof String id)||!ids.add(id)||!(m.get("label") instanceof String display)||display.length()>200)throw bad(label+"选择内容无效");if(id.isBlank()||id.length()>100)throw bad(label+"记录标识无效");if(type.equals("attachment"))try{UUID.fromString(id);}catch(Exception e){throw bad(label+"附件标识无效");}}
                    if(!draft&&Boolean.TRUE.equals(f.get("required"))&&((List<?>)value).isEmpty())throw bad("请填写："+label);
                }
                case "subtable" -> {
                    if(!(value instanceof List<?> rows)||rows.size()>100)throw bad(label+"明细最多 100 行");
                    if(!draft&&Boolean.TRUE.equals(f.get("required"))&&rows.isEmpty())throw bad("请填写："+label);
                    if(config(f).get("selectionField") instanceof String selected){var chosen=new HashSet<Object>();for(var item:rows){if(!(item instanceof Map<?,?> row)||row.get(selected)==null||!chosen.add(row.get(selected)))throw bad(label+"每个选项只能选择一次");}}
                    var normalized=new ArrayList<Map<String,Object>>();for(var row:rows){if(!(row instanceof Map<?,?>))throw bad(label+"明细格式错误");normalized.add(data(Map.of("fields",config(f).get("fields")),cast(row),draft));}value=normalized;
                }
                default -> throw bad("不支持的字段类型");
            }
            result.put(key,value);
        }
        DecimalFormula.calculate(schema,result);
        ModelConstraints.enforce(schema,result,draft);return result;
    }

    public static boolean equivalent(Object a,Object b){if(a instanceof Number&&b instanceof Number)return new BigDecimal(a.toString()).compareTo(new BigDecimal(b.toString()))==0;if(a instanceof Map<?,?> x&&b instanceof Map<?,?> y)return x.keySet().equals(y.keySet())&&x.entrySet().stream().allMatch(e->equivalent(e.getValue(),y.get(e.getKey())));if(a instanceof List<?> x&&b instanceof List<?> y){if(x.size()!=y.size())return false;for(int i=0;i<x.size();i++)if(!equivalent(x.get(i),y.get(i)))return false;return true;}return Objects.equals(a,b);}
    @SuppressWarnings("unchecked") public static Map<String,Object> cast(Object raw){return (Map<String,Object>)raw;}
    public static Map<String,Object> config(Map<String,Object> field){return field.get("config") instanceof Map<?,?>?cast(field.get("config")):Map.of();}
    private static void validateExtra(Map<?,?> raw,List<?> fields){
        var f=cast(raw);ScanConfiguration.validate(f);String type=(String)f.get("type");var c=config(f);
        if(type.equals("subtable")){
            if(!Set.of("fields","selectionField","selectionTitle","editing").containsAll(c.keySet())||!(c.get("fields") instanceof List<?> children)||children.isEmpty()||children.size()>64)throw bad("明细表需配置 1–64 个字段");
            for(var child:children){if(!(child instanceof Map<?,?> item)||Set.of("subtable","section").contains(item.get("type")))throw bad("明细不支持嵌套明细或分组");}
            var childFields=new ArrayList<Object>(children);String title="validation_title";while(children.stream().anyMatch(v->title.equals(cast(v).get("key"))))throw bad("明细字段标识 validation_title 为保留字");
            childFields.add(Map.of("key",title,"label","标题校验","type","text","required",true,"width",1,"options",List.of()));
            validate(Map.of("titleField",title,"columns",40,"fields",childFields));
            if(c.containsKey("selectionField")){
                if(children.stream().map(ModelSchema::cast).noneMatch(x->Objects.equals(c.get("selectionField"),x.get("key"))&&"select".equals(x.get("type"))))throw bad("明细多选入口须绑定下拉列");
                if(c.containsKey("selectionTitle")&&children.stream().map(ModelSchema::cast).noneMatch(x->Objects.equals(c.get("selectionTitle"),x.get("key"))&&"text".equals(x.get("type"))))throw bad("明细名称默认值须绑定文本列");
            }else if(c.containsKey("selectionTitle"))throw bad("请先配置明细多选入口");
            DetailEditing.validate(c);
        }else if(Set.of("select","multiselect").contains(type)&&c.containsKey("unbound")){if(!c.equals(Map.of("unbound",true))||!((List<?>)f.get("options")).isEmpty())throw bad("待配置选项仅适用于空选项字段");
        }else if(type.equals("browser")){
            if(Boolean.TRUE.equals(c.get("unbound"))){if(f.containsKey("calculation")||!c.keySet().equals(Set.of("unbound","multiple"))||!(c.get("multiple") instanceof Boolean))throw bad("未关联浏览框仅能配置多选标志");return;}
            if(!c.keySet().containsAll(Set.of("browserId","version","multiple"))||!Set.of("browserId","version","multiple","fillMappings").containsAll(c.keySet())||!(c.get("browserId") instanceof String id)||!id.matches("[a-z][a-z0-9_]{1,39}")||!(c.get("version") instanceof Number n)||n.intValue()<1||n.doubleValue()!=n.intValue()||!(c.get("multiple") instanceof Boolean))throw bad("请选择一个已配置的系统或自定义浏览框");
            if(c.containsKey("fillMappings")){if(!(c.get("fillMappings") instanceof List<?> mappings)||mappings.size()>12||Boolean.TRUE.equals(c.get("multiple"))&&!mappings.isEmpty())throw bad("带出映射最多 12 项，仅支持单选浏览框");var targets=new HashSet<String>();for(Object item:mappings){if(!(item instanceof Map<?,?> m)||!m.keySet().equals(Set.of("source","target"))||!(m.get("source") instanceof String source)||!source.matches("[a-z][a-z0-9_]{0,39}")||!(m.get("target") instanceof String target)||!targets.add(target)||fields.stream().map(ModelSchema::cast).noneMatch(x->target.equals(x.get("key"))&&Set.of("text","textarea","select","number","money","boolean","date").contains(x.get("type"))&&!x.containsKey("calculation")))throw bad("带出目标须为当前表单普通非计算字段且不能重复");}}

        }else if(type.equals("reference")){ModelReferenceService.configuration(c);
        }else if(f.containsKey("config"))throw bad("该字段类型不支持额外配置");
        if(type.equals("section")&&Boolean.TRUE.equals(f.get("required")))throw bad("分组标题不能必填");
        if(f.containsKey("calculation")){
            if(!Set.of("number","money").contains(type)||!(f.get("calculation") instanceof Map<?,?>))throw bad("仅数字或金额可设置计算");
            var calc=cast(f.get("calculation"));if(!(calc.get("scale") instanceof Number n)||n.intValue()<0||n.intValue()>(type.equals("money")?2:6)||n.doubleValue()!=n.intValue())throw bad("计算精度无效");
            if("MULTIPLY".equals(calc.get("op"))&&calc.keySet().equals(Set.of("op","left","right","scale"))){for(String key:List.of("left","right"))if(fields.stream().map(ModelSchema::cast).noneMatch(x->Objects.equals(x.get("key"),calc.get(key))&&Set.of("number","money").contains(x.get("type"))&&!x.containsKey("calculation")))throw bad("乘法须选择两个非计算的数字字段");}
            else if("SUM".equals(calc.get("op"))&&calc.keySet().equals(Set.of("op","table","field","scale"))){var table=fields.stream().map(ModelSchema::cast).filter(x->Objects.equals(x.get("key"),calc.get("table"))&&"subtable".equals(x.get("type"))).findFirst().orElseThrow(()->bad("请选择汇总明细表"));if(!(config(table).get("fields") instanceof List<?> children)||children.stream().map(ModelSchema::cast).noneMatch(x->Objects.equals(x.get("key"),calc.get("field"))&&Set.of("number","money").contains(x.get("type"))))throw bad("汇总字段须为明细数字或金额");}
            else if(Set.of("EXPRESSION","BRACKETS").contains(Objects.toString(calc.get("op"),"")))DecimalFormula.validateField(calc,fields);
            else throw bad("请选择支持的计算方式");
        }
    }
    private static void validateView(Map<String,Object> schema){
        if(!schema.containsKey("view"))return;if(!(schema.get("view") instanceof Map<?,?>))throw bad("列表配置无效");var view=cast(schema.get("view"));
        if(!view.keySet().containsAll(Set.of("columns","filters","sort","direction"))||!Set.of("columns","filters","sort","direction","detailLinks","mobile").containsAll(view.keySet())||!(view.get("columns") instanceof List<?> columns)||columns.size()>15||!(view.get("filters") instanceof List<?> filters)||filters.size()>8||!(view.get("direction") instanceof String)||!Set.of("ASC","DESC").contains(view.get("direction")))throw bad("列表配置无效");
        var allowed=new HashSet<String>();for(var f:fields(schema))if(!Set.of("section","subtable","attachment","location").contains(f.get("type")))allowed.add((String)f.get("key"));
        var seen=new HashSet<String>();for(var raw:columns){if(!(raw instanceof Map<?,?> c)||!c.keySet().containsAll(Set.of("field","width"))||!Set.of("field","width","label","align").containsAll(c.keySet())||!allowed.contains(c.get("field"))||!seen.add((String)c.get("field"))||!(c.get("width") instanceof Number n)||n.intValue()<80||n.intValue()>600||n.doubleValue()!=n.intValue())throw bad("列表显示列或宽度无效");if(c.containsKey("label"))text(c.get("label"),50);if(c.containsKey("align")&&!Set.of("left","center","right").contains(c.get("align")))throw bad("列表对齐方式无效");}
        if(!allowed.containsAll(filters)||new HashSet<>(filters).size()!=filters.size()||!(Set.of("number","updated_at").contains(view.get("sort"))||allowed.contains(view.get("sort"))))throw bad("筛选或排序字段无效");
        MobileListPresentation.validate(schema, view);
        if(view.containsKey("detailLinks")){
            var linkable=fields(schema).stream().filter(f->!Set.of("section","subtable").contains(f.get("type"))).map(f->f.get("key")).toList();
            if(!(view.get("detailLinks") instanceof List<?> links)||links.size()>40||new HashSet<>(links).size()!=links.size()||!linkable.containsAll(links))throw bad("详情入口请选择有效字段，不可重复");
        }
    }
    private static String text(Object value,int max) {if(!(value instanceof String s)||s.isBlank()||s.length()>max||!s.equals(s.trim())) throw bad("请检查配置文字的长度与空格");return (String)value;}
    public static ResponseStatusException bad(String message){return new ResponseStatusException(HttpStatus.BAD_REQUEST,message);}
}
