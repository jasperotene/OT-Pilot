
import re

from core.ai_engine import AIEngine
from core.content_manager import get_all_content


def build_strategy_prompt(platform, audience, existing_topics, count=5):

    topics = "\n".join(
        f"- {topic}" for topic in existing_topics
    ) or "No previous topics available."

    return f"""
You are the AI Content Strategist for OT Pilot.

Your job is to develop fresh, engaging social media content ideas.

PLATFORM: {platform}
TARGET AUDIENCE: {audience}

EXISTING CONTENT TOPICS:
{topics}

Generate exactly {count} NEW content ideas.

IMPORTANT:
1. Avoid repeating existing topics.
2. Avoid ideas that are merely slight variations of existing topics.
3. Focus on topics relevant to the target audience.
4. Prefer practical, interesting and valuable ideas.
5. Consider engagement, audience growth and business value.
6. Make each idea distinct.

For each idea, use this exact format:

IDEA 1
TOPIC: [Clear topic title]
ANGLE: [How the topic should be approached]
WHY: [Why this idea is worth creating]

Continue numbering all ideas.

At the end, include:

BEST RECOMMENDATION: [Idea number]
REASON: [Why this is the strongest idea]

Do not generate the actual social media post.
Only generate the strategy and ideas.
"""


def generate_content_ideas(platform="Instagram",
                           audience="Small business owners",
                           count=5):

    print("\nOT PILOT CONTENT STRATEGIST")
    print("=" * 40)
    print("Reviewing your existing content...")

    posts = get_all_content()

    existing_topics = []

    for post in posts:
        topic = post.get("topic", "").strip()

        if topic and topic.lower() not in [
            item.lower() for item in existing_topics
        ]:
            existing_topics.append(topic)

    print(f"Existing topics found: {len(existing_topics)}")
    print("Developing fresh content ideas with Gemini...\n")

    prompt = build_strategy_prompt(
        platform,
        audience,
        existing_topics,
        count
    )

    ai = AIEngine()
    result = ai.generate(prompt)

    if not result:
        raise RuntimeError("Gemini returned an empty response.")

    print("\n========== CONTENT STRATEGY ==========\n")
    print(result)
    print("\n======================================")

    topic_lines = re.findall(
        r"(?im)^TOPIC:\s*(.+)$",
        result
    )

    if not topic_lines:
        print("\nCould not automatically identify the topic titles.")
        return None

    choice = input(
        "\nEnter the number of the idea you want to develop (0 to cancel): "
    ).strip()

    if choice == "0":
        print("\nIdea selection cancelled.")
        return None

    try:
        index = int(choice) - 1

        if index < 0 or index >= len(topic_lines):
            print("\nInvalid selection.")
            return None

    except ValueError:
        print("\nPlease enter a valid number.")
        return None

    selected_topic = topic_lines[index].strip()

    print("\nSelected topic:", selected_topic)

    return selected_topic


if __name__ == "__main__":

    generate_content_ideas()
