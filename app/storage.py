import os
import shutil
import json
import asyncio
import aiofiles
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Tuple
import logging
from app.schemas import CleanupRequest, CleanupResponse, StorageStatus

logger = logging.getLogger(__name__)


class StorageManager:
    def __init__(self, storage_path: str = "/tmp/conversions"):
        self.storage_path = Path(storage_path)
        self.jobs_path = self.storage_path / "jobs"
        self.archive_path = self.storage_path / "archive"
        
        # Configuration from environment variables with defaults
        self.max_age_seconds = int(os.getenv("CLEANUP_MAX_AGE", "3600"))  # 1 hour
        self.max_size_mb = int(os.getenv("CLEANUP_MAX_SIZE", "500"))  # 500MB
        self.max_jobs = int(os.getenv("CLEANUP_MAX_JOBS", "1000"))
        self.cleanup_interval = int(os.getenv("CLEANUP_INTERVAL", "900"))  # 15 minutes
        
        self._ensure_directories()

    def _ensure_directories(self):
        """Create necessary directories if they don't exist."""
        for path in [self.storage_path, self.jobs_path, self.archive_path]:
            path.mkdir(parents=True, exist_ok=True)

    async def get_storage_status(self) -> StorageStatus:
        """Get current storage status."""
        total_size = 0
        total_jobs = 0
        active_jobs = 0
        completed_jobs = 0
        failed_jobs = 0
        
        for job_dir in self.jobs_path.iterdir():
            if job_dir.is_dir():
                total_jobs += 1
                job_size = sum(f.stat().st_size for f in job_dir.rglob('*') if f.is_file())
                total_size += job_size
                
                metadata_file = job_dir / "metadata.json"
                if metadata_file.exists():
                    async with aiofiles.open(metadata_file, 'r') as f:
                        metadata = json.loads(await f.read())
                        status = metadata.get("status", "unknown")
                        
                        if status == "processing":
                            active_jobs += 1
                        elif status == "completed":
                            completed_jobs += 1
                        elif status == "failed":
                            failed_jobs += 1
        
        # Get disk usage
        statvfs = os.statvfs(self.storage_path)
        disk_usage = (statvfs.f_blocks - statvfs.f_bfree) / statvfs.f_blocks * 100
        
        return StorageStatus(
            total_size_mb=total_size / (1024 * 1024),
            total_jobs=total_jobs,
            active_jobs=active_jobs,
            completed_jobs=completed_jobs,
            failed_jobs=failed_jobs,
            disk_usage_percentage=disk_usage
        )

    async def cleanup_old_jobs(self, request: CleanupRequest) -> CleanupResponse:
        """Cleanup jobs based on the request parameters."""
        jobs_deleted = 0
        space_freed = 0
        details = []
        
        # Get all jobs with their metadata and age
        all_jobs = []
        current_time = datetime.utcnow()
        
        for job_dir in self.jobs_path.iterdir():
            if job_dir.is_dir():
                metadata_file = job_dir / "metadata.json"
                if metadata_file.exists():
                    async with aiofiles.open(metadata_file, 'r') as f:
                        metadata = json.loads(await f.read())
                        
                    created_at = datetime.fromisoformat(metadata["created_at"].replace('Z', '+00:00'))
                    age_seconds = (current_time - created_at).total_seconds()
                    job_size = sum(f.stat().st_size for f in job_dir.rglob('*') if f.is_file())
                    
                    all_jobs.append({
                        "job_id": metadata["job_id"],
                        "job_dir": job_dir,
                        "age_seconds": age_seconds,
                        "job_size": job_size,
                        "metadata": metadata,
                        "created_at": created_at
                    })
        
        # Sort by creation time (oldest first)
        all_jobs.sort(key=lambda x: x["created_at"])
        
        # Determine which jobs to delete
        jobs_to_delete = []
        
        # Time-based cleanup
        if request.max_age_seconds:
            for job in all_jobs:
                if job["age_seconds"] > request.max_age_seconds:
                    jobs_to_delete.append(job)
        
        # Size-based cleanup
        if request.max_size_mb and not request.max_age_seconds:
            current_size = sum(job["job_size"] for job in all_jobs if job["job_dir"].exists())
            target_size_bytes = request.max_size_mb * 1024 * 1024
            
            for job in all_jobs:
                if current_size <= target_size_bytes:
                    break
                if job["job_dir"].exists() and job not in jobs_to_delete:
                    jobs_to_delete.append(job)
                    current_size -= job["job_size"]
        
        # Count-based cleanup
        if request.max_jobs and not request.max_age_seconds and not request.max_size_mb:
            current_count = len([job for job in all_jobs if job["job_dir"].exists()])
            
            for job in all_jobs:
                if current_count <= request.max_jobs:
                    break
                if job["job_dir"].exists() and job not in jobs_to_delete:
                    jobs_to_delete.append(job)
                    current_count -= 1
        
        # Delete the jobs
        for job in jobs_to_delete:
            if not request.dry_run and job["job_dir"].exists():
                try:
                    shutil.rmtree(job["job_dir"])
                    jobs_deleted += 1
                    space_freed += job["job_size"]
                    details.append(f"Deleted job {job['job_id']} ({job['job_size'] / 1024 / 1024:.2f} MB)")
                    logger.info(f"Cleaned up job {job['job_id']}")
                except Exception as e:
                    details.append(f"Failed to delete job {job['job_id']}: {str(e)}")
                    logger.error(f"Failed to delete job {job['job_id']}: {e}")
            else:
                details.append(f"Would delete job {job['job_id']} ({job['job_size'] / 1024 / 1024:.2f} MB)")
        
        return CleanupResponse(
            jobs_deleted=jobs_deleted,
            space_freed_mb=space_freed / (1024 * 1024),
            details=details,
            dry_run=request.dry_run
        )

    async def automatic_cleanup(self):
        """Perform automatic cleanup based on configured thresholds."""
        logger.info("Starting automatic cleanup")
        
        # Check current storage status
        status = await self.get_storage_status()
        
        # Perform cleanup if needed
        cleanup_needed = False
        cleanup_request = CleanupRequest(dry_run=False)
        
        if status.total_size_mb > self.max_size_mb:
            cleanup_request.max_size_mb = self.max_size_mb
            cleanup_needed = True
            logger.info(f"Storage size ({status.total_size_mb:.2f} MB) exceeds limit ({self.max_size_mb} MB)")
        
        if status.total_jobs > self.max_jobs:
            cleanup_request.max_jobs = self.max_jobs
            cleanup_needed = True
            logger.info(f"Job count ({status.total_jobs}) exceeds limit ({self.max_jobs})")
        
        if cleanup_needed:
            result = await self.cleanup_old_jobs(cleanup_request)
            logger.info(f"Automatic cleanup completed: {result.jobs_deleted} jobs deleted, {result.space_freed_mb:.2f} MB freed")
        
        # Also cleanup jobs older than max_age
        old_jobs_request = CleanupRequest(max_age_seconds=self.max_age_seconds, dry_run=False)
        old_result = await self.cleanup_old_jobs(old_jobs_request)
        if old_result.jobs_deleted > 0:
            logger.info(f"Old jobs cleanup: {old_result.jobs_deleted} jobs deleted, {old_result.space_freed_mb:.2f} MB freed")

    async def archive_job(self, job_id: str) -> bool:
        """Archive a job instead of deleting it."""
        job_path = self.jobs_path / job_id
        
        if not job_path.exists():
            return False
        
        try:
            # Create archive filename with timestamp
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            archive_name = f"job_{job_id}_{timestamp}"
            archive_path = self.archive_path / archive_name
            
            # Move job directory to archive
            shutil.move(str(job_path), str(archive_path))
            
            # Create a compressed archive
            archive_file = self.archive_path / f"{archive_name}.tar.gz"
            shutil.make_archive(str(archive_path).replace('.tar.gz', ''), 'gztar', str(archive_path.parent), archive_name)
            
            # Remove the uncompressed directory
            shutil.rmtree(archive_path)
            
            logger.info(f"Archived job {job_id} to {archive_file}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to archive job {job_id}: {e}")
            return False

    async def get_job_metadata_list(self, page: int = 1, page_size: int = 50, status_filter: str = None) -> Tuple[List[Dict], int]:
        """Get paginated list of job metadata."""
        all_jobs = []
        
        for job_dir in self.jobs_path.iterdir():
            if job_dir.is_dir():
                metadata_file = job_dir / "metadata.json"
                if metadata_file.exists():
                    async with aiofiles.open(metadata_file, 'r') as f:
                        metadata = json.loads(await f.read())
                        
                        if status_filter is None or metadata.get("status") == status_filter:
                            all_jobs.append(metadata)
        
        # Sort by creation time (newest first)
        all_jobs.sort(key=lambda x: x["created_at"], reverse=True)
        
        # Paginate
        total_count = len(all_jobs)
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        page_jobs = all_jobs[start_idx:end_idx]
        
        return page_jobs, total_count