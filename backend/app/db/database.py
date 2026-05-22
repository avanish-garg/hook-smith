import os
import sqlite3
import logging
import asyncio
from datetime import datetime
from typing import List, Dict, Any, Optional
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import ServerSelectionTimeoutError
from app.core.config import settings

logger = logging.getLogger("app.db")
logging.basicConfig(level=logging.INFO)

# Global clients
mongo_client: Optional[AsyncIOMotorClient] = None
mongo_db = None
is_mongodb_active = False

# SQLite database path
sqlite_db_file = settings.SQLITE_DB_PATH


async def init_db() -> bool:
    """
    Initializes the database.
    Attempts to connect to MongoDB. If it fails or is disabled,
    it falls back to local SQLite database and ensures the table exists.
    Returns True if MongoDB is used, False if SQLite fallback is used.
    """
    global mongo_client, mongo_db, is_mongodb_active

    if settings.USE_MONGODB:
        try:
            logger.info(f"Connecting to MongoDB at: {settings.MONGODB_URI}")
            # Set short timeout (2.5s) to avoid blocking startup long if Mongo is down
            mongo_client = AsyncIOMotorClient(
                settings.MONGODB_URI, 
                serverSelectionTimeoutMS=2500
            )
            # Trigger a simple command to check if server is responsive
            await mongo_client.admin.command('ping')
            mongo_db = mongo_client[settings.MONGODB_DB_NAME]
            is_mongodb_active = True
            logger.info("Successfully connected to MongoDB!")
            return True
        except (ServerSelectionTimeoutError, Exception) as e:
            logger.warning(f"MongoDB connection failed: {e}. Falling back to SQLite.")
            is_mongodb_active = False
    else:
        logger.info("MongoDB is disabled in settings. Using SQLite database.")
        is_mongodb_active = False

    # Initialize SQLite table
    init_sqlite_db()
    return False


def init_sqlite_db():
    """Initializes local SQLite database and creates the leads table if not exists."""
    logger.info(f"Initializing SQLite database at: {sqlite_db_file}")
    conn = sqlite3.connect(sqlite_db_file)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            company TEXT NOT NULL,
            message TEXT,
            linkedin_url TEXT,
            company_size TEXT,
            industry TEXT,
            intent TEXT,
            confidence REAL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()
    logger.info("SQLite database initialized successfully.")


async def save_lead(lead_data: Dict[str, Any]) -> str:
    """
    Saves a lead to the active database (MongoDB or SQLite).
    Returns the string ID of the inserted lead.
    """
    # Sanitize and prepare data
    data = lead_data.copy()
    if "created_at" not in data:
        data["created_at"] = datetime.utcnow()

    if is_mongodb_active and mongo_db is not None:
        # Save to MongoDB
        result = await mongo_db.leads.insert_one(data)
        return str(result.inserted_id)
    else:
        # Save to SQLite
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _save_lead_sqlite, data)


def _save_lead_sqlite(data: Dict[str, Any]) -> str:
    """Synchronous helper run in executor to write to SQLite."""
    conn = sqlite3.connect(sqlite_db_file)
    cursor = conn.cursor()
    
    created_at_str = data["created_at"].isoformat() if isinstance(data["created_at"], datetime) else str(data["created_at"])
    
    cursor.execute("""
        INSERT INTO leads (name, email, company, message, linkedin_url, company_size, industry, intent, confidence, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data.get("name"),
        data.get("email"),
        data.get("company"),
        data.get("message"),
        data.get("linkedin_url"),
        data.get("company_size"),
        data.get("industry"),
        data.get("intent"),
        data.get("confidence"),
        created_at_str
    ))
    conn.commit()
    inserted_id = str(cursor.lastrowid)
    conn.close()
    return inserted_id


async def get_leads(limit: int = 100) -> List[Dict[str, Any]]:
    """Retrieves all leads from the active database."""
    if is_mongodb_active and mongo_db is not None:
        leads = []
        cursor = mongo_db.leads.find().sort("created_at", -1).limit(limit)
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            leads.append(doc)
        return leads
    else:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _get_leads_sqlite, limit)


def _get_leads_sqlite(limit: int) -> List[Dict[str, Any]]:
    """Synchronous helper run in executor to retrieve from SQLite."""
    conn = sqlite3.connect(sqlite_db_file)
    # Return rows as dictionaries
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM leads ORDER BY datetime(created_at) DESC LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    
    leads = []
    for row in rows:
        lead = dict(row)
        # map sqlite id to _id key to match MongoDB format
        lead["_id"] = str(lead["id"])
        leads.append(lead)
    return leads


async def close_db():
    """Closes connection pools."""
    global mongo_client
    if mongo_client:
        mongo_client.close()
        logger.info("MongoDB connection closed.")
