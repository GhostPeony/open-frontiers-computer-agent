# SPDX-FileCopyrightText: Copyright (c) 2026 Open Frontiers
# SPDX-License-Identifier: Apache-2.0
import asyncio
import json
import unittest

from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.profiles import ModelProfile

from noca_agent.config import Settings
from noca_agent.planner import Verdict, assess_single_step


class SingleStepCheckTests(unittest.TestCase):
    def check(self, answer):
        async def reply(messages, info):
            self.assertEqual(info.output_tools, [])
            return ModelResponse(parts=[TextPart(json.dumps(answer))])
        return asyncio.run(assess_single_step("Fill in the form", step_id="step_1", observations=["obs-1", "obs-2"], requirements=2,
                                              settings=Settings(), request_budget=5, context={}, model=FunctionModel(reply, profile=ModelProfile(supports_json_schema_output=True))))

    def test_code_fills_in_what_it_knows(self):
        for status in ("satisfied", "unmet", "unknown"):
            outcomes = self.check({"status": status, "reason": "Because."}).output.requirements
            self.assertEqual([(o.requirement_id, o.status, [e.observation_id for e in o.evidence]) for o in outcomes],
                             [("r1", status, ["obs-1", "obs-2"]), ("r2", status, ["obs-1", "obs-2"])])

    def test_an_answer_without_a_status_is_not_accepted(self):
        self.assertEqual(self.check({"reason": "Looks done."}).error, "invalid_plan")

    def test_the_answer_format_has_no_text_pattern(self):
        """vLLM answers 400 to a format with one it can't compile, and every task then ends as failed."""
        self.assertNotIn("pattern", json.dumps(Verdict.model_json_schema()))
        self.assertEqual(self.check({"status": "satisfied", "reason": "  "}).error, "invalid_plan")

    def test_a_text_only_model_is_never_sent_images(self):
        self.assertTrue(Settings().takes_images("planner"))
        model = {"model": "small", "base_url": "http://127.0.0.1:1", "image_input": False}
        settings = Settings(models={"default": model, "computer_use": model | {"image_input": True}})
        self.assertEqual([settings.takes_images(role) for role in ("planner", "browser_use", "computer_use")], [False, False, True])


if __name__ == "__main__":
    unittest.main()
