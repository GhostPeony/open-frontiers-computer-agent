# SPDX-FileCopyrightText: Copyright (c) 2026 Open Frontiers
# SPDX-License-Identifier: Apache-2.0
import unittest

from pydantic import ValidationError

from noca_agent.config import Settings
from noca_agent.planner import Plan, single_step_plan


def step(**changes):
    return {"description": "Fill in the form", "profile": "browser_use", **changes}


class PlanRepairTests(unittest.TestCase):
    def test_slips_are_repaired(self):
        plan = Plan.model_validate({"steps": [step(), step(skills=["web_navigation"], description="Send it")]})
        self.assertEqual([s.id for s in plan.steps], ["step_1", "step_2"])
        self.assertEqual(plan.steps[1].dependencies, ["step_1"])
        self.assertEqual(plan.steps[1].skills, [])

    def test_inner_steps_are_kept_as_text(self):
        plan = Plan.model_validate({"steps": [step(steps=[step(description="Name: Ada")])]})
        self.assertEqual(plan.steps[0].description, "Fill in the form\n- Name: Ada")
        self.assertIsNone(Plan.model_validate({"steps": [step(steps=[])]}).steps[0].reuse or None)

    def test_a_good_plan_is_unchanged(self):
        steps = [step(id="a"), step(id="b", dependencies=["a"]), step(id="c")]
        plan = Plan.model_validate({"steps": steps})
        self.assertEqual([s.dependencies for s in plan.steps], [[], ["a"], []])
        self.assertEqual([s.id for s in Plan.model_validate({"steps": [step(id="step_2"), step()]}).steps], ["step_2", "step_2_new"])

    def test_real_mistakes_are_still_refused(self):
        for steps in ([step(id="a"), step(id="a")], [step(id="a", dependencies=["x"])], [step(steps=[step(profile="terminal_use")])],
                      [{"reuse": True}], [step(id="a", unknown=1)], [{"profile": "browser_use"}], [], ["text"]):
            with self.assertRaises(ValidationError, msg=steps):
                Plan.model_validate({"steps": steps})

    def test_single_step_keeps_the_request_word_for_word(self):
        request = "Fill in the form.\n\nEmail: a+b@example.com"
        self.assertIsNone(single_step_plan(request, Settings()))
        result = single_step_plan(request, Settings(planning={"single_step_profile": "browser_use"}))
        step = result.output.steps[0]
        self.assertEqual((result.model_requests, step.description, step.profile), (0, request, "browser_use"))


if __name__ == "__main__":
    unittest.main()
