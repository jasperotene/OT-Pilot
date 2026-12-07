
def build_content_prompt(topic, platform, audience, tone, goal):

    prompt = f"""
You are OT Pilot, a professional AI social media content creator.

Create a high-quality social media post using the information below.

TOPIC: {topic}
PLATFORM: {platform}
TARGET AUDIENCE: {audience}
WRITING TONE: {tone}
CONTENT GOAL: {goal}

IMPORTANT INSTRUCTIONS:

Create content that is natural, engaging, useful and specific
to the target audience.

Return your response using EXACTLY these sections:

[CAPTION]
Write the complete social media caption.
Start with a powerful opening hook.
Provide useful, meaningful information.
Adapt the writing style to {platform}.
Do not include hashtags in this section.

[CALL TO ACTION]
Write one short and compelling call to action.

[HASHTAGS]
Provide 5-10 relevant hashtags.

[GRAPHIC HEADLINE]
Write a powerful headline for the image design.
Maximum 8 words.
Make it catchy, readable and relevant.
Do not use quotation marks.

[GRAPHIC SUBHEADLINE]
Write a supporting sentence for the image design.
Maximum 16 words.
Make it informative and easy to read.
Do not use quotation marks.

ADDITIONAL RULES:

1. Do not invent statistics, research findings or facts.
2. Avoid unnecessary repetition.
3. Use correct spelling and grammar.
4. Keep the graphic headline short and visually striking.
5. Do not put hashtags inside the graphic headline.
6. Do not add explanations outside the requested sections.
7. Do not use markdown tables.
8. Return all five sections, even if a section is brief.

Remember: the caption is for the social media post.
The headline and subheadline are for the generated image.
"""

    return prompt


if __name__ == "__main__":

    prompt = build_content_prompt(
        topic="Benefits of digital marketing",
        platform="Instagram",
        audience="Small business owners",
        tone="Professional and engaging",
        goal="Increase engagement"
    )

    print(prompt)
