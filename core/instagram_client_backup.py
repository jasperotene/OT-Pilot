
import os
import requests
from dotenv import load_dotenv

load_dotenv()

ACCESS_TOKEN = os.getenv("INSTAGRAM_ACCESS_TOKEN")
INSTAGRAM_ID = "17841424469823399"

BASE_URL = "https://graph.facebook.com/v26.0"


def check_connection():
    if not ACCESS_TOKEN:
        raise ValueError("Instagram access token not found.")

    url = f"{BASE_URL}/{INSTAGRAM_ID}"

    response = requests.get(
        url,
        headers={"Authorization": f"Bearer {ACCESS_TOKEN}"},
        params={"fields": "id,username"}
    )

    response.raise_for_status()
    return response.json()


def create_media_container(image_url, caption):
    url = f"{BASE_URL}/{INSTAGRAM_ID}/media"

    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {ACCESS_TOKEN}"},
        data={
            "image_url": image_url,
            "caption": caption
        }
    )

    response.raise_for_status()
    return response.json()


def publish_media(creation_id):
    url = f"{BASE_URL}/{INSTAGRAM_ID}/media_publish"

    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {ACCESS_TOKEN}"},
        data={"creation_id": creation_id}
    )

    response.raise_for_status()
    return response.json()
