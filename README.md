# AI Resume & Cover Letter Optimizer

![CI](https://github.com/Sub1r/AI-Resume-Cover-Letter-Optimizer/actions/workflows/ci.yml/badge.svg)

A privacy-first Streamlit application for building ATS-ready resumes and auditing existing resumes against job descriptions — combining a deterministic ATS scoring engine, a detection-only AI accuracy validator, and multi-provider LLM support (local **Ollama** by default, plus **Groq**, **Gemini**, and **OpenRouter**).

---

## Two Integrated Workspaces

### 1. Guided Resume Builder (`ats/builder/`, `ui_builder.py`)
- **Deterministic 33-question interview:** Guided step-by-step intake across contact info, target role, experience, projects, education, certifications, technical skills, and soft skills.
- **Fact-preserving architecture ("AI asks, application records"):** The LLM only rewords questions conversationally (cached once per question, with automatic fallback if no provider is configured). Facts are written strictly through `submit_answer` / `apply_answer` — never synthesized by the model.
- **Live ATS-safe preview & export:** Sandboxed HTML preview updates on every answer; complete profiles export cleanly to **PDF** and **HTML**.
- **Edit & resume controls:** Re-answer previously completed top-level fields, remove repeatable entries (`experiences`, `education`, `projects`, `certifications`), and save or restore interview drafts as versioned JSON (`ats/builder/storage.py`).
- **One-click handoff:** Send a completed built resume directly into the Optimizer workspace.

### 2. Resume & Cover Letter Optimizer (`ats_utils.py`, `ats/`, `app.py`, `ui_components.py`)
- **Resume & JD upload:** Upload **PDF**, **DOCX**, or **TXT** files (or paste text directly) for both the resume and the job description.
- **7-dimension deterministic ATS scoring (100 points total):**

  | Dimension | Max Points | Key Behavior |
  |---|---:|---|
  | Technical Skills | 45 | 94-skill categorized vocabulary (`SKILL_TO_CATEGORY`) with boundary-safe regex matching (no `sql` inside `postgresql` or `java` inside `javascript`; preserves `c++`, `c#`, `node.js`, `next.js`, `express.js`, `ci/cd`). Certifications never inflate `resume.skills`. |
  | Experience | 20 | Scoped to the `experience` section when headers exist; month-granularity interval merging for duration calculation. |
  | Projects | 10 | Evaluates project descriptions and technologies against job requirements. |
  | Soft Skills | 10 | Word-boundary matching against required soft skills. |
  | Education | 5 | Broad degree/abbreviation recognition (`B.Sc`, `M.Sc`, `BA`, `MA`, `B.Tech`, `M.Tech`, `Ph.D`, `Diploma`, `Doctorate`, etc.); scores against JD education requirements (full credit when JD omits degree requirements and education is present). |
  | Certifications | 5 | Boundary-safe relevance scoring without dilution by unrelated JD tech skills (`0` → `0`, `1` → `3` or `5` for single-skill JD, `2+` distinct relevant certs → `5`). |
  | Formatting | 5 | Email, international/US phone formats (parentheses, dots, 5-5 splits), and section header structure. |

- **Prose-aware skill extraction:** Parses embedded known skills from narrative JD bullets (including years-of-experience lines without keeping noisy fragments) and non-certification resume sections (`summary`, `skills`, `experience`, `projects`), strictly excluding `certifications`.
- **Rule-based Improvement Engine & Consolidated Rewriting:** Generates prioritized recommendations deterministically (`ats/improvement/`), optionally rewritten in a single consolidated batch LLM call (`BatchRewriteEngine(consolidate_categories=True)`) with conditional-language preservation fallbacks.
- **Fast ATS-only Mode:** Sidebar toggle runs deterministic scoring and rule-based recommendations with **0 LLM calls** (works even without a cloud API key or reachable backend).
- **Cover Letter Customization & Export:** Optional target company, hiring manager, and tone controls (while enforcing factual grounding rules). Exports include the **Analysis PDF Report** (ATS score, 7-dimension breakdown, matched/missing skills, improvement plan, and AI sections) plus the tailored cover letter in **PDF**, **DOCX**, and **TXT**.

---

## Deterministic AI Accuracy Validator (`ai_validator.py`)

`ai_validator.py` is a pure, offline, **detection-only** safety layer (no I/O, no network, never modifies AI text). It inspects every presented AI section and surfaces expandable review warnings for 6 factual-risk categories:

1. **`ats_score_mismatch`** — Flags reported scores that disagree with the deterministic `ats_score` (while ignoring hypothetical ceilings such as "a possible perfect 100").
2. **`speculative_score_contribution`** — Flags invented point-math or causal claims about how individual keywords move the score.
3. **`unverified_technology`** — Flags experiential claims about technologies not established in the resume's non-certification text using boundary-safe token matching and assertion-boundary slicing (so post-marker advice never triggers false positives).
4. **`unverified_metric`** — Flags percentages, multipliers, and schedule claims absent from the candidate's resume.
5. **`unsupported_interview_presupposition`** — Flags interview questions that presuppose unsupported technologies or actions.
6. **`unsupported_technology_action`** — Flags unsupported technology + action pairings within close proximity (e.g., treating an `AWS Cloud Practitioner` certification as evidence of deploying applications to AWS, or `PostgreSQL` connections as SQL query optimization).

---

## Multi-Provider AI Support & Resilience

Supported backends configured through `.env` (see [`.env.example`](.env.example)) and overridable per session in the **AI Settings** sidebar expander:

| Provider | Env Key | Default Model Env | Hardcoded Default |
|---|---|---|---|
| **Ollama** *(default)* | *(local, none)* | `OLLAMA_MODEL` | `llama3.2:3b` |
| **Groq** | `GROQ_API_KEY` | `GROQ_MODEL` | `openai/gpt-oss-120b` |
| **Google Gemini** | `GEMINI_API_KEY` | `GEMINI_MODEL` | `gemini-3.8-flash` |
| **OpenRouter** | `OPENROUTER_API_KEY` | `OPENROUTER_MODEL` | `meta-llama/llama-3.3-70b-instruct` |

- **Secret safety:** API keys are read strictly from the environment, never prompted in the UI, never stored in session state, and redacted (along with `Bearer` tokens) from HTTP error messages.
- **Transient retry & error detail:** OpenAI-compatible providers retry transient `429` and `503` responses with exponential backoff (respecting numeric `Retry-After` capped at `5s`) and surface concise, sanitized JSON/plain-text error details.

**LLM calls per Analyze click:**
- **Full mode:** `1` consolidated rewrite call (if improvements exist) + `1` analysis call (`2` max).
- **Fast ATS-only mode:** `0` calls.

---

## Architecture Flow

```text
Home Landing Page (ui_landing.py)
 ├── Guided Resume Builder (ui_builder.py)
 │    └── 33-question flow (ats/builder/) → live HTML preview → PDF / HTML / JSON draft
 │         └── One-click handoff ──────────────────────────────────┐
 └── Resume & Cover Letter Optimizer (app.py, ui_components.py) ◄──┘
      ├── File Extraction (file_handler.py: PDF / DOCX / TXT for resume & JD)
      ├── Deterministic ATS Engine (ats_utils.py, ats/) → 7-dimension score + 94 skills
      ├── Improvement Engine (ats/improvement/)
      │    ├── Fast Mode: deterministic output (0 LLM calls)
      │    └── Full Mode: consolidated BatchRewriteEngine (1 call) + Analysis Prompt (1 call)
      ├── Response Parser (response_parser.py) & AI Validator (ai_validator.py)
      └── Report & Cover Letter Export (report_generator.py: PDF / DOCX / TXT)
```

---

## Project Structure

```text
AI-Resume-Cover-Letter-Optimizer/
├── .github/workflows/ci.yml   # GitHub Actions CI (Python 3.12, pytest)
├── .env.example               # Environment variable template (Ollama default)
├── .gitignore
├── app.py                     # Streamlit composition root & mode routing
├── ai_client.py               # Multi-provider LLM client with retries & redaction
├── ai_validator.py            # Pure detection-only factual accuracy validator
├── ats_utils.py               # 7-dimension ATS scoring pipeline
├── ats/
│   ├── builder/               # Guided builder (models, questions, flow, storage, render)
│   ├── improvement/           # Deterministic rule-based improvement generators
│   ├── recommendation_engine/ # Structured recommendation templates & rules
│   ├── rewrite/               # Single- & consolidated-batch rewrite engine
│   ├── job_parser.py          # Prose-aware JD skill & education extraction
│   ├── resume_parser.py       # Section-aware resume parsing (certs excluded from skills)
│   ├── skill_categorizer.py   # 94-skill vocabulary & boundary-safe matcher
│   ├── normalization.py       # Text normalization & synonym handling
│   ├── experience.py          # Section-scoped & month-aware experience calculation
│   ├── education.py / education_scoring.py
│   ├── certifications.py / certification_scoring.py
│   ├── projects.py / project_scoring.py
│   ├── soft_skills.py / soft_skill_scoring.py
│   └── formatting.py / formatting_scoring.py
├── file_handler.py            # PDF, DOCX, and TXT text extraction
├── prompts.py                 # Factual-grounding prompt & cover letter preferences
├── report_generator.py        # ReportLab PDF + python-docx cover letter generators
├── response_parser.py         # Markdown/bold heading AI response parser
├── styles.py                  # Scoped dark optimizer & light builder themes
├── ui_landing.py              # Standalone landing page (no AI dependency)
├── ui_builder.py              # Three-pane builder UI with draft save/load & edit controls
├── ui_components.py           # Analysis dashboard & PDF/DOCX/TXT export controls
├── tests/                     # 1,700+ unit, integration, and AppTest UI tests
├── pyproject.toml             # Pytest configuration
├── requirements.txt
└── README.md
```

---

## Quickstart

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/Sub1r/AI-Resume-Cover-Letter-Optimizer.git
cd AI-Resume-Cover-Letter-Optimizer

python -m venv .venv
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure an AI provider (optional)

Copy the template environment file:

```bash
cp .env.example .env
```

- **Local Ollama (default, no API key required):** Install from [ollama.com](https://ollama.com), pull the model (`ollama pull llama3.2:3b`), and run `ollama serve`.
- **Cloud providers (Groq / Gemini / OpenRouter):** Set `AI_PROVIDER` and the corresponding API key in `.env`.

### 3. Run the app

```bash
streamlit run app.py
```

---

## Running Tests

The entire test suite runs offline (no live API calls or Ollama server required) and includes **1,700+ unit, integration, and Streamlit `AppTest` UI tests**:

```bash
python -X utf8 -m pytest
```

CI runs this exact command automatically on every push and pull request to `main` via [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

---

## Roadmap & Future Ideas

- Semantic similarity / embedding-assisted skill matching alongside deterministic keywords
- Side-by-side resume version comparison
- Live screenshots and demo GIF in `assets/`

---

## Author

**Subir Mandi** — GitHub: [@Sub1r](https://github.com/Sub1r)

## License

Licensed under the [MIT License](https://opensource.org/licenses/MIT).
