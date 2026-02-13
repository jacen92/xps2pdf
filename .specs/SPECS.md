# XPS to PDF Converter - Project Specifications

## Project Overview
A containerized Python web application that converts XPS files to PDF format using FastAPI and GhostPDL (GhostXPS), with comprehensive storage management and cleanup features.

## Architecture

### Technology Stack
- **Backend**: FastAPI (Python 3.11)
- **Web Framework**: Uvicorn ASGI server
- **Conversion Engine**: GhostPDL (GhostXPS) from Artifex Software
- **Frontend**: Static HTML with vanilla JavaScript
- **Container**: Docker multi-stage build
- **Task Scheduling**: APScheduler for background cleanup
- **Data Models**: Pydantic for type safety

### File Structure
```
xps-to-pdf-converter/
├── Dockerfile                    # Multi-stage container build
├── requirements.txt              # Python dependencies
├── docker-compose.yml            # Deployment configuration
├── README.md                    # User documentation
└── app/
    ├── __init__.py              # Python package init
    ├── main.py                  # FastAPI application endpoints
    ├── converter.py             # XPS to PDF conversion logic
    ├── storage.py               # Storage management & cleanup
    ├── schemas.py               # Pydantic data models
    ├── jobs/                   # Runtime job storage directory
    ├── archive/                 # Archived jobs directory
    └── static/
        └── index.html           # Web interface
```

## Core Components

### 1. FastAPI Application (app/main.py)
**Port**: 8000
**Health Endpoint**: `/health`

#### Public Endpoints
- `POST /convert` - Upload and convert XPS file
- `GET /status/{job_id}` - Check conversion status
- `GET /download/{job_id}` - Download converted PDF
- `GET /` - Web interface
- `GET /docs` - Auto API documentation

#### Admin Endpoints
- `GET /admin/storage/status` - Storage statistics
- `POST /admin/cleanup/trigger` - Manual cleanup
- `GET /admin/jobs` - List jobs with pagination
- `DELETE /admin/job/{job_id}` - Delete specific job
- `DELETE /admin/cleanup/all` - Delete all jobs

### 2. XPS Converter (app/converter.py)
**Conversion Command**: `gxps -sDEVICE=pdfwrite -o output.pdf -r150 input.xps`
**Job ID Format**: UUID v4
**File Validation**: Only .xps files, max 50MB
**Background Processing**: Async task execution

### 3. Storage Manager (app/storage.py)
**Default Storage**: `/tmp/conversions`
**Cleanup Triggers**:
- Time-based: 3600 seconds (1 hour)
- Size-based: 500 MB
- Count-based: 1000 jobs
- Scheduled: Every 900 seconds (15 minutes)

**Environment Variables**:
- `CLEANUP_MAX_AGE` (default: 3600)
- `CLEANUP_MAX_SIZE` (default: 500)
- `CLEANUP_MAX_JOBS` (default: 1000)
- `CLEANUP_INTERVAL` (default: 900)

### 4. Data Models (app/schemas.py)
**Job Status Enum**: processing, completed, failed, cleaned_up
**Response Models**: ConversionResponse, StorageStatus, CleanupResponse
**Validation**: Pydantic with strict type checking

### 5. Web Interface (app/static/index.html)
**Features**:
- Drag-and-drop file upload
- Real-time progress tracking
- File validation (size, type)
- Auto-status polling
- Download link generation
- Responsive design

## Container Configuration

### Docker Build Stages
1. **Base**: python:3.11-slim
2. **Dependencies**: build-essential, wget, curl
3. **GhostPDL**: Compile from source (10.06.0)
4. **Application**: Python dependencies and code

### Security Features
- Non-root user (appuser:1000)
- File type validation (.xps only)
- Size limits (50MB max)
- UUID-based file names
- Automatic cleanup

### Health Check
```bash
curl -f http://localhost:8000/health
```

## Deployment Instructions

### Using Docker Compose (Recommended)
```bash
cd /opt/shared/xps-to-pdf-converter
docker-compose up --build
```

### Using Docker Only
```bash
docker build -t xps-to-pdf-converter .
docker run -d \
  --name xps-converter \
  -p 8000:8000 \
  -e CLEANUP_MAX_AGE=3600 \
  -e CLEANUP_MAX_SIZE=500 \
  -e CLEANUP_MAX_JOBS=1000 \
  -v ./data:/tmp/conversions \
  xps-to-pdf-converter
```

## API Usage Examples

### Convert XPS File
```bash
curl -X POST http://localhost:8000/convert \
  -F "file=@document.xps"
```

### Check Job Status
```bash
curl http://localhost:8000/status/{job_id}
```

### Download PDF
```bash
curl http://localhost:8000/download/{job_id} -o converted.pdf
```

### Trigger Cleanup
```bash
curl -X POST http://localhost:8000/admin/cleanup/trigger \
  -H "Content-Type: application/json" \
  -d '{"max_age_seconds": 7200}'
```

## Storage Management

### Automatic Cleanup Logic
1. **Priority 1**: Files older than max_age seconds
2. **Priority 2**: If storage > max_size MB, remove oldest
3. **Priority 3**: If job_count > max_jobs, remove oldest

### Storage Status Response
```json
{
  "total_size_mb": 125.5,
  "total_jobs": 25,
  "active_jobs": 2,
  "completed_jobs": 20,
  "failed_jobs": 3,
  "disk_usage_percentage": 15.2
}
```

### Job Metadata Structure
```json
{
  "job_id": "uuid",
  "original_filename": "document.xps",
  "file_size": 1048576,
  "status": "completed",
  "created_at": "2026-01-31T17:00:00",
  "updated_at": "2026-01-31T17:05:00",
  "error_message": null,
  "output_file_size": 524288,
  "download_count": 1
}
```

## Performance Considerations

### Concurrency
- FastAPI async support for multiple simultaneous uploads
- Background tasks for conversion processing
- Non-blocking file operations

### Memory Management
- Streaming file uploads
- Temporary file cleanup
- Configurable resource limits

### Security
- File type restrictions
- Size validation
- Path traversal protection
- Non-root container execution

## Monitoring and Logging

### Logging Levels
- INFO: Normal operations
- ERROR: Conversion failures
- WARNING: Storage limits

### Health Monitoring
- Container health checks
- API endpoint availability
- Storage capacity monitoring

## Troubleshooting

### Common Issues
1. **Build Failures**: Check GhostPDL URL, network connectivity
2. **Conversion Failures**: Verify XPS file integrity
3. **Storage Issues**: Check disk space, permissions
4. **Memory Issues**: Reduce file size limits

### Debug Commands
```bash
# Check container logs
docker-compose logs xps-to-pdf-converter

# Check storage
docker exec xps-converter ls -la /tmp/conversions

# Test conversion manually
docker exec xps-converter gxps -sDEVICE=pdfwrite -o test.pdf test.xps
```

## Configuration Examples

### Production Environment
```yaml
# docker-compose.prod.yml
services:
  xps-to-pdf-converter:
    image: xps-to-pdf-converter:latest
    environment:
      - CLEANUP_MAX_AGE=1800  # 30 minutes
      - CLEANUP_MAX_SIZE=200    # 200MB
      - CLEANUP_MAX_JOBS=500
    volumes:
      - ./data:/tmp/conversions
    deploy:
      resources:
        limits:
          cpus: '1.0'
          memory: 512M
    restart: unless-stopped
```

### Development Environment
```yaml
# docker-compose.dev.yml
services:
  xps-to-pdf-converter:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./app:/app/app  # Live code reloading
    environment:
      - CLEANUP_MAX_AGE=7200  # 2 hours for testing
      - CLEANUP_MAX_SIZE=1000  # 1GB for testing
```

## Dependencies

### Python Requirements
```
fastapi==0.104.1
uvicorn[standard]==0.24.0
python-multipart==0.0.6
aiofiles==23.2.1
pydantic==2.5.0
apscheduler==3.10.4
```

### System Requirements
- Python 3.11+
- GhostPDL 10.06.0+
- Build tools (gcc, make)
- 2GB RAM minimum for GhostPDL compilation
- 10GB disk space for container image

## Version History
- **v1.0.0**: Initial release with FastAPI + GhostPDL
- **v1.1.0**: Added comprehensive storage management
- **v1.2.0**: Improved web interface and error handling

## License and Support
- **Application**: MIT License
- **GhostPDL**: AGPL License (compatible with commercial use)
- **Support**: GitHub issues for bugs and feature requests