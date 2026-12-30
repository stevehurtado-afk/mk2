# MK2 Kombat Coach — Mortal Kombat II Move & Finisher Assistant

Playing **Mortal Kombat II** is a blast, but memorizing every character's special moves, Fatalities, Friendships, Babalities, Stage Fatalities, Shang Tsung morphs, and console button mappings mid-match is tough. **MK2 Kombat Coach** is a multi-agent **Google Agent Development Kit (ADK)** application that serves accurate, platform-translated move lists, finisher rules, and head-to-head matchup gameplans instantly so you can stay in the fight and maximize the fun factor.

---

## Architecture Overview

```text
User Prompt
   │
   ▼
[ADK App: EventsCompactionConfig + ContextCacheConfig]
   ├── Plugins: KombatPolicyGuardrailPlugin │ IntentOutcomeObservabilityPlugin
   │            ReflectAndRetryToolPlugin   │ LoggingPlugin
   │
   ▼
mk2_kombat_coordinator (LlmAgent · gemini-2.5-flash)
   ├── Direct Tools:
   │     • save_player_favorite_fighter
   │     • reset_player_practice_profile  [HITL Confirmation Gate]
   │
   ├── Sub-Agent 1: move_lookup_specialist (LlmAgent · gemini-2.5-flash)
   │     • list_mk2_roster
   │     • lookup_fighter_moves
   │     • lookup_fighter_finishers
   │     • translate_move_inputs_for_controller
   │
   └── Sub-Agent 2: matchup_strategy_pipeline (SequentialAgent)
         ├── Stage 1: parallel_fighter_intel (ParallelAgent)
         │     ├── player_fighter_analyst   (gemini-2.5-flash)
         │     └── opponent_fighter_analyst (gemini-2.5-flash)
         └── Stage 2: matchup_coach_refinement_loop (LoopAgent, max=2)
               ├── strategy_coach_agent  (gemini-2.5-pro)
               │     • publish_tournament_cheat_sheet [HITL Confirmation Gate]
               ├── kombat_critic_agent   (gemini-2.5-flash, output_schema=KombatCriticReport)
               └── critic_approval_gate  (BaseAgent · deterministic PASS escalation)
   │
   ▼
after_agent_callback ──▶ asyncio.create_task() ──▶ PII Scrubbing ──▶ Memory Service
```

---

## Roster & Gameplay Coverage

* **All 12 Playable Arcade MK2 Fighters:** Baraka, Jax, Johnny Cage, Kitana, Kung Lao, Liu Kang, Mileena, Raiden, Reptile, Scorpion, Shang Tsung (including all 11 morph inputs), and Sub-Zero.
* **Complete Move Sets:** Universal basics, special moves, Fatalities, Friendships, Babalities, and Stage Fatalities with distance requirements (`Close`, `Sweep`, `Half Screen`, `Full Screen`, `Anywhere`) and critical MK2 rules (no-punch final-round rule for Friendships/Babalities, hold-Block trick for `Up` inputs).
* **7 Controller Layouts:** Arcade, SNES, Sega Genesis (6-button), PlayStation, Xbox, Nintendo Switch, and Keyboard.
* **Guided Recovery:** Recognizes unplayable MK2 bosses/secrets (Shao Kahn, Kintaro, Smoke, Jade, Noob Saibot) and guides the player back to the 12 playable fighters.

---

## AgentOps Production Design

| Category | Implemented Capabilities |
| :--- | :--- |
| **1. Tool & Interface Design** | Google-style docstrings (`Args:`/`Returns:`), domain-specific `verb_object` names, strict Pydantic v2 schemas & `Literal`/`Enum` validation (`mk2_coach/schemas.py`), guided recovery payloads + `ReflectAndRetryToolPlugin`. |
| **2. Context & Memory** | Kombat Constitution prompt (`mk2_coach/prompts.py`), ADK `EventsCompactionConfig` + `ContextCacheConfig` + stateless critic (`include_contents="none"`), persistent `VertexAiSessionService` / `DatabaseSessionService` & `VertexAiMemoryBankService` / SQLite fallback (`mk2_coach/memory.py`), non-blocking `asyncio.create_task` memory consolidation in `after_agent_callback`. |
| **3. Orchestration & Logic** | Coordinator + `SequentialAgent` + `ParallelAgent` + `LoopAgent` (Generator–Critic), config-driven Flash vs. Pro routing (`mk2_coach/config.py`), `KombatPolicyGuardrailPlugin` + Gemini `SafetySetting` (`mk2_coach/guardrails.py`), Human-in-the-Loop confirmation hooks (`require_confirmation` + `tool_context.request_confirmation`) on profile resets and cheat-sheet exports. |
| **4. Observability & Tracing** | Structured JSON logging (`google-cloud-logging` + `StructuredJsonFormatter` + `LoggingPlugin`, zero `print()`), correlated `TOOL_INTENT` / `TOOL_OUTCOME` / `TOOL_ERROR` logs (`mk2_coach/observability.py`), OpenTelemetry `CloudTraceSpanExporter` + `AdkApp(enable_tracing=True)` + `--trace_to_cloud`, active PII redaction via Cloud DLP `deidentify_content` + deterministic fallback (`mk2_coach/pii.py`). |
| **5. Infrastructure & CI/CD** | Golden ADK eval dataset (`eval/mk2_coach.evalset.json`, `eval/test_config.json`, `tests/test_eval.py`), unit test suite (`tests/test_unit.py`), Terraform IaC (`infra/terraform/`), Dockerfile, GitHub Actions CI (`.github/workflows/ci.yml`), Cloud Build CD (`cloudbuild.yaml`), and Secret Manager (`mk2_coach/secrets.py`) with `.env` gitignored. |

---

## Quick Start

### 1. Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
# Authenticate via ADC (recommended) or configure GOOGLE_API_KEY in .env
gcloud auth application-default login
```

### 2. Run Locally with ADK

```bash
# Launch interactive ADK Web UI with tracing
adk web --trace_to_cloud .

# Or chat in the terminal
adk run mk2_coach
```

Example prompts to try:
* *"What are Scorpion's special moves and fatalities on SNES?"*
* *"Show me all of Shang Tsung's morphs."*
* *"Remember that my main is Sub-Zero on PlayStation."*
* *"Give me a matchup gameplan for Kitana vs Mileena."*
* *"Export a printable tournament cheat sheet for Liu Kang on Arcade."* (triggers HITL approval)

### 3. Run Unit Tests & Golden Evaluations

```bash
# Deterministic offline unit tests
pytest tests/test_unit.py -v

# ADK golden trajectory & response evaluation
adk eval mk2_coach eval/mk2_coach.evalset.json \
  --config_file_path eval/test_config.json \
  --print_detailed_results

# Programmatic AgentEvaluator pytest check
pytest tests/test_eval.py -v
```

---

## Cloud Deployment & Infrastructure as Code

### Provision Google Cloud Resources (Terraform)

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your GCP project_id and container image
terraform init
terraform plan
terraform apply
```

Store runtime secrets in Secret Manager (never commit `.env` or keys):

```bash
printf '%s' "postgresql+asyncpg://user:pass@/mk2?host=/cloudsql/PROJECT:REGION:INSTANCE" \
  | gcloud secrets versions add mk2-session-db-url --data-file=-
```

### Deploy via ADK CLI (Cloud Run) or Vertex AI Agent Engine

```bash
# Option A: ADK CLI deploy to Cloud Run with Cloud Trace enabled
adk deploy cloud_run \
  --project="${GOOGLE_CLOUD_PROJECT}" \
  --region="${GOOGLE_CLOUD_LOCATION:-us-central1}" \
  --service_name=mk2-kombat-coach \
  --trace_to_cloud \
  mk2_coach

# Option B: Vertex AI Agent Engine (AdkApp with enable_tracing=True)
python3 -m mk2_coach.deploy \
  --project="${GOOGLE_CLOUD_PROJECT}" \
  --location="${GOOGLE_CLOUD_LOCATION:-us-central1}" \
  --staging-bucket="gs://${GOOGLE_CLOUD_PROJECT}-mk2-coach-staging-dev"
```
