package cn.campus.lostfound;

import static cn.campus.lostfound.Support.*;
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import java.lang.reflect.Proxy;
import java.net.InetSocketAddress;
import java.util.*;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.ToDoubleFunction;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock("app.ai")
public class SearchDescriptionTest {
    private static final ObjectMapper JSON = new ObjectMapper();
    private final List<Map<String,Object>> candidates = new ArrayList<>();
    private final List<Map<String,Object>> modelRequests = new CopyOnWriteArrayList<>();
    private volatile int modelStatus = 503;
    private volatile ToDoubleFunction<Map<String,Object>> modelScore = document -> .1;
    private HttpServer model;
    private String previousEndpoint;
    private Search search;

    @BeforeEach void setup() throws Exception {
        previousEndpoint = System.getProperty("app.ai");
        model = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        model.createContext("/score", exchange -> {
            Map<String,Object> request = JSON.readValue(exchange.getRequestBody(), Map.class);
            modelRequests.add(request);
            Map<String,Double> scores = new LinkedHashMap<>();
            if (modelStatus == 200) {
                for (Map<String,Object> document : (List<Map<String,Object>>) request.get("documents")) {
                    scores.put(document.get("id").toString(), modelScore.applyAsDouble(document));
                }
            }
            byte[] body = JSON.writeValueAsBytes(data("scores", scores));
            exchange.sendResponseHeaders(modelStatus, body.length);
            try (var output = exchange.getResponseBody()) { output.write(body); }
        });
        model.start();
        System.setProperty("app.ai", "http://127.0.0.1:" + model.getAddress().getPort());
        Db database = (Db) Proxy.newProxyInstance(Db.class.getClassLoader(), new Class<?>[]{Db.class}, (proxy, method, arguments) -> {
            return switch (method.getName()) {
                case "publicItems" -> candidates;
                case "images" -> List.of();
                default -> throw new UnsupportedOperationException("Unexpected database operation: " + method.getName());
            };
        });
        search = new Search(database);
    }

    @AfterEach void shutdown() {
        if (model != null) model.stop(0);
        if (previousEndpoint == null) System.clearProperty("app.ai");
        else System.setProperty("app.ai", previousEndpoint);
    }

    private Map<String,Object> item(long identifier, String title, String category, String description) {
        return data("id", identifier, "owner_id", identifier + 1000, "type", "FOUND", "title", title,
            "category", category, "description", description, "location", "图书馆", "event_date", "2026-12-01",
            "status", "OPEN", "updated_at", "2026-12-01T00:00:00Z");
    }

    private List<Map<String,Object>> resultItems(Map<String,Object> result) {
        return (List<Map<String,Object>>) result.get("items");
    }

    private Map<String,Object> scoringView(Map<String,Object> result) {
        Map<String,Object> snapshot = new LinkedHashMap<>(result);
        snapshot.put("items", resultItems(result).stream().map(item -> {
            Map<String,Object> fields = new LinkedHashMap<>(item);
            fields.remove("description");
            return fields;
        }).toList());
        return snapshot;
    }

    @Test void keywordSearchIgnoresPillingInDescriptionsAndRetainsDisplayedDescriptions() {
        Map<String,Object> ball = item(1, "橙色篮球", "其他", "表面留有磨损痕迹。");
        Map<String,Object> gloves = item(2, "红色毛线手套", "衣物配饰", "左手食指破了一个洞。");
        Map<String,Object> scarf = item(3, "蓝色针织围巾", "衣物配饰", "两端带有流苏。");
        candidates.addAll(List.of(ball, gloves, scarf));
        Map<String,Object> before = search.search(Map.of("q", "球"));
        ball.put("description", "表面留有磨损痕迹，气嘴附近发白。");
        gloves.put("description", "左手食指破了一个洞，手背有起球。");
        scarf.put("description", "两端带有流苏，边缘有一点起球。");
        Map<String,Object> after = search.search(Map.of("q", "球"));
        assertEquals("keyword", after.get("mode"));
        assertEquals(1, after.get("total"));
        assertEquals(1L, id(resultItems(after).getFirst(), "id"));
        assertEquals(scoringView(before), scoringView(after));
        assertEquals(ball.get("description"), resultItems(after).getFirst().get("description"));
        assertTrue(resultItems(search.search(Map.of())).stream()
            .anyMatch(item -> id(item, "id") == 2L && item.get("description").equals(gloves.get("description"))));
    }

    @Test void hybridSearchIgnoresDescriptionsInModelInputScoresAndOrdering() {
        modelStatus = 200;
        modelScore = document -> str(document, "text").contains("描述专用标记") ? .99
            : str(document, "text").contains("篮球") ? .55 : .1;
        Map<String,Object> ball = item(1, "橙色篮球", "其他", "正常磨损记录。");
        Map<String,Object> gloves = item(2, "红色毛线手套", "衣物配饰", "左手食指破了一个洞。");
        Map<String,Object> scarf = item(3, "蓝色针织围巾", "衣物配饰", "两端带有流苏。");
        candidates.addAll(List.of(ball, gloves, scarf));
        Map<String,Object> before = search.search(Map.of("q", "球"));
        ball.put("description", "描述专用标记：气嘴磨损。");
        gloves.put("description", "描述专用标记：手背有起球。");
        scarf.put("description", "描述专用标记：边缘有起球。");
        Map<String,Object> after = search.search(Map.of("q", "球"));
        assertEquals("hybrid", after.get("mode"));
        assertEquals(1, after.get("total"));
        assertEquals(.55, resultItems(after).getFirst().get("semantic_score"));
        assertEquals(scoringView(before), scoringView(after));
        assertEquals(2, modelRequests.size());
        assertEquals(modelRequests.getFirst(), modelRequests.getLast());
        assertFalse(JSON.valueToTree(modelRequests).toString().contains("描述专用标记"));
        assertEquals(ball.get("description"), resultItems(after).getFirst().get("description"));
    }

    @Test void descriptionsCannotSupplyMissingBrandsOrModelsEvenWithHighSemanticScores() {
        modelStatus = 200;
        modelScore = document -> .99;
        candidates.add(item(1, "待认领手机", "数码电子", "这是一部苹果 iPhone 15，白色外壳。"));
        for (String query : List.of("苹果", "iphone15")) {
            Map<String,Object> result = search.search(Map.of("q", query));
            assertEquals("hybrid", result.get("mode"));
            assertEquals(0, result.get("total"), query);
        }
    }

    @Test void descriptionsCannotIntroduceColorConflictsOrChangeScores() {
        modelStatus = 200;
        modelScore = document -> .8;
        Map<String,Object> phone = item(1, "待认领手机", "数码电子", "外壳完好，表面有轻微磨损。");
        candidates.add(phone);
        Map<String,Object> before = search.search(Map.of("q", "白色手机"));
        phone.put("description", "配有黑色透明保护壳，边缘留有使用痕迹。");
        Map<String,Object> after = search.search(Map.of("q", "白色手机"));
        assertEquals("hybrid", after.get("mode"));
        assertEquals(1, after.get("total"));
        assertEquals(scoringView(before), scoringView(after));
        assertEquals(phone.get("description"), resultItems(after).getFirst().get("description"));
    }

    @Test void threshold36FiltersBeforeRoundingCountingAndPagination() {
        modelStatus = 200;
        modelScore = document -> switch ((int) id(document, "id")) {
            case 1 -> .5599;
            case 2 -> .56;
            default -> .7;
        };
        candidates.addAll(List.of(item(1, "第一枚金属徽章", "其他", "边缘略有磨损。"),
            item(2, "第二枚金属徽章", "其他", "边缘略有磨损。"),
            item(3, "第三枚金属徽章", "其他", "边缘略有磨损。")));
        Map<String,Object> firstPage = search.search(Map.of("q", "旋律", "pageSize", "1"));
        assertEquals("hybrid", firstPage.get("mode"));
        assertEquals(36.0, firstPage.get("minScore"));
        assertEquals(2, firstPage.get("total"));
        assertEquals(3L, id(resultItems(firstPage).getFirst(), "id"));
        Map<String,Object> secondPage = search.search(Map.of("q", "旋律", "pageSize", "1", "page", "2"));
        assertEquals(2L, id(resultItems(secondPage).getFirst(), "id"));
        assertEquals(36.0, resultItems(secondPage).getFirst().get("score"));
        assertTrue(resultItems(search.search(Map.of("q", "旋律", "pageSize", "1", "page", "3"))).isEmpty());
    }

    @Test void ballInTitlesCanMatchBallsRacketsAndHatsAtThreshold36() {
        modelStatus = 200;
        modelScore = document -> .5;
        candidates.addAll(List.of(item(1, "橙色篮球", "其他", "表面有正常使用痕迹。"),
            item(2, "红黑羽毛球拍", "其他", "拍框有正常使用痕迹。"),
            item(3, "黑色棒球帽", "衣物配饰", "帽檐有正常使用痕迹。"),
            item(4, "白色无线耳机", "数码电子", "外壳有正常使用痕迹。")));
        Map<String,Object> result = search.search(Map.of("q", "球"));
        assertEquals("hybrid", result.get("mode"));
        assertEquals(3, result.get("total"));
        assertEquals(Set.of(1L, 2L, 3L), resultItems(result).stream().map(item -> id(item, "id")).collect(java.util.stream.Collectors.toSet()));
        assertTrue(resultItems(result).stream().allMatch(item -> ((List<?>) item.get("reasons")).contains("关键词命中")));
        Map<String,Object> recent = search.search(Map.of());
        assertEquals("recent", recent.get("mode"));
        assertEquals(4, recent.get("total"));
        assertNull(recent.get("minScore"));
    }

    @Test void recommendationsIgnoreSourceAndCandidateDescriptionsButKeepStructuredHints() {
        modelStatus = 200;
        modelScore = document -> .8;
        Map<String,Object> source = item(1, "保温杯", "水杯餐具", "日常饮水使用，表面有磨损。");
        Map<String,Object> target = item(2, "保温杯", "水杯餐具", "瓶身有一处浅浅的划痕。");
        target.put("type", "LOST");
        candidates.add(target);
        Map<String,Object> before = search.matches(source);
        source.put("description", "描述专用标记：白色华为手机今天在操场遗失。");
        target.put("description", "描述专用标记：黑色苹果手机，昨天在宿舍捡到。");
        Map<String,Object> after = search.matches(source);
        assertEquals("hybrid", after.get("mode"));
        assertEquals(1, after.get("total"));
        assertEquals(scoringView(before), scoringView(after));
        assertEquals(Map.of("category", "水杯餐具", "location", "图书馆", "date", "2026-12-01"), after.get("suggestions"));
        assertEquals(2, modelRequests.size());
        assertEquals("保温杯", modelRequests.getLast().get("query"));
        assertEquals(modelRequests.getFirst(), modelRequests.getLast());
        assertFalse(JSON.valueToTree(modelRequests).toString().contains("描述专用标记"));
        assertEquals(target.get("description"), resultItems(after).getFirst().get("description"));
    }
}
