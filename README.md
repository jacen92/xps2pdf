# XPS to PDF Converter

A containerized Python web application that converts XPS files to PDF format using FastAPI and GhostXPS (GhostPDL), featuring a modern industrial-themed interface and comprehensive storage management with automatic cleanup capabilities.

## Features

- **FastAPI Backend**: High-performance async web framework with automatic API documentation
- **XPS to PDF Conversion**: Uses `gxps` from GhostPDL for reliable file conversion
- **Industrial Web Interface**: Modern dark theme with orange accents, mechanical animations, and responsive design
- **Storage Management**: 
  - Automatic cleanup of old jobs
  - Configurable size, count, and time limits
  - Background cleanup scheduler
  - Manual cleanup triggers
- **REST API**: Complete API for file conversion and management
- **Security**: Non-root container, file validation, size limits, secure file handling
- **Monitoring**: Storage status, job tracking, health checks
- **Containerized**: Docker-ready with multi-stage builds and enhanced security

## Quick Start

### Using Docker Compose (Recommended)

```bash
# Clone the repository
git clone <repository-url>
cd xps-to-pdf-converter

# Start the service
docker-compose up -d

# Access the application
# Web Interface: http://localhost:8000
# API Documentation: http://localhost:8000/docs
# Admin Panel: http://localhost:8000/admin/storage/status
```

### Using Docker Only

```bash
# Build the image
docker build -t xps-to-pdf-converter .

# Run the container
docker run -d \
  --name xps-converter \
  -p 8000:8000 \
  -e CLEANUP_MAX_AGE=3600 \
  -e CLEANUP_MAX_SIZE=500 \
  -e CLEANUP_MAX_JOBS=1000 \
  xps-to-pdf-converter
```

## API Endpoints

### File Conversion
- `POST /convert` - Upload and convert XPS file
- `GET /status/{job_id}` - Check conversion status
- `GET /download/{job_id}` - Download converted PDF
- `GET /health` - Health check

### Admin Endpoints
- `GET /admin/storage/status` - Get storage statistics
- `POST /admin/cleanup/trigger` - Manual cleanup with custom parameters
- `GET /admin/jobs` - List all jobs with pagination
- `DELETE /admin/job/{job_id}` - Delete specific job
- `DELETE /admin/cleanup/all` - Delete all jobs

## Configuration

Environment variables can be used to configure the cleanup behavior:

| Variable | Default | Description |
|----------|---------|-------------|
| `CLEANUP_MAX_AGE` | `3600` | Remove jobs older than this many seconds (1 hour) |
| `CLEANUP_MAX_SIZE` | `500` | Maximum total storage size in MB (500MB) |
| `CLEANUP_MAX_JOBS` | `1000` | Maximum number of jobs to keep |
| `CLEANUP_INTERVAL` | `900` | Automatic cleanup interval in seconds (15 minutes) |

## Web Interface

The industrial-themed web interface provides:
- **Dark Industrial Design**: Grey metal-like interface with glowing orange accents
- **Drag-and-drop Upload**: Intuitive file upload with mechanical animations
- **File Validation**: Size (50MB max) and type (.xps only) validation
- **Real-time Progress**: Industrial progress bar with glowing effects
- **Direct Downloads**: One-click PDF download with proper filename handling
- **Error Handling**: Industrial-themed status messages with color coding
- **Responsive Design**: Works on desktop and mobile devices

## Storage Management

The application includes comprehensive storage management:

### Automatic Cleanup
- Runs every 15 minutes (configurable)
- Removes jobs older than 1 hour (configurable)
- Enforces storage size limits
- Maintains job count limits

### Manual Cleanup
```bash
# Trigger cleanup via API
curl -X POST "http://localhost:8000/admin/cleanup/trigger" \
  -H "Content-Type: application/json" \
  -d '{"max_age_seconds": 7200, "dry_run": false}'
```

### Storage Monitoring
```bash
# Check storage status
curl "http://localhost:8000/admin/storage/status"
```

## File Structure

```
xps-to-pdf-converter/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application
│   ├── converter.py         # XPS to PDF conversion logic
│   ├── storage.py           # Storage management and cleanup
│   ├── schemas.py           # Pydantic models
│   └── static/
│       └── index.html       # Web interface
├── Dockerfile
├── requirements.txt
├── docker-compose.yml
└── README.md
```

## Security Features

- **File Validation**: Only accepts .xps files
- **Size Limits**: Configurable maximum file size (default: 50MB)
- **Secure Storage**: UUID-based job IDs, no path traversal
- **Automatic Cleanup**: Prevents disk space exhaustion
- **Non-root User**: Container runs as non-privileged user

## Performance Features

- **Async Processing**: Non-blocking file operations
- **Background Tasks**: Conversion runs in background
- **Memory Efficient**: Streaming file operations
- **Resource Limits**: Configurable cleanup prevents resource abuse

## Monitoring

### Health Checks
```bash
curl "http://localhost:8000/health"
```

### Storage Status
```bash
curl "http://localhost:8000/admin/storage/status"
```

### Job List
```bash
curl "http://localhost:8000/admin/jobs?page=1&page_size=50"
```

## Development

### Local Development

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the application
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Running Tests

```bash
# Install test dependencies
pip install pytest httpx

# Run tests
pytest tests/
```

## Deployment

### Production Considerations

1. **Resource Limits**: Set appropriate CPU and memory limits
2. **Volume Persistence**: Mount persistent storage for job data
3. **Load Balancing**: Use multiple instances behind a load balancer
4. **Monitoring**: Implement external monitoring and alerting
5. **Security**: Add authentication for admin endpoints in production

### Environment Configuration

```yaml
# docker-compose.yml (production)
services:
  xps-to-pdf-converter:
    image: xps-to-pdf-converter:latest
    environment:
      - CLEANUP_MAX_AGE=1800  # 30 minutes
      - CLEANUP_MAX_SIZE=200  # 200MB
      - CLEANUP_MAX_JOBS=500
    volumes:
      - ./data:/tmp/conversions
    deploy:
      resources:
        limits:
          cpus: '1.0'
          memory: 512M
```

## Troubleshooting

### Common Issues

1. **Conversion Fails**: Check if `gxps` from GhostPDL is installed and accessible
2. **Storage Issues**: Verify disk space and permissions for `/tmp/conversions`
3. **Memory Issues**: Reduce file size limits or increase container memory
4. **Permission Issues**: Ensure container runs as non-root `appuser` (UID 1000)
5. **GhostPDL Build**: First build takes 5-10 minutes for GhostPDL compilation

### Logs

```bash
# View container logs
docker-compose logs -f xps-to-pdf-converter

# View specific job logs
docker exec xps-to-pdf-converter tail -f /tmp/conversions/cleanup.log
```

## License

This project is licensed under the MIT License.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## Support

For issues and questions:
- Check the troubleshooting section
- Review the API documentation at `/docs`
- Create an issue in the repository