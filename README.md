# AI-Powered Customer Support Agent

FastAPI and Streamlit support copilot with RAG knowledge retrieval, customer memory,
tool-assisted draft generation, LangSmith observability, and moderation guardrails.

## LangSmith and guardrails

Copy `.env.example` to `.env` locally, or set the same variables in the
`EC2_ENV_FILE` GitHub secret used by deployment. Keep `LANGSMITH_TRACING` and
`GUARDRAILS_ENABLED` disabled until the corresponding credentials are configured.

When LangSmith tracing is enabled, the application traces LangChain agent runs to
the configured project and redacts common email addresses, phone numbers, and card
numbers before trace data is sent. Guardrails check both ticket input and generated
draft text using OpenAI moderation. Flagged content, prompt-injection signals, or a
failed moderation request are held for human review by default.
