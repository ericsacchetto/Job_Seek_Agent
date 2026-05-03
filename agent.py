#!/usr/bin/env python
"""Job Seek Agent - CLI entry point."""

import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import click
from loguru import logger
from rich.console import Console
from rich.panel import Panel

from src.config import get_config_manager, get_config, get_api_key
from src.job_scraper import JobScraper, SeekNavigator
from src.cv_parser import CVParser
from src.job_matcher import JobMatcher
from src.report_generator import ReportGenerator
from src.models import Config

console = Console()

# Route raw logs to file to keep CLI clean
logger.remove()
logger.add(
    "job_seek_agent.log",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}",
    level="DEBUG"
)


@click.group(invoke_without_command=True)
@click.pass_context
def cli(ctx):
    """Job Seek Agent - AI-powered job search and matching system.
    
    Default behavior: Run 'full-run' using parameters from config.yaml if no command specified.
    """
    if ctx.invoked_subcommand is None:
        # Default behavior: run full-run with config defaults
        ctx.invoke(full_run, pages=None, window=None, keywords=None, location=None, job_type=None, filter=False)


@cli.command()
@click.option('--pages', '-p', type=int, default=None, help='Number of pages to scrape (default: from config)')
@click.option('--window', '-w', type=str, default=None, 
              help='Job posting window (e.g., 1-31 for days, 24h, week)')
@click.option('--keywords', '-k', type=str, default=None, help='Search keywords (default: from config)')
@click.option('--location', '-l', type=str, default=None, help='Location filter')
@click.option('--job-type', '-t', type=str, default=None, help='Job type filter (default: from config)')
def search(pages: int, window: str, keywords: Optional[str], location: Optional[str], job_type: Optional[str]):
    """Search for jobs on seek.com without analysis.
    
    Examples:
        python agent.py search
        python agent.py search --pages 5 --keywords "python engineer"
        python agent.py search --pages 10 --window week --keywords "data scientist"
    """
    try:
        logger.info("=" * 60)
        logger.info("JOB SEARCH STARTED")
        logger.info("=" * 60)
        
        config = get_config()
        
        # Use defaults from config if not overridden
        if pages is None:
            pages = config.search.default_pages
        if window is None:
            window = config.search.default_window
        if keywords is None:
            keywords = config.search.keywords if config.search.keywords else None
        if not location:
            location = config.search.location if config.search.location else None
        if not job_type:
            job_type = config.search.job_type if config.search.job_type else None
        
        with JobScraper(config) as scraper:
            logger.info(f"Scraping jobs from seek.com ({pages} pages, window: {window})")
            if keywords:
                logger.info(f"Keywords: {keywords}")
            if location:
                logger.info(f"Location: {location}")
            if job_type:
                logger.info(f"Job Type: {job_type}")
            
            jobs = scraper.scrape(
                pages=pages,
                window=window,
                keywords=keywords,
                location=location,
                job_type=job_type
            )
            
            logger.info(f"Scraped {len(jobs)} jobs successfully")
            
            # Save to JSON
            output_file = scraper.save_to_json()
            logger.info(f"Job data saved to: {output_file}")
        
        logger.info("=" * 60)
        logger.info(f"SEARCH COMPLETED - Found {len(jobs)} jobs")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"Search failed: {e}")
        sys.exit(1)


@cli.command()
@click.option('--jobs', '-j', type=str, required=True, help='Path to jobs JSON file')
@click.option('--filter', is_flag=True, help='Only include high-scoring matches in report (≥ threshold)')
def analyze(jobs: str, filter: bool):
    """Analyze previously scraped jobs against CV and generate report.
    
    Auto-loads CV from input/cv/ folder. Only one CV file should exist.
    Performs LLM-based job matching and generates a markdown report.
    
    Examples:
        python agent.py analyze --jobs output/raw_jobs.json
        python agent.py analyze --jobs output/raw_jobs.json --filter
    """
    try:
        logger.info("=" * 60)
        logger.info("JOB ANALYSIS STARTED")
        logger.info("=" * 60)
        
        config = get_config()
        
        # Step 1: Load CV
        logger.info("\n[STEP 1/4] Loading your CV...")
        cv_parser = CVParser(config)
        
        try:
            cv = cv_parser.parse()
            if cv is None:
                logger.error("Failed to load CV. Please ensure a CV file exists in input/cv/")
                sys.exit(1)
            logger.info(f"✓ CV loaded: {cv.name}")
            logger.info(f"  Email: {cv.contact_email}")
            logger.info(f"  Skills: {len(cv.skills)} found")
            logger.info(f"  Experience: {len(cv.experience)} entries")
        except ValueError as e:
            logger.error(f"CV loading error: {e}")
            sys.exit(1)
        
        # Step 2: Load jobs
        logger.info("\n[STEP 2/4] Loading jobs...")
        if not Path(jobs).exists():
            logger.error(f"File not found: {jobs}")
            sys.exit(1)
        
        from src.job_scraper import JobScraper
        jobs_list = JobScraper.load_from_json(jobs)
        total_jobs = len(jobs_list)
        logger.info(f"✓ Loaded {total_jobs} jobs")
        
        # Step 3: Analyze jobs with LLM
        logger.info("\n[STEP 3/4] Analyzing jobs with AI...")
        matcher = JobMatcher(cv, config)
        results = matcher.match_jobs(jobs_list, batch_analysis=True)
        
        # Get summary stats
        stats = matcher.get_summary_stats()
        top_matches = matcher.get_top_matches()
        
        logger.info(f"✓ Analysis complete!")
        logger.info(f"\nSummary Statistics:")
        logger.info(f"  Total jobs analyzed: {stats['total_jobs']}")
        logger.info(f"  Average match score: {stats['average_score']:.1f}%")
        logger.info(f"  Highest score: {stats['highest_score']:.0f}%")
        logger.info(f"  Jobs meeting threshold (≥{config.analysis.match_score_threshold}%): {stats['jobs_above_threshold']}")
        
        # Step 4: Generate report
        logger.info("\n[STEP 4/4] Generating report...")
        report_gen = ReportGenerator(cv, config)
        report_path = report_gen.generate_report(
            results,
            total_jobs,
            include_all=not filter
        )
        logger.info(f"✓ Report generated: {report_path}")
        
        if top_matches:
            logger.info(f"\n✓ Top {min(3, len(top_matches))} matches:")
            for i, result in enumerate(top_matches[:3], 1):
                logger.info(f"  {i}. {result.job.title} at {result.job.company} - Score: {result.match_score:.0f}%")
        
        logger.info("\n" + "=" * 60)
        logger.info("ANALYSIS COMPLETE")
        logger.info(f"Report saved to: {report_path}")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        import traceback
        logger.debug(traceback.format_exc())
        sys.exit(1)


@cli.command()
@click.option('--pages', '-p', type=int, default=None, help='Number of pages to scrape (default: from config)')
@click.option('--window', '-w', type=str, default=None,
              help='Job posting window (e.g., 1-31 for days, 24h, week)')
@click.option('--keywords', '-k', type=str, default=None, help='Search keywords (default: from config)')
@click.option('--location', '-l', type=str, default=None, help='Location filter')
@click.option('--job-type', '-t', type=str, default=None, help='Job type filter (default: from config)')
@click.option('--filter', is_flag=True, help='Only include high-scoring matches in report (≥ threshold)')
def full_run(pages: int, window: str, keywords: Optional[str], location: Optional[str], job_type: Optional[str], filter: bool):
    """Run complete pipeline: search jobs and analyze against CV.
    
    This is the default command when no subcommand is specified.
    Auto-loads CV from input/cv/ folder.
    
    Examples:
        python agent.py
        python agent.py full-run --pages 5 --window week
        python agent.py full-run --keywords "python engineer" --location "Auckland"
    """
    try:
        console.print(Panel.fit("FULL JOB SEARCH & ANALYSIS PIPELINE", style="bold blue"))
        
        config = get_config()
        
        # Use defaults from config if not overridden
        if pages is None:
            pages = config.search.default_pages
        if window is None:
            window = config.search.default_window
        if keywords is None:
            keywords = config.search.keywords if config.search.keywords else None
        if not location:
            location = config.search.location if config.search.location else None
        if not job_type:
            job_type = config.search.job_type if config.search.job_type else None
        
        # Step 1: Load CV
        console.print("\n[bold green]Step 1/4:[/bold green] Loading your CV...")
        cv_parser = CVParser(config)
        
        try:
            cv = cv_parser.parse()
            if cv is None:
                console.print("[bold red]✗ Failed to load CV. Please ensure a CV file exists in input/cv/[/bold red]")
                sys.exit(1)
            console.print(f"[green]✓ CV loaded: {cv.name}[/green]")
            console.print(f"  • Skills: {len(cv.skills)} found")
            console.print(f"  • Experience: {len(cv.experience)} entries")
        except ValueError as e:
            console.print(f"[bold red]✗ CV loading error: {e}[/bold red]")
            sys.exit(1)
        
        # Step 2: Search for jobs
        console.print("\n[bold green]Step 2/4:[/bold green] Searching for jobs on seek.com...")
        console.print(f"[dim]Parameters: pages={pages}, window={window}, keywords={keywords}[/dim]")
        
        with JobScraper(config) as scraper:
            jobs = scraper.scrape(
                pages=pages,
                window=window,
                keywords=keywords,
                location=location,
                job_type=job_type
            )
            
            console.print(f"[green]✓ Found {len(jobs)} jobs[/green]")
            
            # Save raw jobs
            output_file = scraper.save_to_json()
        
        # Step 3: Match jobs with CV
        console.print("\n[bold green]Step 3/4:[/bold green] Matching jobs with your CV using AI...")
        matcher = JobMatcher(cv, config)
        results = matcher.match_jobs(jobs, batch_analysis=True)
        
        # Get summary stats
        stats = matcher.get_summary_stats()
        top_matches = matcher.get_top_matches()
        
        console.print(f"\n[green]✓ Job matching complete![/green]")
        console.print(f"  • Total jobs analyzed: {stats['total_jobs']}")
        console.print(f"  • Average match score: {stats['average_score']:.1f}%")
        console.print(f"  • Highest score: {stats['highest_score']:.0f}%")
        console.print(f"  • Jobs meeting threshold: {stats['jobs_above_threshold']}")
        
        # Step 4: Generate report
        console.print("\n[bold green]Step 4/4:[/bold green] Generating report...")
        report_gen = ReportGenerator(cv, config)
        report_path = report_gen.generate_report(results, len(jobs), include_all=not filter)
        console.print(f"[green]✓ Report generated:[/green] {report_path}")
        
        if top_matches:
            console.print(f"\n[bold cyan]Top 3 Recommendations:[/bold cyan]")
            for i, result in enumerate(top_matches[:3], 1):
                console.print(f"  {i}. [bold]{result.job.title}[/bold] at {result.job.company}")
                console.print(f"     Score: [yellow]{result.match_score:.0f}%[/yellow] | Skills: {result.breakdown.skills_match_percentage:.0f}% | Experience: {result.breakdown.experience_alignment:.0f}%")
        else:
            console.print(f"[yellow]No jobs matched the threshold of {config.analysis.match_score_threshold}%[/yellow]")
        
        console.print("\n[bold blue]PIPELINE COMPLETE - Analysis and report generated![/bold blue]")
        
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        import traceback
        logger.debug(traceback.format_exc())
        sys.exit(1)


@cli.command()
def config_show():
    """Display current configuration."""
    config = get_config()
    
    logger.info("Current Configuration:")
    logger.info(f"  Provider: {config.llm.provider}")
    logger.info(f"  Model: {config.llm.model}")
    logger.info(f"  Default pages: {config.search.default_pages}")
    logger.info(f"  Default window: {config.search.default_window}")
    logger.info(f"  Match score threshold: {config.analysis.match_score_threshold}")
    logger.info(f"  Output folder: {config.output.folder}")


@cli.command()
def verify():
    """Verify configuration and API key."""
    try:
        all_passed = True
        logger.info("Verifying configuration...")
        
        # Load config
        config = get_config()
        logger.info(f"✓ Configuration loaded (provider: {config.llm.provider})")
        
        # Check API key
        api_key = get_api_key()
        masked_key = api_key[:8] + "..." + api_key[-4:] if len(api_key) > 12 else "***"
        logger.info(f"✓ API key found (masked: {masked_key})")
        
        # Test actual API connection
        from src.llm_analyzer import LLMAnalyzer
        analyzer = LLMAnalyzer(config)
        connection_ok, conn_msg = analyzer.test_connection()
        if connection_ok:
            if "rate-limited" in conn_msg:
                logger.warning(f"⚠ API connection successful, but: {conn_msg}")
            else:
                logger.info(f"✓ API connection successful! ({conn_msg})")
        else:
            logger.error(f"✗ API connection failed. {conn_msg}")
            all_passed = False

        # Check input folder
        cv_folder = Path(config.cv.input_folder)
        if cv_folder.exists():
            cv_files = list(cv_folder.glob('*.*'))
            logger.info(f"✓ CV folder exists ({len(cv_files)} files)")
            if len(cv_files) > 0:
                logger.info(f"  Found files: {[f.name for f in cv_files]}")
        else:
            logger.warning(f"⚠ CV folder does not exist: {cv_folder}")
        
        # Check output folder
        output_folder = Path(config.output.folder)
        logger.info(f"✓ Output folder: {output_folder}")
        
        if all_passed:
            logger.info("\n✓ All checks passed! Ready to run.")
        else:
            logger.error("\n✗ Some checks failed. Please resolve the issues above before running.")
            sys.exit(1)
        
    except Exception as e:
        logger.error(f"Verification failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    cli()
