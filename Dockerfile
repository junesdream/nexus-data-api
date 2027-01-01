FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y openssl libatomic1 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN python -m prisma generate

# SQLite file lives in its own directory so that a volume can keep it
ENV DATABASE_URL="file:/app/data/nexus.db"

EXPOSE 8000

# Create or update the tables on start. Without --accept-data-loss, "db push"
# aborts instead of applying a change that would destroy data.
CMD ["sh", "-c", "python -m prisma db push --skip-generate && exec uvicorn main:app --host 0.0.0.0 --port 8000"]
