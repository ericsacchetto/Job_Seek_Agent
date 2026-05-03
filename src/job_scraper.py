"""Job scraper using Playwright to extract jobs from seek.com."""

import asyncio
import json
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional
from urllib.parse import urljoin, urlparse, parse_qs, quote

from loguru import logger
from playwright.async_api import async_playwright, Browser, Page, BrowserContext
from playwright.sync_api import sync_playwright, Page as SyncPage
from rich.progress import Progress, SpinnerColumn, TextColumn

from src.models import Job
from src.config import get_config


class SeekNavigator:
    """Handles Seek.com-specific navigation and filtering."""
    
    BASE_URL = "https://nz.seek.com"
    SEARCH_PATH = "/jobs"
    
    # Date window mappings to Seek parameters
    DATE_FILTERS = {
        "24h": "1",      # Last 24 hours
        "week": "7",     # Last 7 days
        "month": "30",   # Last 30 days
    }
    
    @staticmethod
    def get_search_url(
        pages: int = 1,
        window: str = "24h",
        keywords: Optional[str] = None,
        location: Optional[str] = None,
        job_type: Optional[str] = None
    ) -> str:
        """Build Seek search URL with parameters.
        
        Args:
            pages: Number of pages to scrape
            window: Date window (24h, week, month)
            keywords: Search keywords
            location: Location filter
            job_type: Job type (e.g., full-time, contract)
            
        Returns:
            Search URL for Seek.com
        """
        base_path = ""
        
        if keywords:
            kw_formatted = keywords.replace(' ', '-')
            base_path += f"/{quote(kw_formatted)}-jobs"
        else:
            base_path += "/jobs"
            
        if location:
            loc_formatted = location.replace(' ', '-')
            if not loc_formatted.startswith('in-'):
                loc_formatted = f"in-{loc_formatted}"
            base_path += f"/{quote(loc_formatted)}"
            
        if job_type:
            # Format to URL path style (e.g., "Full-time" -> "full-time")
            formatted_type = job_type.lower().replace(' ', '-').replace('/', '-')
            base_path += f"/{quote(formatted_type)}"
            
        url = f"{SeekNavigator.BASE_URL}{base_path}"
        params = []
        
        if keywords:
            params.append(f"keywords={quote(keywords)}")
        
        # Add date filter if valid
        if window in SeekNavigator.DATE_FILTERS:
            params.append(f"daterange={SeekNavigator.DATE_FILTERS[window]}")
        elif window.isdigit():
            params.append(f"daterange={window}")
        
        if params:
            url += "?" + "&".join(params)
        
        return url
    
    @staticmethod
    def get_next_page_url(current_url: str, page_num: int) -> str:
        """Generate next page URL.
        
        Args:
            current_url: Current page URL
            page_num: Page number
            
        Returns:
            URL for the specified page number
        """
        # Seek uses page parameter or we build pagination into URL
        if "page=" in current_url:
            return re.sub(r'page=\d+', f'page={page_num}', current_url)
        else:
            separator = "&" if "?" in current_url else "?"
            return f"{current_url}{separator}page={page_num}"
    
    @staticmethod
    def parse_date_posted(date_text: str) -> Optional[datetime]:
        """Parse date text from job listing.
        
        Args:
            date_text: Text like "Posted 2 days ago", "Posted today", etc.
            
        Returns:
            Parsed datetime or None
        """
        if not date_text:
            return None
        
        date_text = date_text.lower().strip()
        now = datetime.now()
        
        # Handle "Posted today"
        if "today" in date_text:
            return now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Handle "Posted yesterday"
        if "yesterday" in date_text:
            return (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Handle "Posted X days/hours ago"
        match = re.search(r'(\d+)\s+(day|hour|week|month)s? ago', date_text)
        if match:
            value = int(match.group(1))
            unit = match.group(2)
            
            if unit == "day":
                return now - timedelta(days=value)
            elif unit == "hour":
                return now - timedelta(hours=value)
            elif unit == "week":
                return now - timedelta(weeks=value)
            elif unit == "month":
                return now - timedelta(days=value * 30)
        
        return None


class JobScraper:
    """Scrapes job listings from seek.com using Playwright."""
    
    def __init__(self, config=None):
        """Initialize the job scraper.
        
        Args:
            config: Configuration object (uses default if not provided)
        """
        self.config = config or get_config()
        self.jobs: List[Job] = []
        self.page: Optional[SyncPage] = None
        self.browser = None
        self.context = None
        self.playwright = None
    
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
    
    def start_browser(self) -> None:
        """Start Playwright browser."""
        try:
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.launch(
                headless=self.config.scraping.headless
            )
            self.context = self.browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            )
            self.page = self.context.new_page()
            logger.info("Browser started successfully")
        except Exception as e:
            logger.error(f"Failed to start browser: {e}")
            raise
    
    def close(self) -> None:
        """Close browser and cleanup."""
        try:
            if self.page:
                self.page.close()
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
            logger.debug("Browser closed successfully")
        except Exception as e:
            logger.error(f"Error closing browser: {e}")
    
    def scrape(
        self,
        pages: int = 2,
        window: str = "24h",
        keywords: Optional[str] = None,
        location: Optional[str] = None,
        job_type: Optional[str] = None
    ) -> List[Job]:
        """Scrape job listings from Seek.com.
        
        Args:
            pages: Number of pages to scrape
            window: Date window to filter jobs (24h, week, month)
            keywords: Search keywords
            location: Location filter
            job_type: Job type filter
            
        Returns:
            List of Job objects
        """
        if not self.browser:
            self.start_browser()
        
        try:
            logger.info(f"Starting job scrape: pages={pages}, window={window}, keywords={keywords}, location={location}, type={job_type}")
            
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}")
            ) as progress:
                task = progress.add_task("[cyan]Navigating to Seek.com...", total=None)
                
                # Build initial search URL
                search_url = SeekNavigator.get_search_url(pages, window, keywords, location, job_type)
                self.page.goto(search_url, wait_until="networkidle", timeout=self.config.scraping.timeout * 1000)
                
                # Scrape each page
                for page_num in range(1, pages + 1):
                    progress.update(task, description=f"[cyan]Scraping page {page_num}/{pages}...")
                    
                    # Navigate to page if not first page
                    if page_num > 1:
                        page_url = SeekNavigator.get_next_page_url(search_url, page_num)
                        self.page.goto(page_url, wait_until="networkidle", timeout=self.config.scraping.timeout * 1000)
                    
                    # Extract jobs from current page
                    jobs_on_page = self._extract_jobs_from_page()
                    self.jobs.extend(jobs_on_page)
                    
                    # Add delay between pages to respect rate limits
                    if page_num < pages:
                        progress.update(task, description=f"[yellow]Waiting to respect site limits...")
                        time.sleep(self.config.scraping.request_delay)
                        
            # Remove duplicates
            self.jobs = list(set(self.jobs))
            
            # Fetch full descriptions
            if self.jobs:
                task2 = progress.add_task("[cyan]Fetching full job descriptions...", total=len(self.jobs))
                for idx, job in enumerate(self.jobs, 1):
                    if job.url:
                        try:
                            progress.update(task2, description=f"[cyan]Fetching: {job.title[:30]}...")

                            logger.debug(f"Fetching description {idx}/{len(self.jobs)}: {job.title}")
                            self.page.goto(job.url, wait_until="domcontentloaded", timeout=self.config.scraping.timeout * 1000)
                            
                            desc_elem = self.page.locator('[data-automation="jobAdDetails"]').first
                            if desc_elem.count() > 0:
                                job.description = desc_elem.inner_text().strip()
                            
                            type_elem = self.page.locator('[data-automation="job-detail-work-type"]').first
                            if type_elem.count() > 0:
                                job.employment_type = type_elem.text_content().strip()
                            
                            time.sleep(self.config.scraping.request_delay / 2) # Small delay
                        except Exception as e:
                            logger.warning(f"Failed to fetch full description for {job.url}: {e}")
                    progress.advance(task2)

            return self.jobs
        
        except Exception as e:
            logger.error(f"Error during scraping: {e}")
            raise
    
    def _extract_jobs_from_page(self) -> List[Job]:
        """Extract job listings from the current page.
        
        Returns:
            List of Job objects found on the page
        """
        jobs = []
        
        try:
            # Wait for job listings to load
            self.page.wait_for_selector('[data-testid="job"], .job-item, article', timeout=5000)
            
            # Try different selectors commonly used by Seek
            job_selectors = [
                'article[data-automation="normalJob"], article[data-automation="premiumJob"]',
                '[data-testid="job"]',
                '.job-item',
                'article',
            ]
            
            job_elements = None
            for selector in job_selectors:
                try:
                    job_elements = self.page.locator(selector).all()
                    if job_elements and len(job_elements) > 0:
                        logger.debug(f"Found {len(job_elements)} jobs using selector: {selector}")
                        break
                except Exception as e:
                    logger.debug(f"Selector {selector} failed: {e}")
                    continue
            
            if not job_elements:
                logger.warning("Could not find job elements on page")
                return jobs
            
            # Extract data from each job element
            for idx, element in enumerate(job_elements):
                try:
                    job = self._extract_job_data(element)
                    if job:
                        jobs.append(job)
                        logger.debug(f"Extracted job {idx + 1}: {job.title} at {job.company}")
                except Exception as e:
                    logger.warning(f"Failed to extract job {idx + 1}: {e}")
                    continue
            
            return jobs
        
        except Exception as e:
            logger.error(f"Error extracting jobs from page: {e}")
            return jobs
    
    def _extract_job_data(self, element) -> Optional[Job]:
        """Extract job data from a job element.
        
        Args:
            element: Playwright locator for a job element
            
        Returns:
            Job object or None if extraction failed
        """
        try:
            # Extract text content from element
            element_text = element.text_content()
            
            # Try to find title, company, and URL
            try:
                title_elem = element.locator('[data-automation="jobTitle"]').first
                if title_elem.count() == 0:
                    title_elem = element.locator('a[href*="/jobs/"]').first
                    
                if title_elem.count() > 0:
                    title = title_elem.text_content().strip()
                    url = title_elem.get_attribute('href') or ""
                    if url and not url.startswith('http'):
                        url = urljoin(SeekNavigator.BASE_URL, url)
                else:
                    title = "N/A"
                    url = ""
            except:
                title = "N/A"
                url = ""
            
            # Extract company name
            try:
                company_elem = element.locator('[data-automation="jobCompany"]').first
                if company_elem.count() == 0:
                    company_elem = element.locator('[data-testid="company"], .company, strong').first
                company = company_elem.text_content().strip() if company_elem.count() > 0 else "N/A"
            except:
                company = "N/A"
            
            # Extract location
            try:
                location_elem = element.locator('[data-automation="jobLocation"]').first
                if location_elem.count() == 0:
                    location_elem = element.locator('[data-testid="location"], .location, .job-location').first
                location = location_elem.text_content().strip() if location_elem.count() > 0 else ""
            except:
                location = ""
            
            # Extract salary if available
            try:
                salary_elem = element.locator('[data-automation="jobSalary"]').first
                if salary_elem.count() == 0:
                    salary_elem = element.locator('[data-testid="salary"], .salary, .job-salary').first
                salary_range = salary_elem.text_content().strip() if salary_elem.count() > 0 else None
            except:
                salary_range = None
            
            # Extract job description (full text or preview)
            description = element_text[:500] if element_text else ""
            
            # Extract date posted
            try:
                date_elem = element.locator('[data-testid="posted"], .date-posted, .posted-date').first
                if date_elem.count() > 0:
                    date_text = date_elem.text_content().strip()
                    date_posted = SeekNavigator.parse_date_posted(date_text)
                else:
                    date_posted = datetime.now()
            except:
                date_posted = datetime.now()
            
            # Create Job object
            job = Job(
                title=title,
                company=company,
                description=description,
                salary_range=salary_range,
                location=location,
                url=url,
                date_posted=date_posted
            )
            
            return job
        
        except Exception as e:
            logger.debug(f"Error extracting job data: {e}")
            return None
    
    def save_to_json(self, output_path: Optional[str] = None) -> Path:
        """Save scraped jobs to JSON file.
        
        Args:
            output_path: Output file path (defaults to output/raw_jobs.json)
            
        Returns:
            Path to saved file
        """
        if output_path is None:
            output_path = Path(self.config.output.folder) / "raw_jobs.json"
        else:
            output_path = Path(output_path)
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Convert jobs to dictionaries
        jobs_data = []
        for job in self.jobs:
            jobs_data.append({
                "title": job.title,
                "company": job.company,
                "description": job.description,
                "salary_range": job.salary_range,
                "location": job.location,
                "url": job.url,
                "date_posted": job.date_posted.isoformat() if job.date_posted else None,
                "employment_type": job.employment_type,
            })
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(jobs_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Saved {len(self.jobs)} jobs to {output_path}")
        return output_path
    
    @staticmethod
    def load_from_json(file_path: str) -> List[Job]:
        """Load jobs from JSON file.
        
        Args:
            file_path: Path to JSON file
            
        Returns:
            List of Job objects
        """
        jobs = []
        
        with open(file_path, 'r', encoding='utf-8') as f:
            jobs_data = json.load(f)
        
        for job_data in jobs_data:
            date_posted = None
            if job_data.get('date_posted'):
                try:
                    date_posted = datetime.fromisoformat(job_data['date_posted'])
                except:
                    pass
            
            job = Job(
                title=job_data.get('title', ''),
                company=job_data.get('company', ''),
                description=job_data.get('description', ''),
                salary_range=job_data.get('salary_range'),
                location=job_data.get('location', ''),
                url=job_data.get('url', ''),
                date_posted=date_posted,
                employment_type=job_data.get('employment_type'),
            )
            jobs.append(job)
        
        logger.info(f"Loaded {len(jobs)} jobs from {file_path}")
        return jobs
