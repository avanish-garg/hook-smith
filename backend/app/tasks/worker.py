import logging
import time
from celery import Celery
from app.core.config import settings

logger = logging.getLogger("app.tasks")

# Initialize Celery app
celery_app = Celery(
    "lead_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND
)

# Celery Configurations
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    # Set task retry defaults
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=5)
def send_lead_notification_task(self, lead_data: dict):
    """
    Asynchronous Celery task to send Slack/Email notifications.
    Features automated retry and fallback to Dead-Letter Queue (DLQ) logs on final failure.
    """
    lead_id = lead_data.get("_id", "unknown")
    email = lead_data.get("email", "")
    intent = lead_data.get("intent", "other")
    
    logger.info(f"Starting Celery async notification task for lead {lead_id} ({email})")
    
    try:
        # Simulate notification processing (network latency)
        time.sleep(1.0)
        
        # Simulate potential network error to test retries
        if "@error" in email:
            logger.warning(f"Simulating temporary connection failure for lead {lead_id}")
            raise ConnectionError("Mail delivery service is currently unreachable.")
            
        logger.info(f"Successfully sent async notification via Celery for lead {lead_id}!")
        return {"status": "success", "lead_id": lead_id, "channel": "email"}
        
    except Exception as exc:
        logger.error(f"Error sending notification for lead {lead_id}: {exc}")
        if self.request.retries >= self.max_retries:
            logger.error(f"MAX RETRIES REACHED. Moving lead {lead_id} to Dead-Letter Queue (DLQ).")
            # Write to simulated Dead Letter Log file
            _write_to_dlq(lead_data, str(exc))
            return {"status": "failed", "error": "DLQ", "lead_id": lead_id}
        
        # Retry the task
        logger.info(f"Retrying lead notification in 5 seconds...")
        raise self.retry(exc=exc)


def _write_to_dlq(lead_data: dict, error_message: str):
    """Writes failed messages to a dead letter queue file log."""
    import os
    import json
    from datetime import datetime
    
    dlq_dir = "logs"
    os.makedirs(dlq_dir, exist_ok=True)
    dlq_path = os.path.join(dlq_dir, "dlq_failed_notifications.jsonl")
    
    entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "error": error_message,
        "payload": lead_data
    }
    
    try:
        with open(dlq_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        logger.info(f"Successfully recorded failed lead to DLQ: {dlq_path}")
    except Exception as e:
        logger.critical(f"FATAL: Failed to write to Dead-Letter Queue log: {e}")
