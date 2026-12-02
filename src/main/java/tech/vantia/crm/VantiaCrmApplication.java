package tech.vantia.crm;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@org.springframework.scheduling.annotation.EnableScheduling
public class VantiaCrmApplication {
    public static void main(String[] args) {
        // Prazos e datas são gravados no horário de Brasília (o produto é para o Brasil).
        java.util.TimeZone.setDefault(java.util.TimeZone.getTimeZone(
                System.getenv().getOrDefault("VANTIA_FUSO", "America/Sao_Paulo")));
        SpringApplication.run(VantiaCrmApplication.class, args);
    }
}
