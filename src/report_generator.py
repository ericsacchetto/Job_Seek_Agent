"""Report generator to create markdown reports from job matching results."""

from datetime import datetime
from pathlib import Path
from typing import List, Optional

from loguru import logger

from src.models import CV, JobMatchResult
from src.config import get_config


class ReportGenerator:
    """Generates markdown reports from job matching results."""
    
    def __init__(self, cv: CV, config=None):
        """Initialize report generator.
        
        Args:
            cv: Parsed CV data
            config: Configuration object (uses default if not provided)
        """
        self.cv = cv
        self.config = config or get_config()
        self.output_folder = Path(self.config.output.folder)
    
    def generate_report(
        self,
        results: List[JobMatchResult],
        total_jobs_scraped: int,
        output_path: Optional[str] = None,
        include_all: bool = False
    ) -> Path:
        """Generate a markdown report from job matching results.
        
        Args:
            results: List of JobMatchResult objects (should already be sorted by score)
            total_jobs_scraped: Total number of jobs scraped before filtering
            output_path: Output file path (auto-generated if not provided)
            include_all: If True, include all jobs; if False, filter by threshold
            
        Returns:
            Path to generated report
        """
        # Filter and sort results
        if include_all:
            filtered_results = sorted(results, key=lambda r: r.match_score, reverse=True)
            filtered_count = len(filtered_results)
        else:
            threshold = self.config.analysis.match_score_threshold
            filtered_results = [r for r in results if r.match_score >= threshold]
            filtered_results.sort(key=lambda r: r.match_score, reverse=True)
            filtered_count = len(filtered_results)
        
        logger.info(f"Generating report with {filtered_count} jobs (threshold: {self.config.analysis.match_score_threshold}%)")
        
        # Generate output path if not provided
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.output_folder / f"job_report_{timestamp}.md"
        else:
            output_path = Path(output_path)
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Build report content
        content = self._build_report_content(
            filtered_results,
            total_jobs_scraped,
            filtered_count,
            include_all
        )
        
        # Write report
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        logger.info(f"Report saved to: {output_path}")
        return output_path
    
    def _build_report_content(
        self,
        results: List[JobMatchResult],
        total_jobs_scraped: int,
        filtered_count: int,
        include_all: bool = False
    ) -> str:
        """Build the markdown report content.
        
        Args:
            results: Filtered and sorted job match results
            total_jobs_scraped: Total jobs before filtering
            filtered_count: Number of jobs after filtering
            
        Returns:
            Markdown report content
        """
        parts = []
        
        # Title
        parts.append(self._build_title())
        
        # Summary section
        parts.append(self._build_summary(results, total_jobs_scraped, filtered_count, include_all))
        
        # Results table
        if results:
            parts.append(self._build_results_table(results))
            
            # Detailed job listings
            parts.append(self._build_detailed_listings(results))
            
            # Top recommendations
            parts.append(self._build_recommendations(results))
        else:
            parts.append("\n## Results\n\nNo jobs matched the score threshold.\n")
        
        # Footer
        parts.append(self._build_footer())
        
        return "".join(parts)
    
    def _build_title(self) -> str:
        """Build report title section."""
        # Use CV file name if available, otherwise fall back to extracted name
        cv_display = Path(self.cv.file_path).name if self.cv.file_path else self.cv.name
        return f"""# Job Seek Agent - Analysis Report

**Generated**: {datetime.now().strftime('%B %d, %Y at %H:%M:%S')}  
**CV**: {cv_display}

---

"""
    
    def _build_summary(
        self,
        results: List[JobMatchResult],
        total_jobs_scraped: int,
        filtered_count: int,
        include_all: bool = False
    ) -> str:
        """Build summary statistics section."""
        threshold = self.config.analysis.match_score_threshold
        
        if results:
            avg_score = sum(r.match_score for r in results) / len(results)
            highest_score = max(r.match_score for r in results)
            lowest_score = min(r.match_score for r in results)
        else:
            avg_score = highest_score = lowest_score = 0
        
        pct_matched = (filtered_count / total_jobs_scraped * 100) if total_jobs_scraped > 0 else 0
        
        if include_all:
            summary = f"""## Summary

- **Total jobs scraped**: {total_jobs_scraped}
- **Total jobs analyzed**: **{filtered_count}**

### Match Score Statistics

- **Average score**: {avg_score:.1f}%
- **Highest score**: {highest_score:.0f}%
- **Lowest score**: {lowest_score:.0f}%

> **Note**: All analyzed jobs are shown below, regardless of match score.

"""
        else:
            summary = f"""## Summary

- **Total jobs scraped**: {total_jobs_scraped}
- **Jobs meeting threshold** (≥{threshold}%): **{filtered_count}**
- **Percentage of jobs matched**: {pct_matched:.1f}%

### Match Score Statistics

- **Average score** (for filtered jobs): {avg_score:.1f}%
- **Highest score**: {highest_score:.0f}%
- **Lowest score**: {lowest_score:.0f}%

> **Note**: Only jobs with match score ≥ {threshold}% are shown below.

"""
        return summary
    
    def _build_results_table(self, results: List[JobMatchResult]) -> str:
        """Build results summary table."""
        table = "\n## Job Listings\n\n"
        table += "| # | Position | Company | Location | Score | Skills | Experience | Salary | Apply |\n"
        table += "|---|----------|---------|----------|-------|--------|------------|--------|-------|\n"
        
        for i, result in enumerate(results, 1):
            score_badge = self._score_badge(result.match_score)
            skills = result.breakdown.skills_match_percentage
            exp = result.breakdown.experience_alignment
            salary = result.breakdown.salary_fit
            
            # Map recommendation to emoji
            rec_emoji = {
                "highly_recommended": "🎯",
                "recommended": "✅",
                "consider": "🤔",
                "not_recommended": "❌",
            }.get(result.recommendation.apply_recommendation, "•")
            
            company = result.job.company if result.job.company and result.job.company != "N/A" else "—"
            location = result.job.location if result.job.location else "—"
            
            table += f"| {i} | {result.job.title} | {company} | {location} | {score_badge} | {skills:.0f}% | {exp:.0f}% | {salary:.0f}% | {rec_emoji} |\n"
        
        table += "\n"
        return table
    
    def _build_detailed_listings(self, results: List[JobMatchResult]) -> str:
        """Build detailed job listings section."""
        details = "## Detailed Recommendations\n\n"
        
        for i, result in enumerate(results, 1):
            details += self._build_job_detail(result, i)
        
        return details
    
    def _build_job_detail(self, result: JobMatchResult, index: int) -> str:
        """Build detailed info for single job."""
        job = result.job
        breakdown = result.breakdown
        rec = result.recommendation
        
        # Header with score
        score_badge = self._score_badge(result.match_score)
        detail = f"""### {index}. {job.title}

**Company**: {job.company if job.company and job.company != "N/A" else "Not specified"}  
**Location**: {job.location if job.location else "Not specified"}  
**Salary**: {job.salary_range if job.salary_range else "Not specified"}  
**Match Score**: {score_badge} ({result.match_score:.0f}%)  

"""
        
        # Job URL
        if job.url:
            detail += f"[**View Job Posting →**]({job.url})\n\n"
        
        # Match breakdown
        detail += "#### Match Analysis\n\n"
        detail += f"- **Skills Match**: {breakdown.skills_match_percentage:.0f}%\n"
        detail += f"- **Experience Alignment**: {breakdown.experience_alignment:.0f}%\n"
        detail += f"- **Salary Fit**: {breakdown.salary_fit:.0f}%\n"
        detail += f"- **Location Fit**: {breakdown.location_fit:.0f}%\n"
        
        # Assessments
        if breakdown.experience_assessment:
            detail += f"\n**Experience Assessment**: {breakdown.experience_assessment}\n"
        
        if breakdown.salary_assessment:
            detail += f"\n**Salary Assessment**: {breakdown.salary_assessment}\n"
        
        if breakdown.location_assessment:
            detail += f"\n**Location Assessment**: {breakdown.location_assessment}\n"
        
        # Skills analysis
        if breakdown.skills_matched or breakdown.skills_missing:
            detail += "\n#### Skills Analysis\n\n"
            
            if breakdown.skills_matched:
                matched_names = [s.skill_name for s in breakdown.skills_matched]
                detail += f"**Matched Skills** ({len(matched_names)}):\n"
                detail += "```\n"
                detail += ", ".join(matched_names[:10])
                if len(matched_names) > 10:
                    detail += f", ... (+{len(matched_names) - 10} more)"
                detail += "\n```\n\n"
            
            if breakdown.skills_missing:
                missing_names = [s.skill_name for s in breakdown.skills_missing]
                detail += f"**Skills to Develop** ({len(missing_names)}):\n"
                detail += "```\n"
                detail += ", ".join(missing_names[:10])
                if len(missing_names) > 10:
                    detail += f", ... (+{len(missing_names) - 10} more)"
                detail += "\n```\n\n"
        
        # AI Recommendations
        detail += "#### AI Recommendations\n\n"
        detail += f"**Fit Summary**: {rec.fit_summary}\n\n"
        
        if rec.key_strengths:
            detail += "**Key Strengths**:\n"
            for strength in rec.key_strengths[:3]:
                detail += f"- {strength}\n"
            detail += "\n"
        
        if rec.areas_of_concern:
            detail += "**Areas to Address**:\n"
            for concern in rec.areas_of_concern[:3]:
                detail += f"- {concern}\n"
            detail += "\n"
        
        if rec.next_steps:
            detail += "**Next Steps**:\n"
            for step in rec.next_steps[:3]:
                detail += f"- {step}\n"
            detail += "\n"
        
        # Apply recommendation
        rec_text = {
            "highly_recommended": "🎯 HIGHLY RECOMMENDED",
            "recommended": "✅ RECOMMENDED",
            "consider": "🤔 CONSIDER",
            "not_recommended": "❌ NOT RECOMMENDED",
        }.get(rec.apply_recommendation, "• CONSIDER")
        
        detail += f"\n**Recommendation**: {rec_text}\n\n"
        detail += "---\n\n"
        
        return detail
    
    def _build_recommendations(self, results: List[JobMatchResult]) -> str:
        """Build top recommendations section."""
        recs = "## Top Recommendations\n\n"
        
        # Get top 3
        top_three = results[:3]
        
        for i, result in enumerate(top_three, 1):
            score = result.match_score
            rec = result.recommendation.apply_recommendation
            
            emoji = {
                "highly_recommended": "🎯",
                "recommended": "✅",
                "consider": "🤔",
            }.get(rec, "•")
            
            recs += f"{i}. {emoji} **{result.job.title}** at {result.job.company} — {score:.0f}% match\n"
            recs += f"   {result.recommendation.fit_summary}\n\n"
        
        return recs
    
    def _build_footer(self) -> str:
        """Build report footer."""
        footer = """---

## About This Report

This report was generated by **Job Seek Agent**, an AI-powered job search and analysis system.

**How to use this report**:
1. Review jobs sorted by match score (highest first)
2. Check the "Match Analysis" section for details on each component
3. Read the "AI Recommendations" for insights on strengths and areas to develop
4. Use the "Apply Recommendation" to prioritize which jobs to apply for

**Note**: All scores are calculated by analyzing your CV against the job description using AI. 
Higher scores indicate better alignment between your qualifications and job requirements.

---

*Generated on {timestamp}*
""".format(timestamp=datetime.now().strftime("%B %d, %Y at %H:%M:%S"))
        
        return footer
    
    @staticmethod
    def _score_badge(score: float) -> str:
        """Generate a score badge with color coding.
        
        Args:
            score: Match score (0-100)
            
        Returns:
            Formatted score badge string
        """
        if score >= 90:
            return "🟢 90+"
        elif score >= 80:
            return "🟡 80+"
        elif score >= 70:
            return "🟠 70+"
        elif score >= 60:
            return "🔴 60+"
        else:
            return "⚫ <60"
