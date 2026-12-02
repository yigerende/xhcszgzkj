package com.xinhuachao.platform.documents;

import java.util.*;
import java.io.*;
import java.nio.*;
import java.nio.charset.*;
import java.util.zip.*;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.*;
import static com.xinhuachao.platform.models.ModelSchema.bad;

/** Bounded content preview. Returns plain data only: no macros, HTML, scripts or external resources. */
public final class DocumentPreview {
 private DocumentPreview(){}
 public static String type(String name,byte[] bytes){String ext=name.substring(name.lastIndexOf('.')+1).toLowerCase(Locale.ROOT);
  boolean pdf=bytes.length>=5&&new String(bytes,0,5,StandardCharsets.US_ASCII).equals("%PDF-");
  boolean png=bytes.length>8&&bytes[0]==(byte)137&&bytes[1]==80&&bytes[2]==78&&bytes[3]==71;
  boolean jpg=bytes.length>3&&bytes[0]==(byte)255&&bytes[1]==(byte)216&&bytes[2]==(byte)255;
  if(ext.equals("pdf")&&pdf)return "pdf";if(ext.equals("png")&&png)return "png";if(Set.of("jpg","jpeg").contains(ext)&&jpg)return "jpeg";
  if(Set.of("txt","csv").contains(ext)){decode(bytes);return "text";}if(Set.of("docx","xlsx","pptx").contains(ext)&&bytes.length>4&&bytes[0]==80&&bytes[1]==75)return ext;throw bad("文件内容与扩展名不符，支持 PDF、PNG/JPEG、UTF-8 文本、DOCX、XLSX 和 PPTX");
 }
 static String decode(byte[] bytes){try{return StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes)).toString();}catch(CharacterCodingException e){throw bad("文本请使用 UTF-8 编码");}}
 static Document xml(byte[] data)throws Exception{var f=DocumentBuilderFactory.newInstance();f.setNamespaceAware(true);f.setFeature("http://apache.org/xml/features/disallow-doctype-decl",true);f.setFeature("http://xml.org/sax/features/external-general-entities",false);f.setFeature("http://xml.org/sax/features/external-parameter-entities",false);f.setXIncludeAware(false);f.setExpandEntityReferences(false);f.setAttribute(javax.xml.XMLConstants.ACCESS_EXTERNAL_DTD,"");f.setAttribute(javax.xml.XMLConstants.ACCESS_EXTERNAL_SCHEMA,"");return f.newDocumentBuilder().parse(new ByteArrayInputStream(data));}
 public static Map<String,Object> render(String type,byte[] bytes){
  if(type.equals("text")){String text=decode(bytes);return Map.of("kind","text","text",text.substring(0,Math.min(100000,text.length())),"truncated",text.length()>100000);}
  if(!Set.of("docx","xlsx").contains(type))return Map.of("kind",type);
  try{var files=new HashMap<String,byte[]>();int total=0,entries=0;long deadline=System.nanoTime()+2_000_000_000L;try(var zip=new ZipInputStream(new ByteArrayInputStream(bytes))){ZipEntry entry;byte[] buffer=new byte[8192];while((entry=zip.getNextEntry())!=null){if(++entries>1000)throw bad("文档压缩条目过多，请下载原件查看");String name=entry.getName();if(name.endsWith("vbaProject.bin"))throw bad("不支持含宏文档");var out=new ByteArrayOutputStream();int n;while((n=zip.read(buffer))>0){total+=n;if(total>16*1024*1024||System.nanoTime()>deadline)throw bad("文档展开后过大，请下载原件查看");if(name.endsWith(".xml"))out.write(buffer,0,n);}if(name.endsWith(".xml"))files.put(name,out.toByteArray());}}
   if(type.equals("docx")){var main=files.get("word/document.xml");if(main==null)throw bad("Word 文档格式无效");var paragraphs=xml(main).getElementsByTagNameNS("*","p");var lines=new ArrayList<String>();int length=0;for(int i=0;i<paragraphs.getLength()&&i<2000&&length<100000;i++){var texts=((Element)paragraphs.item(i)).getElementsByTagNameNS("*","t");var line=new StringBuilder();for(int j=0;j<texts.getLength();j++)line.append(texts.item(j).getTextContent());String text=line.toString();length+=text.length();lines.add(text.substring(0,Math.min(text.length(),10000)));}return Map.of("kind","word","paragraphs",lines,"truncated",lines.size()<paragraphs.getLength(),"note","内容预览；版式、批注与图片请下载原件查看");}
   var strings=new ArrayList<String>();if(files.containsKey("xl/sharedStrings.xml")){var list=xml(files.get("xl/sharedStrings.xml")).getElementsByTagNameNS("*","si");for(int i=0;i<list.getLength();i++){if(i>100000)throw bad("共享文本过多，请下载原件查看");strings.add(list.item(i).getTextContent());}}
   var sheets=new ArrayList<Map<String,Object>>();for(String name:files.keySet().stream().filter(n->n.matches("xl/worksheets/sheet[0-9]+\\.xml")).sorted().limit(10).toList()){var rows=xml(files.get(name)).getElementsByTagNameNS("*","row");var result=new ArrayList<List<String>>();for(int i=0;i<rows.getLength()&&i<200;i++){var cells=((Element)rows.item(i)).getElementsByTagNameNS("*","c");var line=new ArrayList<String>();for(int j=0;j<cells.getLength();j++){var cell=(Element)cells.item(j);String ref=cell.getAttribute("r");int column=0;for(char ch:ref.toCharArray()){if(ch<'A'||ch>'Z')break;column=column*26+ch-'A'+1;if(column>40)break;}if(column<1)column=line.size()+1;if(column>40)continue;while(line.size()<column)line.add("");String text="";var v=cell.getElementsByTagNameNS("*","v");if(v.getLength()>0){text=v.item(0).getTextContent();if(cell.getAttribute("t").equals("s")){int index=Integer.parseInt(text);text=index>=0&&index<strings.size()?strings.get(index):"";}}else {var inline=cell.getElementsByTagNameNS("*","t");for(int k=0;k<inline.getLength();k++)text+=inline.item(k).getTextContent();}line.set(column-1,text.substring(0,Math.min(text.length(),2000)));}result.add(line);}sheets.add(Map.of("name",name.substring(name.lastIndexOf('/')+1).replace(".xml",""),"rows",result,"truncated",rows.getLength()>200));}if(sheets.isEmpty())throw bad("Excel 文档格式无效");return Map.of("kind","sheet","sheets",sheets,"note","内容预览：最多 10 张表、每表 200 行 / 40 列；公式只显示文件保存的值，不执行公式");
  }catch(org.springframework.web.server.ResponseStatusException e){throw e;}catch(Exception e){throw bad("文档无法解析，请下载原件查看");}
 }
}
