package com.xinhuachao.platform.models;

import java.math.*;
import java.util.*;
import java.util.function.Function;
import static com.xinhuachao.platform.models.ModelSchema.*;

/** Bounded arithmetic grammar. No scripting, reflection, URLs or SQL. */
public final class DecimalFormula {
 private DecimalFormula(){}
 interface Node { BigDecimal value(Function<String,BigDecimal> fields); }
 record Parsed(Node node,Set<String> dependencies){}
 static final BigDecimal LIMIT=new BigDecimal("999999999999.99");
 static BigDecimal number(Object v){try{return v==null?BigDecimal.ZERO:new BigDecimal(v.toString());}catch(Exception e){throw bad("计算来源必须是有效数字");}}
 static BigDecimal bounded(BigDecimal n){if(n.abs().compareTo(LIMIT.multiply(LIMIT))>0)throw bad("公式中间值超出范围");return n;}
 static final class Parser {
  final String text;int at=0,nodes=0,depth=0;final Set<String> dependencies=new LinkedHashSet<>();
  Parser(String text){if(text==null||text.isBlank()||text.length()>1000)throw bad("公式长度须为 1–1000 个字符");this.text=text;}
  void spaces(){while(at<text.length()&&Character.isWhitespace(text.charAt(at)))at++;}
  boolean take(char c){spaces();if(at<text.length()&&text.charAt(at)==c){at++;return true;}return false;}
  Node counted(Node n){if(++nodes>128)throw bad("公式最多包含 128 个计算项");return n;}
  Node expression(){Node n=term();while(true){if(take('+')){Node a=n,b=term();n=counted(f->bounded(a.value(f).add(b.value(f))));}else if(take('-')){Node a=n,b=term();n=counted(f->bounded(a.value(f).subtract(b.value(f))));}else return n;}}
  Node term(){Node n=atom();while(true){if(take('*')){Node a=n,b=atom();n=counted(f->bounded(a.value(f).multiply(b.value(f))));}else if(take('/')){Node a=n,b=atom();n=counted(f->{var denominator=b.value(f);if(denominator.signum()==0)throw bad("公式除数不能为零");return bounded(a.value(f).divide(denominator,18,RoundingMode.HALF_UP));});}else return n;}}
  Node atom(){if(++depth>16)throw bad("公式嵌套不能超过 16 层");try{
   if(take('-')){var n=atom();return counted(f->n.value(f).negate());}if(take('+'))return atom();
   if(take('(')){var n=expression();if(!take(')'))throw bad("公式括号不匹配");return n;}
   spaces();int start=at;if(at<text.length()&&(Character.isDigit(text.charAt(at))||text.charAt(at)=='.')){
    while(at<text.length()&&(Character.isDigit(text.charAt(at))||text.charAt(at)=='.'))at++;
    String raw=text.substring(start,at);if(!raw.matches("[0-9]{1,12}(\\.[0-9]{1,6})?"))throw bad("公式常量格式无效");var v=new BigDecimal(raw);return counted(f->v);
   }
   while(at<text.length()&&(Character.isLetterOrDigit(text.charAt(at))||text.charAt(at)=='_'))at++;
   String name=text.substring(start,at);if(name.isEmpty())throw bad("公式只能使用数字、字段、括号及加减乘除");
   if(take('(')){
    if(!Set.of("MIN","MAX","ABS","ROUND").contains(name))throw bad("支持的函数为 MIN、MAX、ABS、ROUND");
    var args=new ArrayList<Node>();args.add(expression());while(take(',')){if(args.size()>=8)throw bad("函数最多 8 个参数");args.add(expression());}if(!take(')'))throw bad("函数括号不匹配");
    if(name.equals("ABS")&&args.size()!=1||name.equals("ROUND")&&args.size()!=2||Set.of("MIN","MAX").contains(name)&&args.size()<2)throw bad("公式函数参数数量不正确");
    return counted(f->{var vals=args.stream().map(x->x.value(f)).toList();return switch(name){case "MIN"->vals.stream().min(BigDecimal::compareTo).orElseThrow();case "MAX"->vals.stream().max(BigDecimal::compareTo).orElseThrow();case "ABS"->vals.getFirst().abs();default->{int scale;try{scale=vals.get(1).intValueExact();}catch(Exception e){throw bad("ROUND 精度须为 0–6 的整数");}if(scale<0||scale>6)throw bad("ROUND 精度须为 0–6 的整数");yield vals.getFirst().setScale(scale,RoundingMode.HALF_UP);}};});
   }
   if(!name.matches("[a-z][a-z0-9_]{0,39}")||Set.of("constructor","prototype","__proto__").contains(name))throw bad("公式字段标识无效");dependencies.add(name);return counted(f->f.apply(name));
  }finally{depth--;}}
  Parsed parse(){var n=expression();spaces();if(at!=text.length())throw bad("公式包含不支持的字符");return new Parsed(n,Set.copyOf(dependencies));}
 }
 static Parsed parse(Object text){if(!(text instanceof String s))throw bad("请填写计算公式");return new Parser(s).parse();}
 static Set<String> dependencies(Map<String,Object> calc){return switch(Objects.toString(calc.get("op"))){case "EXPRESSION"->parse(calc.get("expression")).dependencies();case "BRACKETS"->Set.of(Objects.toString(calc.get("input")));case "MULTIPLY"->new LinkedHashSet<>(List.of(Objects.toString(calc.get("left")),Objects.toString(calc.get("right"))));default->Set.of();};}
 public static void validateField(Map<String,Object> calc,List<?> fields){
  String op=Objects.toString(calc.get("op"));
  if(op.equals("EXPRESSION")){if(!calc.keySet().equals(Set.of("op","expression","scale")))throw bad("公式配置无效");parse(calc.get("expression"));}
  else if(op.equals("BRACKETS")){
   if(!calc.keySet().equals(Set.of("op","input","bands","scale"))||!(calc.get("bands") instanceof List<?> bands)||bands.isEmpty()||bands.size()>20)throw bad("分段计算需配置 1–20 档");BigDecimal previous=null;
   for(int i=0;i<bands.size();i++){if(!(bands.get(i) instanceof Map<?,?>))throw bad("分段计算格式无效");var b=cast(bands.get(i));if(!b.keySet().equals(Set.of("max","rate","deduction"))||!(b.get("rate") instanceof Number)||!(b.get("deduction") instanceof Number))throw bad("分段计算格式无效");var max=b.get("max");if(i==bands.size()-1){if(max!=null)throw bad("最后一档上限须为空，覆盖超出区间的数值");}else{if(!(max instanceof Number)||previous!=null&&number(max).compareTo(previous)<=0)throw bad("分段上限须按数值递增");previous=number(max);}if(number(b.get("rate")).abs().compareTo(new BigDecimal("1000"))>0||number(b.get("deduction")).abs().compareTo(LIMIT)>0)throw bad("分段计算参数超出范围");}
  }else throw bad("不支持的计算类型");
  for(String key:dependencies(calc))if(fields.stream().map(ModelSchema::cast).noneMatch(f->key.equals(f.get("key"))&&Set.of("number","money").contains(f.get("type"))))throw bad("公式引用了不存在或非数字的字段："+key);
 }
 public static void validateDependencies(Map<String,Object> schema){
  var fields=new HashMap<String,Map<String,Object>>();fields(schema).forEach(f->fields.put((String)f.get("key"),f));var done=new HashSet<String>();for(String key:fields.keySet())visit(key,fields,done,new HashSet<>());
 }
 static void visit(String key,Map<String,Map<String,Object>> fields,Set<String> done,Set<String> path){if(done.contains(key))return;if(!path.add(key))throw bad("计算字段存在循环引用");var f=fields.get(key);if(f!=null&&f.get("calculation") instanceof Map<?,?> c)for(String dep:dependencies(cast(c)))visit(dep,fields,done,path);path.remove(key);done.add(key);}
 public static void calculate(Map<String,Object> schema,Map<String,Object> data){
  var map=new LinkedHashMap<String,Map<String,Object>>();fields(schema).forEach(f->map.put((String)f.get("key"),f));var done=new HashSet<String>();for(String key:map.keySet())calculateField(key,map,data,done,new HashSet<>());
 }
 static void calculateField(String key,Map<String,Map<String,Object>> fields,Map<String,Object> data,Set<String> done,Set<String> path){
  if(done.contains(key))return;if(!path.add(key))throw bad("计算字段存在循环引用");var f=fields.get(key);if(f==null||!(f.get("calculation") instanceof Map<?,?>)){done.add(key);path.remove(key);return;}var c=cast(f.get("calculation"));for(String dep:dependencies(c))calculateField(dep,fields,data,done,path);
  BigDecimal amount=BigDecimal.ZERO;String op=Objects.toString(c.get("op"));
  if(op.equals("EXPRESSION"))amount=parse(c.get("expression")).node().value(name->number(data.get(name)));
  else if(op.equals("BRACKETS")){var value=number(data.get(c.get("input")));for(Object raw:(List<?>)c.get("bands")){var band=cast(raw);if(band.get("max")==null||value.compareTo(number(band.get("max")))<=0){amount=value.multiply(number(band.get("rate"))).subtract(number(band.get("deduction")));break;}}}
  else if(op.equals("MULTIPLY"))amount=number(data.get(c.get("left"))).multiply(number(data.get(c.get("right"))));
  else if(data.get(c.get("table")) instanceof List<?> list)for(Object raw:list)amount=amount.add(number(cast(raw).get(c.get("field"))));
  amount=amount.setScale(((Number)c.get("scale")).intValue(),RoundingMode.HALF_UP);if(amount.abs().compareTo(LIMIT)>0)throw bad("计算结果超出范围");data.put(key,amount);done.add(key);path.remove(key);
 }
}
