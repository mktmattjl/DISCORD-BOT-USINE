 FROM python:3.11-slim
 
 WORKDIR /app
 
 # Install system dependencies
 RUN apt-get update && apt-get install -y \
     gcc \
     libffi-dev \
     libssl-dev \
     && rm -rf /var/lib/apt/lists/*
 
 # Copy requirements first for better caching
 COPY bot/requirements.txt .
 RUN pip install --no-cache-dir -r requirements.txt
 
 # Copy bot code
 COPY bot/ .
 
 # Create data directory
 RUN mkdir -p data
 
 CMD ["python", "main.py"]
 
