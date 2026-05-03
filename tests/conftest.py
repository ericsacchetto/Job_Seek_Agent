import pytest
from pathlib import Path

from src.models import (
    Config, SearchConfig, OutputConfig, CVConfig,
    CV, Job, JobMatchResult, MatchBreakdown, MatchRecommendation
)


@pytest.fixture
def mock_config(tmp_path):
    """Provides a basic configuration with temporary paths."""
    config = Config()
    # Route outputs and inputs to a safe temp directory during tests
    config.output.folder = str(tmp_path / "output")
    config.cv.input_folder = str(tmp_path / "input" / "cv")
    
    (tmp_path / "output").mkdir(parents=True, exist_ok=True)
    (tmp_path / "input" / "cv").mkdir(parents=True, exist_ok=True)
    
    return config


@pytest.fixture
def mock_cv():
    """Provides a sample parsed CV."""
    return CV(
        name="Jane Doe",
        contact_email="jane.doe@example.com",
        contact_phone="0211234567",
        summary="A passionate software engineer.",
        file_path="mock_cv.pdf"
    )


@pytest.fixture
def mock_match_results():
    """Provides sample job match results with varying scores."""
    return [
        JobMatchResult(
            job=Job(title="Senior Developer", company="Tech Corp", location="Remote", description="A senior role", url="http://example.com/1"),
            match_score=95.0,
            breakdown=MatchBreakdown(skills_match_percentage=90, experience_alignment=95, salary_fit=80, location_fit=100),
            recommendation=MatchRecommendation(fit_summary="Great fit.", apply_recommendation="highly_recommended")
        )
    ]