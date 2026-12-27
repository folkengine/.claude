FROM maven:3.9-eclipse-temurin-11 AS build
WORKDIR /src
COPY . .
RUN mvn -q -DskipTests package

FROM eclipse-temurin:21-jre
COPY --from=build /src/target/orders-service-5.12.0.jar /app/orders.jar
ENTRYPOINT ["java", "-XX:+UseG1GC", "-jar", "/app/orders.jar"]
