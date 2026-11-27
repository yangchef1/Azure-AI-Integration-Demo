FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY hosted-b/requirements.txt .
RUN pip install --disable-pip-version-check --no-cache-dir -r requirements.txt && pip check
COPY hosted-b/server.py instructions.ko.txt ./
EXPOSE 8088
CMD ["python","server.py"]
