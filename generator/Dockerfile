FROM python:3.12-slim
WORKDIR /app
COPY *.py generator/
USER 65534
CMD ["python", "-u", "-m", "generator"]
