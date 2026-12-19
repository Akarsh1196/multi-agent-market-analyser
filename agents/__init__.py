import logging
import os

# CrewAI can send usage data to outside services. Switch that off before it is imported.
os.environ["OTEL_SDK_DISABLED"] = "true"
os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"
os.environ["CREWAI_TRACING_ENABLED"] = "false"
# LangGraph can send every run to LangSmith. Switch that off too.
os.environ["LANGSMITH_TRACING"] = os.environ["LANGCHAIN_TRACING_V2"] = "false"

# Hides a harmless note about estimated token counts. Real errors are still shown.
logging.getLogger("crewai.llms.base_llm").setLevel(logging.ERROR)
