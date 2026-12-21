FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core tini \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 student
RUN pip install --no-cache-dir jupyterlab==4.4.10 pandas==2.3.3 matplotlib==3.10.7 clickhouse-connect==0.15.1
USER student
WORKDIR /home/student
ENTRYPOINT ["tini", "--"]
CMD ["jupyter", "lab", "--ip=0.0.0.0", "--no-browser", "--ServerApp.root_dir=/home/student/work"]
