# Winnovate Med Smart

Demo of AI tools for nursing instructors: virtual patients, communication practice,
skills assessment, scenario builder, class analytics and an admin assistant.

Python (Flask) backend + one HTML page. The AI API key stays on the server.

## Run it

```
python -m venv .venv
.venv\Scripts\activate        # Windows  (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env        # then put your API key in .env
python app.py
```

Open http://127.0.0.1:5000

No key? The app still runs in keyword mode (patient replies come from the case script).

## Files

- `app.py` - routes: `/api/patient`, `/api/scenario`, `/api/write`, `/api/cases`, `/api/health`
- `ai.py` - the one function that calls the AI API
- `static/index.html` - the page
- `data/cases.json` - scenarios the instructor approved (created on first approve)
