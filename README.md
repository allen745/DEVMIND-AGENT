# DevMind AI Agent 🧠

> Multi-step AI reasoning agent for GitHub repository health analysis, powered by Microsoft Foundry IQ.

**🏆 Microsoft Agents League Hackathon 2026 — Reasoning Agents Track**

🔗 **[Live Demo](https://devmind-agent.onrender.com)** | https://devmind-agent.onrender.com/  |Track: Reasoning Agents | Microsoft IQ: Foundry IQ

## 🎥 Demo Video

Watch the full demo here:

https://www.youtube.com/watch?v=uny7i4pHSk8

---

## What It Does

DevMind AI Agent takes any public GitHub repository URL and runs a 4-step intelligent analysis pipeline — autonomously fetching files, analyzing each one, cross-referencing issues across the codebase, and generating a grounded Project Health Report via Microsoft Foundry IQ.

## The 4-Step Reasoning Pipeline

```
GitHub URL
    │
    ▼
Step 1 — GitHub API
    Parses the URL, resolves the default branch,
    fetches up to 10 code files via GitHub REST API
    │
    ▼
Step 2 — Groq / Llama-3.3-70b  (fast per-file analysis)
    Analyzes each file individually:
    bugs, security issues, code quality, severity
    │
    ▼
Step 3 — Groq / Llama-3.3-70b  (cross-file reasoning)
    Identifies systemic patterns across all files:
    recurring issues, inconsistencies, architecture concerns
    │
    ▼
Step 4 — Microsoft Foundry IQ  ★ Required IQ Layer
    Azure AI Foundry / Azure AI Inference (GPT-4o or your deployment)
    Synthesizes grounded, cited Project Health Report
    (Falls back to Groq if Foundry is not configured)
    │
    ▼
Project Health Report
    Overall health score (0-100), critical issues,
    security vulnerabilities, top 5 recommended actions
```

## Microsoft IQ Integration

This project uses **Microsoft Foundry IQ** as the intelligence synthesis layer.

| Detail | Value |
|--------|-------|
| IQ Layer | Foundry IQ |
| Endpoint | Your Azure AI Foundry deployment (e.g. `https://<resource>.services.ai.azure.com/models`) |
| Model | Your Foundry deployment name (default `gpt-4o`) |
| Role | Grounded final synthesis — reduces hallucination by grounding on structured per-file evidence from Steps 2 & 3 |
| Fallback | Groq / Llama-3.3-70b if Foundry env vars are missing |

> **Note (July 30, 2026):** GitHub Models (`models.inference.ai.azure.com`) was retired. This app no longer uses that endpoint. Configure a real Azure AI Foundry deployment, or rely on the Groq fallback for Step 4.

The dual-model architecture is intentional: Groq/Llama handles fast parallel file analysis, while Foundry IQ handles the structured, cited final synthesis that requires higher reasoning quality.

## Architecture Diagram

![DevMind AI Agent Architecture](Architecture.png)
## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | FastAPI (Python) |
| Fast Analysis | Groq + Llama-3.3-70b-versatile |
| **Microsoft IQ** | **Foundry IQ — Azure AI Foundry / Azure AI Inference** |
| Code Source | GitHub REST API |
| Frontend | HTML + Vanilla JS |
| Deployment | Render (`render.yaml` Blueprint) |

## Developer Tools (Additional Endpoints)

Beyond the agent, DevMind AI includes 5 standalone developer tools:

| Tool | Endpoint | Description |
|------|----------|-------------|
| Code Review | `POST /review` | Review code, find bugs, score out of 100 |
| Bug Hunt | `POST /bughunt` | Diagnose errors, get fixed code |
| Dev Docs | `POST /devdocs` | Generate README, API docs, or comments |
| Complexity | `POST /complexity` | Big-O analysis with optimized version |
| Git Commit | `POST /commit` | Generate conventional commit messages |

## Quick Start

```bash
git clone https://github.com/allen745/devmind-ai
cd devmind-ai
pip install -r requirements.txt
```

Create a `.env` file:
```
GROQ_API_KEY=your_groq_api_key
GITHUB_TOKEN=your_github_personal_access_token

# Optional — Microsoft Foundry IQ (Step 4). Without these, Groq synthesizes the final report.
AZURE_AI_CHAT_ENDPOINT=https://<your-resource>.services.ai.azure.com/models
AZURE_AI_CHAT_KEY=your_azure_ai_foundry_key
AZURE_AI_MODEL=gpt-4o
```

> Env var roles:
> 1. `GROQ_API_KEY` — Steps 2 & 3 (required), and Step 4 fallback
> 2. `GITHUB_TOKEN` — higher GitHub API rate limits when fetching repository files
> 3. `AZURE_AI_CHAT_ENDPOINT` + `AZURE_AI_CHAT_KEY` — Microsoft Foundry IQ for Step 4

```bash
uvicorn main:app --reload
```

Open `http://localhost:8000` in your browser.

## Deploy on Render (new account)

1. Cancel “Create a project” if you only need a service, or name the project **DevMind**.
2. **New → Web Service** (or **Blueprint** and select this repo — uses `render.yaml`).
3. Connect GitHub repo `allen745/DEVMIND-AGENT`, branch `main`.
4. Render settings (Blueprint fills these automatically):
   - **Build:** `pip install -r requirements.txt`
   - **Start:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Health check:** `/health`
5. **Environment** → add at least:
   - `GROQ_API_KEY` = your Groq key (required)
   - `GITHUB_TOKEN` = optional, better GitHub API rate limits
6. Deploy → open the new `*.onrender.com` URL and run **Analyze Repository**.

The frontend uses `window.location.origin`, so it always talks to the same Render service (no hardcoded old URL).

## Agent API

```bash
curl -X POST https://devmind-agent.onrender.com/agent/analyze-repo \
  -H "Content-Type: application/json" \
  -d '{"repo_url": "https://github.com/owner/repo"}'
```

**Response:**
```json
{
  "repo": "owner/repo",
  "files_analyzed": 8,
  "intelligence_layer": "Microsoft Foundry IQ — Azure AI Inference (gpt-4o)",
  "pipeline": ["Step 1: GitHub API", "Step 2: Groq/Llama", "Step 3: Cross-reference", "Step 4: Foundry IQ"],
  "file_analyses": [...],
  "cross_reference_insights": "...",
  "project_health_report": "## OVERALL HEALTH SCORE: 72/100\n..."
}
```

## Requirements

```
fastapi
uvicorn
pydantic
python-dotenv
requests
groq
azure-ai-inference
azure-core
```

## Built By

Allen Stivanson Christian | Patent Holder  — 2nd year AI & Data Science student, A.D. Patel Institute of Technology, India

**Microsoft Agents League Hackathon 2026**
Track: Reasoning Agents | Microsoft IQ: Foundry IQ | Target Awards: Best Reasoning Agent, Best Use of IQ Tools, Top Student Award
