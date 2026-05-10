# Stage 1: build C++ binary
FROM python:3.12-slim AS builder

RUN apt-get update \
    && apt-get install -y --no-install-recommends g++ \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
COPY libraries/ ./libraries/
COPY approxymationDenoiseALG2025.cpp .
RUN g++ -O2 -std=c++17 -I./libraries approxymationDenoiseALG2025.cpp -o approxymationDenoiseALG2025

# Stage 2: runtime
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends gosu \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system appgroup && useradd --system --gid appgroup --uid 1000 appuser

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY --from=builder /build/approxymationDenoiseALG2025 .

RUN mkdir -p uploads results media data staticfiles \
    && chown -R appuser:appgroup /app

RUN chmod +x entrypoint.sh

EXPOSE 5000

ENTRYPOINT ["./entrypoint.sh"]
