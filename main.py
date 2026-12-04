import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Application settings
APP_NAME = os.getenv("APP_NAME", "OT_Pilot")
DEBUG = os.getenv("DEBUG", "False").lower() == "true"
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")


def main():
    print("=" * 40)
    print(f"Welcome to {APP_NAME}")
    print("=" * 40)

    print(f"Environment: {ENVIRONMENT}")
    print(f"Debug mode: {DEBUG}")

    print("\nOT Pilot is running successfully!")


if __name__ == "__main__":
    main()