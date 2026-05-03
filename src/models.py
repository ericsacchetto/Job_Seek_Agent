"""Data models for Job Seek Agent."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field, ConfigDict


# ============================================================================
# Job Models
# ============================================================================

@dataclass
class Job:
    """Represents a job listing from seek.com."""
    
    title: str
    company: str
    description: str
    salary_range: Optional[str] = None
    location: str = ""
    url: str = ""
    date_posted: Optional[datetime] = None
    job_id: Optional[str] = None
    employment_type: Optional[str] = None
    
    def __hash__(self):
        """Make Job hashable based on URL."""
        return hash(self.url) if self.url else hash((self.title, self.company))
    
    def __eq__(self, other):
        """Compare jobs by URL."""
        if not isinstance(other, Job):
            return False
        return self.url == other.url if self.url else False


# ============================================================================
# CV Models
# ============================================================================

@dataclass
class CVSkill:
    """Represents a skill from the CV."""
    name: str
    proficiency: Optional[str] = None  # e.g., "expert", "intermediate", "beginner"
    years: Optional[float] = None


@dataclass
class CVExperience:
    """Represents work experience from the CV."""
    job_title: str
    company: str
    duration: Optional[str] = None
    description: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None


@dataclass
class CVEducation:
    """Represents education from the CV."""
    degree: str
    institution: str
    field: Optional[str] = None
    graduation_year: Optional[str] = None


@dataclass
class CV:
    """Represents parsed CV data."""
    name: str
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    summary: Optional[str] = None
    skills: List[CVSkill] = field(default_factory=list)
    experience: List[CVExperience] = field(default_factory=list)
    education: List[CVEducation] = field(default_factory=list)
    raw_text: Optional[str] = None  # Full extracted text
    file_path: Optional[str] = None
    parsed_at: datetime = field(default_factory=datetime.now)


# ============================================================================
# Match Result Models
# ============================================================================

class SkillMatch(BaseModel):
    """Skill match analysis between job and CV."""
    skill_name: str
    found_in_cv: bool
    importance_to_job: str = Field(default="medium", description="low, medium, high")
    match_confidence: float = Field(default=0.0, ge=0, le=100)


class MatchBreakdown(BaseModel):
    """Detailed breakdown of job-to-CV match."""
    skills_match_percentage: float = Field(default=0.0, ge=0, le=100)
    skills_matched: List[SkillMatch] = Field(default_factory=list)
    skills_missing: List[SkillMatch] = Field(default_factory=list)
    
    experience_alignment: float = Field(default=0.0, ge=0, le=100)
    experience_assessment: str = ""
    
    salary_fit: float = Field(default=0.0, ge=0, le=100)
    salary_assessment: str = ""
    
    location_fit: float = Field(default=0.0, ge=0, le=100)
    location_assessment: str = ""


class MatchRecommendation(BaseModel):
    """AI-generated recommendation for the job match."""
    fit_summary: str = ""
    key_strengths: List[str] = Field(default_factory=list)
    areas_of_concern: List[str] = Field(default_factory=list)
    next_steps: List[str] = Field(default_factory=list)
    apply_recommendation: str = Field(default="consider", description="highly_recommended, recommended, consider, not_recommended")


class JobMatchResult(BaseModel):
    """Complete match analysis for a job against CV."""
    job: Job
    match_score: float = Field(default=0.0, ge=0, le=100, description="Overall match score 0-100")
    breakdown: MatchBreakdown = Field(default_factory=MatchBreakdown)
    recommendation: MatchRecommendation = Field(default_factory=MatchRecommendation)
    analysis_timestamp: datetime = Field(default_factory=datetime.now)
    
    model_config = ConfigDict(arbitrary_types_allowed=True)


# ============================================================================
# Configuration Models
# ============================================================================

class SearchConfig(BaseModel):
    """Job search configuration."""
    url: str = "https://nz.seek.com/"
    default_pages: int = 2
    default_window: str = "31"  # 1-31 (days), 24h, week, month
    keywords: str = ""
    location: str = ""
    job_type: str = ""


class ScrapingConfig(BaseModel):
    """Scraping behavior configuration."""
    request_delay: float = 2
    timeout: int = 30
    headless: bool = True
    verify_ssl: bool = True


class CVConfig(BaseModel):
    """CV parsing configuration."""
    input_folder: str = "input/cv/"
    supported_formats: List[str] = Field(default_factory=lambda: [".pdf", ".docx", ".doc"])


class AnalysisConfig(BaseModel):
    """Analysis configuration."""
    match_score_threshold: int = 85
    batch_size: int = 5
    include_recommendations: bool = True
    salary_expectation: Optional[int] = None
    max_description_length: int = 2000


class LLMConfig(BaseModel):
    """LLM configuration."""
    provider: str = "gemini"  # gemini, anthropic, openai, ollama
    model: str = "gemini-2.0-flash"
    temperature: float = 0.7
    max_tokens: int = 1024
    # Ollama-specific settings
    ollama_base_url: str = "http://localhost:11434"  # Default Ollama base URL


class OutputConfig(BaseModel):
    """Output configuration."""
    folder: str = "output/"
    format: str = "markdown"
    include_raw_jobs: bool = True


class LoggingConfig(BaseModel):
    """Logging configuration."""
    level: str = "INFO"
    file: str = "job_seek_agent.log"
    console: bool = True


class APIConfig(BaseModel):
    """API configuration."""
    request_timeout: int = 30
    max_retries: int = 3
    retry_delay: int = 5


class Config(BaseModel):
    """Main configuration model."""
    search: SearchConfig = Field(default_factory=SearchConfig)
    scraping: ScrapingConfig = Field(default_factory=ScrapingConfig)
    cv: CVConfig = Field(default_factory=CVConfig)
    analysis: AnalysisConfig = Field(default_factory=AnalysisConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    api: APIConfig = Field(default_factory=APIConfig)
