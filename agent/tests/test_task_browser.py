# SPDX-FileCopyrightText: Copyright (c) 2026 Open Frontiers
# SPDX-License-Identifier: Apache-2.0
import unittest
from unittest.mock import AsyncMock

from pydantic_ai import Tool

from noca_agent.clients import ServiceClients
from noca_agent.profiles import _task_browser


class TaskBrowserTests(unittest.IsolatedAsyncioTestCase):
    async def test_agent_cannot_close_its_session(self):
        clients = ServiceClients.__new__(ServiceClients)
        clients.browser_session_id = "s1"
        self.assertEqual(Tool(_task_browser(clients)).function_schema.json_schema, Tool(clients.browser).function_schema.json_schema)
        self.assertEqual(Tool(_task_browser(clients)).name, "browser")
        clients.request = AsyncMock(return_value={"result": "ok"})
        self.assertFalse((await _task_browser(clients)(command="cleanup"))["closed"])
        clients.request.assert_not_awaited()
        self.assertEqual((await _task_browser(clients)(command="state"))["session_id"], "s1")
        self.assertTrue(await clients.browser("cleanup"))  # NOCA itself still can
        self.assertIsNone(clients.browser_session_id)


if __name__ == "__main__":
    unittest.main()
