package cn.campus.lostfound;

import java.nio.file.*;
import javax.sql.DataSource;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.*;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import org.springframework.transaction.annotation.EnableTransactionManagement;
import org.springframework.web.servlet.config.annotation.*;
import org.springframework.web.multipart.support.StandardServletMultipartResolver;

@Configuration
@ComponentScan("cn.campus.lostfound")
@MapperScan(basePackages="cn.campus.lostfound",annotationClass=org.apache.ibatis.annotations.Mapper.class)
@EnableWebMvc
@EnableTransactionManagement
public class AppConfig implements WebMvcConfigurer {
    public static Path dataDir() { return Path.of(System.getProperty("app.data", "data")).toAbsolutePath(); }
    @Bean(destroyMethod="close") public com.zaxxer.hikari.HikariDataSource dataSource() throws Exception {
        Files.createDirectories(dataDir());
        var source = DatabaseSettings.open();
        try {
            new ResourceDatabasePopulator(new ClassPathResource("schema.sql")).execute(source);
            migrateUserSchema(source);
            return source;
        } catch (Exception exception) { source.close(); throw exception; }
    }
    static void migrateUserSchema(DataSource source) throws java.sql.SQLException {
        try (var connection = source.getConnection(); var statement = connection.createStatement()) {
            var columns = new java.util.HashSet<String>();
            try (var result = statement.executeQuery("SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='users'")) {
                while (result.next()) columns.add(result.getString(1));
            }
            for (String name : java.util.List.of("phone", "default_address", "session_version")) {
                if (!columns.contains(name)) statement.executeUpdate("ALTER TABLE users ADD COLUMN " + name +
                    (name.equals("session_version") ? " BIGINT NOT NULL DEFAULT 0" : " VARCHAR(100) NOT NULL DEFAULT ''"));
            }
        }
    }
    @Bean public SqlSessionFactoryBean sqlSessionFactory(DataSource source) {
        SqlSessionFactoryBean factory = new SqlSessionFactoryBean(); factory.setDataSource(source); return factory;
    }
    @Bean public DataSourceTransactionManager transactionManager(DataSource source) { return new DataSourceTransactionManager(source); }
    @Bean public StandardServletMultipartResolver multipartResolver() { return new StandardServletMultipartResolver(); }
    @Override public void addResourceHandlers(ResourceHandlerRegistry registry) { registry.addResourceHandler("/assets/**").addResourceLocations("classpath:/static/"); }
}
