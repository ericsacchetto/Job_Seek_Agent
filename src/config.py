"""Configuration management for Job Seek Agent."""

import os
from pathlib import Path
from typing import Optional

import yaml
from dotenv import load_dotenv
from loguru import logger

from src.models import Config


class ConfigManager:
    """Manages configuration loading from YAML and environment variables."""
    
    def __init__(self, config_file: Optional[str] = None, env_file: Optional[str] = None):
        """Initialize configuration manager.
        
        Args:
            config_file: Path to config.yaml (defaults to config/config.yaml)
            env_file: Path to .env file (defaults to .env)
        """
        self.config_file = Path(config_file or "config/config.yaml")
        self.env_file = Path(env_file or ".env")
        self.config = None
        self._load_env()
        self._load_config()
    
    def _load_env(self) -> None:
        """Load environment variables from .env file."""
        if self.env_file.exists():
            load_dotenv(self.env_file)
            logger.debug(f"Loaded environment from {self.env_file}")
        else:
            logger.debug(f"No .env file found at {self.env_file}")
    
    def _load_config(self) -> None:
        """Load configuration from YAML file."""
        if not self.config_file.exists():
            logger.warning(f"Config file not found at {self.config_file}, using defaults")
            self.config = Config()
            return
        
        try:
            with open(self.config_file, 'r') as f:
                config_dict = yaml.safe_load(f)
            
            if config_dict:
                self.config = Config(**config_dict)
                logger.info(f"Loaded configuration from {self.config_file}")
            else:
                logger.warning("Config file is empty, using defaults")
                self.config = Config()
        except Exception as e:
            logger.error(f"Failed to load config from {self.config_file}: {e}")
            raise
    
    def get_api_key(self) -> str:
        """Get the appropriate API key based on LLM provider.
        
        Returns:
            API key for the configured LLM provider
            
        Raises:
            ValueError: If API key is not found
        """
        provider = self.config.llm.provider.lower()
        
        if provider == "gemini":
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise ValueError(
                    "GEMINI_API_KEY not found in environment. "
                    "Please set it in .env file: GEMINI_API_KEY=your_key_here"
                )
            return api_key
        
        elif provider == "anthropic":
            api_key = os.getenv("ANTHROPIC_API_KEY")
            if not api_key:
                raise ValueError(
                    "ANTHROPIC_API_KEY not found in environment. "
                    "Please set it in .env file: ANTHROPIC_API_KEY=your_key_here"
                )
            return api_key
        
        elif provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError(
                    "OPENAI_API_KEY not found in environment. "
                    "Please set it in .env file: OPENAI_API_KEY=your_key_here"
                )
            return api_key
        
        elif provider == "ollama":
            # Ollama is self-hosted and typically doesn't require an API key
            # Return a placeholder for consistency
            return "ollama_local"
        
        else:
            raise ValueError(f"Unknown LLM provider: {provider}")
    
    def get_config(self) -> Config:
        """Get the loaded configuration object.
        
        Returns:
            Config object with all settings
        """
        return self.config
    
    def __repr__(self) -> str:
        return f"ConfigManager(config_file={self.config_file}, provider={self.config.llm.provider})"


# Global configuration manager instance
_config_manager: Optional[ConfigManager] = None


def get_config_manager(reset: bool = False) -> ConfigManager:
    """Get or create the global configuration manager.
    
    Args:
        reset: If True, reinitialize the configuration manager
        
    Returns:
        ConfigManager instance
    """
    global _config_manager
    if _config_manager is None or reset:
        _config_manager = ConfigManager()
        logger.debug(f"Initialized ConfigManager: {_config_manager}")
    return _config_manager


def get_config() -> Config:
    """Get the global configuration.
    
    Returns:
        Config object
    """
    return get_config_manager().get_config()


def get_api_key() -> str:
    """Get the API key for the configured LLM provider.
    
    Returns:
        API key string
        
    Raises:
        ValueError: If API key is not configured
    """
    return get_config_manager().get_api_key()
