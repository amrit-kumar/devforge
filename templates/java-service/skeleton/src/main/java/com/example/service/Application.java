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

    // From configuration rather than from the template: in a cluster the chart's ConfigMap sets it, so one image
    // reports whichever environment it was deployed into.
    private final String environment;

    public Application(@Value("${service.environment}") String environment) {
        this.environment = environment;
    }

    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }

    @GetMapping("/")
    public Map<String, String> root() {
        return Map.of("service", "${{ values.name }}", "owner", "${{ values.owner }}", "environment", environment);
    }
}
