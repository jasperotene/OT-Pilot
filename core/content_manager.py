
import os
import json
from datetime import datetime


# ==========================================
# FILE STORAGE
# ==========================================

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
DATA_FILE = os.path.join(DATA_DIR, "content_library.json")

VALID_STATUSES = ["draft", "approved", "scheduled", "published"]


def get_all_content():

    os.makedirs(DATA_DIR, exist_ok=True)

    if not os.path.exists(DATA_FILE):
        return []

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            posts = json.load(file)

        if isinstance(posts, list):
            return posts

        raise ValueError("Content library must contain a list.")

    except json.JSONDecodeError as error:
        raise ValueError(f"Content library JSON is damaged: {error}")


def save_all_content(posts):

    os.makedirs(DATA_DIR, exist_ok=True)

    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(posts, file, indent=4, ensure_ascii=False)


# ==========================================
# SAVE NEW CONTENT
# ==========================================

def save_content(topic, platform, content):

    posts = get_all_content()

    existing_ids = []

    for post in posts:
        try:
            existing_ids.append(int(post.get("id", 0)))
        except (ValueError, TypeError):
            continue

    new_id = max(existing_ids, default=0) + 1

    new_post = {
        "id": new_id,
        "topic": topic,
        "platform": platform,
        "content": content,
        "created_at": datetime.now().isoformat(),
        "status": "draft",
        "approval_status": "pending"
    }

    posts.append(new_post)
    save_all_content(posts)

    return new_post


# ==========================================
# VIEW ALL CONTENT
# ==========================================

def view_content():

    posts = get_all_content()

    print("\n========== CONTENT LIBRARY ==========")

    if not posts:
        print("\nNo saved content yet.")
        return

    for post in posts:

        print("\n----------------------------------------")
        print(f"Post ID: {post.get('id')}")
        print(f"Topic: {post.get('topic')}")
        print(f"Platform: {post.get('platform')}")
        print(f"Status: {post.get('status')}")
        print(f"Approval: {post.get('approval_status')}")
        print(f"Created: {post.get('created_at')}")

        if post.get("scheduled_at"):
            print(f"Scheduled for: {post.get('scheduled_at')}")

        if post.get("image_url"):
            print(f"Image URL: {post.get('image_url')}")

        print("\nFULL CONTENT:")
        print(post.get("content", ""))

    print("\n=====================================")


# ==========================================
# VIEW ONE POST
# ==========================================

def view_single_post():

    posts = get_all_content()

    if not posts:
        print("\nNo saved posts available.")
        return

    post_id = input("\nEnter Post ID: ").strip()

    post = next(
        (p for p in posts if str(p.get("id")) == post_id),
        None
    )

    if not post:
        print("\nPost not found.")
        return

    print("\n========== POST DETAILS ==========")
    print(f"ID: {post.get('id')}")
    print(f"Topic: {post.get('topic')}")
    print(f"Platform: {post.get('platform')}")
    print(f"Status: {post.get('status')}")
    print(f"Approval: {post.get('approval_status')}")
    print(f"Created: {post.get('created_at')}")
    print(f"Scheduled: {post.get('scheduled_at', 'Not scheduled')}")

    print("\nCONTENT:")
    print(post.get("content", ""))

    print("\nIMAGE:")
    print(post.get("image_url", "No uploaded image"))

    print("==================================")


# ==========================================
# REVIEW CONTENT FOR APPROVAL
# ==========================================

def review_post():

    posts = get_all_content()

    if not posts:
        print("\nNo posts available.")
        return

    pending_posts = [
        post for post in posts
        if post.get("approval_status", "pending") != "approved"
        and post.get("status") != "published"
    ]

    if not pending_posts:
        print("\nNo posts are waiting for review.")
        return

    print("\n========== POSTS AWAITING REVIEW ==========")

    for post in pending_posts:
        print(
            f"ID: {post.get('id')} | "
            f"Topic: {post.get('topic')} | "
            f"Approval: {post.get('approval_status', 'pending')}"
        )

    post_id = input("\nEnter Post ID to review: ").strip()

    post = next(
        (p for p in posts if str(p.get("id")) == post_id),
        None
    )

    if not post:
        print("\nPost not found.")
        return

    if post.get("status") == "published":
        print("\nThis post has already been published.")
        return

    print("\n========== CONTENT REVIEW ==========")
    print(f"Post ID: {post.get('id')}")
    print(f"Topic: {post.get('topic')}")
    print(f"Platform: {post.get('platform')}")
    print(f"Status: {post.get('status')}")
    print(f"Approval: {post.get('approval_status')}")

    print("\nFULL CAPTION:")
    print(post.get("content", ""))

    print("\nIMAGE:")
    image_url = post.get("image_url")

    if image_url:
        print(image_url)
    else:
        print("No image attached.")

    print("\nReview the caption and open the image URL if available.")

    print("\n1. Approve post")
    print("2. Reject post")
    print("3. Leave pending")

    choice = input("Select an option: ").strip()

    if choice == "1":

        post["approval_status"] = "approved"
        post["approved_at"] = datetime.now().isoformat()

        if post.get("status") not in ("scheduled", "published"):
            post["status"] = "approved"

        post.pop("rejection_reason", None)

        save_all_content(posts)

        print("\nPost approved successfully.")
        print("It is now eligible for scheduling.")

    elif choice == "2":

        reason = input("Reason for rejection (optional): ").strip()

        post["approval_status"] = "rejected"
        post["status"] = "draft"
        post["rejection_reason"] = reason

        save_all_content(posts)

        print("\nPost rejected and returned to drafts.")

    elif choice == "3":

        print("\nPost left pending. No changes made.")

    else:
        print("\nInvalid choice. No changes made.")


# ==========================================
# EDIT POST
# ==========================================

def edit_post():

    posts = get_all_content()

    if not posts:
        print("\nNo posts available to edit.")
        return

    post_id = input("\nEnter Post ID to edit: ").strip()

    post = next(
        (p for p in posts if str(p.get("id")) == post_id),
        None
    )

    if not post:
        print("\nPost not found.")
        return

    if post.get("status") == "published":
        print("\nPublished posts cannot be edited here.")
        return

    print("\nCurrent topic:", post.get("topic"))
    new_topic = input("New topic (Enter to keep current): ").strip()

    print("\nCurrent platform:", post.get("platform"))
    new_platform = input("New platform (Enter to keep current): ").strip()

    print("\nCurrent content:")
    print(post.get("content", ""))

    new_content = input(
        "\nEnter new content (Enter to keep current): "
    ).strip()

    if new_topic:
        post["topic"] = new_topic

    if new_platform:
        post["platform"] = new_platform

    if new_content:
        post["content"] = new_content

    post["updated_at"] = datetime.now().isoformat()
    post["approval_status"] = "pending"

    post.pop("approved_at", None)
    post.pop("rejection_reason", None)

    if post.get("status") == "approved":
        post["status"] = "draft"

    save_all_content(posts)

    print("\nPost updated successfully.")
    print("Approval has been reset to pending.")


# ==========================================
# DELETE POST
# ==========================================

def delete_post():

    posts = get_all_content()

    if not posts:
        print("\nNo posts available.")
        return

    post_id = input("\nEnter Post ID to delete: ").strip()

    post = next(
        (p for p in posts if str(p.get("id")) == post_id),
        None
    )

    if not post:
        print("\nPost not found.")
        return

    confirmation = input(
        f"Delete post {post_id}? (yes/no): "
    ).strip().lower()

    if confirmation not in ["yes", "y"]:
        print("\nDeletion cancelled.")
        return

    posts.remove(post)
    save_all_content(posts)

    print("\nPost deleted successfully.")


# ==========================================
# CHANGE POST STATUS
# ==========================================

def change_post_status():

    posts = get_all_content()

    if not posts:
        print("\nNo posts available.")
        return

    post_id = input("\nEnter Post ID: ").strip()

    post = next(
        (p for p in posts if str(p.get("id")) == post_id),
        None
    )

    if not post:
        print("\nPost not found.")
        return

    if post.get("status") == "published":
        print("\nPublished posts cannot have their status changed here.")
        return

    print("\nChoose status:")
    print("1. Draft")
    print("2. Approved")

    choice = input("Select option: ").strip()

    if choice == "1":

        post["status"] = "draft"
        post["approval_status"] = "pending"
        post.pop("approved_at", None)

    elif choice == "2":

        post["status"] = "approved"
        post["approval_status"] = "approved"
        post["approved_at"] = datetime.now().isoformat()

    else:
        print("\nInvalid choice.")
        return

    save_all_content(posts)

    print("\nPost status updated successfully.")


# ==========================================
# SCHEDULE POST
# ==========================================

def schedule_post():

    posts = get_all_content()

    if not posts:
        print("\nNo posts available.")
        return

    post_id = input("\nEnter Post ID to schedule: ").strip()

    post = next(
        (p for p in posts if str(p.get("id")) == post_id),
        None
    )

    if not post:
        print("\nPost not found.")
        return

    if post.get("status") == "published":
        print("\nThis post has already been published.")
        return

    print("\nEnter the scheduled date and time.")
    print("Format: YYYY-MM-DD HH:MM")
    print("Example: 2026-12-10 14:30")

    scheduled_input = input("Scheduled date/time: ").strip()

    try:
        scheduled_time = datetime.strptime(
            scheduled_input,
            "%Y-%m-%d %H:%M"
        )

    except ValueError:
        print("\nInvalid date format.")
        return

    if scheduled_time <= datetime.now():
        print("\nPlease enter a future date and time.")
        return

    post["scheduled_at"] = scheduled_time.isoformat()
    post["status"] = "scheduled"

    save_all_content(posts)

    print("\nPost scheduled successfully.")

    if post.get("approval_status") != "approved":
        print("This post still needs approval before publishing.")


# ==========================================
# VIEW SCHEDULED POSTS
# ==========================================

def view_scheduled_posts():

    posts = get_all_content()

    scheduled_posts = [
        post for post in posts
        if post.get("status") == "scheduled"
    ]

    print("\n========== SCHEDULED POSTS ==========")

    if not scheduled_posts:
        print("\nNo scheduled posts.")
        return

    for post in scheduled_posts:

        print("\n----------------------------------------")
        print(f"Post ID: {post.get('id')}")
        print(f"Topic: {post.get('topic')}")
        print(f"Platform: {post.get('platform')}")
        print(f"Scheduled for: {post.get('scheduled_at')}")
        print(f"Approval: {post.get('approval_status')}")

    print("\n=====================================")
