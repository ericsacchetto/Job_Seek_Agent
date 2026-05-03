from src.report_generator import ReportGenerator
from src.models import JobMatchResult, Job, MatchBreakdown, MatchRecommendation


def test_generate_report_filtered(mock_cv, mock_config, mock_match_results):
    # Add a low-scoring job to the mock results
    mock_match_results.append(
        JobMatchResult(
            job=Job(title="Junior Developer", company="Startup", location="Auckland", description="Entry level", url="http://example.com/2"),
            match_score=70.0,
            breakdown=MatchBreakdown(skills_match_percentage=70, experience_alignment=60, salary_fit=80, location_fit=100),
            recommendation=MatchRecommendation(fit_summary="Okay fit.", apply_recommendation="consider")
        )
    )
    
    rg = ReportGenerator(mock_cv, mock_config)
    
    # Default threshold in config is 85. include_all=False means we filter.
    report_path = rg.generate_report(mock_match_results, total_jobs_scraped=10, include_all=False)
    
    assert report_path.exists()
    content = report_path.read_text(encoding='utf-8')
    
    # 95 score job should be present
    assert "Senior Developer" in content
    # 70 score job should NOT be present because it's < 85 threshold
    assert "Junior Developer" not in content


def test_generate_report_unfiltered(mock_cv, mock_config, mock_match_results):
    mock_match_results.append(
        JobMatchResult(
            job=Job(title="Junior Developer", company="Startup", location="Auckland", description="Entry level", url="http://example.com/2"),
            match_score=70.0,
            breakdown=MatchBreakdown(skills_match_percentage=70, experience_alignment=60, salary_fit=80, location_fit=100),
            recommendation=MatchRecommendation(fit_summary="Okay fit.", apply_recommendation="consider")
        )
    )
    
    rg = ReportGenerator(mock_cv, mock_config)
    
    report_path = rg.generate_report(mock_match_results, total_jobs_scraped=10, include_all=True)
    
    assert report_path.exists()
    content = report_path.read_text(encoding='utf-8')
    
    # Both jobs should be present because include_all=True bypasses the threshold filter
    assert "Senior Developer" in content
    assert "Junior Developer" in content