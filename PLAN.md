# AI Powered Troubleshooting Assistant - Architecture & Roadmap

## 1. Project Goal
An intelligent, conversational troubleshooting assistant for industrial utilities—specifically **Air Compressors** and **Variable Refrigerant Volume (VRV) Units**. The assistant dynamically asks targeted questions one at a time to gather symptoms, error codes, and operating conditions, leading to either a grounded diagnosis or safe escalation to a human technician.

---

## 2. Overall Architecture

```
+--------------------------------------------------------------------+
|                         React Frontend                             |
|  - Equipment Selector (Air Compressor / VRV Unit)                  |
|  - Dynamic Chat Interface (one question at a time)                 |
|  - Quick-action buttons ("I don't know")                           |
|  - Diagnosis / Escalation Cards & Safety Warning Alerts            |
+----------------------------------+---------------------------------+
                                   | HTTP (JSON)
                                   v
+--------------------------------------------------------------------+
|                         FastAPI Backend                            |
|  - POST /start: Initializes session with selected equipment type    |
|  - POST /chat: Processes user responses and manages state          |
|  - Session Store: In-memory dictionary tracking info & counts      |
|  - Business Rule Guardrails: Max questions (8), confidence checks  |
+-----------------+----------------------------------+---------------+
                  |                                  |
                  v                                  v
+---------------------------------+  +-------------------------------+
|         LLM Client Layer        |  |     RAG Layer (Future)        |
| - Configurable (Gemini / Claude)|  | - ChromaDB vector store       |
| - Strict JSON schema validation |  | - Technical manuals & SOPs    |
| - Automatic 1-retry repair loop |  | - Grounded citations & sources|
+-----------------+---------------+  +-------------------------------+
```

---

## 3. Core Principles & Guardrails

1. **Dynamic Adaptive Questioning**:
   - The AI asks exactly **one** question at a time.
   - It targets: equipment model, error codes, symptoms, and operating conditions.
   - It never re-asks information already collected or marked as unknown.

2. **Handling "I don't know"**:
   - When a user responds with "I don't know" (or equivalent), the field is logged in `unknown_fields`.
   - The system adapts and pursues an alternate diagnostic path without repeating the question.

3. **Backend-Enforced Escalation Rules**:
   - **Safety Risks**: High voltage, 3-phase power, high-pressure vessels, refrigerant handling, leaks, or smoke trigger immediate escalation.
   - **Question Limit**: If `question_count` reaches 8 without reaching a diagnosis, backend forces `action="escalate"`.
   - **Confidence Threshold**: If a proposed diagnosis has confidence `< 0.6`, backend forces `action="escalate"`.

4. **Modular Provider Architecture**:
   - Provider-agnostic LLM interface configured purely via `.env` (`LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`).
   - Strict JSON output schema enforced at both LLM generation and Pydantic validation levels.

---

## 4. Phased Implementation Roadmap

- [x] **Task 1: Backend Setup & Core Assistant**
  - Project structure (`/backend`, `/frontend`, `PLAN.md`, `.env.example`).
  - FastAPI `/start` and `/chat` endpoints.
  - Pydantic schema validation for structured LLM output.
  - In-memory session management with state merging.
  - Backend enforcement of business rules (confidence `< 0.6`, question count >= 8).
  - Mocked test suite for schemas, endpoints, retry logic, and "I don't know" flow.

- [ ] **Task 2: React Chat Interface**
  - Equipment selector landing page.
  - Chat bubbles with single-question display.
  - Dedicated "I don't know" button.
  - Diagnosis card with causes, steps, and safety warnings.

- [ ] **Task 3: RAG Integration (ChromaDB)**
  - Ingestion of technical manuals for Air Compressors and VRV Units.
  - Semantic vector retrieval plugged into `/chat` prompt context.
  - Fallback: "not found in documentation" if absent.

- [ ] **Task 4: Safety Hardening & Evaluation Suite**
  - Strict safety guardrails and citations.
  - Automated test scenario set against industrial failure cases.
