"""CV parser to extract data from PDF and Word documents."""

import re
from pathlib import Path
from typing import Optional, List

from loguru import logger

from src.models import CV, CVSkill, CVExperience, CVEducation
from src.config import get_config


class CVParser:
    """Parses CV documents (PDF and Word) and extracts structured data."""
    
    def __init__(self, config=None):
        """Initialize CV parser.
        
        Args:
            config: Configuration object (uses default if not provided)
        """
        self.config = config or get_config()
        self.cv_folder = Path(self.config.cv.input_folder)
    
    def find_cv_file(self) -> Optional[Path]:
        """Find a single CV file in the input/cv/ folder.
        
        Returns:
            Path to CV file, or None if not found
            
        Raises:
            ValueError: If multiple CV files are found
        """
        if not self.cv_folder.exists():
            logger.warning(f"CV folder does not exist: {self.cv_folder}")
            return None
        
        # Find supported CV files
        supported_extensions = tuple(self.config.cv.supported_formats)
        cv_files = []
        
        for file in self.cv_folder.glob('*'):
            if file.is_file() and file.suffix.lower() in supported_extensions:
                cv_files.append(file)
        
        # Filter out .gitkeep and similar placeholder files
        cv_files = [f for f in cv_files if not f.name.startswith('.')]
        
        if len(cv_files) == 0:
            logger.warning(f"No CV files found in {self.cv_folder}")
            return None
        
        if len(cv_files) > 1:
            file_names = [f.name for f in cv_files]
            raise ValueError(
                f"Multiple CV files found in {self.cv_folder}. "
                f"Please keep only one: {file_names}"
            )
        
        return cv_files[0]
    
    def parse(self, cv_file: Optional[Path] = None) -> Optional[CV]:
        """Parse a CV file and extract data.
        
        Args:
            cv_file: Path to CV file (auto-detects if not provided)
            
        Returns:
            CV object with extracted data, or None if parsing fails
        """
        # Auto-detect CV file if not provided
        if cv_file is None:
            cv_file = self.find_cv_file()
        
        if cv_file is None:
            logger.warning("No CV file to parse")
            return None
        
        cv_file = Path(cv_file)
        
        if not cv_file.exists():
            logger.error(f"CV file not found: {cv_file}")
            return None
        
        logger.info(f"Parsing CV: {cv_file.name}")
        
        try:
            if cv_file.suffix.lower() == '.pdf':
                return self._parse_pdf(cv_file)
            elif cv_file.suffix.lower() in ['.docx', '.doc']:
                return self._parse_word(cv_file)
            else:
                logger.error(f"Unsupported file format: {cv_file.suffix}")
                return None
        except Exception as e:
            logger.error(f"Failed to parse CV: {e}")
            return None
    
    def _parse_pdf(self, pdf_file: Path) -> Optional[CV]:
        """Parse PDF CV file.
        
        Args:
            pdf_file: Path to PDF file
            
        Returns:
            CV object or None
        """
        try:
            import fitz  # PyMuPDF
            
            logger.debug(f"Opening PDF: {pdf_file}")
            doc = fitz.open(pdf_file)
            
            # Extract all text from PDF
            raw_text = ""
            for page in doc:
                raw_text += page.get_text()
            
            doc.close()
            
            logger.debug(f"Extracted {len(raw_text)} characters from PDF")
            
            # Parse the text
            cv = self._parse_text(raw_text, pdf_file)
            return cv
        
        except ImportError:
            logger.error("PyMuPDF (fitz) not installed. Install with: pip install pymupdf")
            return None
        except Exception as e:
            logger.error(f"Error parsing PDF: {e}")
            return None
    
    def _parse_word(self, word_file: Path) -> Optional[CV]:
        """Parse Word (.docx or .doc) CV file.
        
        Args:
            word_file: Path to Word file
            
        Returns:
            CV object or None
        """
        try:
            from docx import Document
            
            logger.debug(f"Opening Word document: {word_file}")
            doc = Document(word_file)
            
            # Extract all text from Word document
            raw_text = ""
            for paragraph in doc.paragraphs:
                raw_text += paragraph.text + "\n"
            
            logger.debug(f"Extracted {len(raw_text)} characters from Word document")
            
            # Parse the text
            cv = self._parse_text(raw_text, word_file)
            return cv
        
        except ImportError:
            logger.error("python-docx not installed. Install with: pip install python-docx")
            return None
        except Exception as e:
            logger.error(f"Error parsing Word document: {e}")
            return None
    
    def _parse_text(self, raw_text: str, file_path: Path) -> CV:
        """Parse extracted text to create CV object.
        
        Args:
            raw_text: Raw text extracted from CV file
            file_path: Original file path (for reference)
            
        Returns:
            CV object with parsed data
        """
        cv = CV(
            name=self._extract_name(raw_text),
            contact_email=self._extract_email(raw_text),
            contact_phone=self._extract_phone(raw_text),
            summary=self._extract_summary(raw_text),
            skills=self._extract_skills(raw_text),
            experience=self._extract_experience(raw_text),
            education=self._extract_education(raw_text),
            raw_text=raw_text,
            file_path=str(file_path)
        )
        
        logger.info(
            f"✓ CV parsed: {cv.name} | "
            f"{len(cv.skills)} skills | "
            f"{len(cv.experience)} experiences | "
            f"{len(cv.education)} educations"
        )
        
        return cv
    
    @staticmethod
    def _extract_name(text: str) -> str:
        """Extract name from CV text.
        
        Looks for common name patterns at the beginning of the document.
        
        Args:
            text: Raw CV text
            
        Returns:
            Extracted name or "Unknown"
        """
        lines = text.strip().split('\n')
        
        # Try first few lines (names usually at top)
        for line in lines[:5]:
            line = line.strip()
            if line and len(line) < 100 and not any(c.isdigit() for c in line):
                # Check if line looks like a name (multiple words or single word with capitals)
                if len(line.split()) >= 1:
                    # Prefer lines with 2-4 words as likely names
                    word_count = len(line.split())
                    if 1 <= word_count <= 7:
                        return line
        
        return "Unknown"
    
    @staticmethod
    def _extract_email(text: str) -> Optional[str]:
        """Extract email from CV text.
        
        Args:
            text: Raw CV text
            
        Returns:
            Email address or None
        """
        pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        match = re.search(pattern, text)
        return match.group(0) if match else None
    
    @staticmethod
    def _extract_phone(text: str) -> Optional[str]:
        """Extract phone number from CV text.
        
        Args:
            text: Raw CV text
            
        Returns:
            Phone number or None
        """
        # Match various phone formats
        patterns = [
            r'(?:\+64|0)[0-9\s\-\(\)]{7,}[0-9]',  # NZ format
            r'\+?[\d\s\-\(\)]{10,}',  # General international
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                phone = match.group(0).strip()
                # Clean up
                phone = re.sub(r'[\s\-\(\)]', '', phone)
                if len(phone) >= 7:
                    return phone
        
        return None
    
    @staticmethod
    def _extract_summary(text: str) -> Optional[str]:
        """Extract professional summary from CV text.
        
        Args:
            text: Raw CV text
            
        Returns:
            Summary text or None
        """
        # Look for common summary section headers
        summary_headers = [
            r'(?:professional\s+)?summary',
            r'(?:professional\s+)?overview',
            r'objective',
            r'about\s+(?:me|myself)',
            r'profile',
        ]
        
        for header in summary_headers:
            pattern = rf'{header}[:\s]*([^\n]*(?:\n(?!(?:experience|skills|education|work|projects|certification))[^\n]*)*)'
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                summary = match.group(1).strip()
                if summary and len(summary) > 20:
                    return summary[:500]  # Limit to 500 chars
        
        return None
    
    @staticmethod
    def _extract_skills(text: str) -> List[CVSkill]:
        """Extract skills from CV text.
        
        Args:
            text: Raw CV text
            
        Returns:
            List of CVSkill objects
        """
        skills = []
        
        # Look for skills section
        skill_headers = [
            r'skills',
            r'technical\s+skills',
            r'core\s+competencies',
            r'competencies',
            r'expertise',
        ]
        
        for header in skill_headers:
            pattern = rf'{header}[:\s]*([^\n]*(?:\n(?!(?:experience|education|work|projects|summary|certification|objective|profile))[^\n]*)*)'
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                skills_text = match.group(1)
                break
        else:
            skills_text = ""
        
        if skills_text:
            # Split by common delimiters (comma, semicolon, newline, bullet)
            skill_list = re.split(r'[,;•\-\n]|\s{2,}', skills_text)
            
            for skill_item in skill_list:
                skill_item = skill_item.strip()
                if skill_item and len(skill_item) > 1 and len(skill_item) < 100:
                    # Remove common prefixes
                    skill_item = re.sub(r'^[\*\-•\s]+', '', skill_item).strip()
                    if skill_item:
                        skills.append(CVSkill(name=skill_item))
        
        return skills
    
    @staticmethod
    def _extract_experience(text: str) -> List[CVExperience]:
        """Extract work experience from CV text.
        
        Args:
            text: Raw CV text
            
        Returns:
            List of CVExperience objects
        """
        experiences = []
        
        # Look for experience section
        exp_headers = [
            r'experience',
            r'work\s+experience',
            r'employment\s+history',
            r'work\s+history',
            r'professional\s+history',
        ]
        
        for header in exp_headers:
            pattern = rf'{header}[:\s]*(.*?)(?=\n(?:education|skills|projects|certification|objective|profile|$))'
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                exp_text = match.group(1)
                break
        else:
            exp_text = ""
        
        if exp_text:
            # Split by common job delimiters (2+ newlines, or job title patterns)
            jobs = re.split(r'\n\n+|\n(?=[A-Z].*(?:Engineer|Manager|Developer|Analyst|Designer|Consultant|Specialist))', exp_text)
            
            for job_entry in jobs:
                job_entry = job_entry.strip()
                if job_entry and len(job_entry) > 20:
                    # Try to extract job title and company
                    lines = job_entry.split('\n')
                    if lines:
                        # First line usually has job title
                        job_title = lines[0].strip()
                        company = lines[1].strip() if len(lines) > 1 else ""
                        
                        # Remove common noise
                        if any(keyword in job_title.lower() for keyword in ['engineer', 'manager', 'developer', 'analyst', 'designer']):
                            experiences.append(CVExperience(
                                job_title=job_title,
                                company=company,
                                description=job_entry[:300]  # First 300 chars as description
                            ))
        
        return experiences
    
    @staticmethod
    def _extract_education(text: str) -> List[CVEducation]:
        """Extract education from CV text.
        
        Args:
            text: Raw CV text
            
        Returns:
            List of CVEducation objects
        """
        educations = []
        
        # Look for education section
        edu_headers = [
            r'education',
            r'qualifications',
            r'academic',
            r'university',
        ]
        
        for header in edu_headers:
            pattern = rf'{header}[:\s]*(.*?)(?=\n(?:experience|skills|projects|certification|work|objective|profile|$))'
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                edu_text = match.group(1)
                break
        else:
            edu_text = ""
        
        if edu_text:
            # Split by degree entries
            degrees = re.split(r'\n\n+|\n(?=[A-Z].*(?:Degree|Certificate|Diploma|Bachelor|Master|PhD))', edu_text)
            
            for degree_entry in degrees:
                degree_entry = degree_entry.strip()
                if degree_entry and len(degree_entry) > 10:
                    lines = degree_entry.split('\n')
                    degree = lines[0].strip()
                    institution = lines[1].strip() if len(lines) > 1 else ""
                    
                    # Look for year patterns
                    year_match = re.search(r'(19|20)\d{2}', degree_entry)
                    graduation_year = year_match.group(0) if year_match else None
                    
                    if degree:
                        educations.append(CVEducation(
                            degree=degree,
                            institution=institution,
                            graduation_year=graduation_year
                        ))
        
        return educations
