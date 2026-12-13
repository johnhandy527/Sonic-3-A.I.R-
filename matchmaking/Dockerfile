FROM python:3.13-alpine
WORKDIR /app
COPY matchmaker.py .
USER 65534:65534
EXPOSE 28841/udp
ENTRYPOINT ["python", "-u", "matchmaker.py"]
