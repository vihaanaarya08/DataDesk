PY ?= .venv/bin/python

.PHONY: install run test address

install:
	python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

run:
	.venv/bin/uvicorn web.app:app --reload --port 8000

test:
	$(PY) -m pytest -q

address:
	$(PY) -c "import os;from dotenv import load_dotenv;load_dotenv();from uagents import Agent;a=Agent(name=os.getenv(\"AGENT_NAME\",\"datadesk\"),seed=os.environ[\"AGENT_SEED\"]);print(a.address);print(\"https://agentverse.ai/agents/details/\"+a.address+\"/profile\");print(\"https://asi1.ai/ai/\"+a.address)"
