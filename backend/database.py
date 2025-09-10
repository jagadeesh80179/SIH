import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DATABASE_NAME", "chat_db")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "queries")

client = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]
queries_col = db[COLLECTION_NAME]

# new quiz collection
quizzes_col = db[os.getenv("QUIZ_COLLECTION", "quizzes")]

