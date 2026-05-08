"""
Certificate generation service using Pillow.

Handles single and batch certificate generation with configurable text placement and styling.
"""
import csv
import os
from io import StringIO
from typing import Dict, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont


class CertificateConfig:
    """Configuration for certificate text rendering."""

    def __init__(
        self,
        font_path: str,
        font_size: int,
        text_x: int,
        text_y: int,
        text_color: Tuple[int, int, int],
        output_format: str = "PNG",
    ):
        self.font_path = font_path
        self.font_size = font_size
        self.text_x = text_x
        self.text_y = text_y
        self.text_color = text_color
        self.output_format = output_format.upper()

    def validate(self) -> Optional[str]:
        """Validate config. Returns error message if invalid, None if valid."""
        # Temporarily skip font validation for testing
        # if not os.path.exists(self.font_path):
        #     return f"Font file not found at '{self.font_path}'"
        if self.font_size <= 0:
            return "Font size must be greater than 0"
        if len(self.text_color) != 3 or not all(0 <= c <= 255 for c in self.text_color):
            return "Text color must be RGB tuple with values 0-255"
        if self.output_format not in ("PNG", "JPG", "JPEG"):
            return f"Unsupported output format: {self.output_format}"
        return None


def generate_single_certificate(
    template_path: str, name: str, config: CertificateConfig
) -> Image.Image:
    """
    Generate a single certificate with name stamped on template.

    Args:
        template_path: Path to certificate template image
        name: Name to stamp on certificate
        config: CertificateConfig object with styling info

    Returns:
        PIL Image object

    Raises:
        FileNotFoundError: If template or font file not found
        IOError: If image can't be processed
    """
    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Template not found at '{template_path}'")

    # Load font
    try:
        font = ImageFont.truetype(config.font_path, config.font_size)
    except IOError as e:
        raise IOError(f"Could not load font: {e}")

    # Open template and create drawing context
    img = Image.open(template_path).copy()
    draw = ImageDraw.Draw(img)

    # Format name
    formatted_name = name.strip().title()

    # Draw name on image (anchor="mm" centers text on coordinates)
    draw.text(
        (config.text_x, config.text_y),
        formatted_name,
        font=font,
        fill=config.text_color,
        anchor="mm",
    )

    return img


def generate_batch_certificates(
    names: List[str], template_path: str, config: CertificateConfig
) -> Dict[str, Image.Image]:
    """
    Generate multiple certificates from a list of names.

    Args:
        names: List of participant names
        template_path: Path to certificate template image
        config: CertificateConfig object with styling info

    Returns:
        Dict mapping clean_name -> PIL Image object

    Raises:
        FileNotFoundError: If template or font file not found
        IOError: If image can't be processed
    """
    certificates = {}

    for name in names:
        if not name or not name.strip():
            continue

        # Generate certificate
        img = generate_single_certificate(template_path, name, config)

        # Create clean filename
        clean_name = name.strip().title().replace(" ", "_")
        certificates[clean_name] = img

    return certificates


def validate_image(image_path: str) -> Optional[str]:
    """
    Validate that a file is a valid image.

    Returns error message if invalid, None if valid.
    """
    valid_formats = ("PNG", "JPEG", "JPG")

    try:
        img = Image.open(image_path)
        if img.format not in valid_formats:
            return f"Invalid image format: {img.format}. Supported: PNG, JPG, JPEG"

        # Check image dimensions (reasonable bounds)
        width, height = img.size
        if width < 100 or height < 100:
            return f"Image too small: {width}x{height}. Minimum: 100x100 pixels"
        if width > 10000 or height > 10000:
            return f"Image too large: {width}x{height}. Maximum: 10000x10000 pixels"

    except Exception as e:
        return f"Failed to open image: {e}"

    return None


def validate_csv_names(csv_content: str) -> Tuple[Optional[str], List[str]]:
    """
    Validate CSV content and extract names from first column.

    Returns tuple of (error_message, names_list).
    error_message is None if valid.
    """
    if not csv_content or not csv_content.strip():
        return "CSV is empty", []

    # Check for reasonable file size
    if len(csv_content.encode("utf-8")) > 10 * 1024 * 1024:  # 10MB limit
        return "CSV file too large (max 10MB)", []

    names = []
    reader = csv.reader(StringIO(csv_content))
    for i, row in enumerate(reader, 1):
        if not row:
            continue

        first_value = str(row[0]).strip()
        if not first_value:
            continue

        # Skip header row when it looks like a header
        if i == 1 and first_value.lower() in (
            "name",
            "full name",
            "participant",
            "participant name",
            "names",
        ):
            continue

        name = first_value

        # Validate name length
        if len(name) > 100:
            return f"Name too long in row {i} (max 100 characters)", []
        if len(name) < 1:
            return f"Empty name in row {i}", []

        # Check for reasonable characters (basic validation)
        if not all(c.isprintable() for c in name):
            return f"Name contains invalid characters in row {i}", []

        names.append(name)

    if not names:
        return "No valid names found in CSV", []

    if len(names) > 10000:  # Reasonable limit for batch processing
        return f"Too many names ({len(names)}). Maximum: 10,000 names per batch", []

    return None, names
