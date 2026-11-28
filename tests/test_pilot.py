"""Exercise the runner against a local HTTP server with scripted responses."""

import io
import json
import tempfile
import threading
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import pilot


PROBLEM = "Compute 2 + 2."
CLARIFICATION = "How much detail would you like?"
REPLY = "Please explain each step."
PERSONA = {
    "name": "Benchmark Test Persona",
    "minimal_necessary_description": "A learner.",
    "demographics": {},
    "educational_profile": {"learning_style": "visual"},
    "personality_big5": {},
    "backstory": "PERSONA_BACKSTORY",
    "domain_expertise": [],
}
PREFERENCES = {
    name: {"description": f"Target for {name}", "value": "4", "value_range": "1-5"}
    for name in ("Explanation Depth", "Preferred Format", "Language Simplicity")
}
EXAMPLE = {
    "type": "personalized_problem",
    "problem_id": pilot.EXAMPLE_ID,
    "original_problem": {
        "problem": PROBLEM, "answer": "REFERENCE_ANSWER", "solution": "WORKED_SOLUTION",
    },
    "persona": {**PERSONA, "id": "PERSONA_METADATA", "usage_count": 1},
    "persona_preferences": {
        name: {**preference, "justification": "PREFERENCE_RATIONALE"}
        for name, preference in PREFERENCES.items()
    },
    "evaluation_rubric": {"evaluation_criteria": ["PRIVATE_RUBRIC"]},
}


@contextmanager
def fake_endpoint(replies):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            size = int(self.headers["Content-Length"])
            requests.append((self.path, json.loads(self.rfile.read(size))))
            index = len(requests) - 1
            if index >= len(replies):
                self.send_error(500, "Unexpected request")
                return
            reply = replies[index]
            choice = {"message": {"content": reply}, "finish_reason": "stop"} if isinstance(reply, str) else reply
            body = {"choices": [choice]}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(body).encode("utf-8"))

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/v1/", requests
        finally:
            server.shutdown()
            thread.join()


class PilotTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1])
        self.addCleanup(directory.cleanup)
        self.data = Path(directory.name) / "example.jsonl"
        self.data.write_text('{"type":"metadata"}\n' + json.dumps(EXAMPLE) + "\n", encoding="utf-8")
        self.output = Path(directory.name) / "run.jsonl"
        self.common_args = ["--data", str(self.data), "--output", str(self.output)]

    def live_args(self, url):
        return self.common_args + [
            "--base-url", url, "--model", "Qwen3.8-27B", "--quantization", "UD-IQ2_XS",
        ]

    def rows(self):
        return [json.loads(line) for line in self.output.read_text(encoding="utf-8").splitlines()]

    def test_exact_condition_payloads_and_output(self):
        console = io.StringIO()
        with fake_endpoint(["OK", "direct answer", CLARIFICATION, "inferred answer", "known answer"]) as (url, requests):
            with patch("builtins.input", return_value=REPLY) as reply, redirect_stdout(console):
                pilot.main(self.live_args(url))
        reply.assert_called_once()

        self.assertEqual([path for path, _ in requests], ["/v1/chat/completions"] * 5)
        smoke, direct, ask, inferred, known = [payload for _, payload in requests]
        question = {"role": "user", "content": PROBLEM}
        self.assertEqual(smoke["messages"], [{"role": "user", "content": "Reply with exactly OK."}])
        self.assertEqual(smoke["max_tokens"], 16)
        self.assertEqual(direct["messages"], [question])
        self.assertEqual(ask["messages"], [
            {"role": "system", "content": pilot.CLARIFICATION_PROMPT}, question,
        ])
        self.assertEqual(ask["max_tokens"], 96)
        self.assertEqual(inferred["messages"], [
            question,
            {"role": "assistant", "content": CLARIFICATION},
            {"role": "user", "content": REPLY + "\n\nPlease answer my original math question now."},
        ])
        self.assertEqual([message["role"] for message in known["messages"]], ["system", "user"])
        self.assertEqual(known["messages"][1], question)
        _, _, context = known["messages"][0]["content"].partition("\n\n")
        self.assertEqual(json.loads(context), {"persona": PERSONA, "preferences": PREFERENCES})
        for payload in (direct, inferred, known):
            settings = {key: value for key, value in payload.items() if key != "messages"}
            self.assertEqual(settings, {
                "model": "Qwen3.8-27B", "temperature": 0, "stream": False, "max_tokens": 1024,
                "chat_template_kwargs": {"enable_thinking": False},
            })
        for private in ("REFERENCE_ANSWER", "WORKED_SOLUTION", "PRIVATE_RUBRIC", "PREFERENCE_RATIONALE"):
            self.assertNotIn(private, json.dumps(requests))
        self.assertIn("REFERENCE_ANSWER", console.getvalue())
        self.assertIn("PERSONA_BACKSTORY", console.getvalue())

        rows = self.rows()
        self.assertEqual([row["condition"] for row in rows], ["no_prompt", "infer_persona", "persona_known"])
        self.assertEqual([row["final_answer"] for row in rows], ["direct answer", "inferred answer", "known answer"])
        for row in rows:
            self.assertEqual(row["example_id"], pilot.EXAMPLE_ID)
            self.assertEqual(row["final_finish_reason"], "stop")
            self.assertEqual((row["model"], row["quantization"], row["mode"]), ("Qwen3.8-27B", "UD-IQ2_XS", "local"))
            self.assertEqual(row["pilot"], {"clarification_budget": 1, "respondent": "human_role_play", "grading": "manual"})
            self.assertGreaterEqual(row["final_latency_s"], 0)
        self.assertEqual(rows[1]["clarification"], CLARIFICATION)
        self.assertEqual(rows[1]["reply"], REPLY)
        self.assertGreaterEqual(rows[1]["clarification_latency_s"], 0)
        for row in (rows[0], rows[2]):
            self.assertEqual((row["clarification"], row["reply"], row["clarification_latency_s"]), (None, None, None))

    def test_selected_example_uses_the_local_simulator_and_shared_budget(self):
        example_id = "problem_1_test"
        problem_text = "Compute 3 + 3."
        second = {
            **EXAMPLE,
            "problem_id": example_id,
            "original_problem": {**EXAMPLE["original_problem"], "problem": problem_text},
        }
        with self.data.open("a", encoding="utf-8") as source:
            source.write(json.dumps(second) + "\n")
        responses = ["OK", "direct answer", CLARIFICATION, REPLY, "inferred answer", "known answer"]
        with fake_endpoint(responses) as (url, requests):
            with patch("builtins.input") as ask_human, redirect_stdout(io.StringIO()):
                pilot.main(self.live_args(url) + [
                    "--example-id", example_id, "--respondent", "local", "--max-tokens", "2048",
                ])
        ask_human.assert_not_called()

        smoke, direct, ask, simulation, inferred, known = [payload for _, payload in requests]
        question = {"role": "user", "content": problem_text}
        self.assertEqual([smoke["max_tokens"], ask["max_tokens"], simulation["max_tokens"]], [16, 96, 96])
        self.assertEqual(direct["messages"], [question])
        self.assertEqual(ask["messages"][-1], question)
        simulator_context = simulation["messages"][0]["content"].removeprefix(pilot.SIMULATOR_PROMPT)
        self.assertEqual(json.loads(simulator_context), {"persona": PERSONA, "preferences": PREFERENCES})
        self.assertEqual(simulation["messages"][1], {
            "role": "user", "content": f"Math problem\n{problem_text}\n\nClarification\n{CLARIFICATION}",
        })
        self.assertEqual(inferred["messages"], [
            question,
            {"role": "assistant", "content": CLARIFICATION},
            {"role": "user", "content": REPLY + pilot.ANSWER_NOW},
        ])
        self.assertEqual(known["messages"][-1], question)
        expected_settings = {**pilot.FINAL_SETTINGS, "max_tokens": 2048}
        for payload in (direct, inferred, known):
            self.assertEqual(
                {name: value for name, value in payload.items() if name not in ("messages", "model")},
                expected_settings,
            )
        for private in ("REFERENCE_ANSWER", "WORKED_SOLUTION", "PRIVATE_RUBRIC", "PREFERENCE_RATIONALE"):
            self.assertNotIn(private, json.dumps(requests))
        for row in self.rows():
            self.assertEqual(row["example_id"], example_id)
            self.assertEqual(row["pilot"]["respondent"], "local_model_role_play")
            self.assertEqual(row["final_settings"], expected_settings)

    def test_capped_final_answers_are_saved(self):
        partial = {"message": {"content": "Partial answer"}, "finish_reason": "length"}
        empty = {"message": {}, "finish_reason": "length"}
        with fake_endpoint(["OK", partial, CLARIFICATION, "inferred answer", empty]) as (url, requests):
            with patch("builtins.input", return_value=REPLY), redirect_stdout(io.StringIO()) as console:
                pilot.main(self.live_args(url))

        self.assertEqual(len(requests), 5)
        self.assertEqual(
            [(row["final_answer"], row["final_finish_reason"]) for row in self.rows()],
            [("Partial answer", "length"), ("inferred answer", "stop"), ("", "length")],
        )
        self.assertIn("token limit in no_prompt, persona_known", console.getvalue())

    def test_timeout_keeps_completed_conditions(self):
        replies = [
            {"choices": [{"message": {"content": reply}, "finish_reason": "stop"}]}
            for reply in ("OK", "direct answer", CLARIFICATION, "inferred answer")
        ]
        with patch("pilot.http_client") as client, patch("builtins.input", return_value=REPLY):
            client.return_value.side_effect = [*replies, TimeoutError("timed out")]
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as console:
                with self.assertRaises(SystemExit) as exit_result:
                    pilot.main(self.live_args("http://127.0.0.1:9931/v1"))

        self.assertEqual(exit_result.exception.code, 1)
        self.assertFalse(self.output.exists())
        partial, = self.output.parent.glob("run.partial-*.jsonl")
        rows = [json.loads(line) for line in partial.read_text().splitlines()]
        self.assertEqual([row["condition"] for row in rows], ["no_prompt", "infer_persona"])
        self.assertEqual(rows[1]["reply"], REPLY)
        self.assertIn("Pilot failed: timed out", console.getvalue())

    def test_wrong_smoke_response_stops_before_the_pilot(self):
        with fake_endpoint(["Wrong smoke response"]) as (url, requests):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as error:
                with self.assertRaises(SystemExit) as exit_result:
                    pilot.main(self.live_args(url))
        self.assertEqual(exit_result.exception.code, 1)
        self.assertIn("endpoint preflight", error.getvalue())
        self.assertEqual(len(requests), 1)
        self.assertFalse(self.output.exists())

    def test_two_clarifications_stop_before_requesting_a_reply(self):
        with fake_endpoint(["OK", "direct answer", "What format? How much detail?"]) as (url, requests):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as error:
                with patch("builtins.input") as reply, self.assertRaises(SystemExit):
                    pilot.main(self.live_args(url))
        reply.assert_not_called()
        self.assertIn("Expected one short clarification", error.getvalue())
        self.assertEqual(len(requests), 3)
        self.assertFalse(self.output.exists())

    def test_mock_runs_without_an_endpoint_or_a_human(self):
        with patch("pilot.http_client") as client, patch("builtins.input") as reply:
            with redirect_stdout(io.StringIO()):
                pilot.main(self.common_args + ["--mock"])
        client.assert_not_called()
        reply.assert_not_called()
        rows = self.rows()
        self.assertEqual([row["mode"] for row in rows], ["mock"] * 3)
        self.assertIn("level 4 for explanation depth", rows[1]["reply"])
        self.assertEqual(rows[1]["pilot"]["respondent"], "scripted")

    def test_existing_run_is_preserved(self):
        self.output.write_text("existing run\n", encoding="utf-8")
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            pilot.main(self.common_args + ["--mock"])
        with self.assertRaises(FileExistsError):
            pilot.write_run(self.output, [{"new": "run"}])
        self.assertEqual(self.output.read_text(encoding="utf-8"), "existing run\n")


if __name__ == "__main__":
    unittest.main()
