
import re
import threading
from datetime import datetime

from core.content_manager import get_all_content, save_all_content
from core.instagram_client import publish_image_post
from core.facebook_client import publish_facebook_image


BLOCKED_STATES = {
    "processing",
    "published",
    "simulated",
    "failed"
}

publishing_lock = threading.Lock()



def is_ready(post, current_time):

    if post.get("status") != "scheduled":
        return False

    if post.get("approval_status") != "approved":
        return False

    platform = re.sub(
        r"[^a-z]",
        "",
        str(post.get("platform", "")).lower()
    )

    if platform not in ("instagram", "facebook"):
        return False

    if post.get("publishing_status") in BLOCKED_STATES:
        return False

    scheduled_at = post.get("scheduled_at")

    if not scheduled_at:
        return False

    try:
        scheduled_time = datetime.fromisoformat(scheduled_at)

    except (ValueError, TypeError):
        return False

    return scheduled_time <= current_time


def extract_instagram_caption(content):

    if not content:
        raise ValueError("Post content is empty.")

    sections = {}
    current_section = None

    included_sections = {
        "caption",
        "hashtags",
        "suggested hashtags"
    }

    header_pattern = re.compile(
        r"^\s*(?:#{1,6}\s*)?"
        r"(?:\[([^\]]+)\]|\*\*([^*]+)\*\*|"
        r"(Caption|Hashtags):)\s*$",
        re.IGNORECASE
    )

    for line in content.splitlines():

        match = header_pattern.match(line)

        if match:
            heading = next(
                (value for value in match.groups() if value),
                ""
            ).strip().lower()

            if heading in included_sections:
                current_section = heading
                sections.setdefault(current_section, [])
            else:
                current_section = None

            continue

        if re.match(r"^\s*IMAGE:\s*$", line, re.IGNORECASE):
            current_section = None
            continue

        if current_section:
            sections[current_section].append(line)

    caption_parts = []

    for section in [
        "caption",
        "hashtags",
        "suggested hashtags"
    ]:

        text = "\n".join(
            sections.get(section, [])
        ).strip()

        if text:
            text = re.sub(
                r"(?m)^\s*[-*_]{3,}\s*$",
                "",
                text
            )

            text = text.strip()
            text = text.replace("**", "").replace("__", "")
            text = text.replace("*", "")

            caption_parts.append(text)

    final_caption = "\n\n".join(caption_parts).strip()

    if not final_caption:
        raise ValueError(
            "No recognizable Instagram caption found."
        )

    forbidden_labels = [
        "[CALL TO ACTION]",
        "[GRAPHIC HEADLINE]",
        "[GRAPHIC SUBHEADLINE]"
    ]

    if any(
        label.lower() in final_caption.lower()
        for label in forbidden_labels
    ):
        raise ValueError(
            "Production labels detected in caption."
        )

    return final_caption




def extract_facebook_caption(content):
    import re

    if not content:
        raise ValueError("Facebook caption is empty.")

    # Extract the caption section.
    caption_match = re.search(
        r"\[\s*(?:Instagram\s+)?Caption\s*\](.*?)(?=\[\s*(?:Hashtags|Graphic Headline|Graphic Subheadline)\s*\]|\Z)",
        content,
        flags=re.IGNORECASE | re.DOTALL
    )

    # Extract only the first hashtags section.
    hashtags_match = re.search(
        r"\[\s*Hashtags\s*\](.*?)(?=\[\s*(?:Graphic Headline|Graphic Subheadline|Caption|Instagram Caption)\s*\]|\Z)",
        content,
        flags=re.IGNORECASE | re.DOTALL
    )

    if not caption_match:
        raise ValueError("No recognizable Facebook caption found.")

    caption = caption_match.group(1).strip()

    hashtags = ""
    if hashtags_match:
        hashtags = hashtags_match.group(1).strip()

    # Convert Markdown links into their visible text.
    def remove_links(match):
        return match.group(1)

    caption = re.sub(
        r"\[([^\]]+)\]\(https?://[^)]+\)",
        remove_links,
        caption
    )

    hashtags = re.sub(
        r"\[([^\]]+)\]\(https?://[^)]+\)",
        remove_links,
        hashtags
    )

    # Remove Markdown formatting without removing hashtag symbols.
    for marker in ("**", "__"):
        caption = caption.replace(marker, "")
        hashtags = hashtags.replace(marker, "")

    # Remove unnecessary separator lines.
    
    # Remove Markdown formatting while preserving hashtag symbols.
    caption = re.sub(r"\*{1,3}|_{1,2}", "", caption)
    hashtags = re.sub(r"\*{1,3}|_{1,2}", "", hashtags)

    # Remove standalone Markdown heading markers.
    caption = re.sub(r"(?m)^\s*#{1,6}\s*$", "", caption)
    hashtags = re.sub(r"(?m)^\s*#{1,6}\s*$", "", hashtags)

    # Remove unnecessary separator lines.
    caption = re.sub(r"(?m)^\s*-{3,}\s*$", "", caption)
    hashtags = re.sub(r"(?m)^\s*-{3,}\s*$", "", hashtags)


    result = caption.strip()

    if hashtags.strip():
        result += "\n\n" + hashtags.strip()

    if not result:
        raise ValueError("Facebook caption is empty after cleaning.")

    return result

def publish_post(post):

    latest_posts = get_all_content()

    fresh_post = next(
        (
            item for item in latest_posts
            if str(item.get("id")) == str(post.get("id"))
        ),
        None
    )

    if fresh_post is None:
        raise ValueError("Post no longer exists.")

    if fresh_post.get("status") != "scheduled":
        raise ValueError("Post is no longer scheduled.")

    if fresh_post.get("approval_status") != "approved":
        raise ValueError("Post approval has been withdrawn.")

    if fresh_post.get("publishing_status") != "processing":
        raise ValueError("Post is not locked for publishing.")

    platform = re.sub(
        r"[^a-z]",
        "",
        str(fresh_post.get("platform", "")).lower()
    )

    if platform not in ("instagram", "facebook"):
        raise ValueError(
            f"Unsupported publishing platform: {platform}"
        )

    if not fresh_post.get("image_url"):
        raise ValueError("Post has no uploaded image.")

    if platform == "instagram":

        caption = extract_instagram_caption(
            fresh_post.get("content", "")
        )

        print("\n========== INSTAGRAM PUBLISHING ==========")

        print(f"Post ID: {fresh_post['id']}")
        print(f"Topic: {fresh_post.get('topic', 'Untitled')}")

        result = publish_image_post(
            fresh_post["image_url"],
            caption
        )

        if not isinstance(result, dict) or not result.get("id"):
            raise RuntimeError(
                f"Instagram did not return a media ID: {result}"
            )

        print("\nInstagram publication successful!")
        print(f"Media ID: {result['id']}")

        return {
            "platform": "instagram",
            "id": result["id"]
        }

    
    elif platform == "facebook":

        caption = extract_facebook_caption(
            fresh_post.get("content", "")
        )

        print("\n========== FACEBOOK PUBLISHING ==========")
        print(f"Post ID: {fresh_post['id']}")
        print(f"Topic: {fresh_post.get('topic', 'Untitled')}")

        result = publish_facebook_image(
            fresh_post["image_url"],
            caption
        )

        if not isinstance(result, dict) or not result.get("post_id"):
            raise RuntimeError(
                f"Facebook did not return a Page post ID: {result}"
            )

        print("\nFacebook publication successful!")
        print(f"Page Post ID: {result['post_id']}")

        return {
            "platform": "facebook",
            "id": result["post_id"],
            "photo_id": result.get("id")
        }



def check_scheduled_posts():

    if not publishing_lock.acquire(blocking=False):
        print(
            "\nAnother publishing operation is already running."
        )
        return

    try:

        posts = get_all_content()
        current_time = datetime.now()
        posts_found = 0

        for post in posts:

            if not is_ready(post, current_time):
                continue

            post["publishing_status"] = "processing"
            post["publishing_started_at"] = (
                datetime.now().isoformat()
            )

            save_all_content(posts)
            posts_found += 1

            try:

                result = publish_post(post)

                platform = result["platform"]
                publication_id = result["id"]

                post["publishing_status"] = "published"
                post["status"] = "published"

                if platform == "instagram":
                    post["instagram_media_id"] = publication_id

                elif platform == "facebook":
                    post["facebook_post_id"] = publication_id

                    if result.get("photo_id"):
                    	post["facebook_photo_id"] = result["photo_id"]

                post["published_platform"] = platform
                post["published_at"] = datetime.now().isoformat()

                post.pop("publishing_error", None)

                print(
                    f"\nPost {post['id']} successfully published "
                    f"to {platform.title()}."
                )

            except Exception as error:

                post["publishing_status"] = "failed"
                post["publishing_error"] = str(error)

                print("\nPUBLISHING FAILED")
                print(f"Reason: {error}")

            post["last_attempt_at"] = datetime.now().isoformat()

            save_all_content(posts)

        if posts_found == 0:

            print(
                "\nNo approved Facebook or Instagram posts "
                "are currently due."
            )

        else:

            print(f"\nProcessed {posts_found} post(s).")

    finally:

        publishing_lock.release()
