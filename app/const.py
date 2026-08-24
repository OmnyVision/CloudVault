from pathlib import Path


PROJECT_NAME = "Cloud-Voult"
PROJECT_NAME_LOWER = PROJECT_NAME.lower()
PROJECT_NAME_SAFE = PROJECT_NAME_LOWER.replace("-", "_")
PROJECT_PATH = Path(__file__).parent.parent.resolve()
