import logging
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks

from app.core.config import settings
from app.core.security import get_api_key
from app.models.lead import (
    EnrichmentInput, EnrichmentOutput,
    ClassificationInput, ClassificationOutput,
    LeadCreate, LeadDB
)
from app.services.enrichment import enrich_lead_data
from app.services.classifier import classify_intent
from app.db import database as db

logger = logging.getLogger("app.api")
router = APIRouter()


@router.get("/health", status_code=status.HTTP_200_OK)
async def health_check():
    """
    Public health check endpoint.
    Verifies connection status of active database and services.
    """
    db_status = "connected"
    db_type = "MongoDB" if db.is_mongodb_active else "SQLite Fallback"
    
    if db.is_mongodb_active:
        try:
            if db.mongo_client:
                await db.mongo_client.admin.command('ping')
            else:
                db_status = "disconnected"
        except Exception:
            db_status = "error"
            
    return {
        "status": "healthy",
        "database": {
            "type": db_type,
            "status": db_status
        },
        "caching": {
            "provider": "Redis" if settings.USE_CELERY else "Memory (Disabled)"
        },
        "project": settings.PROJECT_NAME,
        "version": settings.VERSION
    }


@router.post(
    "/enrich", 
    response_model=EnrichmentOutput, 
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(get_api_key)]
)
async def enrich_lead(lead_input: EnrichmentInput):
    """
    Enriches basic lead profile data (Company, Email Domain, Name).
    Requires 'X-API-Key' authentication header.
    """
    try:
        enriched_data = enrich_lead_data(lead_input)
        return enriched_data
    except Exception as e:
        logger.error(f"Enrichment endpoint error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to enrich lead: {str(e)}"
        )


@router.post(
    "/classify", 
    response_model=ClassificationOutput, 
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(get_api_key)]
)
async def classify_lead_intent(class_input: ClassificationInput):
    """
    Classifies intent and parses confidence scores from lead message text using LLM / Local engine.
    Requires 'X-API-Key' authentication header.
    """
    try:
        result = await classify_intent(class_input.message)
        return result
    except Exception as e:
        logger.error(f"Intent classification endpoint error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to classify intent: {str(e)}"
        )


@router.post(
    "/leads", 
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(get_api_key)]
)
async def create_lead(lead: LeadCreate, background_tasks: BackgroundTasks):
    """
    Stores structured lead data inside the active DB.
    Launches asynchronous notifications using Celery workers (if enabled) or FastAPI BackgroundTasks.
    Requires 'X-API-Key' authentication header.
    """
    try:
        # Convert Pydantic to Dict
        lead_dict = lead.model_dump()
        
        # Save to database
        lead_id = await db.save_lead(lead_dict)
        lead_dict["_id"] = lead_id
        
        # Trigger background task asynchronously
        if settings.USE_CELERY:
            try:
                from app.tasks.worker import send_lead_notification_task
                # Dispatch async tasks using Celery
                send_lead_notification_task.delay(lead_dict)
                logger.info(f"Dispatched Celery notification task for lead {lead_id}")
            except Exception as celery_err:
                logger.warning(f"Failed to queue Celery task: {celery_err}. Falling back to inline BackgroundTasks.")
                background_tasks.add_task(inline_notification_sender, lead_dict)
        else:
            # Fallback to standard FastAPI BackgroundTasks (non-blocking)
            background_tasks.add_task(inline_notification_sender, lead_dict)
            logger.info(f"Dispatched FastAPI inline BackgroundTask for lead {lead_id}")

        return {
            "status": "success",
            "message": "Lead saved and background worker task initialized.",
            "lead_id": lead_id
        }
    except Exception as e:
        logger.error(f"Lead creation endpoint error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save lead: {str(e)}"
        )


@router.get(
    "/leads", 
    response_model=List[LeadDB], 
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(get_api_key)]
)
async def get_all_leads(limit: int = 100):
    """
    Retrieves all processed leads.
    Requires 'X-API-Key' authentication header.
    """
    try:
        leads = await db.get_leads(limit=limit)
        return leads
    except Exception as e:
        logger.error(f"Retrieving leads endpoint error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve leads: {str(e)}"
        )


def inline_notification_sender(lead_data: dict):
    """FastAPI BackgroundTask handler that mimics an async notification agent."""
    import time
    lead_id = lead_data.get("_id", "unknown")
    logger.info(f"[FastAPI BackgroundTask] Sending simulated Slack/Email notification for lead {lead_id}")
    # Simulates mailing api call latency
    time.sleep(1.0)
    logger.info(f"[FastAPI BackgroundTask] Notification successfully delivered for lead {lead_id}!")
