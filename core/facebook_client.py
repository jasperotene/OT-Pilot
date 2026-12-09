
import os
import requests
from dotenv import load_dotenv

load_dotenv()

FACEBOOK_PAGE_ID = os.getenv("FACEBOOK_PAGE_ID")
FACEBOOK_PAGE_ACCESS_TOKEN = os.getenv(
    "FACEBOOK_PAGE_ACCESS_TOKEN"
)

GRAPH_API_VERSION = os.getenv(
    "FACEBOOK_GRAPH_API_VERSION",
    "v27.0"
)

BASE_URL = (
    f"https://graph.facebook.com/{GRAPH_API_VERSION}"
)


def publish_facebook_image(image_url, caption):

    if not FACEBOOK_PAGE_ID:
        raise ValueError("FACEBOOK_PAGE_ID is missing.")

    if not FACEBOOK_PAGE_ACCESS_TOKEN:
        raise ValueError(
            "FACEBOOK_PAGE_ACCESS_TOKEN is missing."
        )

    if not image_url:
        raise ValueError("Image URL is missing.")

    if not caption:
        raise ValueError("Caption is empty.")

    endpoint = (
        f"{BASE_URL}/{FACEBOOK_PAGE_ID}/photos"
    )

    payload = {
        "url": image_url,
        "caption": caption,
        "published": "true",
        "access_token": FACEBOOK_PAGE_ACCESS_TOKEN
    }

    try:
        response = requests.post(
            endpoint,
            data=payload,
            timeout=60
        )

        result = response.json()

        if response.status_code != 200:
            error = result.get("error", {})
            message = error.get(
                "message",
                "Unknown Facebook API error."
            )

            raise RuntimeError(
                f"Facebook API error: {message}"
            )

        if not result.get("id"):
            raise RuntimeError(
            f"Facebook returned an unexpected response: {result}"
            )

        if not result.get("post_id"):
            raise RuntimeError(
           "Facebook uploaded the photo but did not return a Page post ID."
            )

        return result

    except requests.RequestException as error:
        raise RuntimeError(
            f"Facebook network error: {error}"
        )
