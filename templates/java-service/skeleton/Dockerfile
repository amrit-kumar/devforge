FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /build
COPY pom.xml .
RUN mvn -B -q dependency:go-offline
COPY src ./src
RUN mvn -B -q package -DskipTests

FROM eclipse-temurin:21-jre-alpine
WORKDIR /app
# Non-root by default. A generated service running as root is a decision nobody made.
RUN addgroup -S app && adduser -S app -G app
USER app
COPY --from=build --chown=app:app /build/target/*.jar app.jar
EXPOSE ${{ values.port }} 9090
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
