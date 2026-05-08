"""
FastAPI backend for Certificate Generator web app.

Endpoints for template upload, certificate configuration, and batch generation.
"""
import os
import uuid
from typing import List, Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from services.certificate_service import (
    CertificateConfig,
    generate_batch_certificates,
    validate_csv_names,
    validate_image,
)
from services.file_handler import SessionManager, create_zip_from_images

# Initialize FastAPI app
app = FastAPI(title="Certificate Generator API")

# Initialize session manager
session_manager = SessionManager()

# In-memory session store (maps session_id -> {template_path, config_dict})
sessions: dict = {}

# Simple API key auth (hardcoded for now, would be moved to env var in production)
VALID_API_KEY = os.getenv("API_KEY", "default_secret_key")

# Default font paths to try (in order of preference)
DEFAULT_FONT_PATHS = [
    "/app/fonts/roboto.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]


def verify_api_key(key: Optional[str]) -> bool:
    """Simple API key verification."""
    return key == VALID_API_KEY


def find_available_font() -> Optional[str]:
    """Find the first available font from the default paths."""
    for font_path in DEFAULT_FONT_PATHS:
        if os.path.exists(font_path):
            return font_path
    return None


# ============================================================================
# HEALTH & AUTH ENDPOINTS
# ============================================================================


@app.get("/")
def health_check():
    """Health check endpoint."""
    return {
        "status": "running",
        "service": "Certificate Generator API",
        "version": "1.0.0",
    }


@app.post("/api/auth/login")
def login(api_key: str):
    """
    Simple API key authentication.

    Request body: {"api_key": "your_api_key"}
    Returns: {session_id, expires_in}
    """
    if not verify_api_key(api_key):
        raise HTTPException(status_code=401, detail="Invalid API key")

    session_id = session_manager.create_session_id()
    sessions[session_id] = {"template_path": None, "config": None}

    return {"session_id": session_id, "message": "Authentication successful"}


# ============================================================================
# TEMPLATE ENDPOINTS
# ============================================================================


@app.post("/api/templates/upload")
async def upload_template(session_id: str, file: UploadFile = File(...)):
    """
    Upload a certificate template image.

    Args:
        session_id: Session ID (from login)
        file: PNG, JPG, or JPEG image file

    Returns: {template_path, filename}
    """
    if session_id not in sessions:
        raise HTTPException(
            status_code=401,
            detail={"error": "INVALID_SESSION", "message": "Invalid session ID"}
        )

    # Validate file format
    if file.content_type not in ("image/png", "image/jpeg", "image/jpg"):
        raise HTTPException(
            status_code=400,
            detail={
                "error": "INVALID_FILE_TYPE",
                "message": f"Invalid file type: {file.content_type}. Supported: PNG, JPG, JPEG"
            }
        )

    # Check file size (10MB limit)
    file_size = 0
    content = await file.read()
    file_size = len(content)

    if file_size > 10 * 1024 * 1024:  # 10MB
        raise HTTPException(
            status_code=400,
            detail={
                "error": "FILE_TOO_LARGE",
                "message": f"File too large: {file_size} bytes. Maximum: 10MB"
            }
        )

    if file_size == 0:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "EMPTY_FILE",
                "message": "Uploaded file is empty"
            }
        )

    # Save to session temp directory
    template_path = session_manager.save_uploaded_file(session_id, content, file.filename or "template.png")

    # Validate it's a valid image
    error = validate_image(template_path)
    if error:
        # Clean up invalid file
        try:
            os.remove(template_path)
        except:
            pass
        raise HTTPException(
            status_code=400,
            detail={"error": "INVALID_IMAGE", "message": error}
        )

    # Store in session
    sessions[session_id]["template_path"] = template_path

    return {
        "template_path": template_path,
        "filename": file.filename,
        "file_size": file_size,
        "message": "Template uploaded successfully",
    }


@app.get("/api/admin/templates")
def list_templates(session_id: str):
    """
    List templates in session (placeholder for admin panel).

    Returns: {templates: [list of template info]}
    """
    if session_id not in sessions:
        raise HTTPException(status_code=401, detail="Invalid session ID")

    template_path = sessions[session_id].get("template_path")
    if not template_path:
        return {"templates": []}

    return {
        "templates": [
            {
                "id": "default",
                "filename": os.path.basename(template_path),
                "path": template_path,
            }
        ]
    }


# ============================================================================
# CERTIFICATE CONFIG ENDPOINTS
# ============================================================================


@app.post("/api/certificates/configure")
def configure_certificate(
    session_id: str,
    font_path: Optional[str] = None,
    font_size: int = 150,
    text_x: int = 1000,
    text_y: int = 720,
    text_color_r: int = 12,
    text_color_g: int = 38,
    text_color_b: int = 75,
    output_format: str = "PNG",
):
    """
    Configure certificate text placement and styling.

    Args:
        session_id: Session ID
        font_path: Path to .ttf or .otf font file (optional, uses default if not provided)
        font_size: Font size in pixels
        text_x: X coordinate for text center
        text_y: Y coordinate for text center
        text_color_r/g/b: RGB color values (0-255)
        output_format: PNG, JPG, or JPEG

    Returns: {config, validation_message}
    """
    if session_id not in sessions:
        raise HTTPException(
            status_code=401,
            detail={"error": "INVALID_SESSION", "message": "Invalid session ID"}
        )

    # Use default font if none provided
    if not font_path:
        default_font = find_available_font()
        if not default_font:
            raise HTTPException(
                status_code=500,
                detail={
                    "error": "NO_FONT_AVAILABLE",
                    "message": "No font files found on server. Please specify a font_path."
                }
            )
        font_path = default_font

    # Validate parameters
    if font_size < 8 or font_size > 500:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "INVALID_FONT_SIZE",
                "message": f"Font size must be between 8 and 500 pixels, got {font_size}"
            }
        )

    if text_x < 0 or text_x > 10000 or text_y < 0 or text_y > 10000:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "INVALID_COORDINATES",
                "message": f"Text coordinates must be between 0 and 10000, got ({text_x}, {text_y})"
            }
        )

    for color_name, color_value in [("red", text_color_r), ("green", text_color_g), ("blue", text_color_b)]:
        if color_value < 0 or color_value > 255:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "INVALID_COLOR",
                    "message": f"{color_name.capitalize()} color value must be between 0 and 255, got {color_value}"
                }
            )

    if output_format.upper() not in ("PNG", "JPG", "JPEG"):
        raise HTTPException(
            status_code=400,
            detail={
                "error": "INVALID_FORMAT",
                "message": f"Output format must be PNG, JPG, or JPEG, got {output_format}"
            }
        )

    # Create config object
    config = CertificateConfig(
        font_path=font_path,
        font_size=font_size,
        text_x=text_x,
        text_y=text_y,
        text_color=(text_color_r, text_color_g, text_color_b),
        output_format=output_format,
    )

    # Validate
    error = config.validate()
    if error:
        raise HTTPException(
            status_code=400,
            detail={"error": "CONFIG_VALIDATION_FAILED", "message": error}
        )

    # Store in session
    sessions[session_id]["config"] = {
        "font_path": font_path,
        "font_size": font_size,
        "text_x": text_x,
        "text_y": text_y,
        "text_color": (text_color_r, text_color_g, text_color_b),
        "output_format": output_format,
    }

    return {
        "config": sessions[session_id]["config"],
        "message": "Configuration saved successfully",
    }


# ============================================================================
# CERTIFICATE GENERATION ENDPOINTS
# ============================================================================


@app.post("/api/certificates/generate")
async def generate_certificates(
    session_id: str,
    names: Optional[List[str]] = None,
    csv_file: Optional[UploadFile] = File(None),
):
    """
    Generate certificates and return as ZIP file.

    Args:
        session_id: Session ID
        names: List of names (optional, if not using CSV)
        csv_file: CSV file with names in first column (optional)

    Returns: ZIP file download
    """
    print(f"[DEBUG] Generate request: session_id={session_id}, csv_file={csv_file.filename if csv_file else None}, names={names}")
    if session_id not in sessions:
        raise HTTPException(
            status_code=401,
            detail={"error": "INVALID_SESSION", "message": "Invalid session ID"}
        )

    # Validate template and config are set
    template_path = sessions[session_id].get("template_path")
    config_dict = sessions[session_id].get("config")

    if not template_path:
        raise HTTPException(
            status_code=400,
            detail={"error": "NO_TEMPLATE", "message": "No template uploaded"}
        )
    if not config_dict:
        raise HTTPException(
            status_code=400,
            detail={"error": "NO_CONFIG", "message": "No configuration set"}
        )

    # Get names from CSV or parameter
    if csv_file:
        # Validate CSV file type (accept common upload types)
        allowed_csv_types = ("text/csv", "application/csv", "text/plain", "application/octet-stream")
        if csv_file.content_type not in allowed_csv_types:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "INVALID_CSV_TYPE",
                    "message": f"Invalid CSV file type: {csv_file.content_type}. Supported: text/csv, application/csv, text/plain, application/octet-stream"
                }
            )

        content = await csv_file.read()
        if not content:
            raise HTTPException(
                status_code=400,
                detail={"error": "EMPTY_CSV", "message": "Uploaded CSV file is empty"}
            )

        try:
            content_str = content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(
                status_code=400,
                detail={"error": "INVALID_CSV_ENCODING", "message": "CSV file must be UTF-8 encoded"}
            )

        error, names_list = validate_csv_names(content_str)
        if error:
            raise HTTPException(
                status_code=400,
                detail={"error": "INVALID_CSV", "message": error}
            )
    elif names:
        # Validate manual names
        if not names or len(names) == 0:
            raise HTTPException(
                status_code=400,
                detail={"error": "EMPTY_NAMES", "message": "No names provided"}
            )
        if len(names) > 10000:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "TOO_MANY_NAMES",
                    "message": f"Too many names ({len(names)}). Maximum: 10,000"
                }
            )
        names_list = names
    else:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "NO_NAMES",
                "message": "No names provided (CSV or list). csv_file received: {}, names: {}".format(
                    "yes" if csv_file else "no",
                    "yes" if names else "no"
                )
            }
        )

    # Validate names
    if not names_list:
        raise HTTPException(
            status_code=400,
            detail={"error": "NO_VALID_NAMES", "message": "No valid names found"}
        )

    # Reconstruct config object
    config = CertificateConfig(
        font_path=config_dict["font_path"],
        font_size=config_dict["font_size"],
        text_x=config_dict["text_x"],
        text_y=config_dict["text_y"],
        text_color=config_dict["text_color"],
        output_format=config_dict["output_format"],
    )

    # Generate certificates
    try:
        certificates = generate_batch_certificates(names_list, template_path, config)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "GENERATION_FAILED",
                "message": f"Certificate generation failed: {str(e)}"
            }
        )

    if not certificates:
        raise HTTPException(
            status_code=400,
            detail={"error": "NO_CERTIFICATES", "message": "No certificates generated"}
        )

    # Create ZIP file
    try:
        zip_buffer = create_zip_from_images(certificates, config_dict["output_format"])
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "ZIP_CREATION_FAILED",
                "message": f"Failed to create ZIP file: {str(e)}"
            }
        )

    # Return as download
    zip_buffer.seek(0)
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=certificates.zip"},
    )


# ============================================================================
# CLEANUP (optional endpoint for manual cleanup)
# ============================================================================


@app.post("/api/sessions/{session_id}/cleanup")
def cleanup_session(session_id: str):
    """Delete session and its temporary files."""
    if session_id in sessions:
        del sessions[session_id]
        session_manager.cleanup_session(session_id)
        return {"message": "Session cleaned up successfully"}

    raise HTTPException(status_code=404, detail="Session not found")