from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class JobStatus(str, Enum):
    processing = "processing"
    completed = "completed"
    failed = "failed"
    cleaned_up = "cleaned_up"


class ConversionRequest(BaseModel):
    file_size: int = Field(..., description="Size of the uploaded file in bytes")
    original_filename: str = Field(..., description="Original filename of the XPS file")


class ConversionResponse(BaseModel):
    job_id: str = Field(..., description="Unique identifier for the conversion job")
    status: JobStatus = Field(..., description="Current status of the conversion")
    message: str = Field(..., description="Status message")
    download_url: Optional[str] = Field(None, description="URL to download the converted PDF")


class JobMetadata(BaseModel):
    job_id: str
    original_filename: str
    file_size: int
    status: JobStatus
    created_at: datetime
    updated_at: datetime
    error_message: Optional[str] = None
    output_file_size: Optional[int] = None
    download_count: int = 0


class StorageStatus(BaseModel):
    total_size_mb: float
    total_jobs: int
    active_jobs: int
    completed_jobs: int
    failed_jobs: int
    disk_usage_percentage: float


class CleanupRequest(BaseModel):
    max_age_seconds: Optional[int] = Field(None, description="Remove jobs older than this many seconds")
    max_size_mb: Optional[int] = Field(None, description="Remove oldest jobs until total size is below this MB")
    max_jobs: Optional[int] = Field(None, description="Remove oldest jobs until total job count is below this number")
    dry_run: bool = Field(False, description="Only report what would be cleaned up without actually deleting")


class CleanupResponse(BaseModel):
    jobs_deleted: int
    space_freed_mb: float
    details: List[str]
    dry_run: bool


class JobListResponse(BaseModel):
    jobs: List[JobMetadata]
    total_count: int
    page: int
    page_size: int