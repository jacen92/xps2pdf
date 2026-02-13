import os
import subprocess
import uuid
import shutil
import json
import asyncio
import aiofiles
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Optional, List, Tuple
from fastapi import UploadFile, HTTPException
import logging

logger = logging.getLogger(__name__)


class XPSConverter:
    def __init__(self, storage_path: str = "/tmp/conversions"):
        self.storage_path = Path(storage_path)
        self.jobs_path = self.storage_path / "jobs"
        self.archive_path = self.storage_path / "archive"
        self._ensure_directories()

    def _ensure_directories(self):
        """Create necessary directories if they don't exist."""
        for path in [self.storage_path, self.jobs_path, self.archive_path]:
            path.mkdir(parents=True, exist_ok=True)

    async def create_job(self, upload_file: UploadFile) -> str:
        """Create a new job and save the uploaded XPS file."""
        job_id = str(uuid.uuid4())
        job_path = self.jobs_path / job_id
        job_path.mkdir(exist_ok=True)
        
        # Validate file type
        if not upload_file.filename.lower().endswith('.xps'):
            raise HTTPException(status_code=400, detail="Only XPS files are allowed")
        
        # Save uploaded file
        input_file = job_path / "input.xps"
        async with aiofiles.open(input_file, 'wb') as f:
            content = await upload_file.read()
            await f.write(content)
        
        # Create metadata
        metadata = {
            "job_id": job_id,
            "original_filename": upload_file.filename,
            "file_size": len(content),
            "status": "processing",
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
            "error_message": None,
            "output_file_size": None,
            "download_count": 0
        }
        
        metadata_file = job_path / "metadata.json"
        async with aiofiles.open(metadata_file, 'w') as f:
            await f.write(json.dumps(metadata, indent=2))
        
        logger.info(f"Created job {job_id} for file {upload_file.filename}")
        return job_id

    async def convert_xps_to_pdf(self, job_id: str) -> Tuple[bool, Optional[str]]:
        """Convert XPS file to PDF using GhostXPS (gxps)."""
        job_path = self.jobs_path / job_id
        input_file = job_path / "input.xps"
        output_file = job_path / "output.pdf"
        
        if not input_file.exists():
            return False, "Input file not found"
        
        try:
            # Use GhostXPS command
            cmd = [
                "gxps",
                "-sDEVICE=pdfwrite",
                "-o", str(output_file),
                "-r150",
                str(input_file)
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode == 0 and output_file.exists():
                await self._update_job_metadata(job_id, status="completed", output_file_size=output_file.stat().st_size)
                logger.info(f"Successfully converted job {job_id}")
                return True, None
            else:
                error_msg = stderr.decode() if stderr else "Conversion failed"
                await self._update_job_metadata(job_id, status="failed", error_message=error_msg)
                logger.error(f"Failed to convert job {job_id}: {error_msg}")
                return False, error_msg
                
        except Exception as e:
            error_msg = f"Conversion error: {str(e)}"
            await self._update_job_metadata(job_id, status="failed", error_message=error_msg)
            logger.error(f"Error converting job {job_id}: {error_msg}")
            return False, error_msg

    async def _update_job_metadata(self, job_id: str, **kwargs):
        """Update job metadata."""
        job_path = self.jobs_path / job_id
        metadata_file = job_path / "metadata.json"
        
        if metadata_file.exists():
            async with aiofiles.open(metadata_file, 'r') as f:
                metadata = json.loads(await f.read())
        else:
            metadata = {}
        
        metadata.update(kwargs)
        metadata["updated_at"] = datetime.utcnow().isoformat()
        
        async with aiofiles.open(metadata_file, 'w') as f:
            await f.write(json.dumps(metadata, indent=2))

    async def get_job_metadata(self, job_id: str) -> Optional[Dict]:
        """Get job metadata."""
        job_path = self.jobs_path / job_id
        metadata_file = job_path / "metadata.json"
        
        if metadata_file.exists():
            async with aiofiles.open(metadata_file, 'r') as f:
                return json.loads(await f.read())
        return None

    async def get_file_path(self, job_id: str, file_type: str) -> Optional[Path]:
        """Get file path for a job."""
        job_path = self.jobs_path / job_id
        
        if file_type == "input":
            file_path = job_path / "input.xps"
        elif file_type == "output":
            file_path = job_path / "output.pdf"
        else:
            return None
        
        return file_path if file_path.exists() else None

    async def delete_job(self, job_id: str) -> bool:
        """Delete a job and all its files."""
        job_path = self.jobs_path / job_id
        
        if job_path.exists():
            shutil.rmtree(job_path)
            logger.info(f"Deleted job {job_id}")
            return True
        return False

    async def increment_download_count(self, job_id: str):
        """Increment download count for a job."""
        metadata = await self.get_job_metadata(job_id)
        if metadata:
            metadata["download_count"] += 1
            # Remove job_id from metadata dict to avoid passing it twice
            metadata_copy = metadata.copy()
            metadata_copy.pop("job_id", None)
            await self._update_job_metadata(job_id, **metadata_copy)

    def get_all_jobs(self) -> List[Dict]:
        """Get all jobs metadata."""
        jobs = []
        
        for job_dir in self.jobs_path.iterdir():
            if job_dir.is_dir():
                metadata_file = job_dir / "metadata.json"
                if metadata_file.exists():
                    with open(metadata_file, 'r') as f:
                        jobs.append(json.load(f))
        
        return sorted(jobs, key=lambda x: x["created_at"], reverse=True)