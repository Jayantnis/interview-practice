# Clearview AI Interview Coach

A small FastAPI app for practicing technical interviews. The browser uses
plain HTML, CSS, and JavaScript; interview state and the AI API key stay on the
server. Sessions live in memory, so a server restart ends active interviews and
the app will explain that a fresh session is needed.

## Run locally

Use Python 3.10 or newer:

```sh
cd project
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
if [ ! -f .env ]; then cp .env.example .env; fi
# Add your replacement key to .env if it is not already configured.
uvicorn app:app --reload --env-file .env
```

Open <http://127.0.0.1:8000>. The key is read by the server and is never sent
to the browser. `GROQ_API_KEY`, `GROQ_BASE_URL`, and `GROQ_MODEL` are required
server environment variables. Without them, the site still loads and shows a
clear setup message when an interview is started.

If a key has been pasted into a chat, revoke it in the provider console and
create a replacement before setting `GROQ_API_KEY`.

## Deploy to Render

The root `render.yaml` configures one web service with `project/` as its root.
Connect this repository to Render and deploy the Blueprint. Set `GROQ_API_KEY`
in the service's environment settings when prompted; the base URL and model are
configured as service environment variables. The service serves the frontend
and API from the same origin.

## Run tests

```sh
python -m pytest
```

The server enforces the six-question limit and validates the final report
before showing it. Chat and report content is inserted as text, not HTML.
# interview-practice
