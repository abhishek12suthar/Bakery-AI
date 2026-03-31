# Bakery AI — SMS Order Processing System

Multilingual AI-powered SMS order processor for bakeries.  
Clients text orders in **English, French, or Portuguese** → system parses, stores, and delivers daily production and delivery summaries.

---

## Project Structure

```
bakery-ai/
├── app/
│   ├── main.py                  # FastAPI app + scheduler startup
│   ├── config.py                # Settings from .env
│   ├── catalog.py               # Fixed product catalog + alias map
│   ├── models.py                # Pydantic models
│   ├── parser/
│   │   ├── prompt.py            # LangChain prompt template (EN/FR/PT)
│   │   └── llm_parser.py        # GPT-4o-mini chain
│   ├── processor/
│   │   └── order_processor.py   # Deterministic catalog validation
│   ├── storage/
│   │   ├── store.py             # Facade: selects backend from env
│   │   ├── memory_store.py      # In-memory (default, MVP)
│   │   └── sheets_store.py      # Google Sheets (optional)
│   ├── summary/
│   │   └── daily_summary.py     # Baker / delivery / owner summaries
│   ├── scheduler/
│   │   └── jobs.py              # APScheduler daily job
│   └── routes/
│       └── webhook.py           # /sms-webhook + /test-order
├── tests/
│   ├── test_parser.py           # Processor unit tests
│   └── test_summary.py         # Summary unit tests
├── .env.example
├── requirements.txt
└── README.md
```

---

## Quick Start

### 1. Install dependencies

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env and fill in your keys
```

Minimum required:
```
OPENAI_API_KEY=sk-...
```

### 3. Run the server

```bash
uvicorn app.main:app --reload --port 8000
```

Visit `http://localhost:8000/docs` for the interactive API docs.

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/sms-webhook` | Real Twilio webhook (form-encoded) |
| `POST` | `/test-order` | JSON test endpoint (no Twilio needed) |
| `GET`  | `/orders` | All stored orders |
| `GET`  | `/orders/flagged` | Orders flagged for review |
| `GET`  | `/summary/baker` | Baker production totals |
| `GET`  | `/summary/delivery` | Delivery grouped by client |
| `GET`  | `/summary/owner` | Owner overview + flagged count |
| `POST` | `/summary/send-now` | Trigger daily summaries immediately |

---

## Testing Without Twilio

```bash
curl -X POST http://localhost:8000/test-order \
  -H "Content-Type: application/json" \
  -d '{"phone": "+33600000001", "message": "Demain 12 baguettes et 6 croissants"}'
```

---

## Test Cases & Expected Outputs

### 1. French — `"Demain 12 baguettes et 6 croissants"`
```json
{
  "client_phone": "+33600000001",
  "delivery_date": "2024-03-28",
  "items": [
    {"product": "baguette", "quantity": 12},
    {"product": "croissant", "quantity": 6}
  ],
  "unclear": false,
  "notes": ""
}
```

### 2. English — `"Tomorrow 5 white loaves"`
```json
{
  "client_phone": "+44700000002",
  "delivery_date": "2024-03-28",
  "items": [
    {"product": "white_loaf", "quantity": 5}
  ],
  "unclear": false,
  "notes": ""
}
```

### 3. Portuguese — `"Amanhã 10 pães e 3 croissants"`
```json
{
  "client_phone": "+351900000003",
  "delivery_date": "2024-03-28",
  "items": [
    {"product": "baguette", "quantity": 10},
    {"product": "croissant", "quantity": 3}
  ],
  "unclear": false,
  "notes": ""
}
```

### 4. Vague — `"Same as usual + 2 croissants"`
```json
{
  "client_phone": "+33600000004",
  "delivery_date": null,
  "items": [
    {"product": "croissant", "quantity": 2}
  ],
  "unclear": true,
  "notes": "Message contains vague reference: 'same as usual'"
}
```

---

## Baker Summary (example output)

```
PRODUCTION - 2024-03-28:
  • Baguette: 34
  • Chocolate Croissant: 48
  • Croissant: 96
  • Multigrain Loaf: 12
  • White Loaf: 20
```

## Delivery Summary (example output)

```
DELIVERIES - 2024-03-28:
  +33600000001 → 12x baguette, 6x croissant
  +33600000002 → 8x baguette, 4x chocolate croissant
  +351900000003 → 10x baguette, 3x croissant
```

---

## Product Catalog

| Canonical Key | Language Examples |
|---------------|-------------------|
| `baguette` | baguette, pain (FR), pão (PT) |
| `croissant` | croissant, croissants |
| `chocolate_croissant` | pain au chocolat (FR), chocolate croissant (EN), croissant ao chocolate (PT) |
| `white_loaf` | white loaf (EN), pain blanc (FR), pão branco (PT) |
| `multigrain_loaf` | multigrain (EN), pain multigrain (FR), pão multigrão (PT) |

---

## Twilio Setup

1. Create a [Twilio](https://www.twilio.com) account.
2. Buy a phone number.
3. In **Messaging → Phone Numbers → Webhooks**, set:
   - **When a message comes in** → `https://your-domain.com/sms-webhook` (HTTP POST)
4. Fill in `.env` with your Twilio credentials.

### Expose localhost for testing (ngrok)
```bash
ngrok http 8000
# Copy the HTTPS URL → paste into Twilio webhook config
```

---

## Switching to Google Sheets

1. Create a Google Cloud service account.
2. Download the JSON credentials → save as `credentials.json` in the project root.
3. Share your Google Sheet with the service account email.
4. Update `.env`:
```
STORAGE_BACKEND=sheets
GOOGLE_SHEETS_ID=your-sheet-id
GOOGLE_CREDENTIALS_PATH=credentials.json
```

---

## Running Tests

```bash
pytest tests/ -v
```

Tests are fully offline — they mock LLM calls and test processor + summary logic directly.

---

## Scaling to Multiple Bakeries (SaaS)

The MVP is single-tenant. To scale:
1. Add a `bakery_id` to every model and storage call.
2. Provision one Twilio number per bakery (route by `To` field in webhook).
3. Add per-bakery product catalogs stored in the database.
4. Add Stripe billing and a simple onboarding flow.

---

## Architecture Decisions

| Decision | Rationale |
|----------|-----------|
| `gpt-4o-mini` | Cheapest OpenAI model with strong multilingual + JSON output |
| In-memory store as default | Zero setup for MVP; swappable via env var |
| Processor validates after LLM | AI handles language; Python enforces catalog (deterministic) |
| Empty TwiML response | We don't auto-reply — owner handles flagged orders manually |
| `APScheduler` in-process | No Redis/Celery needed for MVP |
