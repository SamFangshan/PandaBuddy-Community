FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PANDA_HOME=/guide
COPY requirements.txt requirements-export.txt ./
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt -r requirements-export.txt
COPY guide/ guide/
COPY web/ web/
COPY assets/trip-bao.png assets/trip-bao.png
COPY server.py documents.py LICENSE ./
RUN mkdir -p /guide && chown 10001:10001 /guide
USER 10001:10001
EXPOSE 8765
HEALTHCHECK --interval=20s --timeout=4s --retries=3 CMD ["python", "-c", "import os,urllib.request as u,urllib.parse as p; host=p.urlsplit(os.getenv('PANDA_ORIGIN','')).netloc or '127.0.0.1:8765'; u.urlopen(u.Request('http://127.0.0.1:8765/healthz',headers={'Host':host}),timeout=3).read()"]
CMD ["python", "server.py", "--container"]
