# System Design Document: AI-Powered Lead Automation System

This document outlines the architecture, scalability patterns, and reliability strategies for the AI-Powered Lead Automation System.

---

## 1. High-Level Architecture Diagram

The system coordinates incoming lead traffic through an event-driven workflow model. Below is the data flow from the webhook ingestion point down to storage, classification, and async alerting.

```mermaid
graph TD
    %% Define Nodes
    Client[Client / Ingestion Webhook] -->|1. JSON Payload| n8nWebhook[n8n Webhook Trigger]
    
    subgraph n8n Workflow Engine
        n8nWebhook -->|2. Validate| n8nValidate[Validation Node]
        n8nValidate -->|3. POST /enrich| n8nEnrich[HTTP Request: Enrich]
        n8nValidate -->|4. POST /classify| n8nClassify[HTTP Request: Classify]
        n8nEnrich & n8nClassify -->|5. Combine & POST /leads| n8nStore[HTTP Request: Store Lead]
        n8nStore -->|6. Check Intent| n8nSwitch{Route by Intent}
        n8nSwitch -->|sales_enquiry| n8nSalesNotif[Send Sales Alert]
        n8nSwitch -->|partnership| n8nPartnerNotif[Send Partner Alert]
        n8nSwitch -->|support| n8nSupportNotif[Route Support Ticket]
        n8nSwitch -->|other/spam| n8nDefaultNotif[Log Default/Spam]
        
        n8nError[Error Trigger] -.->|On Node Failure| n8nErrorLog[Log Workflow Failure]
    end

    subgraph FastAPI Backend App
        n8nEnrich <==>|Enrichment Service| appEnrich[Enrichment Endpoint]
        n8nClassify <==>|Gemini LLM / Heuristics| appClassify[Classify Endpoint]
        n8nStore <==>|Lead Service| appLeads[Leads Storage Endpoint]
        
        appLeads -->|7a. Sync Write| ActiveDB[(Active DB: MongoDB / SQLite)]
        appLeads -->|7b. Delay Job| RedisQueue[(Redis Broker)]
    end

    subgraph Asynchronous Worker Tier
        RedisQueue -->|8. Fetch Job| CeleryWorker[Celery Task Worker]
        CeleryWorker -->|9a. Success| Dispatcher[Notification Service]
        CeleryWorker -->|9b. Failure / Max Retries| DLQLog[[Dead Letter Queue Log]]
    end

    %% Styles
    style n8n Workflow Engine fill:#f9f,stroke:#333,stroke-width:2px
    style FastAPI Backend App fill:#bbf,stroke:#333,stroke-width:2px
    style Asynchronous Worker Tier fill:#dfd,stroke:#333,stroke-width:2px
    style ActiveDB fill:#fbb,stroke:#333,stroke-width:2px
```

---

## 2. Scalability (Handling 1000+ Leads/Hour)

To scale seamlessly and support high-throughput bursts (e.g., promotional campaigns or marketing campaigns generating 1000+ leads/hour), the system uses several architectural patterns:

### Queueing and Asynchronous Task Offloading
- **Decoupled Workloads**: Instead of performing long-running tasks (e.g., sending emails, executing outbound API notifications, or triggering CRM syncing) during the HTTP request cycle, the FastAPI service immediately saves the lead to MongoDB and pushes an execution job to a **Redis-backed Celery queue**. The API responds within milliseconds, keeping webhook response times low.
- **Independent Scaling**: The Celery task worker runs as a separate process (isolated container). During traffic spikes, we can horizontally scale the number of Celery worker instances (using Kubernetes HPA or Docker scaling) without impacting the web server or n8n webhooks.

### Database Connection Pooling
- **MongoDB Connection Tuning**: Using the async `motor` driver, we establish a single client with configurable pool size configurations (e.g., `maxPoolSize=100`, `minPoolSize=10`). This ensures that the application doesn't exhaust DB connections.
- **SQLite Single-Writer Model**: When running in the local SQLite fallback mode, database interactions are dispatched to a Python thread executor (`loop.run_in_executor`) to prevent blocking the async event loop during disk writes.

---

## 3. Reliability & Resiliency Strategy

### Retry Mechanisms
- **n8n Level Retries**: The HTTP Request nodes calling the FastAPI enrichment and classification endpoints are configured with **retries on failure** (3 attempts, 2-second interval, with optional exponential backoff). This handles transient network hiccups or backend container restarts.
- **Celery Task Retries**: Tasks running inside Celery are configured with `bind=True`, `max_retries=3`, and a `default_retry_delay=5`. Celery intercepts transient communication failures (e.g., email service down) and schedules retries.

### Dead-Letter Queue (DLQ) Design
- If a background Celery task fails after reaching the max retry threshold, the execution payload is rejected and transferred to a **Dead-Letter Queue (DLQ)** logger.
- The DLQ is persisted inside `logs/dlq_failed_notifications.jsonl`. This allows operators to inspect failed lead alerts, identify root causes (e.g., invalid webhook channels or API key expiry), and re-inject them into the pipeline once resolved.

### Rate Limiting and LLM Failover
- **LLM Rate-Limit Fallback**: LLM services (like Google Gemini API) have rate limits (requests per minute). If Gemini returns an HTTP `429 Too Many Requests` or fails due to network outage, the classification router catches the error and falls back to a **high-speed, rules-based keyword classifier** to ensure zero downtime.
- **API Authentication**: Secure endpoints prevent DoS/DDoS attacks. The backend authenticates clients via custom headers (`X-API-Key`). Only authenticated requests (like those from n8n) can consume database resources or trigger AI classification.
