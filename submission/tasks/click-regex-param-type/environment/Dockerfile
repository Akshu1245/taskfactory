FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git init -q /app && cd /app && git remote add origin https://github.com/pallets/click.git && git fetch -q --depth 1 --no-tags origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 && git checkout -q -B task FETCH_HEAD && git remote remove origin
WORKDIR /app
RUN pip install --no-cache-dir -e . pytest==9.2.0
