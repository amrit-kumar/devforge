FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /build
COPY pom.xml .
RUN mvn -B -q dependency:go-offline
COPY src ./src
RUN mvn -B -q package -DskipTests

FROM eclipse-temurin:21-jre-alpine
# The security fixes Alpine has published since this base was last rebuilt. Without them the image scan (DF-14) fails on
# packages that already have a fix.
RUN apk upgrade --no-cache
WORKDIR /app
# Non-root by default. A generated service running as root is a decision nobody made.
RUN addgroup -S -g 10001 app && adduser -S -u 10001 -G app app
# By number, not by name: Kubernetes can only verify runAsNonRoot against a numeric user (DF-15).
USER 10001
COPY --from=build --chown=10001:10001 /build/target/*.jar app.jar
EXPOSE ${{ values.port }} 9090
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
