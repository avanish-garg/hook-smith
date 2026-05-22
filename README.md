# Adhya An AI-Powered Lead Automation System

A production-grade lead enrichment, classification, and orchestration pipeline designed for **Aviara Labs**. This project includes a FastAPI backend service and an n8n automation workflow that ingest webhooks, perform AI intent classification, auto-enrich business details, write results to a database, and trigger alerts.

---

## Project Structure

```
aviara-labs-assignment/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── router.py          # API endpoints (/enrich, /classify, /leads, /health)
│   │   ├── core/
│   │   │   ├── config.py          # Environment settings loader
│   │   │   └── security.py        # X-API-Key authentication header validation
│   │   ├── db/
│   │   │   └── database.py        # MongoDB client and SQLite fallback driver
│   │   ├── models/
│   │   │   └── lead.py            # Pydantic schemas and serialization models
│   │   ├── services/
│   │   │   ├── classifier.py      # LLM Gemini client & rules fallback engine
│   │   │   └── enrichment.py      # Lead enrichment heuristics engine
│   │   ├── tasks/
│   │   │   └── worker.py          # Celery worker & dead-letter queue (DLQ) logger
│   │   └── main.py                # FastAPI main app lifecycle
│   ├── Dockerfile
│   └── requirements.txt           # Python backend dependencies
├── docs/
│   └── SYSTEM_DESIGN.md           # System design & architecture document
├── workflow/
│   └── n8n_lead_workflow.json     # Importable n8n workflow schema
├── docker-compose.yml             # Orchestration compose file (FastAPI, Redis, Celery, Mongo, n8n)
├── test_pipeline.py               # E2E integration validation script
└── README.md                      # Setup & documentation guide
```

---

## Getting Started

You can run this project in two environments: **Docker Orchestration (Recommended)** or **Local Execution**.

### Environment Variables (.env)
Create a `.env` file inside the `backend/` folder (or set them directly in your environment). Reference `backend/.env.example` for details:

```env
# Mandatory API token for authentication between n8n and FastAPI
API_KEY="aviara_super_secret_api_key_123"

# Optional (Required for AI LLM Intent Classification)
# Get a free key from https://aistudio.google.com/
GEMINI_API_KEY="AIzaSy..."
```

---

### Option A: Docker Orchestration (Recommended)

Docker automatically boots all infrastructure components (FastAPI Web API, MongoDB, Redis, Celery background worker, and an n8n instance).

1. Clone or navigate to the directory:
   ```bash
   cd c:/Users/manis/OneDrive/Desktop/aviara-labs-assignment
   ```
2. Build and launch all containers:
   ```bash
   docker-compose up -d --build
   ```
3. **Verify running containers**:
   - **FastAPI Documentation**: Open [http://localhost:8000/docs](http://localhost:8000/docs)
   - **n8n Web UI**: Open [http://localhost:5678](http://localhost:5678)
   - **MongoDB Port**: `27017`
   - **Redis Port**: `6379`

---

### Option B: Local Execution (No Docker Required)

If running without Docker, the FastAPI application automatically detects MongoDB status and seamlessly falls back to a **local SQLite database** (`leads.db`), while Celery tasks gracefully fallback to FastAPI's inline `BackgroundTasks`.

1. Navigate to the project root:
   ```bash
   cd c:/Users/manis/OneDrive/Desktop/aviara-labs-assignment
   ```
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r backend/requirements.txt
   ```
4. Copy env file and launch FastAPI:
   ```bash
   cd backend
   copy .env.example .env
   # Set your GEMINI_API_KEY inside the .env file!
   python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
5. Run the integration test suite to verify endpoints:
   ```bash
   # In another terminal window:
   cd c:/Users/manis/OneDrive/Desktop/aviara-labs-assignment
   .venv\Scripts\python test_pipeline.py
   ```

---

## n8n Workflow Integration

To set up the n8n automation pipeline:

1. Launch n8n (via [http://localhost:5678](http://localhost:5678) if using Docker, or use your existing cloud/desktop instance).
2. Create a new workflow.
3. Click the menu icon (top-right) and select **Import from File**. Select the [n8n_lead_workflow.json](file:///c:/Users/manis/OneDrive/Desktop/aviara-labs-assignment/workflow/n8n_lead_workflow.json) file.
4. **Configure Credentials**:
   - In n8n, under **Credentials**, add a new **Header Auth** credential.
   - **Name**: `FastAPI Key Authentication`
   - **Header Name**: `X-API-Key`
   - **Header Value**: `aviara_super_secret_api_key_123` (or whatever `API_KEY` is configured in your backend `.env`).
5. **Start Webhook**: Click **Listen for Test Event** on the webhook trigger node, and send a sample payload to the webhook URL.

---

## API Endpoint Documentation

All backend endpoints require the `X-API-Key` header for authentication (except `/health`).

### 1. Health Status
- **Endpoint**: `GET /api/v1/health`
- **Response**:
  ```json
  {
    "status": "healthy",
    "database": {
      "type": "MongoDB",
      "status": "connected"
    },
    "caching": {
      "provider": "Redis"
    },
    "project": "Lead Automation System",
    "version": "1.0.0"
  }
  ```

### 2. Lead Enrichment
- **Endpoint**: `POST /api/v1/enrich`
- **Payload**:
  ```json
  {
    "name": "Alice Smith",
    "email": "alice@stripe.com",
    "company": "Stripe"
  }
  ```
- **Response**:
  ```json
  {
    "linkedin_url": "https://linkedin.com/company/stripe",
    "company_size": "1000-5000",
    "industry": "Financial Services"
  }
  ```

### 3. AI Intent Classification
- **Endpoint**: `POST /api/v1/classify`
- **Payload**:
  ```json
  {
    "message": "We would love to collaborate on a reseller partnership with your dev shop."
  }
  ```
- **Response**:
  ```json
  {
    "intent": "partnership",
    "confidence": 0.95
  }
  ```

### 4. Create and Save Lead
- **Endpoint**: `POST /api/v1/leads`
- **Payload**: Combines enriched details & classified outputs:
  ```json
  {
    "name": "Alice Smith",
    "email": "alice@stripe.com",
    "company": "Stripe",
    "message": "Interested in sales automation",
    "linkedin_url": "https://linkedin.com/company/stripe",
    "company_size": "1000-5000",
    "industry": "Financial Services",
    "intent": "sales_enquiry",
    "confidence": 0.95
  }
  ```
- **Response**:
  ```json
  {
    "status": "success",
    "message": "Lead saved and background worker task initialized.",
    "lead_id": "6a10c956e5ef68d5e7499c7c"
  }
  ```

### 5. Fetch Leads
- **Endpoint**: `GET /api/v1/leads`
- **Response**: List of saved lead objects.

---

## System Design and Reliability Highlights

For a deep dive into our design choices, please read [docs/SYSTEM_DESIGN.md](file:///c:/Users/manis/OneDrive/Desktop/aviara-labs-assignment/docs/SYSTEM_DESIGN.md).

- **High-Throughput Ingestion**: FastAPI handles asynchronous requests while CPU-heavy classification/enrichment logic is offloaded or ran non-blocking.
- **Failover Database**: Seamless connection switches to local SQLite keep the system online if MongoDB goes down.
- **Fault-Tolerant Workers**: Celery retries failing notification requests 3 times with exponential backoff before sending them to a local JSON Dead-Letter Queue (DLQ) file.
- **LLM Rate-Limiting Fallback**: The classifier automatically downgrades to rules-based keyword scanning if the Gemini API key hits a rate limit (HTTP 429) or is invalid.
