
import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

ACCESS_TOKEN = os.getenv("INSTAGRAM_ACCESS_TOKEN")
INSTAGRAM_ID = "17841424469823399"

BASE_URL = "https://graph.facebook.com/v26.0"


def get_headers():
    if not ACCESS_TOKEN:
        raise ValueError("Instagram access token not found in .env")

    return {
        "Authorization": f"Bearer {ACCESS_TOKEN}"
    }


def make_request(method, url, **kwargs):
    response = requests.request(
        method,
        url,
        headers=get_headers(),
        timeout=60,
        **kwargs
    )

    if not response.ok:
        print("\n========== META API ERROR ==========")
        print("HTTP Status:", response.status_code)
        print("Response:", response.text)
        print("====================================")

        response.raise_for_status()

    return response.json()


def check_connection():
    url = f"{BASE_URL}/{INSTAGRAM_ID}"

    return make_request(
        "GET",
        url,
        params={"fields": "id,username"}
    )


def create_media_container(image_url, caption):
    if not image_url or not image_url.startswith("https://"):
        raise ValueError("A public HTTPS image URL is required.")

    url = f"{BASE_URL}/{INSTAGRAM_ID}/media"

    return make_request(
        "POST",
        url,
        data={
            "image_url": image_url,
            "caption": caption
        }
    )


def get_media_status(creation_id):
    url = f"{BASE_URL}/{creation_id}"

    return make_request(
        "GET",
        url,
        params={"fields": "id,status_code"}
    )


def wait_for_media_ready(creation_id, max_attempts=30, delay=5):
    print("\nWaiting for Instagram to process the image...")

    for attempt in range(max_attempts):
        result = get_media_status(creation_id)
        status = result.get("status_code")

        print(f"Status: {status} ({attempt + 1}/{max_attempts})")

        if status == "FINISHED":
            return True

        if status == "ERROR":
            raise RuntimeError(f"Instagram processing failed: {result}")

        if status == "PUBLISHED":
            raise RuntimeError("This media has already been published.")

        if status not in ["IN_PROGRESS", "FINISHED"]:
            raise RuntimeError(f"Unexpected processing status: {result}")

        if attempt < max_attempts - 1:
            time.sleep(delay)

    raise TimeoutError("Instagram image processing timed out.")


def publish_media(creation_id):
    url = f"{BASE_URL}/{INSTAGRAM_ID}/media_publish"

    return make_request(
        "POST",
        url,
        data={"creation_id": creation_id}
    )


def publish_image_post(image_url, caption):
    print("\nCreating Instagram media container...")

    container = create_media_container(image_url, caption)
    creation_id = container["id"]

    print("Container created:", creation_id)

    wait_for_media_ready(creation_id)

    print("\nPublishing to Instagram...")

    result = publish_media(creation_id)

    print("\nInstagram publication successful!")
    print("Media ID:", result.get("id"))

    return result
