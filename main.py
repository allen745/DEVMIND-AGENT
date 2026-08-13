from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import os
import base64
import requests
from groq import Groq
from azure.ai.inference import ChatCompletionsClient
from azure.ai.inference.models import SystemMessage, UserMessage
from azure.core.credentials import AzureKeyCredential
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(
    title="DevMind AI",
    description="AI-powered developer tools — Microsoft Agents League Hackathon 2026",
    version="2.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def serve_frontend():
    return FileResponse("index.html")


# Groq client — fast per-file analysis (Steps 2 & 3) and Foundry fallback (Step 4)
# Allow boot without GROQ_API_KEY so /health works; tools will error clearly if missing.
_groq_api_key = os.getenv("GROQ_API_KEY")
groq_client = Groq(api_key=_groq_api_key) if _groq_api_key else None

# Retired GitHub Models endpoint (returns 404 as of July 30, 2026)
_RETIRED_GITHUB_MODELS_ENDPOINT = "https://models.inference.ai.azure.com"


def _create_foundry_client():
    """Build a Microsoft Foundry / Azure AI Inference client when configured.

    GitHub Models (`models.inference.ai.azure.com`) was retired on July 30, 2026.
    Use a real Azure AI Foundry deployment instead:

      AZURE_AI_CHAT_ENDPOINT  — e.g. https://<resource>.services.ai.azure.com/models
      AZURE_AI_CHAT_KEY       — Foundry / Azure AI API key
      AZURE_AI_MODEL          — deployment / model name (default: gpt-4o)
    """
    endpoint = (
        os.getenv("AZURE_AI_CHAT_ENDPOINT")
        or os.getenv("AZURE_INFERENCE_ENDPOINT")
        or os.getenv("FOUNDRY_ENDPOINT")
        or ""
    ).strip().rstrip("/")

    key = (
        os.getenv("AZURE_AI_CHAT_KEY")
        or os.getenv("AZURE_INFERENCE_CREDENTIAL")
        or os.getenv("AZURE_AI_API_KEY")
        or os.getenv("FOUNDRY_API_KEY")
        or ""
    ).strip()

    model = (
        os.getenv("AZURE_AI_MODEL")
        or os.getenv("FOUNDRY_MODEL")
        or "gpt-4o"
    ).strip()

    # Never use the retired GitHub Models endpoint — it always 404s now.
    if not endpoint or not key or endpoint.startswith(_RETIRED_GITHUB_MODELS_ENDPOINT):
        return None, None

    return (
        ChatCompletionsClient(
            endpoint=endpoint,
            credential=AzureKeyCredential(key),
        ),
        model,
    )


foundry_client, foundry_model = _create_foundry_client()


@app.get("/health")
def health():
    """Lightweight health check for Render / uptime probes."""
    return {
        "status": "ok",
        "groq_configured": bool(os.getenv("GROQ_API_KEY")),
        "foundry_configured": foundry_client is not None,
        "version": app.version,
    }


def _require_groq():
    if groq_client is None:
        raise RuntimeError(
            "GROQ_API_KEY is not set. Add it in the Render Environment tab and redeploy."
        )


class CodeInput(BaseModel):
    code: str
    language: str = "python"


@app.post("/review")
def review_code(input: CodeInput):
    _require_groq()
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{
            "role": "user",
            "content": f"Review this {input.language} code. Find bugs, security issues and give a score out of 100:\n\n{input.code}"
        }]
    )
    return {"review": response.choices[0].message.content}


class BugInput(BaseModel):
    error: str
    code: str = ""
    language: str = "python"


@app.post("/bughunt")
def hunt_bug(input: BugInput):
    _require_groq()
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{
            "role": "user",
            "content": f"I got this error in my {input.language} code:\n\nError: {input.error}\n\nCode: {input.code}\n\nExplain why this bug occurred and provide the fixed code."
        }]
    )
    return {"solution": response.choices[0].message.content}


class DocInput(BaseModel):
    code: str
    doc_type: str = "readme"
    language: str = "python"


@app.post("/devdocs")
def generate_docs(input: DocInput):
    _require_groq()
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{
            "role": "user",
            "content": f"Generate a {input.doc_type} for this {input.language} code:\n\n{input.code}"
        }]
    )
    return {"documentation": response.choices[0].message.content}


class ComplexityInput(BaseModel):
    code: str
    language: str = "python"


@app.post("/complexity")
def analyze_complexity(input: ComplexityInput):
    _require_groq()
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{
            "role": "user",
            "content": f"""Analyze the time and space complexity of this {input.language} code:

{input.code}

Provide:
1. Time Complexity (Big O notation)
2. Space Complexity (Big O notation)
3. Why this complexity?
4. How to optimize it?
5. Optimized version of the code"""
        }]
    )
    return {"complexity": response.choices[0].message.content}


class CommitInput(BaseModel):
    code: str
    language: str = "python"


@app.post("/commit")
def generate_commit(input: CommitInput):
    _require_groq()
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{
            "role": "user",
            "content": f"""Analyze this {input.language} code and generate:
1. A concise git commit message (conventional commits format)
2. A detailed description
3. Type of change (feat/fix/refactor/docs/test)

Code:
{input.code}

Format:
Type:
Commit:
Description:"""
        }]
    )
    return {"commit": response.choices[0].message.content}


class RepoInput(BaseModel):
    repo_url: str
    github_token: str = ""


def parse_github_repo(repo_url: str):
    """Parse owner/repo from a GitHub URL or shorthand."""
    cleaned = repo_url.strip()
    if "github.com/" not in cleaned:
        return None, None, "Invalid GitHub URL. Use format: https://github.com/owner/repo"

    path = cleaned.split("github.com/")[-1]
    path = path.split("?")[0].split("#")[0].strip("/")
    parts = [p for p in path.split("/") if p]

    if len(parts) < 2:
        return None, None, "Invalid GitHub URL format"

    owner = parts[0]
    repo = parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]

    return owner, repo, None


def get_repo_files(owner: str, repo: str, token: str = "") -> list:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "DevMind-AI"
    }

    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        # Get repository
        repo_api_url = f"https://api.github.com/repos/{owner}/{repo}"
        repo_res = requests.get(repo_api_url, headers=headers, timeout=30)

        print("REPO STATUS:", repo_res.status_code)

        if repo_res.status_code == 404:
            print(repo_res.text)
            return {"error": f"Repository not found: {owner}/{repo}. Check the URL or make sure the repo is public."}

        if repo_res.status_code == 401:
            print(repo_res.text)
            return {"error": "GitHub authentication failed. Check GITHUB_TOKEN."}

        if repo_res.status_code == 403:
            print(repo_res.text)
            return {"error": "GitHub API rate limit or access denied. Set GITHUB_TOKEN for higher limits."}

        if repo_res.status_code != 200:
            print(repo_res.text)
            return {"error": f"GitHub API error ({repo_res.status_code}) while fetching repository."}

        default_branch = repo_res.json().get("default_branch", "main")
        print("DEFAULT BRANCH:", default_branch)

        # Get full tree
        tree_url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{default_branch}?recursive=1"
        tree_res = requests.get(tree_url, headers=headers, timeout=30)

        print("TREE STATUS:", tree_res.status_code)

        if tree_res.status_code != 200:
            print(tree_res.text)
            return {"error": f"Could not fetch repository file tree for {owner}/{repo}."}

        tree = tree_res.json().get("tree", [])

        print("TREE ITEMS:", len(tree))

        allowed_extensions = (
            ".py",
            ".js",
            ".jsx",
            ".ts",
            ".tsx",
            ".java",
            ".cpp",
            ".c",
            ".html",
            ".css",
        )

        code_files = []

        for item in tree:
            if item.get("type") != "blob":
                continue

            path = item.get("path", "")

            if path.lower().endswith(allowed_extensions):
                code_files.append(path)

        print("CODE FILES:", code_files)

        files_content = []

        for path in code_files[:20]:
            content_url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
            content_res = requests.get(content_url, headers=headers, timeout=30)

            print(f"FETCHING {path}:", content_res.status_code)

            if content_res.status_code != 200:
                continue

            data = content_res.json()

            try:
                content = base64.b64decode(
                    data["content"]
                ).decode("utf-8", errors="ignore")

                files_content.append({
                    "path": path,
                    "content": content[:3000]
                })

            except Exception as e:
                print("DECODE ERROR:", path, str(e))

        print("FILES RETURNED:", len(files_content))

        if not files_content:
            return {"error": f"No supported code files found in {owner}/{repo}."}

        return files_content

    except Exception as e:
        print("GET_REPO_FILES ERROR:", str(e))
        return {"error": f"Failed to fetch repository files: {str(e)}"}


def analyze_file(file_path: str, content: str) -> str:
    """Step 2: Analyze a single file for bugs, security issues, and code quality."""
    _require_groq()
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{
            "role": "user",
            "content": f"""Analyze this file: {file_path}

Code:
{content}

Provide a concise analysis:
1. Purpose of this file
2. Bugs or errors found
3. Security issues
4. Code quality issues
5. Severity: Critical / High / Medium / Low

Max 200 words."""
        }],
        max_tokens=400
    )
    return response.choices[0].message.content


def cross_reference_issues(file_analyses: list) -> str:
    """Step 3: Cross-reference all file analyses to find systemic patterns.

    This is the ACTUAL Step 3 that was missing from the original — it finds
    issues that span multiple files, not just individual file problems.
    """
    _require_groq()
    all_analyses = "\n\n".join([
        f"FILE: {a['path']}\n{a['analysis']}"
        for a in file_analyses
    ])

    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{
            "role": "user",
            "content": f"""You are a senior engineer performing cross-file codebase analysis.

Individual file analyses:
{all_analyses}

Identify only what spans multiple files:
1. RECURRING PATTERNS — Same issues appearing in multiple files (systemic)
2. CROSS-FILE DEPENDENCIES — Files that affect each other's behavior
3. INCONSISTENCIES — Different coding styles or naming across the codebase
4. SYSTEMIC SECURITY RISKS — Vulnerabilities that affect multiple files
5. ARCHITECTURE CONCERNS — High-level structural problems

Max 200 words. Focus on cross-file patterns only, not individual file issues."""
        }],
        max_tokens=500
    )
    return response.choices[0].message.content


_REPORT_SYSTEM_PROMPT = """You are DevMind AI Agent — an elite code intelligence system powered by Microsoft Foundry IQ.
Your role: deliver grounded, structured, actionable project health reports.
Always cite specific file names when referencing issues. Avoid generic advice."""


def _build_report_user_prompt(repo_name: str, analyses_text: str, cross_ref: str) -> str:
    return f"""Repository: {repo_name}

=== INDIVIDUAL FILE ANALYSES (Steps 2) ===
{analyses_text}

=== CROSS-FILE PATTERN ANALYSIS (Step 3) ===
{cross_ref}

Generate a comprehensive Project Health Report.
Use EXACTLY these markdown headings (##) and keep each section short and scannable:

## OVERALL HEALTH SCORE
Score: [0-100]/100
One sentence explaining the score.

## EXECUTIVE SUMMARY
3-4 sentences on the overall state of the codebase.

## CRITICAL ISSUES
- **Issue:** ... | **File(s):** ... | **Why critical:** ...
(Use "None found." if empty.)

## HIGH PRIORITY ISSUES
- **Issue:** ... | **File(s):** ...
(Use "None found." if empty.)

## SECURITY VULNERABILITIES
- **Vulnerability:** ... | **Severity:** Critical/High/Medium/Low | **File(s):** ...
(Use "None found." if empty.)

## CODE QUALITY OBSERVATIONS
- Observation with specific file references

## ARCHITECTURE OVERVIEW
- How the codebase is structured and key patterns observed

## TOP 5 RECOMMENDED ACTIONS
1. Action — expected impact
2. Action — expected impact
3. Action — expected impact
4. Action — expected impact
5. Action — expected impact

Rules:
- Be specific and cite file names
- Prefer bullet lists over long paragraphs
- Avoid generic advice
- Do not invent issues that are not supported by the analyses above"""


def _generate_report_with_foundry(repo_name: str, analyses_text: str, cross_ref: str) -> str:
    response = foundry_client.complete(
        messages=[
            SystemMessage(content=_REPORT_SYSTEM_PROMPT),
            UserMessage(content=_build_report_user_prompt(repo_name, analyses_text, cross_ref)),
        ],
        model=foundry_model,
        max_tokens=1500,
    )
    return response.choices[0].message.content


def _generate_report_with_groq(repo_name: str, analyses_text: str, cross_ref: str) -> str:
    """Fallback synthesis when Azure AI Foundry is not configured or unavailable."""
    _require_groq()
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": _REPORT_SYSTEM_PROMPT},
            {"role": "user", "content": _build_report_user_prompt(repo_name, analyses_text, cross_ref)},
        ],
        max_tokens=1500,
    )
    return response.choices[0].message.content


def generate_final_report(repo_name: str, file_analyses: list, cross_ref: str) -> tuple:
    """Step 4: Generate unified Project Health Report via Microsoft Foundry IQ.

    Prefers Azure AI Foundry when AZURE_AI_CHAT_ENDPOINT + AZURE_AI_CHAT_KEY are set.
    Falls back to Groq if Foundry is missing or fails (GitHub Models was retired).
    Returns (report_text, synthesis_engine_label).
    """
    analyses_text = "\n\n".join([
        f"File: {a['path']}\n{a['analysis']}"
        for a in file_analyses
    ])

    if foundry_client is not None:
        try:
            report = _generate_report_with_foundry(repo_name, analyses_text, cross_ref)
            return (
                report,
                f"Microsoft Foundry IQ — Azure AI Inference ({foundry_model})",
            )
        except Exception as e:
            print("FOUNDRY ERROR (falling back to Groq):", str(e))

    report = _generate_report_with_groq(repo_name, analyses_text, cross_ref)
    return (
        report,
        "Groq / Llama-3.3-70b (synthesis fallback)",
    )


@app.post("/agent/analyze-repo")
def analyze_repo(input: RepoInput):
    """
    DevMind AI Agent — Multi-step Repository Intelligence

    Step 1: Parse GitHub URL and fetch all code files (GitHub API)
    Step 2: Analyze each file individually (Groq / Llama-3.3-70b) — fast parallel reasoning
    Step 3: Cross-reference issues across all files (Groq / Llama-3.3-70b) — pattern detection
    Step 4: Generate unified Project Health Report (Microsoft Foundry IQ / GPT-4o, with Groq fallback)

    Track: Reasoning Agents — Microsoft Agents League Hackathon 2026
    Microsoft IQ Layer: Foundry IQ via Azure AI Inference
    """
    try:
        # Step 1: Parse GitHub URL
        owner, repo, parse_error = parse_github_repo(input.repo_url)
        if parse_error:
            return {"error": parse_error}

        repo_name = f"{owner}/{repo}"

        # Step 1: Fetch code files via GitHub API
        token = input.github_token.strip() or os.getenv("GITHUB_TOKEN", "")
        print("TOKEN EXISTS:", bool(token))
        files = get_repo_files(owner, repo, token)
        print("FILES FOUND:", 0 if isinstance(files, dict) else len(files))

        if isinstance(files, dict) and files.get("error"):
            return {
                "error": files["error"],
                "repo": repo_name,
                "owner": owner,
                "repository": repo,
            }

        # Step 2: Analyze each file individually (fast Groq inference)
        file_analyses = []
        for file in files:
            analysis = analyze_file(file['path'], file['content'])
            file_analyses.append({
                "path": file['path'],
                "analysis": analysis
            })

        # Step 3: Cross-reference issues across all files
        cross_ref = cross_reference_issues(file_analyses)

        # Step 4: Synthesize final report via Microsoft Foundry IQ (or Groq fallback)
        final_report, intelligence_layer = generate_final_report(
            repo_name, file_analyses, cross_ref
        )

        pipeline = [
            "Step 1: GitHub API — fetched code files",
            "Step 2: Groq / Llama-3.3-70b — per-file analysis",
            "Step 3: Groq / Llama-3.3-70b — cross-file pattern detection",
        ]
        if intelligence_layer.startswith("Microsoft Foundry"):
            pipeline.append("Step 4: Microsoft Foundry IQ — grounded synthesis")
        else:
            pipeline.append("Step 4: Groq / Llama-3.3-70b — synthesis (Foundry fallback)")

        return {
            "repo": repo_name,
            "files_analyzed": len(files),
            "intelligence_layer": intelligence_layer,
            "pipeline": pipeline,
            "file_analyses": file_analyses,
            "cross_reference_insights": cross_ref,
            "project_health_report": final_report,
            "powered_by": "DevMind AI Agent — Microsoft Agents League Hackathon 2026"
        }

    except Exception as e:
        print("ANALYZE_REPO ERROR:", str(e))
        message = str(e)
        if "Not Found" in message:
            return {
                "error": (
                    "Agent error: Microsoft Foundry / model endpoint returned Not Found. "
                    "GitHub Models was retired on July 30, 2026. "
                    "Set AZURE_AI_CHAT_ENDPOINT and AZURE_AI_CHAT_KEY to a Foundry deployment, "
                    "or ensure GROQ_API_KEY is set for the fallback synthesizer."
                )
            }
        return {"error": f"Agent error: {message}"}
