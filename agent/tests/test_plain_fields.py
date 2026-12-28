# SPDX-FileCopyrightText: Copyright (c) 2026 Open Frontiers
# SPDX-License-Identifier: Apache-2.0
import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from pydantic_ai import ModelRetry, Tool

from noca_agent.clients import ServiceClients, plain_fields, whole_fields


class PlainFieldsTests(unittest.TestCase):
    def test_other_ways_to_write_fields(self):
        wanted = [{"index": 5, "value": "Ada"}, {"index": 6, "value": True}]
        for given in (wanted, {"5": "Ada", "6": True}, {"5": {"text": "Ada"}, "6": {"value": True}}, {"'5'": "Ada", "[6]": True}, {'<|"|>[5]"': "Ada", '"[6]"': True},
                      [{"index": 5, "text": "Ada"}, {"index": 6, "value": True}]):
            self.assertEqual(plain_fields(given), wanted)

    def test_unclear_fields_are_left_for_validation(self):
        for given in ({"name": "Ada"}, {"5": "Ada", "[5]": "Bea"}, [{"index": 5, "text": "a", "value": "b"}], ["x"], None, "x", {}):
            self.assertEqual(plain_fields(given), given)

    def test_a_value_that_swallowed_the_next_field_is_refused(self):
        for value in ("Wood'},'9':{'text':'5", 'Wood"},"9":{"text":"5', "Wood','9':'5", 'Wood"}, {"index": 9, "value": "5"', 'Wood<|"|>},<|"|>9<|"|>:{<|"|>text<|"|>:'):
            with self.assertRaises(ModelRetry, msg=value):
                whole_fields([{"index": 8, "value": value}])
        for value in ("O'Brien, 'Al'", 'Error: "not found", then: retry', "Says 'yes', 'no' or 'maybe'", True, ["a", "b"], "Hours: 9:00, 10:00"):
            fields = [{"index": 8, "value": value}]
            self.assertEqual(whole_fields(fields), fields)

    def test_the_model_is_told_one_form(self):
        tool = Tool(ServiceClients.__new__(ServiceClients).browser).function_schema
        self.assertIn('"FormField"', str(tool.json_schema).replace("'", '"'))
        checked = tool.validator.validate_python({"command": "fill_form", "fields": {"5": "Ada"}})
        self.assertIn("Ada", str(checked))

    def test_a_number_is_taken_as_text(self):
        tool = Tool(ServiceClients.__new__(ServiceClients).browser).function_schema
        sent = [(5, "5"), (2.5, "2.5"), (5.0, "5"), (0, "0"), (True, True), ("5", "5"), ([1, "b"], ["1", "b"])]
        checked = tool.validator.validate_python({"command": "fill_form", "fields": [{"index": i, "value": v} for i, (v, _) in enumerate(sent)]})
        values = [f["value"] for f in checked["fields"]]
        self.assertEqual([(type(v), v) for v in values], [(type(w), w) for _, w in sent])

    def test_an_element_in_the_wrong_setting(self):
        async def use(**arguments):
            clients = ServiceClients.__new__(ServiceClients)
            clients.browser_session_id = "s1"
            clients.settings = SimpleNamespace(forms=SimpleNamespace(send_once=True))
            clients.request = AsyncMock(return_value={"result": "ok"})
            await clients.browser(**arguments)
            return clients.request.await_args.kwargs["data"]
        self.assertEqual(asyncio.run(use(command="click", target_id="[182]"))["index"], 182)
        self.assertEqual(asyncio.run(use(command="click", target_id="86"))["index"], 86)
        self.assertEqual(plain_fields({"'5'": {"'text'": "Ada's"}}), [{"index": 5, "value": "Ada's"}])
        self.assertEqual(plain_fields({"index": 14, "value": True}), [{"index": 14, "value": True}])
        self.assertEqual(plain_fields({"text": [{"index": 5, "text": "Ada"}]}), [{"index": 5, "value": "Ada"}])
        validate = Tool(ServiceClients.__new__(ServiceClients).browser).function_schema.validator.validate_python
        self.assertIsNone(validate({"command": "fill_form", "index": "obs-d59d", "fields": {"5": "Ada"}})["index"])
        self.assertEqual(validate({"command": "click", "index": "[86]"})["index"], 86)
        self.assertEqual(plain_fields({"requestType": "Software", "7": "x"}), [{"index": "requestType", "value": "Software"}, {"index": 7, "value": "x"}])
        self.assertEqual(plain_fields({"target_id": "[5]", "text": "Ada"}), [{"index": 5, "value": "Ada"}])
        self.assertEqual(plain_fields({"id": "email", "text": "a@b.c"}), [{"index": "email", "value": "a@b.c"}])
        self.assertEqual(asyncio.run(use(command="click", target_id="Submit Artwork"))["index"], "Submit Artwork")
        self.assertEqual(asyncio.run(use(command="click", text="Send")), {"session_id": "s1", "index": "Send", "send_once": True})
        with self.assertRaises(ModelRetry):
            asyncio.run(use(command="click", target_id="obs-20cfb9d71bcb"))
        for unclear in ("5894", "36FE"):  # These could be tabs.
            with self.assertRaises(ModelRetry):
                asyncio.run(use(command="click", target_id=unclear))
        checked = Tool(ServiceClients.__new__(ServiceClients).browser).function_schema.validator.validate_python(
            {"command": "select_dropdown", "index": 9, "option_index": 1})
        self.assertIn("'1'", str(checked))


if __name__ == "__main__":
    unittest.main()
