"""Job matcher to analyze jobs against CV using LLM."""

from typing import List, Optional
from datetime import datetime

from loguru import logger
from pydantic import ValidationError

from src.models import CV, Job, JobMatchResult, MatchBreakdown, SkillMatch, MatchRecommendation
from src.llm_analyzer import LLMAnalyzer
from src.config import get_config


class JobMatcher:
    """Matches jobs against CV using LLM analysis."""
    
    def __init__(self, cv: CV, config=None):
        """Initialize job matcher.
        
        Args:
            cv: Parsed CV data
            config: Configuration object (uses default if not provided)
        """
        self.cv = cv
        self.config = config or get_config()
        self.llm_analyzer = LLMAnalyzer(config)
        self.results: List[JobMatchResult] = []
    
    def match_job(self, job: Job) -> Optional[JobMatchResult]:
        """Analyze a single job and return match result.
        
        Args:
            job: Job listing to match
            
        Returns:
            JobMatchResult with match analysis
        """
        try:
            logger.debug(f"Matching job: {job.title} at {job.company}")
            
            # Get LLM analysis
            analysis = self.llm_analyzer.analyze_job_match(self.cv, job)
            
            # Build MatchResult from analysis
            match_result = self._build_match_result(job, analysis)
            
            return match_result
        
        except Exception as e:
            logger.error(f"Error matching job {job.title}: {e}")
            return None
    
    def match_jobs(self, jobs: List[Job], batch_analysis: bool = True) -> List[JobMatchResult]:
        """Analyze multiple jobs.
        
        Args:
            jobs: List of jobs to match
            batch_analysis: If True, uses batch analysis with rate limiting
            
        Returns:
            List of JobMatchResult objects
        """
        logger.info(f"Starting job matching for {len(jobs)} jobs")
        
        if batch_analysis:
            # Use batch analysis for efficiency
            analyses = self.llm_analyzer.batch_analyze(self.cv, jobs)
            
            for i, (job, analysis) in enumerate(zip(jobs, analyses)):
                try:
                    match_result = self._build_match_result(job, analysis)
                    self.results.append(match_result)
                except Exception as e:
                    logger.warning(f"Error building match result for job {i + 1}: {e}")
        else:
            # Analyze one by one
            for i, job in enumerate(jobs):
                logger.debug(f"Matching job {i + 1}/{len(jobs)}: {job.title}")
                match_result = self.match_job(job)
                if match_result:
                    self.results.append(match_result)
        
        logger.info(f"Job matching complete: {len(self.results)}/{len(jobs)} jobs matched")
        return self.results
    
    def _build_match_result(self, job: Job, analysis: dict) -> JobMatchResult:
        """Build JobMatchResult from LLM analysis.
        
        Args:
            job: Job listing
            analysis: Analysis dictionary from LLM
            
        Returns:
            JobMatchResult object
        """
        try:
            # Extract scores
            match_score = analysis.get("match_score", 50)
            
            # Build skill matches
            skills_matched = [
                SkillMatch(
                    skill_name=skill,
                    found_in_cv=True,
                    importance_to_job="high",
                    match_confidence=80
                )
                for skill in analysis.get("skills_matched", [])
            ]
            
            skills_missing = [
                SkillMatch(
                    skill_name=skill,
                    found_in_cv=False,
                    importance_to_job="high",
                    match_confidence=80
                )
                for skill in analysis.get("skills_missing", [])
            ]
            
            # Build breakdown
            breakdown = MatchBreakdown(
                skills_match_percentage=analysis.get("skills_match_percentage", 50),
                skills_matched=skills_matched,
                skills_missing=skills_missing,
                experience_alignment=analysis.get("experience_alignment", 50),
                experience_assessment=analysis.get("experience_assessment", ""),
                salary_fit=analysis.get("salary_fit", 50),
                salary_assessment=analysis.get("salary_assessment", ""),
                location_fit=analysis.get("location_fit", 50),
                location_assessment=analysis.get("location_assessment", ""),
            )
            
            # Build recommendation
            recommendation = MatchRecommendation(
                fit_summary=analysis.get("fit_summary", ""),
                key_strengths=analysis.get("key_strengths", []),
                areas_of_concern=analysis.get("areas_of_concern", []),
                next_steps=analysis.get("next_steps", []),
                apply_recommendation=analysis.get("apply_recommendation", "consider"),
            )
            
            # Build and return result
            result = JobMatchResult(
                job=job,
                match_score=match_score,
                breakdown=breakdown,
                recommendation=recommendation,
                analysis_timestamp=datetime.now()
            )
            
            logger.debug(f"Built match result for {job.title}: score={match_score}")
            return result
        
        except (KeyError, ValidationError) as e:
            logger.warning(f"Error building match result: {e}")
            # Return default result
            return JobMatchResult(
                job=job,
                match_score=50,
                breakdown=MatchBreakdown(),
                recommendation=MatchRecommendation(),
            )
    
    def get_top_matches(self, threshold: Optional[int] = None, limit: Optional[int] = None) -> List[JobMatchResult]:
        """Get top matching jobs.
        
        Args:
            threshold: Minimum match score to include (defaults to config value)
            limit: Maximum number of results (None = unlimited)
            
        Returns:
            List of JobMatchResult sorted by match score (descending)
        """
        if threshold is None:
            threshold = self.config.analysis.match_score_threshold
        
        # Filter by threshold
        filtered = [r for r in self.results if r.match_score >= threshold]
        
        # Sort by match score descending
        filtered.sort(key=lambda r: r.match_score, reverse=True)
        
        # Limit results
        if limit:
            filtered = filtered[:limit]
        
        logger.info(f"Found {len(filtered)} jobs with match score >= {threshold}")
        
        return filtered
    
    def get_summary_stats(self) -> dict:
        """Get summary statistics for all matches.
        
        Returns:
            Dictionary with summary stats
        """
        if not self.results:
            return {
                "total_jobs": 0,
                "average_score": 0,
                "highest_score": 0,
                "lowest_score": 0,
                "jobs_above_threshold": 0,
            }
        
        scores = [r.match_score for r in self.results]
        threshold = self.config.analysis.match_score_threshold
        
        return {
            "total_jobs": len(self.results),
            "average_score": sum(scores) / len(scores),
            "highest_score": max(scores),
            "lowest_score": min(scores),
            "jobs_above_threshold": len([s for s in scores if s >= threshold]),
        }
