import os
import unittest
from unittest.mock import patch

from agent_framework import Agent
from mcp.types import Tool

from server import READ, WRITE, approval, make_agent


def tool(name, policy=None):
    data={"name":name,"inputSchema":{"type":"object"}}
    if policy is not None:
        data["_meta"]={"tool_configuration":{"require_approval":policy}}
    return Tool.model_validate(data)


class HostedContract(unittest.TestCase):
    def test_policy_matrix(self):
        self.assertEqual(approval(tool(WRITE,"always")), "always_require")
        for name in READ:
            self.assertEqual(approval(tool(name,"never")), "never_require")
        for item in (tool(WRITE),tool(WRITE,"never"),tool("other.createEcr","always"),tool("plm_read.getBom"),tool("iq.knowledge_base_retrieve","always")):
            with self.assertRaises(ValueError):
                approval(item)

    def test_construct_without_credentials_or_inference(self):
        project="https://unit.services.ai.azure.com/api/projects/design"
        with patch.dict(os.environ,{"DEMO_PROJECT_ENDPOINT":project,"TOOLBOX_ENDPOINT":project+"/toolboxes/cps-design-tools/mcp?api-version=v1"},clear=True):
            a=make_agent()
            self.assertIsInstance(a,Agent)
            self.assertEqual(len(a.mcp_tools),1)
            self.assertEqual(a.mcp_tools[0]._determine_approval_mode(WRITE,item=tool(WRITE,"always")), "always_require")

    def test_wrong_scope_rejected(self):
        with patch.dict(os.environ,{"DEMO_PROJECT_ENDPOINT":"https://unit.services.ai.azure.com/api/projects/design","TOOLBOX_ENDPOINT":"https://invalid.example/mcp"},clear=True):
            with self.assertRaises(ValueError):
                make_agent()
