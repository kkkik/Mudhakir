FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src src
RUN pip install --no-cache-dir . && useradd --create-home student
USER student
WORKDIR /data
ENTRYPOINT ["mudhakir"]
CMD ["--help"]
