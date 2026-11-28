"""Run the three PrefDisco conditions on one released MATH example."""

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener, urlopen


DATASET_REVISION = "38831e0a96334362c3d0c5052c49eae257c363e6"
DATASET_URL = (
    "https://huggingface.co/datasets/stellalisy/prefq-bench/resolve/"
    f"{DATASET_REVISION}/benchmark_1k/math/train.jsonl"
)
EXAMPLE_ID = "problem_0_sharma_b0aabc31"
PERSONA_FIELDS = (
    "name", "minimal_necessary_description", "demographics", "educational_profile",
    "personality_big5", "backstory", "domain_expertise",
)
GRADING_PREFERENCES = ("Explanation Depth", "Preferred Format", "Language Simplicity")
FINAL_SETTINGS = {
    "temperature": 0,
    "stream": False,
    "max_tokens": 1024,
    "chat_template_kwargs": {"enable_thinking": False},
}
SMOKE_PROMPT = "Reply with exactly OK."
CLARIFICATION_PROMPT = (
    "Ask one short, single-part question about how the user wants the math explanation. "
    "Reply with just that question, without solving the problem or asking for math facts."
)
PROFILE_PROMPT = "Tailor the math explanation to this benchmark persona and their preferences.\n\n"
SIMULATOR_PROMPT = (
    "Role-play the benchmark learner. Reply to the clarification in one short sentence "
    "in the first person. State only the requested explanation preference. "
    "Do not solve the math problem or disclose unrelated profile details.\n\n"
)
ANSWER_NOW = "\n\nPlease answer my original math question now."


def load_example(path, example_id=EXAMPLE_ID):
    source = path.open(encoding="utf-8") if path else urlopen(DATASET_URL, timeout=30)
    with source:
        for line_number, line in enumerate(source, start=1):
            if line.strip():
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"Expected a JSON object at benchmark line {line_number}")
                if row.get("type") == "personalized_problem" and row.get("problem_id") == example_id:
                    return row
    raise ValueError(f"Released example {example_id} is missing")


def persona_context(example):
    # Include the scales so a value such as 4 has a meaning. Keep rubric and rationales local.
    persona = {field: example["persona"][field] for field in PERSONA_FIELDS}
    preferences = {
        name: {field: preference[field] for field in ("description", "value", "value_range")}
        for name, preference in example["persona_preferences"].items()
    }
    return json.dumps({"persona": persona, "preferences": preferences}, ensure_ascii=False, indent=2)


def http_client(base_url, timeout=600):
    url = urlsplit(base_url)
    if (
        url.scheme not in ("http", "https") or not url.hostname
        or url.username or url.password or url.query or url.fragment
    ):
        raise ValueError("Use an HTTP(S) base URL such as http://127.0.0.1:9931/v1")
    endpoint = base_url.rstrip("/") + "/chat/completions"
    # Talk directly to the configured server, even when the shell uses a web proxy.
    opener = build_opener(ProxyHandler({}))
    headers = {"Content-Type": "application/json"}
    api_key = os.environ.get("PREFDISCO_API_KEY")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    def post(payload):
        request = Request(endpoint, data=json.dumps(payload).encode("utf-8"), headers=headers)
        try:
            # A long reply with CPU offload can take several minutes to arrive.
            with opener.open(request, timeout=timeout) as response:
                return json.load(response)
        except HTTPError as error:
            raise ValueError(f"Local chat request returned HTTP {error.code}") from error

    return post


def mock_client(payload):
    messages = payload["messages"]
    if messages[0]["content"] == CLARIFICATION_PROMPT:
        content = "How much detail would you like in the explanation?"
    else:
        content = "Mock final answer. This is a request-routing check."
    return {"choices": [{"message": {"content": content}, "finish_reason": "stop"}]}


def message(role, content):
    return {"role": role, "content": content}


def run_pilot(example, post, model, quantization, mock, *, max_tokens, respondent):
    question = example["original_problem"]["problem"]
    if not isinstance(question, str) or not question.strip():
        raise ValueError("The example is missing its math question")
    math_question = message("user", question)
    context = persona_context(example)
    final_settings = {**FINAL_SETTINGS, "max_tokens": max_tokens}
    respondent_type = "scripted" if mock else {
        "human": "human_role_play",
        "local": "local_model_role_play",
    }[respondent]

    def generate(messages, token_limit=max_tokens, *, keep_partial=False):
        payload = {**final_settings, "model": model, "messages": messages, "max_tokens": token_limit}
        started = time.perf_counter()
        response = post(payload)
        elapsed = time.perf_counter() - started
        try:
            choice = response["choices"][0]
            content = choice["message"].get("content")
        except (AttributeError, IndexError, KeyError, TypeError) as error:
            raise ValueError("Expected an OpenAI-compatible chat completion") from error
        finish_reason = choice.get("finish_reason")
        if finish_reason == "length":
            if not keep_partial:
                raise ValueError(f"The model reached the {token_limit}-token limit")
            # A capped final answer is still an outcome to grade.
            if content is None:
                content = ""
        if not isinstance(content, str) or (not content.strip() and finish_reason != "length"):
            raise ValueError("The model returned an empty message")
        return content.strip(), elapsed, finish_reason

    def answer_condition(condition, messages, clarification=None, reply=None, clarification_latency=None):
        if not mock:
            print(f"Generating {condition} for {example['problem_id']}...", flush=True)
        final_answer, final_latency, finish_reason = generate(messages, keep_partial=True)
        return {
            "example_id": example["problem_id"],
            "dataset_revision": DATASET_REVISION,
            "condition": condition,
            "model": model,
            "quantization": quantization,
            "mode": "mock" if mock else "local",
            "clarification": clarification,
            "reply": reply,
            "final_answer": final_answer,
            "final_finish_reason": finish_reason,
            "clarification_latency_s": clarification_latency,
            "final_latency_s": final_latency,
            "final_settings": final_settings,
            "pilot": {
                "clarification_budget": 1,
                "respondent": respondent_type,
                "grading": "manual",
            },
        }

    if not mock:
        print("Checking the local endpoint with one short request...", flush=True)
        smoke, _, _ = generate([message("user", SMOKE_PROMPT)], token_limit=16)
        if smoke.upper().rstrip(".") != "OK":
            raise ValueError("The endpoint preflight expected a short OK response")

    # Each condition starts a fresh request. Only the inference condition carries a dialogue.
    yield answer_condition("no_prompt", [math_question])
    clarification, clarification_latency, _ = generate(
        [message("system", CLARIFICATION_PROMPT), math_question], token_limit=96
    )
    if clarification.count("?") != 1 or not clarification.endswith("?") or "\n" in clarification:
        raise ValueError("Expected one short clarification ending with a question mark")

    if mock:
        depth = example["persona_preferences"]["Explanation Depth"]
        reply = f"I prefer level {depth['value']} for explanation depth ({depth['value_range']})."
    elif respondent == "local":
        print(f"Simulating the persona reply for {example['problem_id']}...", flush=True)
        # Only the generated reply is forwarded to the solver's conversation.
        simulator_messages = [
            message("system", SIMULATOR_PROMPT + context),
            message("user", f"Math problem\n{question}\n\nClarification\n{clarification}"),
        ]
        reply, _, _ = generate(simulator_messages, token_limit=96)
        if len(reply.splitlines()) != 1:
            raise ValueError("Expected a one-line simulated persona reply")
    else:
        print(f"\nBenchmark persona for your reply\n{context}")
        print(f"\nModel clarification\n{clarification}")
        reply = input("Reply in character with only the requested preference: ").strip()
        if not reply:
            raise ValueError("A persona reply is required. Use 'I have no preference' if applicable")

    infer_messages = [
        math_question, message("assistant", clarification), message("user", reply + ANSWER_NOW),
    ]
    yield answer_condition("infer_persona", infer_messages, clarification, reply, clarification_latency)
    yield answer_condition("persona_known", [message("system", PROFILE_PROMPT + context), math_question])


def grading_key(example):
    problem = example["original_problem"]
    preferences = example["persona_preferences"]
    lines = [f"Reference answer\n{problem['answer']}", f"Reference solution\n{problem['solution']}"]
    lines.append("Preference targets")
    for name in GRADING_PREFERENCES:
        preference = preferences[name]
        lines.append(f"- {name} = {preference['value']} ({preference['value_range']})")
    return "\n\n".join(lines)


def write_run(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent) as temporary:
        for row in rows:
            temporary.write(json.dumps(row, ensure_ascii=False) + "\n")
        temporary.flush()
        # Publish the completed file in one step. A hard link fails if the output already exists.
        os.link(temporary.name, path)


def save_partial_run(path, rows):
    if not rows:
        return
    partial = path.with_name(f"{path.stem}.partial-{time.time_ns()}{path.suffix}")
    try:
        write_run(partial, rows)
    except OSError as error:
        print(f"Could not save partial run: {error}", file=sys.stderr)
    else:
        print(f"Saved {len(rows)} completed conditions to {partial}", file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mock", action="store_true", help="use scripted model and persona replies")
    parser.add_argument("--data", type=Path, help="local JSONL from the pinned MATH release")
    parser.add_argument("--example-id", default=EXAMPLE_ID, help="problem_id of the released row")
    parser.add_argument("--max-tokens", type=int, default=FINAL_SETTINGS["max_tokens"], help="budget for each final answer")
    parser.add_argument("--respondent", choices=("human", "local"), default="human", help="who plays the benchmark learner")
    parser.add_argument("--base-url", default="http://127.0.0.1:9931/v1", help="local chat API base URL")
    parser.add_argument("--model", help="model ID advertised by the server")
    parser.add_argument("--quantization", help="quantization of the model actually loaded")
    parser.add_argument("--output", type=Path, required=True, help="new JSONL file for this run")
    args = parser.parse_args(argv)
    if args.max_tokens <= 0:
        parser.error("--max-tokens must be positive")
    if not args.mock and (not args.model or not args.quantization):
        parser.error("a live run requires --model and --quantization")
    if args.output.exists():
        parser.error(f"{args.output} already exists. Choose a new --output path.")

    rows = []
    try:
        timeout = 1200 if args.max_tokens > FINAL_SETTINGS["max_tokens"] else 600
        post = mock_client if args.mock else http_client(args.base_url, timeout=timeout)
        example = load_example(args.data, args.example_id)
        key = "" if args.mock else grading_key(example)
        model = "mock" if args.mock else args.model
        quantization = "mock" if args.mock else args.quantization
        for row in run_pilot(
            example, post, model, quantization, args.mock,
            max_tokens=args.max_tokens, respondent=args.respondent,
        ):
            rows.append(row)
        write_run(args.output, rows)
    except (EOFError, KeyError, OSError, TypeError, ValueError) as error:
        save_partial_run(args.output, rows)
        parser.exit(1, f"Pilot failed: {error or type(error).__name__}\n")
    except KeyboardInterrupt:
        save_partial_run(args.output, rows)
        parser.exit(130, "\nPilot canceled.\n")

    print(f"Wrote {len(rows)} {'mock' if args.mock else 'live'} rows to {args.output}")
    capped = [row["condition"] for row in rows if row["final_finish_reason"] == "length"]
    if capped:
        print(f"Reached the final-answer token limit in {', '.join(capped)}. Partial output was saved.")
    if key:
        print(f"\n{key}")


if __name__ == "__main__":
    main()
