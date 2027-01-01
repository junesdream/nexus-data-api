FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y openssl libatomic1 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN python -m prisma generate

# DATABASE_URL (PostgreSQL) and API_KEY are provided at run time
ENV PORT=8000
EXPOSE 8000

# Create or update the tables on start. Without --accept-data-loss, "db push"
# aborts instead of applying a change that would destroy data.
CMD ["sh", "-c", "python -m prisma db push --skip-generate && exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
