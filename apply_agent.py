"""
apply_agent.py — AI-powered job application cover letter generator.

Usage:
    python apply_agent.py --url <JOB_POSTING_URL>
    python apply_agent.py --text <PATH_TO_JOB_DESCRIPTION_FILE>

Requires:
    - ANTHROPIC_API_KEY environment variable
    - resume.txt in the current directory
"""

import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel
import anthropic


# ---------------------------------------------------------------------------
# Pydantic model
# ---------------------------------------------------------------------------

class FitAnalysis(BaseModel):
    matched_skills: list[str]
    missing_skills: list[str]
    recommended_angle: str


# ---------------------------------------------------------------------------
# Spinner (loading indicator)
# ---------------------------------------------------------------------------

class Spinner:
    """Thread-based terminal spinner used as a context manager."""

    FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def __init__(self, message: str = ""):
        self.message = message
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def _spin(self) -> None:
        i = 0
        while not self._stop_event.is_set():
            frame = self.FRAMES[i % len(self.FRAMES)]
            sys.stdout.write(f"\r{frame} {self.message}")
            sys.stdout.flush()
            time.sleep(0.1)
            i += 1
        # Clear the spinner line
        sys.stdout.write("\r" + " " * (len(self.message) + 3) + "\r")
        sys.stdout.flush()

    def __enter__(self) -> "Spinner":
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join()


# ---------------------------------------------------------------------------
# Core functions
# ---------------------------------------------------------------------------

def scrape_job(url: str) -> str:
    """Fetch a job posting URL and return cleaned readable text."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
    except requests.HTTPError as exc:
        print(f"Error: HTTP {exc.response.status_code} when fetching job URL.")
        sys.exit(1)
    except requests.RequestException as exc:
        print(f"Error fetching job URL: {exc}")
        sys.exit(1)

    soup = BeautifulSoup(response.text, "html.parser")

    # Remove elements that add noise
    for tag in soup(["script", "style", "nav", "header", "footer", "noscript"]):
        tag.decompose()

    raw_text = soup.get_text(separator="\n")
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    return "\n".join(lines)


def read_resume() -> str:
    """Read resume.txt from the current working directory."""
    path = Path("resume.txt")
    if not path.exists():
        print("Error: resume.txt not found in the current directory.")
        print("Please create resume.txt with your resume content before running.")
        sys.exit(1)
    return path.read_text(encoding="utf-8")


def analyze_fit(resume_text: str, job_text: str) -> FitAnalysis:
    """
    Call Claude to perform a structured fit analysis between the resume
    and the job posting. Uses tool_use to guarantee structured output.
    """
    client = anthropic.Anthropic()

    tool_definition = {
        "name": "submit_fit_analysis",
        "description": (
            "Submit a structured analysis of how well the candidate's resume "
            "matches the job posting."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "matched_skills": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Skills and experiences from the resume that directly "
                        "match requirements in the job posting."
                    ),
                },
                "missing_skills": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Skills, qualifications, or experiences the job requires "
                        "that are absent or clearly weak in the resume. "
                        "Be highly critical — do not minimize gaps."
                    ),
                },
                "recommended_angle": {
                    "type": "string",
                    "description": (
                        "A strategic narrative angle for the cover letter. "
                        "Explain how the candidate's real experience can be "
                        "framed to bridge the identified gaps. "
                        "Be specific — reference actual resume content."
                    ),
                },
            },
            "required": ["matched_skills", "missing_skills", "recommended_angle"],
        },
    }

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        tools=[tool_definition],
        tool_choice={"type": "tool", "name": "submit_fit_analysis"},
        system=(
            "You are a brutally honest career coach and talent analyst. "
            "Your job is to assess a candidate's resume against a job posting "
            "with no sugar-coating. Identify genuine skill gaps critically. "
            "Then craft a strategic recommended_angle that honestly frames "
            "the candidate's real experience to address those gaps. "
            "Never invent skills or experiences that are not present."
        ),
        messages=[
            {
                "role": "user",
                "content": (
                    f"RESUME:\n{resume_text}\n\n"
                    f"JOB POSTING:\n{job_text}\n\n"
                    "Analyze the fit between this resume and the job posting."
                ),
            }
        ],
    )

    tool_use_block = next(
        block for block in response.content if block.type == "tool_use"
    )
    return FitAnalysis(**tool_use_block.input)


def generate_letter(
    resume_text: str,
    job_text: str,
    fit_analysis: FitAnalysis,
) -> str:
    """
    Call Claude to write a tailored cover letter based on the fit analysis.
    """
    client = anthropic.Anthropic()

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=(
            "You are an expert cover letter writer. Your output must read like "
            "a well-spoken, confident human wrote it — not an AI. "
            "Follow these rules strictly:\n"
            "- No em dashes (—) anywhere in the letter\n"
            "- No hyphens used as stylistic pauses\n"
            "- No 'it's not X — it's Y' or similar constructions\n"
            "- No bullet points or lists\n"
            "- No overly formal transitions such as 'Furthermore,' 'Moreover,' "
            "'In conclusion,' 'It is worth noting,' or 'I am writing to express'\n"
            "- Write in plain, direct prose with natural sentence rhythm\n"
            "- Never hallucinate experience that is not in the resume\n"
            "- Be specific, not generic — reference actual details from the resume\n"
            "- Maximum 300 words total"
        ),
        messages=[
            {
                "role": "user",
                "content": (
                    f"RESUME:\n{resume_text}\n\n"
                    f"JOB POSTING:\n{job_text}\n\n"
                    f"FIT ANALYSIS:\n{fit_analysis.model_dump_json(indent=2)}\n\n"
                    "Write a professional cover letter following these requirements:\n"
                    "1. Start with 'Dear Hiring Manager,' or a named salutation\n"
                    "2. Follow the recommended_angle strategy from the fit analysis exactly\n"
                    "3. Stay under 300 words\n"
                    "4. Do not include a date, address, or subject line\n"
                    "5. End with a confident closing like 'Best regards,' followed by [Your Name]"
                ),
            }
        ],
    )

    return response.content[0].text


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a tailored cover letter from a job posting.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python apply_agent.py --url https://example.com/jobs/123\n"
            "  python apply_agent.py --text job_description.txt"
        ),
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url", help="URL of the job posting to scrape")
    source.add_argument("--text", metavar="FILE", help="Path to a plain text file containing the job description")
    args = parser.parse_args()

    # Guard: API key must be set
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Error: ANTHROPIC_API_KEY environment variable is not set.")
        sys.exit(1)

    # Step 1: Read resume
    resume_text = read_resume()
    print("Resume loaded.")

    # Step 2: Load job description
    if args.url:
        with Spinner("Scraping job posting..."):
            job_text = scrape_job(args.url)
        print(f"Job posting scraped ({len(job_text):,} characters).")
    else:
        job_path = Path(args.text)
        if not job_path.exists():
            print(f"Error: job description file not found: {args.text}")
            sys.exit(1)
        job_text = job_path.read_text(encoding="utf-8")
        print(f"Job description loaded from {job_path} ({len(job_text):,} characters).")

    # Step 3: Analyze fit
    with Spinner("Analyzing fit with Claude..."):
        fit_analysis = analyze_fit(resume_text, job_text)

    print("\n--- FIT ANALYSIS ---")
    print(fit_analysis.model_dump_json(indent=2))
    print("--------------------\n")

    # Step 4: Generate cover letter
    with Spinner("Generating cover letter..."):
        cover_letter = generate_letter(resume_text, job_text, fit_analysis)

    # Step 5: Save output
    output_path = Path("cover_letter_output.md")
    output_path.write_text(cover_letter, encoding="utf-8")
    print(f"Cover letter saved to {output_path.resolve()}")


if __name__ == "__main__":
    main()
