# PrefDisco · The one-question pilot

> Does one clarifying question help the same Qwen3.8 model explain math the way a user prefers while keeping its answer correct?

One clarification per problem, three conditions, and a local inference endpoint. The one-problem pilot expands to five distinct released MATH problems. Based on [PrefDisco at ICLR 2026](https://openreview.net/pdf/7d0dcdc2c11cc79f3c930205861514f966153149.pdf).

[Laptop results](#laptop-run-results) &nbsp;·&nbsp; [Quickstart](#quickstart) &nbsp;·&nbsp; [Run on Linux](#run-on-linux) &nbsp;·&nbsp; [Grade the answers](#grade-the-answers)

```mermaid
flowchart LR
    item["One released<br/>MATH item"]
    direct["no_prompt<br/>Question only"]
    infer["infer_persona<br/>Qwen asks once"]
    known["persona_known<br/>Full profile and preferences"]
    reply["One focused<br/>persona reply"]
    answer["Same Qwen3.8<br/>Final answer in each condition"]
    math["Math correctness"]
    preference["Preference match"]

    item --> direct --> answer
    item --> infer --> reply --> answer
    item --> known --> answer
    answer --> math
    answer --> preference

    classDef source fill:#134e4a,stroke:#14b8a6,color:#fff
    classDef exchange fill:#312e81,stroke:#818cf8,color:#fff
    classDef scoring fill:#713f12,stroke:#f59e0b,color:#fff
    class item,answer source
    class infer,reply exchange
    class math,preference scoring
```

## Laptop run results

[Read the research paper (PDF)](docs/PrefDisco_Laptop_Study.pdf) · [Download the editable Word file](docs/PrefDisco_Laptop_Study.docx)

The laptop generated all **15 answers across five MATH problems**. Four problems met the focused-reply rule and enter the paired comparison below. A separate request to the same local model played the benchmark persona during this unattended batch. All conditions used Qwen3.8-27B `UD-IQ2_XS`, a 2,048-token final-answer cap, and temperature 0. Inference ran on a Linux laptop with an RTX 3060 Laptop GPU (6 GiB VRAM), 16 GB of system RAM, and 30 layers offloaded to the GPU through `llama.cpp`.

| Measure across four paired problems | Question only | One clarification | Full persona |
| --- | ---: | ---: | ---: |
| Correct result and sound reasoning | **4/4** | 2/4 | 2/4 |
| Correct final value | **4/4** | 3/4 | 3/4 |
| Mean preference match (out of 2) | 1.00 | **1.25** | **1.25** |
| Final answers that reached the token cap | 1/4 | 1/4 | 2/4 |
| Median final request time | 4m 42s | 6m 43s | 9m 39s |

On the bus-ridership problem, the clarification surfaced a preference for visuals and hands-on verification. Both personalized answers added a comparison table and a numerical check, kept the correct answer, and earned full preference credit. This one problem accounts for the entire increase in mean preference match. The same run also shows why the math grade checks the reasoning. One answer reached 284 and then incorrectly called it a perfect number. Another reached 16 for a complex-number modulus and gave a false rule about repeated multiplication.

The fifth problem, about a greatest common divisor, was excluded from the paired scores because the simulated reply volunteered two preferences beyond the choice the model asked about. All three answers for that problem had correct math and earned 1 out of 2 for preference match. The paired results use one manual review of three preference dimensions. Final-request times exclude the clarification and reply, and the run resumed with the RAM prompt cache disabled after a timeout. Treat the figures as observations from this laptop pilot.

## Quickstart

From the checkout, run the tests and then the mock pilot with Python 3.9 or newer.

```bash
python3 -m unittest discover -s tests -v
python3 pilot.py --mock --output runs/mock.jsonl
```

The mock uses scripted responses and reads the first personalized record (`problem_0_sharma_b0aabc31`) from the [pinned MATH release](https://huggingface.co/datasets/stellalisy/prefq-bench/blob/38831e0a96334362c3d0c5052c49eae257c363e6/benchmark_1k/math/train.jsonl). Supply `--data path/to/train.jsonl` to use a local copy. The tests capture all five HTTP requests of a live-shaped run, including the endpoint check. They verify the context each condition receives and keep the worked solution, reference answer, and evaluation rubric out of the request bodies.

## Run on Linux

Use a ready Qwen3.8 endpoint if available. For a 6 GiB RTX 3060, the fallback is a single **7.63 GB Qwen3.8-27B UD-IQ2_XS GGUF** with partial GPU offload. At 30 GPU layers, budget roughly **5 to 6 GiB available system RAM** and **4 to 5 GiB free VRAM** for weights and runtime buffers. Check with `free -h` and `nvidia-smi`. Start with at least 6 GiB available RAM and 5 GiB free VRAM, and confirm the fit in the server’s load log. The mock check ran with about 4.7 GiB RAM available. [GGUF file](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF/blob/main/Qwen3.8-27B-UD-IQ2_XS.gguf) · [llama.cpp CUDA release](https://github.com/ggml-org/llama.cpp/releases/tag/b12756)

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

In another terminal, from the checkout, run the pilot. For another local server, set `--base-url` to its OpenAI-compatible API base and pass the model ID and quantization it actually serves. Set `PREFDISCO_API_KEY` if that server requires a token.

```bash
python3 pilot.py --base-url http://127.0.0.1:9931/v1 --model Qwen3.8-27B \
  --quantization UD-IQ2_XS --output runs/pilot.jsonl
```

The runner sends one short chat request to check the endpoint before the pilot. When asked, read the benchmark persona printed in the terminal and answer the clarification in character, revealing only the requested preference. The same final-answer settings apply to all three conditions.

### Five-problem run

Start the same server with `--ctx-size 5120 --cache-ram 0`. The larger context fits the full profiles and 2,048-token answer budget. Disabling the RAM prompt cache leaves memory available for CPU offload on a 16 GB laptop. Use one server slot and save a local copy of the pinned MATH release as `runs/math.jsonl`. The selected rows are the first eligible ones in release order for five distinct source problems. Each has a reference answer and the three pilot preference targets.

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

With `--respondent local`, a separate request to the same local model plays the persona so the batch can run unattended. The solver gets only the simulator's reply in `infer_persona`. Review each reply for relevance before comparing scores. `--respondent human` remains the default.

<details>
<summary>Strata and Qwen3.8-Flash-Next</summary>

If Strata is installed, inspect this compatibility plan before any model download.

```bash
strata launch --plan --family qwen --model q2_0 --context 4096 \
  --parallel 1 --vision off --drafting off
```

This pack is **66.4 GB** on disk and needs about **37.6 GB** of resident weights across CPU and GPU before runtime overhead. Strata was unavailable during the laptop check. The pack exceeds the laptop’s memory budget for RAM offload. [Strata model guide](https://github.com/Niko1221/Strata/blob/main/docs/MODELS.md#qwen38-flash-next)

</details>

## Grade the answers

The pilot uses one clarification and manual grades. The runner prints the reference and preference targets after a live run. The JSONL records the three answers, who played the persona, the clarification and reply, and request times in seconds. The reply time and endpoint check are excluded from those times.

If a final answer reaches the shared token cap, the runner saves the text generated so far and records `length` as its `final_finish_reason`. Check whether the visible answer and reasoning are complete before scoring.

Each local request has a ten-minute socket timeout at the default budget and a twenty-minute timeout above 1,024 tokens. If a problem stops after finishing some conditions, the runner saves those rows in a separate partial JSONL file.

| Score | Rule |
| --- | --- |
| **Math correctness · 0 or 1** | Give 1 for a result equivalent to the reference with sound reasoning. Give 0 otherwise. |
| **Preference match · 0 to 2** | Grade explanation depth, presentation format, and language simplicity against the same released targets in each condition. Give 0 for none met, 1 for one or two, and 2 for all three. |

Compare `infer_persona` with `no_prompt` first. Look for an explanation that uses the preference revealed in the reply and earns a higher match grade with correctness intact. Compare it with `persona_known` to see what a single exchange captured from the full profile. Use real model outputs to grade the research question.

Released data and the original evaluation are from [the upstream PrefDisco project](https://github.com/stellalisy/PrefDisco).
