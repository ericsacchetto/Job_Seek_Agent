#!/usr/bin/env python
"""Debug script to test Ollama analysis."""

from src.llm_analyzer import LLMAnalyzer
from src.models import CV, Job, CVSkill

# Create test CV and Job
cv = CV(
    name='Test User',
    contact_email='test@example.com',
    contact_phone='123456789',
    skills=[CVSkill(name='Testing'), CVSkill(name='Automation')]
)
job = Job(
    title='Test Job',
    company='Test Company',
    location='Auckland',
    url='http://test.com',
    description='We are looking for a test engineer with experience in automated testing and quality assurance.'
)

# Try to analyze
print("Testing Ollama analysis...")
analyzer = LLMAnalyzer()
result = analyzer.analyze_job_match(cv, job)
print("\n=== RESULT ===")
import json
print(json.dumps(result, indent=2))
