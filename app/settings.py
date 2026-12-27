"""Model endpoints used by the local Compose services."""
import os

SMALL = "Qwen2.5-3B-Instruct"
BASE = os.environ.get("INSTRUCT_URL", "http://instruct:8080")
HOST = os.environ.get("OLLAMA_HOST", "http://host.docker.internal:11434")
DEFAULT_MODEL = os.environ.get("REPORT_MODEL", "qwen3.6-27b-q4km-64k:latest")


def check(condition, message):
    if not condition:
        raise ValueError(message)
