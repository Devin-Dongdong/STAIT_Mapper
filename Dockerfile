FROM python:3.10-slim

WORKDIR /app

COPY . /app

RUN pip install --no-cache-dir -r Analysis/Python/requirements.txt && \
    pip install --no-cache-dir -r Wrangling/Python/requirements.txt && \
    pip install -e Wrangling/Python

CMD ["python", "Analysis/Python/process.py"]
