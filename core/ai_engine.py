
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()


class AIEngine:

    def __init__(self, provider="gemini"):
        self.provider = provider

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in .env")

        self.client = genai.Client(api_key=api_key)

    def generate(self, prompt):

        if self.provider != "gemini":
            raise ValueError("Unsupported AI provider")

        return self._generate_gemini(prompt)

    def _generate_gemini(self, prompt):

        try:
            print("Connecting to Gemini...")

            interaction = self.client.interactions.create(
                model="gemini-3.5-flash-lite",
                input=prompt,
                timeout=60
            )

            return interaction.output_text

        except Exception as error:
            raise RuntimeError(
                f"Gemini request failed: {error}"
            ) from error
