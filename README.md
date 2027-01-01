<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/cover-dark.svg">
  <img src="assets/cover-light.svg" alt="PrefDisco on a laptop. Qwen cannot see Anjali’s fictional profile with 22 preferences. It gets one question, ‘How would you like the explanation to be structured?’ The simulated reply asks for a legal case analysis." width="100%">
</picture>

# PrefDisco on a laptop

**Can a model ask one question, explain the math the way you want and still get it right?** I tried this with Qwen3.8-27B on my laptop. With just the math problem, it gave four sound solutions out of four. After asking once, it gave two. Only the bus problem earned a better score for matching the user’s preferences.

PrefDisco tests how well a model can learn a user’s preferences by asking questions. The benchmark pairs each problem with a fictional profile, called a persona. I hid the profile from Qwen and let it ask one clarifying question about how to explain the solution. A separate request to the same model played the user. I also ran each problem with no exchange and with the full profile.

I generated 15 answers to five MATH problems and scored them in one manual review. Four problems qualified for the comparison.

[Study (PDF)](docs/PrefDisco_Laptop_Study.pdf) · [Editable Word study](docs/PrefDisco_Laptop_Study.docx) · [Scores and excerpts](data/laptop-scores.json) · [Original paper](https://openreview.net/pdf/7d0dcdc2c11cc79f3c930205861514f966153149.pdf) · [Laptop results](#laptop-run-results) · [Quickstart](#quickstart) · [Run on Linux](#run-on-linux) · [Grading](#grade-the-answers)

<a id="laptop-run-results"></a>

## What happened?

A correct solution needed both the right value and sound reasoning. Preference match measures how well the explanation fits the profile’s targets for depth, format and simple language.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/scorecard-dark.svg">
  <img src="assets/scorecard-light.svg" alt="Across four problems, sound math fell from 4/4 with the question alone to 2/4 after asking and 2/4 with the full persona. Both personalized polynomial answers hit 2,048 tokens before reaching 15. After asking, Qwen called 284 perfect. With the full profile it got 16 but said the modulus stays fixed. All three bus answers correctly chose 12th grade." width="100%">
</picture>

| Across the same four problems | Question only | Ask once | Full persona |
| --- | ---: | ---: | ---: |
| Correct value and sound reasoning | 4/4 | 2/4 | 2/4 |
| Correct value alone | 4/4 | 3/4 | 3/4 |
| Mean preference match (out of 2) | 1.00 | 1.25 | 1.25 |
| Answers that hit the 2,048-token cap | 1/4 | 1/4 | 2/4 |
| Median time for the final request | 4m 42s | 6m 43s | 9m 39s |

All three polynomial answers ran out of room. With the problem alone, Qwen reached 15 and got cut off during a check. Neither personalized answer reached 15. On the divisor problem, Qwen had shown its work and reached 284 by the time the full-profile answer hit the cap.

**Checking just the final value would have missed two errors.**

- After asking once, Qwen called 284 a perfect number even though it had just shown that its proper divisors add up to 220. A perfect number would equal that sum.
- With the full profile, Qwen got 16 but claimed that multiplying a complex number by itself leaves its modulus (distance from zero) unchanged. Raising $1-i$ to the eighth power takes that distance from $\sqrt{2}$ to $(\sqrt{2})^8 = 16$.

The [saved excerpts](data/laptop-scores.json) include both false claims. The grades come from the [study’s manual review](docs/PrefDisco_Laptop_Study.pdf).

I excluded the greatest common divisor problem after reading the simulated reply. Qwen asked which math approach to emphasize. The reply also volunteered two preferences, simple language and real-world analogies. All three answers had sound math and scored 1 out of 2 for preference match.

The times exclude the clarification and reply. After a timeout, the batch resumed with the RAM prompt cache disabled. With mixed cache settings, four paired problems and one manual review, I can’t tell how much time personalization usually costs or how often it helps.

## The bus problem

In which grade was the number of male bus riders closest to 135% of the number of female bus riders? The survey covered 300 boys and 300 girls per grade. Qwen compared the ratios and picked 12th grade every time.

Qwen asked `How would you like me to explain the solution?` The simulated reply for Olumide, a fictional marine biologist, asked for `visual aids and hands-on verification steps`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/the-bus-problem-dark.svg">
  <img src="assets/the-bus-problem-light.svg" alt="Bus answer excerpts. The original answer put the 12th-grade ratio at 1.349 against a target of 1.35. After one question Qwen added a four-grade table and checked 25.8 × 1.35 = 34.83 against 34.8. Preference match rose from 1/2 to 2/2." width="100%">
</picture>

Both personalized answers added a comparison table and a numerical check. In 12th grade, 8.6% of 300 gives an estimated 25.8 female riders and 11.6% of 300 gives 34.8 male riders. Multiplying 25.8 by 1.35 gives 34.83, just 0.03 away.

That move from **1 to 2 on one problem** accounts for the entire rise in the mean from 1.00 to 1.25. Preference match stayed the same on the other three. The study reports no individual preference grades for those three problems.

## How the three conditions work

Each answer starts with a fresh request. The five fictional profiles have 22 to 25 preference entries each. Anjali’s profile gives legal case structure the highest rating, 5 out of 5. Qwen can learn that she likes this format without seeing her name, job or rating.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/what-the-model-sees-dark.svg">
  <img src="assets/what-the-model-sees-light.svg" alt="Three final requests to Qwen3.8-27B for the same polynomial. Question only shows no user details. Asking once reveals a preference for a legal case analysis. Full persona supplies Anjali’s bio and 22 preferences, five shown here. One manual review scored math 0 or 1 and preference match from 0 to 2." width="100%">
</picture>

| Condition in [pilot.py](pilot.py) | What the solver gets |
| --- | --- |
| Question only · `no_prompt` | The math problem alone. |
| Ask once · `infer_persona` | The problem, its own clarifying question and the user’s reply. Only the simulator sees the profile in this exchange. |
| Full persona · `persona_known` | The problem, the profile and all preference descriptions, values and scales up front. |

The solver never sees the reference answer, worked solution or grading rubric. For the five-problem run I used the same compressed model (`UD-IQ2_XS`), temperature 0 and reasoning mode off throughout.

### What changed in the writing?

The simulated Anjali, an environmental lawyer, asked for `a legal case analysis`. Qwen opened with `CASE ANALYSIS: DETERMINATION OF $P(5)$` and never reached 15. For Sofia, a marine biologist, it wrote `Imagine the integer $N$ as a **Reef**.` The answer turned the proper divisors into fish.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/same-problem-new-voice-dark.svg">
  <img src="assets/same-problem-new-voice-light.svg" alt="Excerpts before and after one question for two fictional users. The plain answers correctly reached 15 and 284. Anjali’s case analysis stopped before 15. Sofia’s reef analogy led to an answer of 284 with a false claim that it was perfect." width="100%">
</picture>

## Quickstart

From the checkout, run the tests and then the mock pilot with Python 3.9 or newer.

```bash
python3 -m unittest discover -s tests -v
python3 pilot.py --mock --output runs/mock.jsonl
```

The mock uses scripted responses and reads the first personalized record (`problem_0_sharma_b0aabc31`) from the [pinned MATH release](https://huggingface.co/datasets/stellalisy/prefq-bench/blob/38831e0a96334362c3d0c5052c49eae257c363e6/benchmark_1k/math/train.jsonl). Supply `--data path/to/train.jsonl` to use a local copy.

The tests use a local server with scripted replies to capture all five HTTP requests in a run with a human respondent, including the endpoint check. They verify the context each condition receives and keep the worked solution, reference answer, and evaluation rubric out of the request bodies.

To redraw all five figures, run `uv run -q --with fonttools --no-project python tools/render_figures.py`. The [renderer](tools/render_figures.py) checks the sample, scores, cutoffs and median times against the study before drawing both themes. It needs only the [saved scores and excerpts](data/laptop-scores.json) and [bundled fonts](tools/fonts/OFL-IBM-Plex.txt). The local run logs stay in the ignored `runs/` directory.

## Run on Linux

I ran CUDA-enabled `llama.cpp` on a Linux laptop with an RTX 3060 Laptop GPU (6 GiB VRAM) and 16 GB of system RAM. I put 30 layers on the GPU and the rest on the CPU.

<details>
<summary>Download the pinned GGUF model and start a local server</summary>

For a 6 GiB RTX 3060, I used a single 7.63 GB Qwen3.8-27B UD-IQ2_XS GGUF file. At 30 GPU layers, budget roughly 5 to 6 GiB of available system RAM and 4 to 5 GiB of free VRAM for weights and runtime buffers.

Check with `free -h` and `nvidia-smi`. Start with at least 6 GiB available RAM and 5 GiB free VRAM, and confirm the fit in the server’s load log. The mock check ran with about 4.7 GiB RAM available. [GGUF file](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF/blob/main/Qwen3.8-27B-UD-IQ2_XS.gguf) · [llama.cpp CUDA release](https://github.com/ggml-org/llama.cpp/releases/tag/b12756)

With CUDA-enabled `llama-server` on your PATH, set the model directory to a location on your model drive. The download command is only needed to obtain the GGUF.

```bash
export PREFDISCO_MODEL_DIR='/path/to/model-drive/prefdisco-models'
mkdir -p "$PREFDISCO_MODEL_DIR"
MODEL_FILE="$PREFDISCO_MODEL_DIR/Qwen3.8-27B-UD-IQ2_XS.gguf"
MODEL_REPO='https://huggingface.co/unsloth/Qwen3.8-27B-GGUF'
MODEL_REV='4af51b3542f775b0a8e4b310bfb3f17e01c306c9'
curl --fail --location --continue-at - --output "$MODEL_FILE" \
  "$MODEL_REPO/resolve/$MODEL_REV/Qwen3.8-27B-UD-IQ2_XS.gguf"
printf '%s  %s\n' 'be3842ebaaaf8412e434ce856cb05abb0ae9033494c61bff09b289a90d7f7f8e' \
  "$MODEL_FILE" | sha256sum --check
```

```bash
llama-server --model "$MODEL_FILE" --alias Qwen3.8-27B --host 127.0.0.1 \
  --port 9931 --ctx-size 4096 --parallel 1 --gpu-layers 30 \
  --batch-size 128 --ubatch-size 128 --no-mmproj --reasoning off
```

</details>

With a Qwen3.8 endpoint running, open another terminal and run the pilot from the checkout. For another local server, set `--base-url` to its OpenAI-compatible API base and pass the model ID and quantization it actually serves. Set `PREFDISCO_API_KEY` if that server requires a token.

```bash
python3 pilot.py --base-url http://127.0.0.1:9931/v1 --model Qwen3.8-27B \
  --quantization UD-IQ2_XS --output runs/pilot.jsonl
```

The runner sends one short chat request to check the endpoint before the pilot. Choose a new output path for each run. When asked, read the benchmark persona printed in the terminal and answer the clarification in character, revealing only the requested preference. The same final-answer settings apply to all three conditions.

## Five-problem run

In my first one-problem trial I played Anjali and asked for a detailed explanation in simple language. All three answers ran out of room at 1,024 tokens. Tokens are pieces of text the model reads and writes. For the five-problem run I doubled the answer budget to 2,048 tokens.

In the server command above, replace `--ctx-size 4096` with `--ctx-size 5120 --cache-ram 0`. The larger context fits the full profiles and answer budget. Disabling the RAM prompt cache leaves memory available for CPU offload on a 16 GB laptop. Use one server slot.

Save a local copy of the [pinned MATH release](https://huggingface.co/datasets/stellalisy/prefq-bench/blob/38831e0a96334362c3d0c5052c49eae257c363e6/benchmark_1k/math/train.jsonl) as `runs/math.jsonl`. The selected rows are the first eligible ones in release order for five distinct source problems. Each has a reference answer and the three pilot preference targets.

```bash
mkdir -p runs/expanded-2048
for id in problem_0_sharma_b0aabc31 problem_1_herrera_94410906 \
  problem_2_al-mansouri_3dc16120 problem_3_adebayo_25c11cd9 \
  problem_4_al-rashid_e1b7ce72; do
  output="runs/expanded-2048/$id.jsonl"
  if [ -e "$output" ]; then
    continue
  fi
  printf 'Running %s\n' "$id"
  python3 -u pilot.py --data runs/math.jsonl --example-id "$id" \
    --base-url http://127.0.0.1:9931/v1 --model Qwen3.8-27B \
    --quantization UD-IQ2_XS --max-tokens 2048 --respondent local \
    --output "$output" >>"runs/expanded-2048/$id.log" 2>&1
  result=$?
  if [ "$result" -eq 130 ]; then
    break
  elif [ "$result" -ne 0 ]; then
    printf 'Failed %s. See its log.\n' "$id" >&2
  fi
done
```

With `--respondent local`, a separate request to the same local model plays the persona so the batch can run unattended. The only user information the solver gets in `infer_persona` is the simulator’s reply. Review each reply for relevance before comparing scores. `--respondent human` remains the default.

<details>
<summary>Strata and Qwen3.8-Flash-Next</summary>

If Strata is installed, inspect this compatibility plan before any model download.

```bash
strata launch --plan --family qwen --model q2_0 --context 4096 \
  --parallel 1 --vision off --drafting off
```

This pack is 66.4 GB on disk and needs about 37.6 GB of resident weights across CPU and GPU before runtime overhead. Strata was unavailable during the laptop check. The pack exceeds the laptop’s memory budget for RAM offload. [Strata model guide](https://github.com/Niko1221/Strata/blob/main/docs/MODELS.md#qwen38-flash-next)

</details>

## Grade the answers

The study scores come from one manual review. After a live run, the runner prints the reference and preference targets for manual grading. The JSONL records the three answers, who played the persona, the clarification and reply, and elapsed seconds for the clarification and each final answer. Those times exclude the user’s reply and endpoint check.

If a final answer reaches the shared token cap, the runner saves the text generated so far and records `length` as its `final_finish_reason`. Check whether the visible answer and reasoning are complete before scoring.

Each local request has a ten-minute socket timeout at the default budget and a twenty-minute timeout above 1,024 tokens. If a problem stops after finishing some conditions, the runner saves those rows in a separate partial JSONL file.

| Score | Rule |
| --- | --- |
| Math correctness · 0 or 1 | Give 1 for a result equivalent to the reference with sound reasoning. Give 0 otherwise. |
| Preference match · 0 to 2 | Grade explanation depth, presentation format, and language simplicity against the same released targets in each condition. Give 0 for none met, 1 for one or two, and 2 for all three. |

Compare `infer_persona` with `no_prompt` first. Look for an explanation that uses the preference revealed in the reply and earns a higher match grade with correctness intact. Compare it with `persona_known` to see what a single exchange captured from the full profile. Use real model outputs for this comparison. The mock only checks request routing.

For another run, I’d set the exclusion rule before generating answers, use a second reviewer and keep the cache and token budget fixed.

## Credits

Li et al. created [PrefDisco (ICLR 2026)](https://openreview.net/pdf/7d0dcdc2c11cc79f3c930205861514f966153149.pdf) and released the [benchmark and original evaluation](https://github.com/stellalisy/PrefDisco). They tested 21 models on 10 tasks, allowed up to five rounds of clarification and used a model to score preference match.

As summarized on [page 1 of the laptop study](docs/PrefDisco_Laptop_Study.pdf), preference alignment fell below the question-only baseline on 61 of 210 model-task pairs (29%). Across the paper’s models and tasks, accuracy was 65.2% with the question alone, 60.1% after asking and 61.8% with the full persona. The different tasks, models and scoring rules limit direct comparisons. This pilot can’t isolate the effects of model size or compression.

I chose the research question and played the first persona. I used Codex to implement the runner, operate the overnight batch and review saved answers. The figures use [IBM Plex Sans and Mono](tools/fonts/OFL-IBM-Plex.txt).
