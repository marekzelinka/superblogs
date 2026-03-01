import uuid
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

PROFILE_PICS_DIR = Path("media/profile_pics")


def process_profile_image(content: bytes) -> str:
    """Returns the filename of the processed and saved file."""
    with Image.open(BytesIO(content)) as original:
        img = ImageOps.exif_transpose(
            original
        )  # Remove orientation data from the image
        img = ImageOps.fit(img, size=(300, 300), method=Image.Resampling.LANCZOS)

        # Convert to RGB format if the iaage includes transparency
        # JPGs do not support transparency
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGB")

        filename = f"{uuid.uuid4().hex}.jpg"
        filepath = PROFILE_PICS_DIR / filename

        PROFILE_PICS_DIR.mkdir(parents=True, exist_ok=True)

        img.save(filepath, format="JPEG", quality=85, optimize=True)

    return filename


def delete_profile_image(filename: str) -> None:
    """Deletes the saved file if it exists."""
    filepath = PROFILE_PICS_DIR / filename
    filepath.unlink(missing_ok=True)
