"""
File handling utilities for certificate generation.

Manages temporary file storage, session directories, and ZIP creation.
"""
import io
import os
import shutil
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Dict, Optional

from PIL import Image


class SessionManager:
    """Manages temporary directories and files for user sessions."""

    # Base temp directory for all sessions
    BASE_TEMP_DIR = "/tmp/ez_certs_sessions"

    def __init__(self):
        """Initialize the base temp directory."""
        Path(self.BASE_TEMP_DIR).mkdir(parents=True, exist_ok=True)

    @staticmethod
    def create_session_id() -> str:
        """Generate a unique session ID."""
        return str(uuid.uuid4())

    def get_session_dir(self, session_id: str) -> str:
        """Get or create the temporary directory for a session."""
        session_dir = os.path.join(self.BASE_TEMP_DIR, session_id)
        Path(session_dir).mkdir(parents=True, exist_ok=True)
        return session_dir

    def save_uploaded_file(self, session_id: str, file_content: bytes, filename: str) -> str:
        """
        Save an uploaded file to session temp directory.

        Args:
            session_id: Session ID
            file_content: File bytes
            filename: Original filename

        Returns:
            Path to saved file
        """
        session_dir = self.get_session_dir(session_id)
        # Sanitize filename
        filename = os.path.basename(filename)
        file_path = os.path.join(session_dir, filename)

        with open(file_path, "wb") as f:
            f.write(file_content)

        return file_path

    def cleanup_session(self, session_id: str) -> bool:
        """Delete all files in session directory."""
        session_dir = os.path.join(self.BASE_TEMP_DIR, session_id)
        if os.path.exists(session_dir):
            shutil.rmtree(session_dir)
            return True
        return False

    @staticmethod
    def cleanup_all_sessions():
        """Delete all session directories (for cleanup on app shutdown)."""
        if os.path.exists(SessionManager.BASE_TEMP_DIR):
            shutil.rmtree(SessionManager.BASE_TEMP_DIR)


def create_zip_from_images(images: Dict[str, Image.Image], image_format: str = "PNG") -> io.BytesIO:
    """
    Create a ZIP file from PIL Images in memory.

    Args:
        images: Dict mapping filename (without extension) -> PIL Image
        image_format: Image format (PNG, JPG, JPEG)

    Returns:
        BytesIO object containing ZIP file data
    """
    # Determine file extension
    ext = "png" if image_format.upper() == "PNG" else "jpg"

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for name, img in images.items():
            # Convert image if needed
            if img.mode == "RGBA" and image_format.upper() in ("JPG", "JPEG"):
                img = img.convert("RGB")

            # Save image to bytes
            img_buffer = io.BytesIO()
            img.save(img_buffer, format=image_format.upper())
            img_buffer.seek(0)

            # Add to zip
            zip_file.writestr(f"{name}_certificate.{ext}", img_buffer.getvalue())

    zip_buffer.seek(0)
    return zip_buffer


def parse_csv_file(file_content: bytes) -> tuple[Optional[str], list[str]]:
    """
    Parse CSV file and extract names from first column.

    Args:
        file_content: Raw file bytes

    Returns:
        Tuple of (error_message, names_list)
    """
    try:
        text = file_content.decode("utf-8")
    except UnicodeDecodeError:
        return "Could not decode file as UTF-8", []

    lines = text.strip().split("\n")
    names = []

    for i, line in enumerate(lines, 1):
        if not line.strip():
            continue

        # Split by comma, take first column
        parts = line.split(",")
        name = parts[0].strip()

        if not name:
            continue

        names.append(name)

    if not names:
        return "No valid names found in CSV", []

    return None, names
