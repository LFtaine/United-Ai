import os, secrets
from pathlib import Path
import uvicorn
from unified_ai.api import create_app

data = Path(os.environ.get("APPDATA", Path.home())) / "UnifiedAI"
data.mkdir(parents=True, exist_ok=True)
token = secrets.token_urlsafe(24)
print(f"UNIFIED AI -> http://127.0.0.1:8765   Jeton local : {token}")
uvicorn.run(create_app(str(data / "unified.db"), token), host="127.0.0.1", port=8765)
