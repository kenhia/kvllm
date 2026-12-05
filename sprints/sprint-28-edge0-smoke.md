# Sprint 28: Edge0-145B smoke test (RA candidate, non-vLLM backend)

**Proposal:** korg:5200 (slice of program korg:5204, "Low-hanging fruit, 2026-12-05")
· **Work item:** #4607. **Branch:** `28-edge0-smoke` · **Driving model:** Claude Opus, as a
headless karc leg (`kvllm-d5e9bc`) on kai under an overseer session.

## Goal

Ken authorised a **smoke test only** (staff meeting, 2026-11-27, WI 4607 comment 5210). The
test covers the tool-call contract plus measured speed on the 32 GB card. He allowed kvllm to
go down this weekend, ideally restored before kmon's ~03:01 PST run (comment 5370). The full
14-rung interview is **not** authorised: if the smoke passes, that is a new ask.

## Premise check (2026-12-05 14:35 PST, kai)

- **The weights exist as described. The premise holds.** `Edge0/Edge0-145B-NVFP4` is at
  revision `8109172f603900ab820f0c7a553083393de5ec73`, 113.8 GB with the 16 MB `assets/`
  directory excluded. Its files match the WI: `experts.bin` 47.6 GB, `ple-fp8.gguf` 51.2 GB,
  `latent_dense_q{4,8}.bin` and `model-skeleton.gguf`.
- **The runtime builds from source as described. The premise holds.** The repo is
  `Edge0-AI/edge0` at `4d83fa7` (2026-12-01). The 145B path is `edge0-infer serve`, which
  starts `edge0-strata` (`build/strata`) with its Python server.
- **The tool-call format was "undocumented". It has drifted, in the WI's favour.** The
  release's `tokenizer/chat_template.jinja` uses the Qwen3.8 XML form:
  `<tool_call><function=…><parameter=…>`. edge0-strata's `serve/frontend.py` OutputParser
  reads that form and has a test suite around it (`test_native_tool_parser.py`,
  `test_tool_call_envelope.py` and others). Its server also accepts `reasoning_effort` and
  `chat_template_kwargs`. The smoke is still the test.
- **The name loose end is settled.** `model.json` reads `"model_name": "edge0-145b-fp4"`.
  The edge0-infer doc maps that to the registration alias `edge0_145b`, so the served name
  is `edge0_145b`. Separately, `model.json` says `active_params: "6.6 B"`, while the model
  docs say 10.12B active. That is a release inconsistency; it does not affect the smoke.

## License (read in full before anything ran)

The **Edge0 Community Model License 1.0** covers homelab RA use. §3(a) allows personal use
and local deployment, and §3(d) allows internal use "when You are not making a Commercial
Model Offering". The §4 reservations are paid model distribution, a commercial inference
service for third parties, and a *commercial* independent coding/office assistant. None of
them applies to a private resident agent. The upstream **Qwen Community License 1.0** (in
`third-party/`) adds nothing for internal use that exposes nothing to third parties.

## Build (kvllm up throughout)

The build ran while kvllm kept the GPU and stayed up. Compiling for `native` needs only the
toolkit, not the card's memory.

- **edge0-strata:** pinned llama.cpp `3cf0325` for ggml; CUDA 13.2 `nvcc`;
  `-DCMAKE_CUDA_ARCHITECTURES=native` (sm_120); `cmake --build build --target strata`. It
  produced `build/strata` (94 MB) in about 8 minutes. The repo's own
  `requirements-build.txt` supplied Ninja and CMake, installed into the engine's `.venv`
  next to the runtime requirements. Nothing was installed system-wide.
- **edge0-infer:** `cmake --preset cpu`. Per the docs, it needs no GPU backend for the
  delegated models. `edge0-infer info` reports engine 0.2.0 at `4d83fa7`, unmodified.

Everything is under `/scratch/edge0/`: the `edge0/` checkout, `Edge0-145B-NVFP4/` weights,
and `logs/`. The download and both builds ran as transient `systemd-run --user` units,
because a karc leg's own background jobs die with its turn.

## Smoke: PASS (14:56–14:59 PST)

The full record is
`model-research/ra-interview/envelope/smoke/edge0-145b-nvfp4-2026-12-05.md`, with the raw
outputs beside it.

- **Timing.** kvllm was stopped at 14:56 PST and the GPU drained to 2 MiB. `edge0-infer serve`
  was then started as a transient unit. It printed `Listening:` 38 s later, using 31.7 GB VRAM.
- **Tool-call contract.** It passed under the default settings, `enable_thinking:false`, and
  `reasoning_effort` low, medium and xhigh. Every run returned `391` with
  `reasoning_content`, and a well-formed `get_service_status` call with `finish: tool_calls`.
  A tool round trip worked, and `tool_choice:"none"` was honoured.
- **Speed.**
  - Board probe, warm: 147–164 tok/s decode. The incumbent's board row reads 61.1.
  - 1024-token decode: 120 tok/s.
  - Prefill: 3.6–4.0k tok/s from 16K to 52K.
- **The full 14-rung interview was not started**, per the authorisation. WI 4607 stays
  `open`. The next step is a new ask to Ken.

## Restore (15:00–15:01 PST)

`edge0-serve` was stopped, no strata or edge0-infer process remained, and the GPU was back to
2 MiB. Then `systemctl --user start kvllm.service`. Every check required by the brief passed
at 15:01 PST:

- `kvllm.service` and `kvllm-helper.service` are both `active`. The helper's `/api/status`
  returns 200 with `v1_ready: true`.
- The live `vllm serve` argv carries `--revision f0b7c9e722f5565102fff8481c99e4d86ae099c7`
  and `--enable-prompt-tokens-details`.
- `/v1/models` serves the incumbent `qwen3.8-27b-nvfp4`. This was compared in-shell, because
  the tool output redacts that string: it equals the value of a classified `.env` key.
- A short chat completion returned `ok` with `finish: stop`, and
  `usage.prompt_tokens_details` was present.

Total kvllm downtime was about 5 minutes, so kmon's 03:01 PST run is untouched.

**Left in place:** the weights at `/scratch/edge0/Edge0-145B-NVFP4` (107 GiB, 114.4 GB) for a
possible full interview, and the built runtime at `/scratch/edge0/edge0` (1.1 GB). The logs
are under `/scratch/edge0/logs/`.

## Decisions taken

- **Scope stayed on the smoke, plus a few cheap contract and speed extras:** a tool round
  trip, `tool_choice:none`, a long decode and three prefill lengths. They took seconds with
  the model already loaded, and they give the next ask real numbers. They are not interview
  rungs.
- **Ninja came from the engine's own `requirements-build.txt` into its `.venv`.** That avoided
  an apt install on kai, so there is no machine change to record.
- **No repo code changed.** No `models.toml` row was added: kvllm cannot serve a non-vLLM
  backend, and adding one is the adoption decision.

## Follow-ups

- **A new ask to Ken: run the full 14-rung interview on Edge0-145B against the incumbent?**
  It needs kvllm down for the interview's duration, and it needs `interview.run` pointed at
  `edge0_145b` on port 8000. The smoke shows the API surface it uses works. This is Ken's
  decision, so it is a question, not a work item.

## Deployed

**Nothing deployed this sprint: a deliberate no-op.** The squash merge `6a5e968` (PR #16)
touched only `sprints/`, `model-research/ra-interview/envelope/smoke/` and
`interview/README.md`. None of these is on the serve path, so the declared `deploy-kvllm`
step had nothing to restart. The overseer's clearance said the same: "sprint-ship only, no
deploy" (korg:5200 comment 5402).

The overseer also verified on kai at 15:03 PST that `kvllm.service` was serving the
incumbent with the pinned `--revision` and `--enable-prompt-tokens-details`.
