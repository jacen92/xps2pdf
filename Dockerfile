# Dockerfile for XPS to PDF Converter
FROM python:3.11-slim

# Set environment variables
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    wget \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install GhostPDL (includes GhostXPS for XPS to PDF conversion)
RUN wget https://github.com/ArtifexSoftware/ghostpdl-downloads/releases/download/gs10060/ghostpdl-10.06.0.tar.gz \
    && tar -xzf ghostpdl-10.06.0.tar.gz \
    && cd ghostpdl-10.06.0 \
    && ./configure --disable-cups --disable-gtk --without-x \
    && make \
    && make install \
    && cd .. \
    && rm -rf ghostpdl-10.06.0 ghostpdl-10.06.0.tar.gz

# Set working directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/

# Create app user with no shell and restricted permissions
RUN useradd -m -u 1000 -s /usr/sbin/nologin appuser && \
    mkdir -p /tmp/conversions/jobs /tmp/conversions/archive && \
    chown -R appuser:appuser /tmp/conversions /app

# Switch to non-root user
USER appuser

# Create storage directories (as appuser)
RUN mkdir -p /tmp/conversions/jobs /tmp/conversions/archive

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run the application
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]