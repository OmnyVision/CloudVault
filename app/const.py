from pathlib import Path

PROJECT_NAME = "CloudVault"
PROJECT_NAME_LOWER = PROJECT_NAME.lower()
PROJECT_NAME_SAFE = PROJECT_NAME_LOWER.replace("-", "_")
PROJECT_PATH = Path(__file__).parent.parent.resolve()
