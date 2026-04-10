from dotenv import load_dotenv
import os

load_dotenv()

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
SUPPORT_CHAT_ID: int = int(os.getenv("SUPPORT_CHAT_ID", "0"))
SUPPORT_PHONE: str = os.getenv("SUPPORT_PHONE", "")
WEBAPP_URL: str = os.getenv("WEBAPP_URL", "http://localhost:5173")
# For Telegram Stars payments the provider token must be empty ("").
PAYMENTS_TOKEN: str = os.getenv("PAYMENTS_TOKEN", "")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is not set. Please check your .env file.")
