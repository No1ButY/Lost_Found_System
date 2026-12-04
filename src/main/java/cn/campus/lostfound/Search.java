package cn.campus.lostfound;

import static cn.campus.lostfound.Support.*;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.*;
import java.time.*;
import java.time.temporal.ChronoUnit;
import java.util.*;
import java.util.regex.*;
import org.springframework.stereotype.Service;

@Service
public class Search {
    private final Db db;
    private final ObjectMapper json = new ObjectMapper();
    private final HttpClient http = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).connectTimeout(Duration.ofSeconds(2)).build();
    private final String endpoint = System.getProperty("app.ai","http://127.0.0.1:8765");
    public static final double MIN_SCORE = 36.0;
    private static final double SEMANTIC_RECALL = .45;
    private static final List<List<String>> BRANDS = List.of(
        List.of("苹果","apple","iphone","ipad","macbook","airpods"),List.of("华为","huawei","mate","pura"),
        List.of("小米","xiaomi","redmi","红米"),List.of("三星","samsung"),List.of("荣耀","honor"),List.of("oppo"),List.of("vivo"),
        List.of("联想","lenovo","thinkpad"),List.of("罗技","logitech"));
    private static final Map<String,List<String>> TERMS = Map.of(
        "证件卡片",List.of("校园卡","学生卡","饭卡","身份证","银行卡"),"数码电子",List.of("手机","耳机","电脑","平板","充电器"),
        "钥匙",List.of("钥匙","门禁"),"包袋",List.of("书包","背包","电脑包","钱包"),"衣物配饰",List.of("外套","衣服","手表","围巾","帽子"),
        "水杯餐具",List.of("水杯","保温杯","杯子","饭盒"),"雨伞",List.of("雨伞","折叠伞","伞"),"书籍文具",List.of("书籍","课本","笔记本","文具"));
    public Search(Db db) { this.db=db; }
    public static String normalize(String text) {
        return SearchText.identity(text);
    }
    private static Set<String> grams(String text) {
        Set<String> result = new LinkedHashSet<>(); Matcher matcher = Pattern.compile("[a-z0-9]+|[\\p{IsHan}]+").matcher(normalize(text));
        while(matcher.find()) { String token=matcher.group(); if(token.matches("[a-z0-9]+") || token.length()==1) result.add(token); else for(int index=0;index<token.length()-1;index++) result.add(token.substring(index,index+2)); }
        return result;
    }
    public static double lexical(String query,String document) {
        String normalized=normalize(document); Set<String> tokens=grams(query); if(tokens.isEmpty()) return 0;
        return tokens.stream().filter(normalized::contains).count()/(double)tokens.size();
    }
    public static int conflicts(String query,String document) {
        int count=SearchText.featureConflicts(query,document); String first=normalize(query),second=normalize(document);
        List<List<String>> wantedBrands=BRANDS.stream().filter(group->containsAny(first,group)).toList();
        List<List<String>> actualBrands=BRANDS.stream().filter(group->containsAny(second,group)).toList();
        if(!wantedBrands.isEmpty()&&!actualBrands.isEmpty()&&Collections.disjoint(wantedBrands,actualBrands))count++;
        Matcher models=Pattern.compile("(?:mate|iphone|nova|redmi|pura)\\s*\\d+[a-z]*").matcher(query.toLowerCase(Locale.ROOT));
        while(models.find()) { String model=normalize(models.group()); Matcher actual=Pattern.compile("(?:mate|iphone|nova|redmi|pura)\\d+[a-z]*").matcher(second); if(actual.find() && !model.equals(actual.group())) count++; }
        return count;
    }
    private static boolean containsAny(String text,List<String> terms) { return terms.stream().map(Search::normalize).anyMatch(text::contains); }
    private static boolean brandOnlyMatch(String query,String document) {
        String first=normalize(query),second=normalize(document);
        return BRANDS.stream().anyMatch(group->group.stream().map(Search::normalize).anyMatch(first::equals)&&containsAny(second,group));
    }
    public static boolean relevant(String query,String document,double semantic) {
        String first=normalize(query),second=normalize(document);
        if(conflicts(query,document)>0)return false;
        for(List<String> brand:BRANDS)if(containsAny(first,brand)&&!containsAny(second,brand))return false;
        if(!SearchText.compatible(query,document))return false;
        Matcher models=Pattern.compile("(?:iphone|mate|nova|redmi|pura)\\d+[a-z]*").matcher(first);
        while(models.find())if(!Pattern.compile(Pattern.quote(models.group())+"(?![a-z0-9])").matcher(second).find())return false;
        return SearchText.nameEvidence(query,document)||brandOnlyMatch(query,document)||semantic>=SEMANTIC_RECALL;
    }
    public Map<String,Object> suggestions(String query) {
        Map<String,Object> values=new LinkedHashMap<>(SearchText.parse(query).hints()); String normalized=normalize(query);
        List<String> categories=TERMS.keySet().stream().sorted().toList();
        List<String> matched=categories.stream().filter(category->TERMS.get(category).stream().anyMatch(term->normalized.contains(normalize(term)))).toList();
        if(matched.size()==1)values.put("category",matched.getFirst());
        return values;
    }
    private Map<String,Double> semantic(String query,List<Map<String,Object>> items) throws Exception {
        Map<String,Double> result=new HashMap<>();
        for(int offset=0;offset<items.size();offset+=1000) {
            List<Map<String,Object>> documents=items.subList(offset,Math.min(offset+1000,items.size())).stream().map(item->data("id",item.get("id"),"text",publicText(item))).toList();
            HttpRequest request=HttpRequest.newBuilder(URI.create(endpoint+"/score")).timeout(Duration.ofSeconds(8)).header("Content-Type","application/json").POST(HttpRequest.BodyPublishers.ofString(json.writeValueAsString(data("query",query,"documents",documents)))).build();
            HttpResponse<String> response=http.send(request,HttpResponse.BodyHandlers.ofString());
            if(response.statusCode()!=200) throw new IllegalStateException("model unavailable");
            Map<String,Object> body=json.readValue(response.body(),new TypeReference<>(){});
            if(!(body.get("scores") instanceof Map<?,?> scores)) throw new IllegalStateException("invalid model response");
            for(Map<String,Object> item:items.subList(offset,Math.min(offset+1000,items.size()))) {
                Object value=scores.get(item.get("id").toString());
                if(!(value instanceof Number number) || !Double.isFinite(number.doubleValue())) throw new IllegalStateException("invalid model score");
                result.put(item.get("id").toString(),number.doubleValue());
            }
        }
        return result;
    }
    public String publicText(Map<String,Object> item) { return SearchText.title(str(item,"title")); }
    public boolean healthy() {
        try { return http.send(HttpRequest.newBuilder(URI.create(endpoint+"/health")).timeout(Duration.ofSeconds(2)).GET().build(),HttpResponse.BodyHandlers.discarding()).statusCode()==200; }
        catch(Exception exception){return false;}
    }
    public Map<String,Object> search(Map<String,String> filters) {
        String query=filters.getOrDefault("q","").trim(); if(query.length()>200) throw fail(400,"查询内容最多 200 字");
        String from=filters.getOrDefault("from",""),to=filters.getOrDefault("to","");
        try { if(!from.isBlank()) LocalDate.parse(from); if(!to.isBlank()) LocalDate.parse(to); }catch(Exception exception){throw fail(400,"日期格式不正确");}
        if(!from.isBlank()&&!to.isBlank()&&from.compareTo(to)>0) throw fail(400,"开始日期不能晚于结束日期");
        List<Map<String,Object>> items=db.publicItems().stream().filter(item->{
            String status=filters.getOrDefault("status","");
            if(status.isBlank()&&!Set.of("OPEN","HANDOVER").contains(str(item,"status")))return false;
            for(String field:List.of("category","type","status")) {String value=filters.getOrDefault(field,""); if(!value.isBlank()&&!value.equals(str(item,field)))return false;}
            String location=filters.getOrDefault("location",""); if(!location.isBlank()&&!normalize(str(item,"location")).contains(normalize(location))) return false;
            String date=str(item,"event_date"); return (from.isBlank()||date.compareTo(from)>=0)&&(to.isBlank()||date.compareTo(to)<=0);
        }).toList();
        return rank(query,items,filters,null);
    }
    public Map<String,Object> matches(Map<String,Object> item) {
        List<Map<String,Object>> items=db.publicItems().stream().filter(candidate->!Objects.equals(candidate.get("type"),item.get("type"))&&id(candidate,"owner_id")!=id(item,"owner_id")&&"OPEN".equals(candidate.get("status"))).toList();
        return rank(publicText(item),items,Map.of("pageSize","10"),item);
    }
    private Map<String,Object> rank(String query,List<Map<String,Object>> candidates,Map<String,String> filters,Map<String,Object> source) {
        Map<String,Object> hints=suggestions(query); query=SearchText.parse(query).name();
        if(source!=null) {hints.put("category",source.get("category"));hints.put("location",source.get("location"));hints.put("date",source.get("event_date"));}
        String mode=query.isBlank()?"recent":"keyword"; Map<String,Double> scores=Map.of();
        if(!query.isBlank()&&!candidates.isEmpty()) {try{scores=semantic(query,candidates); mode="hybrid";}catch(Exception exception){mode="keyword";}}
        List<Map<String,Object>> ranked=new ArrayList<>();
        for(Map<String,Object> original:candidates) {
            Map<String,Object> item=new LinkedHashMap<>(original); List<String> reasons=new ArrayList<>();
            if(!query.isBlank()) {
                String text=publicText(item);double similarity=scores.getOrDefault(item.get("id").toString(),0.0);
                if(!relevant(query,text,similarity))continue;
                double keyword=brandOnlyMatch(query,text)?1:lexical(query,text); double total=.25*keyword,weight=.25;
                if(keyword>0)reasons.add("关键词命中");
                if(mode.equals("hybrid")) {total+=.45*Math.max(0,Math.min(1,similarity));weight+=.45;item.put("semantic_score",similarity);if(keyword==0)reasons.add("语义相关");}
                if(hints.containsKey("category")&&!str(item,"category").isBlank()) { boolean same=Objects.equals(hints.get("category"),item.get("category"));total+=.15*(same?1:0);weight+=.15;if(same)reasons.add("物品同类"); }
                double itemScore=100*total/weight;
                if(itemScore<MIN_SCORE)continue;
                double bonus=0;
                if(hints.containsKey("location")&&!str(item,"location").isBlank()) {double related=lexical(hints.get("location").toString(),str(item,"location"));bonus+=10*related;if(related==1)reasons.add("地点相关");}
                if(hints.containsKey("date")&&!str(item,"event_date").isBlank()) {
                    long days=ChronoUnit.DAYS.between(LocalDate.parse(hints.get("date").toString()),LocalDate.parse(str(item,"event_date")));
                    double temporal=1.0/(1+Math.abs(days)/7.0);
                    if(source!=null&&(("LOST".equals(source.get("type"))&&days<0)||("FOUND".equals(source.get("type"))&&days>0)))temporal*=.25;
                    bonus+=5*temporal;if(Math.abs(days)<=3)reasons.add("日期接近");
                }
                double score=itemScore+(100-itemScore)*bonus/100;
                item.put("itemScore",Math.round(itemScore*10)/10.0);
                item.put("score",Math.round(score*10)/10.0);
            }
            item.put("reasons",reasons);item.put("images",db.images(id(item,"id")));ranked.add(item);
        }
        if(!query.isBlank()) ranked.sort(Comparator.<Map<String,Object>>comparingDouble(item->((Number)item.get("score")).doubleValue()).reversed().thenComparing(item->str(item,"updated_at"),Comparator.reverseOrder()).thenComparingLong(item->-id(item,"id")));
        int page=number(filters,"page",1,1,100000),size=number(filters,"pageSize",10,1,50);int start=Math.min((page-1)*size,ranked.size());
        return data("items",ranked.subList(start,Math.min(start+size,ranked.size())),"total",ranked.size(),"page",page,"pageSize",size,"mode",mode,"suggestions",hints,"minScore",query.isBlank()?null:MIN_SCORE);
    }
    private int number(Map<String,String> values,String key,int fallback,int min,int max) {try{int value=Integer.parseInt(values.getOrDefault(key,Integer.toString(fallback)));if(value<min||value>max)throw new NumberFormatException();return value;}catch(NumberFormatException exception){throw fail(400,"分页参数不正确");}}
}
