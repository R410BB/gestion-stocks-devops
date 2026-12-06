FROM maven:3.9.11-eclipse-temurin-17 AS build
WORKDIR /build
COPY pom.xml .
RUN mvn -B dependency:go-offline
COPY src src
RUN mvn -B package -DskipTests

FROM eclipse-temurin:17-jre-alpine
RUN apk upgrade --no-cache && addgroup -S stock && adduser -S stock -G stock
WORKDIR /app
COPY --from=build --chown=stock:stock /build/target/backend-0.0.1-SNAPSHOT.jar app.jar
USER stock
EXPOSE 8081
HEALTHCHECK --interval=20s --timeout=5s --start-period=120s --retries=10 CMD wget -q -O /dev/null http://127.0.0.1:8081/actuator/health || exit 1
ENTRYPOINT ["java","-XX:MaxRAMPercentage=70","-jar","app.jar"]
