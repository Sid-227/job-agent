# job-agent

A CLI tool that generates a tailored cover letter for any job posting URL using Claude AI.

It scrapes the job description, runs a structured fit analysis against your resume, then writes a concise, human-sounding cover letter in two sequential AI steps.

## Prerequisites

- Python 3.10 or higher
- An [Anthropic API key](https://console.anthropic.com/)

## Setup

**1. Install dependencies**

```bash
pip install -r requirements.txt
```

**2. Set your API key**

```bash
# macOS / Linux
export ANTHROPIC_API_KEY=sk-ant-...

# Windows (Command Prompt)
set ANTHROPIC_API_KEY=sk-ant-...

# Windows (PowerShell)
$env:ANTHROPIC_API_KEY="sk-ant-..."
```

**3. Create your resume file**

Create a plain text file named `resume.txt` in the same directory and paste in your resume content. Plain text works best — no formatting required.

```
resume.txt
```

## Usage

```bash
python apply_agent.py --url <JOB_POSTING_URL>
```

**Example:**

```bash
python apply_agent.py --url https://example.com/jobs/senior-engineer-123
```

## What it does

1. Loads your `resume.txt`
2. Scrapes the job posting at the given URL
3. Calls Claude (`claude-sonnet-4-6`) to produce a **fit analysis** with:
   - `matched_skills` — resume strengths that align with the role
   - `missing_skills` — honest gaps the job requires but you lack
   - `recommended_angle` — a strategic narrative to bridge those gaps
4. Prints the fit analysis JSON to the console
5. Calls Claude again to write a **cover letter** (max 300 words) using the recommended angle
6. Saves the letter to `cover_letter_output.md`

## Output

| Output | Description |
|--------|-------------|
| Console | Fit analysis JSON (matched skills, gaps, strategy) |
| `cover_letter_output.md` | The final cover letter, ready to copy |

## Notes

- The fit analysis is intentionally critical. Gaps are not minimized — this gives you honest signal before applying.
- The cover letter will never include experience not present in your resume.
- Re-run with a different `--url` to generate a new letter; the output file is overwritten each time.
- Some job boards block scrapers. If the scraped text looks wrong, try a direct link to the job description page rather than a search results page.
