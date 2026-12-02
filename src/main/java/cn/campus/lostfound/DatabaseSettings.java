package cn.campus.lostfound;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.mysql.cj.jdbc.MysqlDataSource;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.nio.file.*;
import java.util.*;

public final class DatabaseSettings {
    private DatabaseSettings() {}
    public static HikariDataSource open() throws Exception {
        String configured = System.getProperty("app.db.config", System.getenv("LOSTFOUND_DB_CONFIG"));
        Path file = configured == null || configured.isBlank() ? AppConfig.dataDir().resolve("database.json") : Path.of(configured).toAbsolutePath();
        Map<String,Object> settings = Files.isRegularFile(file)
            ? new ObjectMapper().readValue(Files.readString(file), new com.fasterxml.jackson.core.type.TypeReference<Map<String,Object>>() {}) : Map.of();
        String host = value(settings,"host","127.0.0.1");
        int port = Integer.parseInt(value(settings,"port","3306"));
        String database = value(settings,"database","lost_found");
        String username = value(settings,"username","");
        String password = value(settings,"password","");
        String sslMode = value(settings,"ssl_mode","REQUIRED").toUpperCase(Locale.ROOT);
        if (Boolean.getBoolean("app.db.test") && !database.startsWith("lostfound_test_")) throw new IllegalStateException("禁止在业务数据库执行自动测试。");
        if (!database.matches("[A-Za-z0-9_]{1,64}") || port < 1 || port > 65535) throw new IllegalStateException("MySQL 数据库名或端口配置不正确。");
        if (username.isBlank()) throw new IllegalStateException("尚未配置 MySQL。请填写 data/database.json 或 LOSTFOUND_DB_* 环境变量，参见 docs/MySQL部署与迁移.md。");
        boolean local = Set.of("127.0.0.1","localhost","::1").contains(host);
        if (!local && Set.of("DISABLED","PREFERRED").contains(sslMode)) throw new IllegalStateException("远程 MySQL 连接须使用 REQUIRED、VERIFY_CA 或 VERIFY_IDENTITY 加密模式。");
        MysqlDataSource source = new MysqlDataSource();
        source.setServerName(host); source.setPortNumber(port); source.setDatabaseName(database);
        source.setUser(username); source.setPassword(password); source.setCharacterEncoding("UTF-8");
        source.setSslMode(sslMode); source.setTinyInt1isBit(false);
        source.setAllowPublicKeyRetrieval(local && sslMode.equals("DISABLED"));
        source.setConnectTimeout(5000); source.setSocketTimeout(15000);
        HikariConfig pool = new HikariConfig(); pool.setDataSource(source); pool.setMaximumPoolSize(10); pool.setMinimumIdle(1);
        pool.setConnectionTimeout(10000); pool.setInitializationFailTimeout(5000); pool.setTransactionIsolation("TRANSACTION_READ_COMMITTED");
        pool.setPoolName("lost-found-mysql");
        try { return new HikariDataSource(pool); }
        catch (RuntimeException exception) { throw new IllegalStateException("无法连接 MySQL，请检查服务、库名、账号权限和 data/database.json。原 SQLite 文件不会自动迁移。", exception); }
    }
    private static String value(Map<String,Object> settings,String key,String fallback) {
        String environment = Boolean.getBoolean("app.db.test") ? null : System.getenv("LOSTFOUND_DB_" + key.toUpperCase(Locale.ROOT));
        return environment != null ? environment : Objects.toString(settings.get(key),fallback);
    }
}
