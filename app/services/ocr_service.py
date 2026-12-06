import os
import shutil
from io import BytesIO

import pytesseract
from PIL import Image, ImageOps, UnidentifiedImageError

TESSERACT_PATH = os.environ.get("TESSERACT_CMD") or shutil.which("tesseract")

if not TESSERACT_PATH and os.name == "nt":
    TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

MAX_IMAGE_PIXELS = 20_000_000
MAX_IMAGE_DIMENSION = 2200
MAX_OCR_CHARACTERS = 200_000


def extract_image_text(content: bytes) -> str:
    """Extract English text from PNG/JPEG without interpreting medical findings."""
    if not content:
        raise ValueError("The image is empty.")

    if not TESSERACT_PATH:
        raise RuntimeError("Tesseract OCR engine is not installed.")

    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

    try:
        with Image.open(BytesIO(content)) as image:
            if image.format not in {"PNG", "JPEG"}:
                raise ValueError("Only PNG and JPEG images are supported.")

            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise ValueError("The image dimensions exceed the OCR limit.")

            image.verify()

        with Image.open(BytesIO(content)) as image:
            image = ImageOps.exif_transpose(image)
            image = ImageOps.grayscale(image)
            image.thumbnail(
                (MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION),
                Image.Resampling.LANCZOS,
            )
            image = ImageOps.autocontrast(image)

            text = pytesseract.image_to_string(
                image,
                lang="eng",
                config="--oem 1 --psm 6",
                timeout=20,
            )

    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("The image could not be read.") from exc

    return text[:MAX_OCR_CHARACTERS].strip()

