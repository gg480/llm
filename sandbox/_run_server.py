import os, sys
script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(script_dir)
sys.path.insert(0, script_dir)
key = "sk-b99c28a49e874401b8206e7ce8ea5741"
os.environ["DEEPSEEK_API_KEY"] = key
os.environ["LITELLM_LOG"] = "ERROR"
import uvicorn
uvicorn.run("backend.api.server:app", host="0.0.0.0", port=9434)
