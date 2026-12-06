FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN apt-get update && apt-get install -y --no-install-recommends less && rm -rf /var/lib/apt/lists/*
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin tfrunner
RUN pip install --no-cache-dir pytest==9.2.0 flit_core==3.12.0
WORKDIR /app
COPY . /tests/
RUN chmod -R go-w /tests
