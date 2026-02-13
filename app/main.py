from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks, Query, Depends
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
import os
import logging
from pathlib import Path
from typing import Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Import our modules
from app.schemas import (
    ConversionResponse, JobStatus, JobMetadata, 
    StorageStatus, CleanupRequest, CleanupResponse, JobListResponse
)
from app.converter import XPSConverter
from app.storage import StorageManager

# Initialize FastAPI app
app = FastAPI(
    title="XPS to PDF Converter",
    description="A web service to convert XPS files to PDF with storage management",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize components
converter = XPSConverter()
storage_manager = StorageManager()

# Setup scheduler for automatic cleanup
scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Start the cleanup scheduler
    scheduler.add_job(
        storage_manager.automatic_cleanup,
        trigger=IntervalTrigger(seconds=storage_manager.cleanup_interval),
        id="auto_cleanup",
        name="Automatic cleanup of old jobs"
    )
    scheduler.start()
    logger.info("Application started with automatic cleanup scheduler")
    
    yield
    
    # Cleanup on shutdown
    scheduler.shutdown()
    logger.info("Application shutdown")


# Initialize FastAPI app
app = FastAPI(
    title="XPS to PDF Converter",
    description="A web service to convert XPS files to PDF with storage management",
    version="1.0.0",
    lifespan=lifespan
)

# Mount static files
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main web interface."""
    index_path = Path("app/static/index.html")
    if index_path.exists():
        return FileResponse(index_path)
    return """
    <html>
        <head><title>XPS to PDF Converter</title></head>
        <body>
            <h1>XPS to PDF Converter</h1>
            <p>API documentation: <a href="/docs">/docs</a></p>
            <p>Web interface not found. Please check static files.</p>
        </body>
    </html>
    """


@app.post("/convert", response_model=ConversionResponse)
async def convert_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """Upload and convert an XPS file to PDF."""
    try:
        # Create job and save file
        job_id = await converter.create_job(file)
        
        # Add conversion task to background
        background_tasks.add_task(process_conversion, job_id)
        
        return ConversionResponse(
            job_id=job_id,
            status=JobStatus.processing,
            message="File uploaded successfully. Conversion in progress.",
            download_url=f"/download/{job_id}" if job_id else None
        )
        
    except Exception as e:
        logger.error(f"Error uploading file: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def process_conversion(job_id: str):
    """Background task to process XPS to PDF conversion."""
    try:
        success, error = await converter.convert_xps_to_pdf(job_id)
        if success:
            logger.info(f"Conversion completed for job {job_id}")
        else:
            logger.error(f"Conversion failed for job {job_id}: {error}")
    except Exception as e:
        logger.error(f"Error processing conversion for job {job_id}: {e}")
        await converter._update_job_metadata(job_id, status="failed", error_message=str(e))


@app.get("/status/{job_id}")
async def get_job_status(job_id: str):
    """Get the status of a conversion job."""
    metadata = await converter.get_job_metadata(job_id)
    
    if not metadata:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return {
        "job_id": job_id,
        "status": metadata.get("status"),
        "message": f"Job is {metadata.get('status')}",
        "created_at": metadata.get("created_at"),
        "updated_at": metadata.get("updated_at"),
        "error_message": metadata.get("error_message"),
        "download_count": metadata.get("download_count", 0)
    }


@app.get("/download/{job_id}")
async def download_file(job_id: str):
    """Download the converted PDF file."""
    # Check if job exists and is completed
    metadata = await converter.get_job_metadata(job_id)
    if not metadata:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if metadata.get("status") != "completed":
        raise HTTPException(status_code=400, detail="File not ready for download")
    
    # Get the output file path
    output_path = await converter.get_file_path(job_id, "output")
    if not output_path:
        raise HTTPException(status_code=404, detail="Output file not found")
    
    # Increment download count
    await converter.increment_download_count(job_id)
    
    original_filename = metadata.get("original_filename", "document")
    pdf_filename = original_filename.rsplit('.', 1)[0] + '.pdf'
    
    return FileResponse(
        path=str(output_path),
        filename=pdf_filename,
        media_type="application/pdf"
    )


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "xps-to-pdf-converter"}


# Admin endpoints
@app.get("/admin/storage/status", response_model=StorageStatus)
async def get_storage_status():
    """Get current storage status."""
    return await storage_manager.get_storage_status()


@app.post("/admin/cleanup/trigger", response_model=CleanupResponse)
async def trigger_cleanup(request: CleanupRequest):
    """Manually trigger cleanup with custom parameters."""
    return await storage_manager.cleanup_old_jobs(request)


@app.delete("/admin/job/{job_id}")
async def delete_job(job_id: str):
    """Delete a specific job."""
    success = await converter.delete_job(job_id)
    if success:
        return {"message": f"Job {job_id} deleted successfully"}
    else:
        raise HTTPException(status_code=404, detail="Job not found")


@app.get("/admin/jobs", response_model=JobListResponse)
async def list_jobs(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    status: Optional[str] = Query(None, description="Filter by status")
):
    """List all jobs with pagination."""
    jobs, total_count = await storage_manager.get_job_metadata_list(page, page_size, status or "")
    return JobListResponse(
        jobs=jobs,
        total_count=total_count,
        page=page,
        page_size=page_size
    )


@app.delete("/admin/cleanup/all")
async def cleanup_all_jobs():
    """Delete all jobs (admin only)."""
    jobs_deleted = 0
    for job_dir in storage_manager.jobs_path.iterdir():
        if job_dir.is_dir():
            await converter.delete_job(job_dir.name)
            jobs_deleted += 1
    
    return {"message": f"Deleted {jobs_deleted} jobs"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)