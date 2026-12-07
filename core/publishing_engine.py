
import re
import threading
from datetime import datetime

from core.content_manager import get_all_content, save_all_content
from core.instagram_client import publish_image_post


BLOCKED_STATES = {
    "processing",
    "published",
    "simulated",
    "failed"
}
def is_ready(post, current_time):

    # Only scheduled posts can be published.
    if post.get("status") != "scheduled":
        return False

    # Approval is mandatory.
    if post.get("approval_status") != "approved":
        return False

    # Prevent duplicate or invalid publishing attempts.
    if post.get("publishing_status") in BLOCKED_STATES:
        return False

    # A scheduled date must exist.
    scheduled_at = post.get("scheduled_at")

    if not scheduled_at:
        return False

    try:
        scheduled_time = datetime.fromisoformat(scheduled_at)

    except (ValueError, TypeError):
        return False

    # Only publish when the scheduled time has arrived.
    return scheduled_time <= current_time
# Prevent simultaneous publishing attempts in this process.
publishing_lock = threading.Lock()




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
        text = "\n".join(sections.get(section, [])).strip()

        if text:
            text = re.sub(r"(?m)^\s*[-*_]{3,}\s*$", "", text)
            text = text.strip()

            text = text.replace("**", "").replace("__", "")
            text = text.replace("*", "")

            caption_parts.append(text)

    final_caption = "\n\n".join(caption_parts).strip()

    if not final_caption:
        raise ValueError("No recognizable Instagram caption found.")

    forbidden_labels = [
        "[CALL TO ACTION]",
        "[GRAPHIC HEADLINE]",
        "[GRAPHIC SUBHEADLINE]"
    ]

    if any(label.lower() in final_caption.lower()
           for label in forbidden_labels):
        raise ValueError("Production labels detected in caption.")

    return final_caption

def publish_post(post):

    # Fetch the latest saved version before publishing.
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

    if re.sub(r"[^a-z]", "", str(fresh_post.get("platform", "")).lower()) != "instagram":
        raise ValueError("Only Instagram publishing is connected.")

    if not fresh_post.get("image_url"):
        raise ValueError("Post has no uploaded image.")

    caption = extract_instagram_caption(
        fresh_post.get("content", "")
    )

    print("\n========== INSTAGRAM PUBLISHING ==========")
    print(f"Post ID: {fresh_post['id']}")
    print(f"Topic: {fresh_post.get('topic', 'Untitled')}")
    print("\nSending clean caption and image to Instagram...")
    print("\n========== CAPTION BEING SENT ==========")
    print(repr(caption))
    print("========================================")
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
    print("=" * 40)

    return result


def check_scheduled_posts():

    if not publishing_lock.acquire(blocking=False):
        print("\nAnother publishing operation is already running.")
        return

    try:

        posts = get_all_content()
        current_time = datetime.now()
        posts_found = 0

        for post in posts:

            if not is_ready(post, current_time):
                continue

            post["publishing_status"] = "processing"
            post["publishing_started_at"] = datetime.now().isoformat()

            save_all_content(posts)
            posts_found += 1

            try:

                result = publish_post(post)

                post["publishing_status"] = "published"
                post["status"] = "published"
                post["instagram_media_id"] = result["id"]
                post["published_at"] = datetime.now().isoformat()

                print(f"\nPost {post['id']} marked as published.")

            except Exception as error:

                post["publishing_status"] = "failed"
                post["publishing_error"] = str(error)

                print("\nPUBLISHING FAILED")
                print(f"Reason: {error}")

            post["last_attempt_at"] = datetime.now().isoformat()
            save_all_content(posts)

        if posts_found == 0:
            print("\nNo approved Instagram posts are currently due.")

        else:
            print(f"\nProcessed {posts_found} post(s).")

    finally:
        publishing_lock.release()
