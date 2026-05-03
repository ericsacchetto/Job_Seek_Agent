"""LLM Analyzer wrapper for API communication and structured analysis."""

import json
import time
from typing import Optional, Dict, Any, List, Tuple
import hashlib
from pathlib import Path

from loguru import logger
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn

from src.config import get_config, get_api_key
from src.models import CV, Job


class LLMAnalyzer:
    """Wrapper around LLM APIs (Gemini, Anthropic, OpenAI) for job analysis."""
    
    def __init__(self, config=None):
        """Initialize LLM analyzer.
        
        Args:
            config: Configuration object (uses default if not provided)
        """
        self.config = config or get_config()
        self.provider = self.config.llm.provider.lower()
        self.model = self.config.llm.model
        self.api_key = get_api_key()
        self.temperature = self.config.llm.temperature
        self.max_tokens = self.config.llm.max_tokens
        self.retry_count = 0
        self.max_retries = self.config.api.max_retries
        self.retry_delay = self.config.api.retry_delay
        self.cache_file = Path(self.config.output.folder) / "llm_cache.json"
        self.cache = self._load_cache()

    def _load_cache(self) -> dict:
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _save_cache(self) -> None:
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.cache_file, 'w', encoding='utf-8') as f:
            json.dump(self.cache, f, ensure_ascii=False, indent=2)
    
    def test_connection(self) -> Tuple[bool, str]:
        """Test API connection with a minimal prompt.
        
        Returns:
            Tuple of (success_boolean, status_message)
        """
        logger.debug(f"Testing connection to {self.provider} API...")
        try:
            if self.provider == "gemini":
                from google import genai
                from google.genai import types
                client = genai.Client(api_key=self.api_key)
                response = client.models.generate_content(
                    model=self.model,
                    contents="Say 'OK'",
                    config=types.GenerateContentConfig(max_output_tokens=5)
                )
                return bool(response.text), "Test prompt passed"
            
            elif self.provider == "anthropic":
                from anthropic import Anthropic
                client = Anthropic(api_key=self.api_key)
                message = client.messages.create(
                    model=self.model,
                    max_tokens=5,
                    messages=[{"role": "user", "content": "Say 'OK'"}]
                )
                return bool(message.content), "Test prompt passed"
                
            elif self.provider == "openai":
                from openai import OpenAI
                client = OpenAI(api_key=self.api_key)
                response = client.chat.completions.create(
                    model=self.model,
                    max_tokens=5,
                    messages=[{"role": "user", "content": "Say 'OK'"}]
                )
                return bool(response.choices), "Test prompt passed"
            
            elif self.provider == "ollama":
                import requests
                base_url = self.config.llm.ollama_base_url
                
                # First, test basic connectivity with tags endpoint (quick)
                try:
                    response = requests.get(
                        f"{base_url}/api/tags",
                        timeout=5
                    )
                    if response.status_code != 200:
                        return False, f"Ollama server returned {response.status_code}"
                    
                    # Check if model is available
                    tags_data = response.json()
                    available_models = [m.get("name", "").split(":")[0] for m in tags_data.get("models", [])]
                    model_name = self.model.split(":")[0]
                    
                    if model_name not in available_models:
                        return False, f"Model '{self.model}' not found on Ollama. Available: {available_models}"
                    
                except requests.exceptions.Timeout:
                    return False, "Ollama server is not responding (timeout on tags endpoint)"
                except Exception as e:
                    return False, f"Failed to connect to Ollama at {base_url}: {e}"
                
                # Then test with actual inference (longer timeout for model inference)
                try:
                    response = requests.post(
                        f"{base_url}/api/generate",
                        json={
                            "model": self.model,
                            "prompt": "Say 'OK'",
                            "stream": False,
                            "temperature": 0.1,
                        },
                        timeout=60  # 60 seconds for inference
                    )
                    if response.status_code == 200:
                        return True, f"Ollama connected successfully with model '{self.model}'"
                    else:
                        return False, f"Ollama inference failed: {response.status_code}"
                except requests.exceptions.Timeout:
                    return False, "Ollama inference timed out (model may be too slow or busy)"
                except Exception as e:
                    return False, f"Ollama inference error: {e}"
                
            return False, f"Unknown provider: {self.provider}"
        except Exception as e:
            error_str = str(e)
            if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str or "quota" in error_str.lower():
                return True, "API key is valid, but you are currently rate-limited."
            elif "401" in error_str or "403" in error_str or "unauthorized" in error_str.lower():
                return False, "API key is invalid or unauthorized."
            else:
                return False, f"Connection failed: {e}"

    def analyze_job_match(self, cv: CV, job: Job) -> Dict[str, Any]:
        """Analyze job-to-CV match using LLM.
        
        Args:
            cv: Parsed CV data
            job: Job listing data
            
        Returns:
            Dictionary with match analysis results
        """
        # Check cache first
        cache_key = f"{cv.name}_{job.url}_{job.title}_{job.company}_{self.model}"
        cache_hash = hashlib.md5(cache_key.encode()).hexdigest()
        
        if cache_hash in self.cache:
            logger.debug(f"Using cached analysis for {job.title}")
            return self.cache[cache_hash]
            
        if self.provider == "gemini":
            result = self._analyze_with_gemini(cv, job)
        elif self.provider == "anthropic":
            result = self._analyze_with_anthropic(cv, job)
        elif self.provider == "openai":
            result = self._analyze_with_openai(cv, job)
        elif self.provider == "ollama":
            result = self._analyze_with_ollama(cv, job)
        else:
            logger.error(f"Unknown provider: {self.provider}")
            return {}
            
        # Save to cache if successful
        if result and "Analysis failed" not in result.get("fit_summary", ""):
            self.cache[cache_hash] = result
            self._save_cache()
            
        return result
    
    def _analyze_with_gemini(self, cv: CV, job: Job) -> Dict[str, Any]:
        """Analyze using Google Gemini API.
        
        Args:
            cv: Parsed CV data
            job: Job listing data
            
        Returns:
            Match analysis results
        """
        try:
            from google import genai
            from google.genai import types
            import re
            
            # Configure API
            client = genai.Client(api_key=self.api_key)
            
            # Build prompt
            prompt = self._build_analysis_prompt(cv, job)
            
            for attempt in range(self.max_retries):
                try:
                    logger.debug(f"Sending request to Gemini ({self.model}) - Attempt {attempt + 1}/{self.max_retries}")
                    
                    response = client.models.generate_content(
                        model=self.model,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            temperature=self.temperature,
                            max_output_tokens=self.max_tokens,
                        )
                    )
                    
                    result = self._parse_analysis_response(response.text, job)
                    logger.debug(f"Gemini analysis completed for {job.title}")
                    return result
                    
                except Exception as e:
                    error_str = str(e)
                    if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                        if attempt < self.max_retries - 1:
                            wait_time = self.retry_delay * (2 ** attempt)
                            match = re.search(r'retry in ([\d\.]+)s', error_str)
                            if match:
                                try:
                                    wait_time = float(match.group(1)) + 1.0 # Add 1s buffer
                                except ValueError:
                                    pass
                            
                            logger.warning(f"Rate limit hit for '{job.title}'. Retrying in {wait_time:.1f}s... (Attempt {attempt+1}/{self.max_retries})")
                            time.sleep(wait_time)
                            continue
                            
                    raise e
        
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            return self._default_analysis(job)
    
    def _analyze_with_anthropic(self, cv: CV, job: Job) -> Dict[str, Any]:
        """Analyze using Anthropic Claude API.
        
        Args:
            cv: Parsed CV data
            job: Job listing data
            
        Returns:
            Match analysis results
        """
        try:
            from anthropic import Anthropic
            
            client = Anthropic(api_key=self.api_key)
            
            # Build prompt
            prompt = self._build_analysis_prompt(cv, job)
            
            logger.debug(f"Sending request to Anthropic ({self.model})")
            
            # Call API
            message = client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=self.temperature,
            )
            
            # Parse response
            result = self._parse_analysis_response(message.content[0].text, job)
            logger.debug(f"Anthropic analysis completed for {job.title}")
            
            return result
        
        except Exception as e:
            logger.error(f"Anthropic API error: {e}")
            return self._default_analysis(job)
    
    def _analyze_with_openai(self, cv: CV, job: Job) -> Dict[str, Any]:
        """Analyze using OpenAI API.
        
        Args:
            cv: Parsed CV data
            job: Job listing data
            
        Returns:
            Match analysis results
        """
        try:
            from openai import OpenAI
            
            client = OpenAI(api_key=self.api_key)
            
            # Build prompt
            prompt = self._build_analysis_prompt(cv, job)
            
            logger.debug(f"Sending request to OpenAI ({self.model})")
            
            # Call API
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
            
            # Parse response
            result = self._parse_analysis_response(response.choices[0].message.content, job)
            logger.debug(f"OpenAI analysis completed for {job.title}")
            
            return result
        
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            return self._default_analysis(job)
    
    def _analyze_with_ollama(self, cv: CV, job: Job) -> Dict[str, Any]:
        """Analyze using Ollama (local LLM).
        
        Args:
            cv: Parsed CV data
            job: Job listing data
            
        Returns:
            Match analysis results
        """
        try:
            import requests
            
            base_url = self.config.llm.ollama_base_url
            
            # Build prompt
            prompt = self._build_analysis_prompt(cv, job)
            
            logger.debug(f"Sending request to Ollama ({self.model}) at {base_url}")
            
            # Call Ollama API with extended timeout for local inference
            response = requests.post(
                f"{base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "temperature": self.temperature,
                },
                timeout=600  # 10 minute timeout for local Ollama inference
            )
            
            if response.status_code != 200:
                logger.error(f"Ollama API error: {response.status_code} - {response.text}")
                return self._default_analysis(job)
            
            response_data = response.json()
            response_text = response_data.get("response", "")
            
            # Parse response
            result = self._parse_analysis_response(response_text, job)
            logger.debug(f"Ollama analysis completed for {job.title}")
            
            return result
        
        except requests.exceptions.ConnectionError:
            logger.error(f"Failed to connect to Ollama at {self.config.llm.ollama_base_url}. "
                        f"Make sure Ollama is running and accessible at that URL.")
            return self._default_analysis(job)
        except requests.exceptions.Timeout:
            logger.error(f"Ollama request timed out. The model may be too large or system too slow.")
            return self._default_analysis(job)
        except Exception as e:
            logger.error(f"Ollama API error: {e}")
            return self._default_analysis(job)
    
    def _build_analysis_prompt(self, cv: CV, job: Job) -> str:
        """Build analysis prompt for LLM.
        
        Args:
            cv: Parsed CV data
            job: Job listing data
            
        Returns:
            Prompt string
        """
        # Format CV skills
        skills_text = ", ".join([s.name for s in cv.skills]) if cv.skills else "N/A"
        
        # Format experience
        experience_text = ""
        if cv.experience:
            for exp in cv.experience[:2]:  # Top 2 experiences (shortened for faster inference)
                experience_text += f"- {exp.job_title} at {exp.company}\n"
        else:
            experience_text = "N/A"
        
        # Format salary expectation
        salary_exp = self.config.analysis.salary_expectation
        salary_text = f"${salary_exp:,}" if salary_exp else "Not specified"
        
        # Build prompt - simplified for faster local LLM inference
        prompt = f"""Analyze job match for CV vs job description. Return ONLY valid JSON.

CV: {cv.name}
Skills: {skills_text}
Experience: {experience_text}
Salary Expectation: {salary_text}

Job: {job.title} at {job.company}
Location: {job.location}
Salary: {job.salary_range or 'N/A'}
Description: {job.description[:self.config.analysis.max_description_length]}

RESPOND WITH THIS JSON STRUCTURE (all fields required, use integers 0-100):
{{
    "match_score": 50,
    "skills_match_percentage": 50,
    "experience_alignment": 50,
    "salary_fit": 50,
    "location_fit": 50,
    "fit_summary": "brief summary",
    "apply_recommendation": "consider"
}}

IMPORTANT: Return ONLY valid JSON, no other text. All percentage fields must be numbers 0-100."""
        
        return prompt
    
    def _parse_analysis_response(self, response_text: str, job: Job) -> Dict[str, Any]:
        """Parse LLM response and extract analysis.
        
        Args:
            response_text: LLM response text
            job: Job for context
            
        Returns:
            Parsed analysis dictionary
        """
        try:
            # Try to extract JSON from response
            # Sometimes LLMs wrap JSON in markdown code blocks
            if "```json" in response_text:
                json_str = response_text.split("```json")[1].split("```")[0].strip()
            elif "```" in response_text:
                json_str = response_text.split("```")[1].split("```")[0].strip()
            else:
                json_str = response_text
            
            # Parse JSON
            analysis = json.loads(json_str)
            
            # Ensure all required fields are present and are valid numbers
            required_fields = ["match_score", "skills_match_percentage", "experience_alignment", "salary_fit", "location_fit"]
            for field in required_fields:
                if field not in analysis or analysis[field] is None:
                    analysis[field] = 50
                # Ensure it's a number
                try:
                    analysis[field] = float(analysis[field])
                except (ValueError, TypeError):
                    analysis[field] = 50
            
            # Ensure other fields have defaults
            analysis["fit_summary"] = str(analysis.get("fit_summary", "")).strip() or "Job analyzed"
            analysis["apply_recommendation"] = str(analysis.get("apply_recommendation", "consider")).lower().strip()
            
            analysis["job"] = {
                "title": job.title,
                "company": job.company,
                "url": job.url
            }
            
            logger.debug(f"Successfully parsed analysis for {job.title}: score={analysis.get('match_score', 'N/A')}")
            return analysis
        
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse LLM response as JSON: {e}")
            logger.debug(f"Response text: {response_text[:200]}")
            return self._default_analysis(job)
    
    def _default_analysis(self, job: Job) -> Dict[str, Any]:
        """Return default analysis when LLM fails.
        
        Args:
            job: Job listing
            
        Returns:
            Default analysis dictionary
        """
        return {
            "match_score": 50,
            "skills_match_percentage": 50,
            "skills_matched": [],
            "skills_missing": [],
            "experience_alignment": 50,
            "experience_assessment": "Unable to assess due to API error",
            "salary_fit": 50,
            "salary_assessment": "Unable to assess due to API error",
            "location_fit": 50,
            "location_assessment": "Unable to assess due to API error",
            "fit_summary": "Analysis failed - using default score",
            "key_strengths": [],
            "areas_of_concern": ["Analysis unavailable"],
            "next_steps": ["Retry analysis"],
            "apply_recommendation": "consider",
            "job": {
                "title": job.title,
                "company": job.company,
                "url": job.url
            }
        }
    
    def batch_analyze(self, cv: CV, jobs: List[Job], batch_size: Optional[int] = None) -> List[Dict[str, Any]]:
        """Analyze multiple jobs in batches.
        
        Args:
            cv: Parsed CV data
            jobs: List of jobs to analyze
            batch_size: Number of jobs per batch (defaults to config)
            
        Returns:
            List of analysis results
        """
        if batch_size is None:
            batch_size = self.config.analysis.batch_size
        
        results = []
        total_jobs = len(jobs)
        
        logger.info(f"Starting batch analysis of {total_jobs} jobs (batch size: {batch_size})")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TextColumn("({task.completed}/{task.total})")
        ) as progress:
            task = progress.add_task("[cyan]Analyzing jobs with AI...", total=total_jobs)
            
            for i, job in enumerate(jobs):
                try:
                    # Wait 5 seconds between every request to stay under Gemini Free Tier limits
                    if i > 0:
                        progress.update(task, description=f"[yellow]Waiting 5s (Pacing API)...")
                        time.sleep(5)
                    
                    progress.update(task, description=f"[cyan]Analyzing: {job.title[:30]}...")
                    analysis = self.analyze_job_match(cv, job)
                    results.append(analysis)
                
                except Exception as e:
                    logger.warning(f"Error analyzing job {i + 1}: {e}")
                    results.append(self._default_analysis(job))
                    
                progress.advance(task)
        
        logger.info(f"Batch analysis complete: {len(results)}/{total_jobs} jobs analyzed")
        return results
