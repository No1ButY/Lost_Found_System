package cn.campus.lostfound;

import java.text.Normalizer;
import java.time.*;
import java.util.*;
import java.util.regex.*;

final class SearchText {
    record Query(String name, Map<String,Object> hints) {}
    private record Alias(String word, String canonical) {}
    private static final List<List<String>> NAMES = List.of(
        List.of("耳机充电仓","无线耳机充电仓","耳机充电盒","耳机盒","充电仓"),
        List.of("转接头","转接器"),List.of("电池盖"),List.of("充电线"),List.of("支架"),List.of("电池"),
        List.of("手机壳","保护壳"),List.of("充电宝","移动电源"),
        List.of("充电器","电源适配器","充电头"),List.of("数据线"),
        List.of("校园卡","校园一卡通","学生卡","饭卡","餐卡","一卡通"),
        List.of("借阅证","图书馆借阅证","借书证","借书卡"),List.of("学生证"),
        List.of("身份证"),List.of("银行卡","储蓄凭证"),List.of("准考证"),List.of("卡套"),
        List.of("电脑","笔记本电脑","联想笔记本","thinkpad笔记本","macbook"),
        List.of("平板","平板电脑","ipad"),List.of("手机","iphone"),
        List.of("耳机","无线耳机","蓝牙耳机","耳塞","airpods"),
        List.of("u盘","优盘","随身碟"),List.of("鼠标","滑鼠"),List.of("键盘"),List.of("手环"),
        List.of("球拍","羽毛球拍","乒乓球拍","拍子"),List.of("篮球"),List.of("足球"),
        List.of("水杯","保温杯","杯子","水瓶","玻璃瓶"),List.of("水壶","保温壶","暖壶"),
        List.of("雨伞","折叠伞","三折伞","长柄伞","直杆伞","雨遮","伞"),
        List.of("书包","双肩书包","背包","双肩包"),List.of("单肩包","斜挎包","斜挎小包"),
        List.of("手提袋"),List.of("腰包"),List.of("钱包"),List.of("钥匙包"),List.of("钥匙","钥匙串","钥匙扣"),
        List.of("手套"),List.of("围巾"),List.of("外套","衣服"),List.of("帽子","棒球帽"),
        List.of("t恤","短袖"),List.of("眼镜","近视镜"),List.of("饭盒"),
        List.of("教材","课本","书籍"),List.of("笔记","记事册","手账簿"),List.of("计算器"),
        List.of("绘图工具","绘图工具套装"),List.of("跳绳"),List.of("瑜伽垫"),List.of("板擦"));
    private static final List<String> LOCATIONS = List.of("图书馆","食堂","教学楼","操场","宿舍","体育馆");
    private static final List<String> COLORS = List.of("黑色","白色","蓝色","红色","绿色","黄色","粉色","灰色","银色","紫色","橙色");
    private static final List<List<String>> FEATURES = List.of(
        List.of("左耳","右耳"),List.of("有线","无线"),List.of("四级","六级"),
        List.of("type-c","micro-usb","lightning"));
    private static final List<String> PARTS = List.of("耳机充电仓","转接头","电池盖","充电线","支架","电池","手机壳");
    private static final List<Alias> ALIASES = NAMES.stream().flatMap(group->group.stream().map(word->new Alias(word,group.getFirst())))
        .sorted(Comparator.comparingInt((Alias alias)->alias.word().length()).reversed()).toList();
    private static final List<Alias> EQUIVALENTS = List.of(
        new Alias("无线耳机充电仓","耳机充电仓"),new Alias("耳机充电盒","耳机充电仓"),new Alias("耳机盒","耳机充电仓"),
        new Alias("校园一卡通","校园卡"),new Alias("学生卡","校园卡"),new Alias("饭卡","校园卡"),new Alias("餐卡","校园卡"),
        new Alias("移动电源","充电宝"),new Alias("电源适配器","充电器"),new Alias("充电头","充电器"),
        new Alias("随身碟","u盘"),new Alias("优盘","u盘"),new Alias("滑鼠","鼠标"),
        new Alias("借书证","借阅证"),new Alias("借书卡","借阅证"),new Alias("蓝牙耳机","无线耳机"),
        new Alias("耳塞","耳机"),new Alias("拍子","球拍"),new Alias("雨遮","雨伞"),new Alias("暖壶","保温壶"));

    private SearchText() {}

    static String normalize(String text) {
        return Normalizer.normalize(text,Normalizer.Form.NFKC).toLowerCase(Locale.ROOT)
            .replace("u 盘","u盘").replace("type c","type-c").replace("type－c","type-c")
            .replace("校图书馆","图书馆").replace("图书馆大楼","图书馆").replaceAll("\\s+","");
    }

    static String identity(String text) {
        String normalized=normalize(text);
        StringBuilder result=new StringBuilder();
        for(int offset=0;offset<normalized.length();) {
            int current=offset;
            Alias match=EQUIVALENTS.stream().filter(alias->normalized.startsWith(alias.word(),current)).findFirst().orElse(null);
            if(match==null) {result.append(normalized.charAt(offset));offset++;}
            else {result.append(match.canonical());offset+=match.word().length();}
        }
        return result.toString();
    }

    static Set<String> types(String text) {
        String normalized=normalize(text);
        String identity=identity(normalized);
        for(String part:PARTS) if(identity.contains(part)) return Set.of(part);
        Set<String> result=new LinkedHashSet<>();
        boolean[] occupied=new boolean[normalized.length()];
        for(Alias alias:ALIASES) {
            for(int start=normalized.indexOf(alias.word());start>=0;start=normalized.indexOf(alias.word(),start+1)) {
                int end=start+alias.word().length();
                boolean overlaps=false;
                for(int index=start;index<end;index++) overlaps|=occupied[index];
                if(overlaps)continue;
                result.add(alias.canonical());
                Arrays.fill(occupied,start,end,true);
            }
        }
        return result;
    }

    static boolean compatible(String query,String title) {
        Set<String> wanted=types(query),actual=types(title);
        if(wanted.isEmpty())return true;
        if(!Collections.disjoint(wanted,actual))return true;
        if(!Collections.disjoint(wanted,Set.of("水杯","水壶"))&&!Collections.disjoint(actual,Set.of("水杯","水壶")))return true;
        if(!actual.isEmpty()&&actual.stream().noneMatch(PARTS::contains)&&!wanted.stream().anyMatch(PARTS::contains)
                &&identity(title).contains(identity(query)))return true;
        return false;
    }

    static int featureConflicts(String query,String title) {
        String first=normalize(query),second=normalize(title);
        int count=0;
        List<List<String>> groups=new ArrayList<>(FEATURES);groups.add(COLORS);
        for(List<String> group:groups) {
            Set<String> wanted=new HashSet<>(),actual=new HashSet<>();
            for(String value:group) {if(first.contains(value))wanted.add(value);if(second.contains(value))actual.add(value);}
            if(!wanted.isEmpty()&&!actual.isEmpty()&&Collections.disjoint(wanted,actual))count++;
        }
        return count;
    }

    static boolean nameEvidence(String query,String title) {
        String name=identity(query),candidate=identity(title);
        if(candidate.contains(name)&&!name.isBlank())return true;
        Set<String> wanted=types(query),actual=types(title);
        if(!Collections.disjoint(wanted,actual))return true;
        String content=name;
        for(String color:COLORS)content=content.replace(color,"");
        return !content.isBlank()&&candidate.contains(content);
    }

    static Query parse(String text) {
        Map<String,Object> hints=new LinkedHashMap<>();
        String name=Normalizer.normalize(text,Normalizer.Form.NFKC).trim();
        LocalDate today=LocalDate.now(ZoneId.of("Asia/Shanghai"));
        for(String relative:List.of("前天","昨天","今天")) if(name.contains(relative)) {
            hints.put("date",today.minusDays(relative.equals("前天")?2:relative.equals("昨天")?1:0).toString());
            name=name.replace(relative," ");break;
        }
        Matcher date=Pattern.compile("\\d{4}-\\d{2}-\\d{2}").matcher(name);
        if(date.find())try {hints.put("date",LocalDate.parse(date.group()).toString());name=name.replace(date.group()," ");}catch(DateTimeException ignored){}
        for(String location:LOCATIONS) {
            Pattern contextual=Pattern.compile("(?:在|于|从)?"+Pattern.quote(location)+"(?:[一二三四五六七八九十0-9]+楼)?(?:遗失|丢失|丢的|遗失的|拾到|捡到|拾获|的|里|内)?");
            Matcher match=contextual.matcher(name);
            if(match.find()) {
                String remainder=(name.substring(0,match.start())+" "+name.substring(match.end())).trim();
                if(!types(remainder).isEmpty()&&!name.contains(location+"借阅证")) {
                    hints.put("location",location);name=remainder;
                }
            }
        }
        String cleaned=name.replaceAll("(?:遗失|丢失|丢的|遗失的|拾到|捡到|拾获)(?:了|的)?"," ").replaceAll("\\s+"," ").trim();
        if(!cleaned.isBlank())name=cleaned;
        return new Query(name,hints);
    }

    static String title(String text) {return parse(text).name();}
}
