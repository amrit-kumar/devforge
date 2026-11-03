package com.example.service;

import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
public class Application {

    // From configuration rather than from the template: in a cluster the chart sets both, so one image reports whichever
    // environment it was deployed into and which version it was deployed as (DF-18).
    private final String environment;
    private final String version;

    public Application(@Value("${service.environment}") String environment, @Value("${service.version}") String version) {
        this.environment = environment;
        this.version = version;
    }

    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }

    @GetMapping("/")
    public Map<String, String> root() {
        return Map.of("service", "${{ values.name }}", "owner", "${{ values.owner }}", "environment", environment,
                "version", version);
    }
}
