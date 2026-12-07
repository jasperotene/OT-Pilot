import os
from urllib.parse import urlparse, unquote

import cloudinary
import cloudinary.uploader
from dotenv import load_dotenv

load_dotenv()

cloudinary_url = os.getenv("CLOUDINARY_URL")

if not cloudinary_url:
    raise ValueError("CLOUDINARY_URL is missing from .env")

parsed_url = urlparse(cloudinary_url)

cloudinary.config(
    cloud_name=parsed_url.hostname,
    api_key=unquote(parsed_url.username or ""),
    api_secret=unquote(parsed_url.password or ""),
    secure=True
)


def upload_image(image_path):
    """Upload an image and return its public HTTPS URL."""

    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Image not found: {image_path}")

    result = cloudinary.uploader.upload(
        image_path,
        folder="ot_pilot",
        resource_type="image"
    )

    image_url = result.get("secure_url")

    if not image_url:
        raise RuntimeError("Cloudinary did not return an image URL.")

    print("\nImage uploaded successfully!")
    print("Public image URL:", image_url)

    return image_url