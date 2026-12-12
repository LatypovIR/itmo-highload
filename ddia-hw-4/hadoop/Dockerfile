FROM --platform=linux/amd64 apache/hadoop:3.4.1 AS hadoop
FROM eclipse-temurin:11-jre-jammy AS java

FROM python:3.13-slim
COPY --from=java /opt/java/openjdk /opt/java/openjdk
COPY --from=hadoop /opt/hadoop /opt/hadoop
ENV JAVA_HOME=/opt/java/openjdk PATH=/opt/hadoop/bin:$PATH
RUN useradd -m hadoop && mkdir -p /data /opt/hadoop/logs && chown hadoop /data /opt/hadoop/logs
COPY conf/ /opt/hadoop/etc/hadoop/
WORKDIR /work
COPY *.py *.sh ./
USER hadoop
