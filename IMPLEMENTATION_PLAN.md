# Job Seek Agent - Implementation Plan

## Requirements Summary
- **Tech Stack**: Python
- **Job Access**: Browser automation (Playwright)
- **CV Input**: PDF/Word file upload
- **Report Delivery**: Save to local folder
- **Search Trigger**: Manual (CLI command)
- **Analysis**: Skills match %, experience alignment, salary comparison, location suitability, AI recommendations, full description comparison, 0-100 match score

## Architecture Overview
The agent will have three main components:
1. **CV Parser** - Extract text/data from uploaded CV (PDF/Word)
2. **Job Scraper** - Use Playwright to browse seek.com and collect job listings
3. **Analysis Engine** - Use LLM (Claude/GPT) to analyze jobs against CV and generate match scores
4. **Report Generator** - Create markdown report with results

## Implementation Steps

### Phase 1: Project Setup (Parallel Steps 1-3)
1. Initialize Python project structure with `pyproject.toml` / `requirements.txt`
2. Set up dependency management:
   - `playwright` - browser automation
   - `python-pptx` / `pdf2image` + `pytesseract` OR `pymupdf` - PDF/Word parsing
   - `python-docx` - Word file parsing
   - `google-generativeai` - Google Gemini API for CV analysis (free tier available)
   - `anthropic` or `openai` - Alternative LLM APIs
   - `pydantic` - data validation
   - Testing/linting tools
3. Create project structure: `src/`, `config/`, `input/`, `output/`, `tests/`

### Phase 2: Core Job Scraping (Steps 4-6)
4. Build **JobScraper class** using Playwright:
   - Accept `window` parameter (24h, week, month) to filter jobs by posting date
   - Open Playwright browser instance
   - Navigate to https://nz.seek.com
   - Search for jobs with date filters applied
   - Extract: job title, company, description, salary, location, URL, date_posted
   - Return list of Job objects (dataclass with title, company, description, salary_range, location, url, date_posted)
   - Handle pagination to collect multiple pages
   - Filter out jobs posted outside the specified window

5. Create **SeekNavigator** module:
   - Implement date filtering logic (last 24 hours, last 7 days, last 30 days)
   - Handle Seek's date filter UI or post-process results to filter by window
   - Login/authentication handling if needed
   - Error handling for network issues
   - Save raw job data to JSON for debugging

6. Build CLI entry point:
   - Command: `python agent.py search --pages 5 --window 24h` 
   - Outputs job listings to `output/raw_jobs.json`

### Phase 3: CV Parsing (Steps 7-8)
7. Build **CVParser class**:
   - Support PDF (use PyMuPDF or pdfplumber) and Word (python-docx)
   - Auto-detect and load CV from designated `input/cv/` folder
   - Extract: name, contact, skills, experience, education, summary
   - Return CV object (dataclass with structured fields)
   - Handle errors gracefully for corrupted/unusual formats
   - Support single CV file (error if multiple found, skip if none found)

8. Create **CLI integration**:
   - Command: `python agent.py full-run --pages 5` (auto-loads CV from input/cv/)
   - Command: `python agent.py analyze --jobs output/raw_jobs.json` (auto-loads CV)
   - No explicit file path needed—app scans `input/cv/` folder automatically

### Phase 4: Analysis & Matching (Steps 9-11)
9. Build **JobMatcher class** using LLM:
   - Takes CV data and job listing
   - Prompt template for Claude/GPT to analyze:
     - Skills match percentage
     - Experience level alignment
     - Salary expectation fit
     - Location suitability
     - Overall 0-100 match score
     - AI-generated recommendations (fit, concerns, next steps)
   - Batch API calls to reduce latency
   - Return MatchResult dataclass

10. Create **LLMAnalyzer module**:
    - Wrapper around Anthropic/OpenAI API
    - Structured output (JSON mode if available)
    - Error handling and retries
    - Token usage tracking

11. Implement **matching orchestration**:
    - Load CV from cache
    - Load scraped jobs
    - Run all jobs through matcher (with batching)
    - Collect all MatchResults

### Phase 5: Report Generation (Step 12-13)
12. Build **ReportGenerator class**:
    - **Filter jobs by match score >= 85** (only high-quality matches shown)
    - Sort remaining jobs by match score (descending)
    - Create markdown structure:
      - Summary (total jobs scraped, jobs meeting threshold, average score of filtered jobs, date)
      - Detailed listings per job with match breakdown (sorted by score)
      - Recommendations section
    - Save to `output/job_report_{timestamp}.md`

13. Create **report styling**:
    - Use tables for job summaries
    - Highlight best matches with badges/emojis
    - Include links back to job postings
    - Color-coded match scores if supported
    - Add note showing filter applied (e.g., "Showing 15 of 87 jobs with match score ≥ 85%")

### Phase 6: CLI & Integration (Steps 14-15)
14. Build **main CLI interface** (`agent.py`):
    - **Default command**: `python agent.py` runs `full-run --pages 2 --window 24h` automatically
    - Command: `python agent.py search --pages 5 --window week --keywords "data scientist"`
    - Command: `python agent.py analyze --jobs output/raw_jobs.json` (auto-loads CV from input/cv/)
    - Command: `python agent.py full-run --pages 5 --window month` (searches + analyzes, auto-loads CV)
    - Scraping window parameter `--window` with options: `24h` (default), `week`, `month`
    - Add logging and progress indicators

15. Add **configuration management**:
    - `config.yaml` for defaults (search filters, API keys, output paths)
    - Environment variable support for API keys
    - Validation of config on startup

### Phase 7: Testing & Documentation (Steps 16-17)
16. Create **unit tests**:
    - CV parser (test PDF/Word parsing)
    - Job scraper (mock Playwright for testing)
    - LLM matcher (mock LLM responses)
    - Report generator (check markdown format)

17. Write **documentation**:
    - README with setup instructions
    - API key setup guide (Anthropic/OpenAI)
    - Usage examples
    - Configuration reference

## Relevant Files to Create
- `src/job_scraper.py` — Playwright-based job listing collector
- `src/cv_parser.py` — PDF/Word CV extraction
- `src/job_matcher.py` — LLM-based job-to-CV matching
- `src/report_generator.py` — Markdown report creation
- `src/llm_analyzer.py` — Anthropic/OpenAI wrapper
- `src/models.py` — Pydantic dataclasses (Job, CV, MatchResult, etc.)
- `src/config.py` — Configuration management
- `agent.py` — Main CLI entry point
- `pyproject.toml` — Python project dependencies
- `config.yaml` — Default configuration
- `tests/` — Unit tests for all modules
- `README.md` — Setup and usage guide

## Verification Steps
1. Test CV parsing with sample PDFs/Word docs
2. Verify Playwright can navigate seek.com and extract job data
3. Validate LLM API calls return structured match results
4. Generate sample markdown report and verify formatting
5. Test full pipeline: upload CV → scrape jobs → generate report
6. Verify reports save correctly to `output/` folder
7. Check CLI commands work as documented

## Decisions
- **Language**: Python selected (ideal for scraping + AI analysis)
- **Browser Automation**: Playwright chosen (lightweight, reliable, cross-browser)
- **LLM Choice**: Google Gemini recommended (free tier available), with Anthropic Claude and OpenAI as alternatives
- **Data Storage**: JSON for raw scraped data, markdown for reports (no database initially)
- **Report Format**: Markdown chosen for readability and Git-friendliness
- **Default CLI Behavior**: `python agent.py` → automatically runs `full-run --pages 2 --window 24h`
- **Report Filtering**: Only display jobs with match score ≥ 85% (focuses on high-quality matches only)
- **Scraping Window**: `--window` parameter with options: `24h` (default), `week`, `month` to filter jobs by posting date
- **Scope Inclusions**: 
  - Job scraping with date-range filtering and pagination
  - PDF & Word CV support with auto-discovery from `input/cv/` folder
  - Comprehensive matching analysis with AI recommendations
  - Batch LLM calls for efficiency
  - Report filtering by match score threshold
- **Scope Exclusions** (for future):
  - Email delivery (save to folder only)
  - Scheduled runs (manual trigger only)
  - Database persistence
  - Web UI/API server

## Further Considerations
1. **API Credentials**: How should Anthropic/OpenAI API keys be managed? 
   - Recommendation: Use `.env` file (added to `.gitignore`) or environment variables

2. **Seek.com Terms of Service**: Browser automation compliance
   - Recommendation: Add delays between requests, respect robots.txt, include user-agent headers

3. **CV Storage**: CVs stored in `input/cv/` folder (auto-discovered by parser)
   - User simply pastes CV file into `input/cv/` folder
   - App scans folder and loads single CV automatically
   - Error handling: warn if multiple CVs found, error if none found
   - Add `input/cv/` to `.gitignore` for privacy
