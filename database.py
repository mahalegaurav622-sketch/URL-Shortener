
from pymongo import MongoClient, ASCENDING, DESCENDING
import os
from pymongo.errors import PyMongoError

MONGO_URI = os.environ.get(
    "MONGO_URI",
    "mongodb://localhost:27017"
)

client = MongoClient(
    MONGO_URI,
    serverSelectionTimeoutMS=5000
)

db = client["url_shortener"]

# Collections
urls_collection = db["urls"]
click_history_collection = db["click_history"]


def create_table():
    try:
        client.admin.command("ping")

        # Unique short code index
        urls_collection.create_index(
            [("short_code", ASCENDING)],
            unique=True
        )

        # URL indexes
        urls_collection.create_index(
            [("id", DESCENDING)]
        )

        urls_collection.create_index(
            [("expiry_date", ASCENDING)]
        )

        # Click history indexes
        click_history_collection.create_index(
            [("short_code", ASCENDING)]
        )

        click_history_collection.create_index(
            [("id", DESCENDING)]
        )

        print("MongoDB Connected Successfully!")
        print("MongoDB Indexes Created Successfully!")

    except PyMongoError as e:
        print("MongoDB Connection Error:", e)
        raise


def get_db_connection():
    return urls_collection
