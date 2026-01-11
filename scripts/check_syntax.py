import ast
import sys

files = [
    "apps/bot/src/config/settings.py",
    "apps/bot/src/workers/handlers.py",
    "apps/bot/src/workers/runner.py",
    "apps/api/src/routes/replicate_webhook.py"
]

for file_path in files:
    try:
        with open(file_path, "r") as f:
            source = f.read()
        ast.parse(source)
        print(f"Syntax OK: {file_path}")
    except SyntaxError as e:
        print(f"Syntax Error in {file_path}: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
        sys.exit(1)