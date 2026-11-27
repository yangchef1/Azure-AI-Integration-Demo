import os
from pathlib import Path
from urllib.parse import urlsplit

from agent_framework import Agent
from agent_framework.foundry import FoundryChatClient
from agent_framework_foundry_hosting import FoundryToolbox, ResponsesHostServer
from azure.identity.aio import ManagedIdentityCredential
from mcp.types import Tool

WRITE = "plm_write.createEcr"
READ = {"iq.knowledge_base_retrieve", "erp.getMaterial", "erp.getAlternates",
        "plm_read.getDrawingRevisions", "plm_read.getBom", "plm_read.getEcr"}


def approval(tool):
    if not isinstance(tool, Tool) or tool.name not in READ | {WRITE}:
        raise ValueError("Unapproved tool or prompt discovered; refusing to expose it.")
    policy = (tool.meta or {}).get("tool_configuration", {}).get("require_approval")
    if tool.name == WRITE and policy == "always":
        return "always_require"
    if tool.name in READ and (policy == "never" or (policy is None and tool.name.startswith("erp."))):
        return "never_require"
    raise ValueError("Unsafe approval metadata: " + tool.name)


def make_agent():
    project = os.environ["DEMO_PROJECT_ENDPOINT"]
    url = urlsplit(project)
    if (url.scheme != "https" or url.path != "/api/projects/design" or not url.hostname
            or not url.hostname.endswith(".services.ai.azure.com") or url.username or url.password or url.port or url.query or url.fragment):
        raise ValueError("Invalid project endpoint.")
    endpoint = os.environ["TOOLBOX_ENDPOINT"]
    if endpoint != project + "/toolboxes/cps-design-tools/mcp?api-version=v1":
        raise ValueError("Toolbox belongs to a different project or is not the consumer endpoint.")
    credential = ManagedIdentityCredential()
    client = FoundryChatClient(project_endpoint=project, model="design-chat", credential=credential)
    tools = FoundryToolbox(credential, url=endpoint, name="design_tools", approval_mode=approval, load_prompts=False)
    options = [Path(__file__).with_name("instructions.ko.txt"), Path(__file__).resolve().parents[1]/"instructions.ko.txt"]
    instructions = next(p for p in options if p.is_file()).read_text(encoding="utf-8")
    return Agent(client=client, tools=[tools], name="CpsDesignB", instructions=instructions)


if __name__ == "__main__":
    # Request-scoped agents; the Responses host binds pending approvals to the stored session.
    ResponsesHostServer(make_agent).run(port=8088)
