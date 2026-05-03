# Job Seek Agent

![Version](https://img.shields.io/badge/version-0.1.0-blue.svg)
![Python](https://img.shields.io/badge/python-3.9+-blue.svg)
![Status](https://img.shields.io/badge/status-Core_Implementation_Complete-success.svg)

An AI-powered agent that automatically searches for jobs on seek.com (NZ), analyzes them against your CV using Claude AI, and generates a comprehensive markdown report with job recommendations.

## Features

- 🔍 **Automated Job Scraping** - Browser automation using Playwright to scrape jobs from seek.com
- 📄 **CV Parsing** - Supports PDF and Word documents, auto-discovered from `input/cv/` folder
- 🤖 **AI-Powered Matching** - Uses Claude AI to analyze job-to-CV compatibility
- 📊 **Match Scoring** - Comprehensive 0-100 score with breakdown of:
  - Skills match percentage
  - Experience level alignment
  - Salary fit analysis
  - Location suitability
  - AI-generated recommendations
- 📋 **Smart Filtering** - Reports only show jobs with match score ≥ 85%
- 🎯 **Flexible Scraping** - Filter jobs by posting window (last 24hrs, week, or month)
- ⚡ **Easy to Use** - Simple CLI with sensible defaults

## Quick Start

### Installation

1. Clone the repository and navigate to the directory:
```bash
cd Job_Seek_Agent
```

2. Install dependencies:
```bash
pip install -e ".[dev]"
```

3. Set up Playwright browsers:
```bash
playwright install chromium
```

4. Create a `.env` file with your API key:
```bash
ANTHROPIC_API_KEY=your_api_key_here
```

5. Place your CV (PDF or Word) in the `input/cv/` folder

### Usage

**Run a full search and analysis (default):**
```bash
python agent.py
```
This scrapes 2 pages of jobs from the last 24 hours and generates a report.

**Custom parameters:**
```bash
python agent.py full-run --pages 5 --window week
```

**Search only (without analysis):**
```bash
python agent.py search --pages 10 --window month
```

**Analyze previously scraped jobs:**
```bash
python agent.py analyze --jobs output/raw_jobs.json
```

## Project Structure

```
Job_Seek_Agent/
├── src/
│   ├── job_scraper.py       # Playwright-based job scraping
│   ├── cv_parser.py         # PDF/Word CV parsing
│   ├── job_matcher.py       # Job-to-CV matching logic
│   ├── llm_analyzer.py      # Claude/OpenAI API wrapper
│   ├── report_generator.py  # Markdown report creation
│   ├── models.py            # Pydantic dataclasses
│   └── config.py            # Configuration management
├── config/
│   └── config.yaml          # Configuration defaults
├── input/
│   └── cv/                  # Place your CV here (PDF or Word)
├── output/
│   ├── raw_jobs.json        # Raw scraped job data
│   └── job_report_*.md      # Generated reports
├── tests/                   # Pytest unit test suite
│   ├── conftest.py          # Shared mock data and fixtures
│   ├── test_cv_parser.py    # Tests for regex and data extraction
│   └── test_report_generator.py # Tests for threshold filtering and markdown formatting
├── agent.py                 # Main CLI entry point
├── pyproject.toml           # Project dependencies
└── README.md                # This file
```

## Configuration

Edit `config.yaml` to customize:
- Default search parameters
- Job filtering criteria
- Output paths
- API settings

## API Keys

### Google Gemini (Recommended - Free Tier Available)

1. Get your API key from [makersuite.google.com/app/apikey](https://makersuite.google.com/app/apikey)
2. Add to `.env`:
```
GEMINI_API_KEY=your_key_here
```

### Anthropic Claude (Alternative)

1. Get your API key from [console.anthropic.com](https://console.anthropic.com)
2. Add to `.env`:
```
ANTHROPIC_API_KEY=your_key_here
```

### OpenAI (Alternative)

1. Get your API key from [platform.openai.com](https://platform.openai.com)
2. Add to `.env`:
```
OPENAI_API_KEY=your_key_here
```

## Report Output

Reports are saved to `output/job_report_YYYY-MM-DD_HHmmss.md` with:
- Summary of search results and filters applied
- Jobs sorted by match score (descending)
- Detailed match breakdown per job
- AI-generated recommendations
- Direct links to job postings

## Development

### Running Tests

The project includes a robust `pytest` suite that uses mock fixtures (`conftest.py`). This allows tests to run completely offline, instantly, and without requiring actual browser automation or valid LLM API keys.

```bash
pytest
pytest --cov=src --cov-report=html  # With coverage report
```

### Code Formatting

```bash
black src/ tests/
isort src/ tests/
flake8 src/ tests/
```

### Type Checking

```bash
mypy src/
```

## Terms of Service

This tool respects seek.com's terms of service by:
- Adding request delays to avoid overwhelming servers
- Including proper user-agent headers
- Limiting concurrent requests
- Honoring robots.txt guidelines

## Privacy & Security

- Your CV is stored locally in `input/cv/` and never uploaded
- API keys are managed via `.env` file (never committed to Git)
- Raw job data is stored locally in `output/`
- All processing happens on your machine

## Troubleshooting

### No CV found
Ensure you place your CV (PDF or Word) in the `input/cv/` folder. The app expects exactly one CV file.

### Playwright issues
Reinstall Playwright browsers:
```bash
playwright install chromium
```

### API errors
Check your `.env` file and verify your API key is valid and has sufficient credits/quota.

## Future Enhancements

- Email report delivery
- Scheduled job searches
- Database persistence for historical analysis
- Web UI for easier interaction
- Job comparison tool
- Resume optimization suggestions

## License

MIT

## Support

For issues or feature requests, please open an issue or contact the maintainers.
