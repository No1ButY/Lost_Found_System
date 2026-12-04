package cn.campus.lostfound;

import static cn.campus.lostfound.Support.*;
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import java.lang.reflect.Proxy;
import java.net.InetSocketAddress;
import java.util.*;
import org.junit.jupiter.api.*;

class SearchTest {
    private final List<Map<String,Object>> records=new ArrayList<>();
    private final Map<String,Double> similarities=new HashMap<>();
    private final List<Map<String,Object>> requests=new ArrayList<>();
    private final ObjectMapper json=new ObjectMapper();
    private HttpServer model;
    private String previous;
    private Search search;

    @BeforeEach void setup() throws Exception {
        previous=System.getProperty("app.ai");
        model=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
        model.createContext("/score",exchange->{
            Map<String,Object> request=json.readValue(exchange.getRequestBody(),Map.class);
            requests.add(request);
            Map<String,Double> values=new HashMap<>();
            for(Map<String,Object> document:(List<Map<String,Object>>)request.get("documents")) {
                String key=document.get("id").toString();values.put(key,similarities.getOrDefault(key,.8));
            }
            byte[] body=json.writeValueAsBytes(Map.of("scores",values));
            exchange.sendResponseHeaders(200,body.length);
            try(var output=exchange.getResponseBody()){output.write(body);}
        });
        model.start();System.setProperty("app.ai","http://127.0.0.1:"+model.getAddress().getPort());
        Db db=(Db)Proxy.newProxyInstance(Db.class.getClassLoader(),new Class<?>[]{Db.class},(proxy,method,arguments)->switch(method.getName()) {
            case "publicItems" -> records;
            case "images" -> List.of();
            default -> throw new UnsupportedOperationException(method.getName());
        });
        search=new Search(db);
    }

    @AfterEach void shutdown() {
        model.stop(0);
        if(previous==null)System.clearProperty("app.ai");else System.setProperty("app.ai",previous);
    }

    private Map<String,Object> item(long identifier,String title,String category,String location) {
        var item=data("id",identifier,"title",title,"category",category,"location",location,"event_date","2026-12-01",
            "description","秘密描述，起球的表面，曾放在手机旁。","hidden_features","隐藏特征","contact","私密联系方式",
            "status","OPEN","type","FOUND","owner_id",identifier,"updated_at","2026-12-03T00:00:00Z");
        records.add(item);return item;
    }

    private Map<String,Object> result(String query) {return search.search(Map.of("q",query,"pageSize","50"));}
    private List<Map<String,Object>> rows(Map<String,Object> result) {return (List<Map<String,Object>>)result.get("items");}
    private Set<Long> ids(Map<String,Object> result) {Set<Long> found=new HashSet<>();for(var row:rows(result))found.add(id(row,"id"));return found;}

    @Test void aliasesWorkWithoutTheModel() {
        assertEquals(Search.normalize("校园一卡通"),Search.normalize("饭卡"));
        assertEquals(Search.normalize("电源适配器"),Search.normalize("充电头"));
        assertEquals(Search.normalize("移动电源"),Search.normalize("充电宝"));
        item(1,"银色金属 U 盘","数码电子","食堂");model.stop(0);
        assertEquals(Set.of(1L),ids(result("随身碟")));assertEquals("keyword",result("随身碟").get("mode"));
    }

    @Test void modelOnlyReceivesCleanNamesAndDescriptionsRemainVisible() throws Exception {
        item(1,"图书馆拾到黑色折叠伞","雨伞","图书馆");
        var actual=result("昨天在图书馆丢的黑色折叠伞");assertEquals(1,actual.get("total"));
        String encoded=json.writeValueAsString(requests.getFirst());
        assertFalse(encoded.contains("图书馆"));assertFalse(encoded.contains("昨天"));assertFalse(encoded.contains("秘密"));
        assertFalse(encoded.contains("隐藏"));assertFalse(encoded.contains("联系方式"));
        assertTrue(rows(actual).getFirst().containsKey("description"));
        assertEquals("图书馆借阅证",SearchText.title("图书馆借阅证"));
    }

    @Test void descriptionChangesDoNotChangeRankingOrInputs() {
        var first=item(1,"黑色折叠伞","雨伞","食堂");
        var before=result("雨伞");String text=search.publicText(first);
        first.put("description","橙色篮球，起球的毛衣，图书馆，iPhone 14");
        var after=result("雨伞");assertEquals(ids(before),ids(after));
        assertEquals(rows(before).getFirst().get("score"),rows(after).getFirst().get("score"));
        assertEquals(rows(before).getFirst().get("semantic_score"),rows(after).getFirst().get("semantic_score"));
        assertEquals(rows(before).getFirst().get("reasons"),rows(after).getFirst().get("reasons"));
        assertEquals(text,search.publicText(first));
    }

    @Test void contextChangesCannotChangeCandidateMembershipOrSemanticInputs() {
        var first=item(1,"黑色充电宝","数码电子","食堂");item(2,"黑色耳机充电仓","数码电子","图书馆");
        var before=result("昨天在图书馆丢的充电宝");String text=search.publicText(first);
        first.put("location","图书馆");first.put("event_date","2026-12-04");
        var after=result("昨天在图书馆丢的充电宝");
        assertEquals(Set.of(1L),ids(before));assertEquals(ids(before),ids(after));
        assertEquals(rows(before).getFirst().get("itemScore"),rows(after).getFirst().get("itemScore"));
        assertEquals(text,search.publicText(first));
    }

    @Test void contextBonusesCannotRescueABelowThresholdCandidate() {
        item(1,"铜制钥匙","钥匙","图书馆");similarities.put("1",.5);
        assertEquals(0,result("开门的小东西").get("total"));
        var source=data("id",2L,"title","开门的小东西","category","其他","location","图书馆","event_date","2026-12-01","type","LOST","owner_id",2L);
        assertEquals(0,search.matches(source).get("total"));
    }

    @Test void thresholdUsesUnroundedObjectScoreAndFiltersBeforePaging() {
        item(1,"铜制钥匙甲","其他","图书馆");item(2,"铜制钥匙乙","其他","图书馆");
        similarities.put("1",.55999);similarities.put("2",.56);
        var actual=search.search(Map.of("q","开门的小东西","pageSize","1"));
        assertEquals(1,actual.get("total"));assertEquals(2L,id(rows(actual).getFirst(),"id"));
        assertTrue(rows(search.search(Map.of("q","开门的小东西","pageSize","1","page","2"))).isEmpty());
    }

    @Test void partsAndExplicitConflictsCannotPassEvenWithHighSimilarity() {
        assertFalse(Search.relevant("充电宝","耳机充电仓",.99));
        assertFalse(Search.relevant("U盘转接头","银色 U 盘",.99));
        assertFalse(Search.relevant("计算器电池盖","科学计算器",.99));
        assertFalse(Search.relevant("右耳耳机","无线耳机左耳单只",.99));
        assertFalse(Search.relevant("六级准考证","四级准考证",.99));
        assertFalse(Search.relevant("有线耳机","无线耳机",.99));
        assertFalse(Search.relevant("iPhone15","iPhone150手机",.99));
        assertFalse(Search.relevant("苹果手机","华为手机",.99));
    }

    @Test void titleContainmentAndCommonAliasesRemainCandidates() {
        assertTrue(Search.relevant("球","棒球帽",0));assertTrue(Search.relevant("球","羽毛球拍",0));
        assertTrue(Search.relevant("拍子","红黑羽毛球拍",.6));
        assertTrue(Search.relevant("校园卡","校园一卡通",0));
        assertTrue(Search.relevant("充电头","白色苹果电源适配器",0));
        assertTrue(Search.relevant("耳塞","无线耳机左耳单只",0));
    }

    @Test void explicitConditionsAreStillStrictAndEmptySearchStillBrowses() {
        item(1,"黑色充电宝","数码电子","图书馆");item(2,"黑色充电宝","数码电子","宿舍");
        assertEquals(Set.of(1L),ids(search.search(Map.of("q","充电宝","location","图书馆"))));
        assertEquals(0,search.search(Map.of("q","充电宝","from","2026-12-02")).get("total"));
        assertEquals(0,search.search(Map.of("q","充电宝","type","LOST")).get("total"));
        var recent=result("");assertEquals(2,recent.get("total"));assertNull(recent.get("minScore"));
    }

    @Test void recommendationsExcludeOwnerAndSameTypeAndNeverUseSourceDescription() {
        item(1,"黑色充电宝","数码电子","图书馆");
        var own=item(2,"黑色充电宝","数码电子","图书馆");own.put("owner_id",10L);
        var lost=item(3,"黑色充电宝","数码电子","图书馆");lost.put("type","LOST");
        var source=data("id",10L,"title","黑色充电宝","description","秘密描述的耳机","category","数码电子","location","图书馆","event_date","2026-12-01","type","LOST","owner_id",10L);
        assertEquals(Set.of(1L),ids(search.matches(source)));assertEquals("黑色充电宝",requests.getFirst().get("query"));
    }

    @Test void categorySuggestionsAreStableAndAmbiguityDoesNotPickArbitrarily() {
        for(int attempt=0;attempt<20;attempt++)assertEquals(search.suggestions("钥匙钱包"),search.suggestions("钥匙钱包"));
        assertFalse(search.suggestions("钥匙钱包").containsKey("category"));
        assertEquals("雨伞",search.suggestions("雨伞").get("category"));
    }
}
