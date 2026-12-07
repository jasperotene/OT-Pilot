
import re
from apscheduler.schedulers.background import BackgroundScheduler

from core.ai_engine import AIEngine
from core.content_generator import build_content_prompt
from core.image_generator import generate_image
from core.cloudinary_uploader import upload_image
from core.content_strategist import generate_content_ideas

from core.content_manager import (
    save_content,
    view_content,
    view_single_post,
    edit_post,
    delete_post,
    change_post_status,
    schedule_post,
    view_scheduled_posts,
    get_all_content,
    save_all_content,
    review_post
)

from core.publishing_engine import check_scheduled_posts



def extract_image_text(content, topic, audience):

    headline = topic.strip().title()
    subheadline = f"Practical insights for {audience}"

    headline_match = re.search(
        r"(?ims)^\[GRAPHIC HEADLINE\]\s*(.*?)(?=^\[|\Z)",
        content
    )

    subheadline_match = re.search(
        r"(?ims)^\[GRAPHIC SUBHEADLINE\]\s*(.*?)(?=^\[|\Z)",
        content
    )

    # Backward compatibility with older response formats
    if not headline_match:
        headline_match = re.search(
            r"(?im)^(?:main\s+)?headline\s*[:\-]\s*(.+)$",
            content
        )

    if not subheadline_match:
        subheadline_match = re.search(
            r"(?im)^subheadline\s*[:\-]\s*(.+)$",
            content
        )

    if headline_match:
        headline = headline_match.group(1).strip()

    if subheadline_match:
        subheadline = subheadline_match.group(1).strip()

    # Remove unwanted markdown formatting
    headline = headline.strip().strip('"*#')
    subheadline = subheadline.strip().strip('"*#')

    return headline, subheadline

# ==========================================
# GENERATE CONTENT
# ==========================================

def generate_content(topic=None, platform_default=None, audience_default=None):

    print("\n--- NEW CONTENT ---")

    if topic is None:
        topic = input("Topic: ").strip()
    else:
        print(f"Selected topic: {topic}")

    platform = input(
        f"Platform [{platform_default or 'Instagram'}]: "
    ).strip() or platform_default or "Instagram"

    audience = input(
        f"Target audience [{audience_default or 'Small business owners'}]: "
    ).strip() or audience_default or "Small business owners"

    tone = input("Tone: ").strip()
    goal = input("Goal: ").strip()

    print("\nChoose image style:")
    print("1. Photographic")
    print("2. Graphic design")
    print("3. Illustration")
    print("4. Infographic")

    styles = {
        "1": "photographic",
        "2": "graphic",
        "3": "illustration",
        "4": "infographic"
    }

    style_choice = input("Select image style (1-4): ").strip()
    style = styles.get(style_choice, "graphic")

    prompt = build_content_prompt(
        topic, platform, audience, tone, goal
    )

    print("\nOT Pilot is generating your content...\n")

    try:
        ai = AIEngine()
        result = ai.generate(prompt)

        print("\n========== GENERATED CONTENT ==========\n")
        print(result)

        image_path = None
        image_url = None

        try:
            headline, subheadline = extract_image_text(
                result, topic, audience
            )

            print("\nOT Pilot is creating the matching image...")

            image_path = generate_image(
                topic=topic,
                audience=audience,
                platform=platform,
                style=style,
                brand_colors=[
                    "dark charcoal",
                    "neon green",
                    "white"
                ],
                headline=headline,
                subheadline=subheadline,
                extra_instructions=(
                    "Premium modern SaaS editorial design. "
                    "Create a visually striking composition "
                    "that communicates the topic immediately. "
                    "No text, letters, numbers or logos in the artwork."
                )
            )

            image_url = upload_image(image_path)

        except Exception as image_error:
            print("\nImage generation or upload failed.")
            print(f"Reason: {image_error}")
            print("The written post will still be saved.")

        saved_post = save_content(topic, platform, result)

        if image_url:
            posts = get_all_content()

            for post in posts:
                if str(post.get("id")) == str(saved_post["id"]):
                    post["image_path"] = image_path
                    post["image_url"] = image_url
                    post["image_style"] = style
                    break

            save_all_content(posts)

        print("\n========== CONTENT SAVED ==========")
        print(f"Post ID: {saved_post['id']}")

        if image_url:
            print("Image attached successfully!")
            print(f"Image URL: {image_url}")
        else:
            print("Post saved without an image.")

        print("Review the post before approving or publishing.")

    except Exception as error:
        print(f"\nAn error occurred: {error}")


# ==========================================
# AI CONTENT STRATEGIST
# ==========================================

def run_content_strategist():

    print("\n========== AI CONTENT STRATEGIST ==========")

    platform = input("Platform [Instagram]: ").strip() or "Instagram"

    audience = input(
        "Target audience [Small business owners]: "
    ).strip() or "Small business owners"

    try:
        selected_topic = generate_content_ideas(
            platform=platform,
            audience=audience,
            count=5
        )

        if not selected_topic:
            print("\nContent strategy cancelled.")
            return

        print("\nOT Pilot will now develop your selected idea.")

        generate_content(
            topic=selected_topic,
            platform_default=platform,
            audience_default=audience
        )

    except Exception as error:
        print(f"\nContent strategist error: {error}")


# ==========================================
# CONTENT MANAGEMENT DASHBOARD
# ==========================================

def get_post_category(post):

    status = post.get("status")
    publishing = post.get("publishing_status")

    if status == "published" or publishing == "published":
        return "published"

    if publishing in ("failed", "simulated"):
        return "failed"

    if status == "scheduled":
        return "scheduled"

    return "draft"


def view_posts_by_category(category):

    posts = get_all_content()

    filtered_posts = [
        post for post in posts
        if get_post_category(post) == category
    ]

    titles = {
        "draft": "DRAFTS",
        "scheduled": "SCHEDULED POSTS",
        "published": "PUBLISHED POSTS",
        "failed": "FAILED / TEST POSTS"
    }

    print(f"\n========== {titles[category]} ==========")

    if not filtered_posts:
        print("\nNo posts in this section.")
        return

    for post in filtered_posts:

        print("\n----------------------------------------")
        print(f"Post ID: {post.get('id')}")
        print(f"Topic: {post.get('topic')}")
        print(f"Platform: {post.get('platform')}")
        print(f"Status: {post.get('status')}")
        print(f"Approval: {post.get('approval_status')}")
        print(f"Publishing: {post.get('publishing_status', 'Not attempted')}")

        if post.get("scheduled_at"):
            print(f"Scheduled: {post.get('scheduled_at')}")

        if post.get("published_at"):
            print(f"Published: {post.get('published_at')}")

        if post.get("publishing_error"):
            print(f"Error: {post.get('publishing_error')}")

    print("\n========================================")


def show_content_dashboard():

    categories = ["draft", "scheduled", "published", "failed"]

    posts = get_all_content()

    counts = {
        category: sum(
            1 for post in posts
            if get_post_category(post) == category
        )
        for category in categories
    }

    print("\n========== OT PILOT CONTENT DASHBOARD ==========")
    print(f"Drafts:       {counts['draft']}")
    print(f"Scheduled:    {counts['scheduled']}")
    print(f"Published:    {counts['published']}")
    print(f"Failed:       {counts['failed']}")
    print("================================================")


# ==========================================
# BACKGROUND SCHEDULER
# ==========================================

def start_background_scheduler():

    scheduler = BackgroundScheduler()

    scheduler.add_job(
        check_scheduled_posts,
        trigger="interval",
        minutes=1,
        id="scheduled_post_checker",
        replace_existing=True,
        max_instances=1,
        coalesce=True
    )

    scheduler.start()

    print("\nOT Pilot background scheduler started.")
    print("Checking for scheduled posts every 1 minute.")

    return scheduler


# ==========================================
# MAIN MENU
# ==========================================

def main():

    scheduler = start_background_scheduler()

    try:
        while True:

            print("\n========== OT PILOT ==========")
            print("1. Generate new content")
            print("2. View all saved content")
            print("3. View a single post by ID")
            print("4. Edit a saved post")
            print("5. Delete a saved post")
            print("6. Change post status")
            print("7. Schedule a post")
            print("8. Content dashboard")
            print("9. View drafts")
            print("10. View scheduled posts")
            print("11. View published posts")
            print("12. View failed posts")
            print("13. Check posts ready for publishing")
            print("14. Exit")
            print("15. AI Content Strategist")
            print("16. Review content for approval")
            print("==============================")

            choice = input("Select an option: ").strip()

            if choice == "1":
                generate_content()

            elif choice == "2":
                view_content()

            elif choice == "3":
                view_single_post()

            elif choice == "4":
                edit_post()

            elif choice == "5":
                delete_post()

            elif choice == "6":
                change_post_status()

            elif choice == "7":
                schedule_post()

            elif choice == "8":
                show_content_dashboard()

            elif choice == "9":
                view_posts_by_category("draft")

            elif choice == "10":
                view_posts_by_category("scheduled")

            elif choice == "11":
                view_posts_by_category("published")

            elif choice == "12":
                view_posts_by_category("failed")

            elif choice == "13":
                check_scheduled_posts()

            elif choice == "14":
                print("\nThank you for using OT Pilot!")
                break

            elif choice == "15":
                run_content_strategist()

            elif choice == "16":
                review_post()

            else:
                print("\nInvalid choice. Enter a number from 1 to 16.")

    except KeyboardInterrupt:
        print("\nOT Pilot interrupted.")

    finally:
        scheduler.shutdown(wait=False)
        print("\nBackground scheduler stopped.")


if __name__ == "__main__":
    main()
