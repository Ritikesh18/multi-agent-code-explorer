"""Test configuration for the code analyst agent."""
import os

os.environ.setdefault("GROQ_API_KEY", "test-key-not-real")
os.environ.setdefault("REPO_CLONE_PATH", "/tmp/fastapi-test-repo")
