
FROM python:3.10-slim

RUN pip install --no-cache-dir pytest==9.2.0

WORKDIR /workspace

CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
