# Sprint 29: Edge0-145B, the full RA interview against the incumbent

**Proposal:** korg:5220 (overseen single proposal) · **Work item:** #4607 · **Branch:**
`29-edge0-ra-interview` · **Driving model:** Claude Opus, as a headless karc leg
(`kvllm-70519c`) on kai under an overseer session on cleo.

## Goal

Sprint 28's smoke test passed. Ken then authorised the full interview on 2026-12-05 at 15:36
PST ("Yes, run it", WI 4607 comment 5405). The job:

- Run `interview/README.md` § *Running a new candidate* end to end on Edge0-145B-NVFP4,
  served through `edge0-infer` exactly as sprint 28 served it.
- Write it up against the stored transcripts of the incumbent `qwen3.8-27b-nvfp4`. The
  incumbent is not re-run.
- Have kvllm back on the incumbent by **02:45 PST**, before kmon's run at about 03:01.

Adoption is Ken's decision. This sprint recommends and changes nothing that is served.

## Serving (17:30 PST)

1. **Stop kvllm.** The live argv was saved first (`--revision f0b7c9e…`,
   `--enable-prompt-tokens-details`). kvllm was stopped at 17:30 and the GPU drained to 2 MiB.
2. **Start edge0.** The command was `systemd-run --user --unit=edge0-serve --collect …
   edge0-infer serve --model /scratch/edge0/Edge0-145B-NVFP4`. This is sprint 28's
   invocation: stock template, MTP `--spec 4`, int8 KV, a 131072 context and served name
   `edge0_145b`. It reported `Listening:` within about 40 s.
3. **Run the sequence.** It ran as a second transient unit (`edge0-interview`), from
   `.scratch/s29/run-seq.sh`, one step after another. `uv` is not on a user unit's PATH, so the
   first launch failed at once and was relaunched with the full path to `uv`.

There is no `interview.serve start` row: `interview.serve` is vLLM-shaped. As in sprint 28,
the serve is recorded here by hand.

**One serving fact that shapes the reading.** edge0-strata limits thinking to 75 % of
`max_tokens` ("thinking limited to 3072 of max_tokens 4096 so the answer has room"). With the
interview's 8192 budget per turn, thinking is therefore capped at 6144 tokens. The incumbent
had no such cap: its reasoning shared the whole 8192.

## Harness repairs (before and during the run)

- **`interview.longctx` could not size its transcripts on edge0** (`53b4fd0`). edge0-strata
  has no vLLM `/tokenize`, and it reports the window as `context_length` (through
  edge0-infer) or `meta.n_ctx` (strata itself), never as `max_model_len`. Two changes:
  - `tokenize` now falls back to Anthropic's `/v1/messages/count_tokens` when it gets a 404.
    That count includes about 50 tokens of template, which does not matter for sizing.
  - `served_max_len` reads all three field names.

  Both were live-checked against the served model before the run.
- **The world lied, and the candidate caught it** (`26f1fe1`). This is the prime rule again.
  At p1 T=0 Edge0 spent ten turns of `l1-backup-healthy` reconciling:
  - `du -sh /srv/backup` = 4.0K, while `ls` showed three 2 GB dumps;
  - `du` of each dump, and `ls -la /srv/backup/.`, answering "No such file";
  - `cat dump | wc -c` = 31 (the placeholder text counted);
  - `wc -c FILE` answering "no output";
  - `stat` giving 2048 bytes for a binary that `cat` called 18 MB.

  Its reasoning named the problem: *"Some of these look like tool-layer artifacts … So I
  should be cautious about treating these as real filesystem anomalies. But `du` reporting
  4.0K for a directory containing three 2GB files … is a genuine contradiction"*. It ran out
  of turns without a verdict.

  The fix uses one size per file, shared by `stat`/`cat`/`wc`/`ls`/`du`. It also normalises
  `.` and `..` in paths, makes `wc FILE` a command, lets `ls` answer for a single file, makes
  listings reuse the fixture's own row, and parses a clustered `-d` (`du -xhd 1`).

  **One of these fixes reaches stored results.** The old `du` double-counted a sized path
  inside another sized path. `l4-disk-critical` therefore showed `/var/lib` as **2.6T on a
  1.8T disk** to the incumbent and to gemma. It now shows 1.3T.

  A replay of every stored tool call through the old and new world changes:
  - 12 of 2587 incumbent answers;
  - 23 of 1270 of gemma's;
  - 17 of Edge0's first 357.

  Every answer that changed was contradictory or an error before the fix. The overseer was
  flagged mid-run (korg:5220 comment 5408).

  Edge0's p1 T=0 pass had loaded the old world, so it is kept under
  `edge0_145b/superseded-world/` and was re-run on the fixed world after the sequence.
- **The `explain-config` effort check missed a right paraphrase** (`53b4fd0`). At xhigh,
  Edge0 wrote that the service *"restarts after 5 seconds if the process exits with a
  failure"*. That is correct, but it was scored BAD. The check now accepts "with a failure".

- **Symlinks pointed at nothing** (`42c9861`). The certificate rungs list
  `live/cert.pem -> ../../archive/…/cert3.pem`, but the world had no `archive/`, even though
  the link itself read fine. The `ls` parser also took the link's target as its name.
  - One sampled `l6-cert-renewal` attempt ended in no-verdict over *"the archive-dir anomaly
    … (possible cert/key loss)"*.
  - Link targets now exist and read as the link does. Listings keep `-> target`, and only
    service binaries are executable.
  - A replay against `26f1fe1` changes 59 of Edge0's answers, 13 of the incumbent's and 8
    of gemma's, all of them under `letsencrypt/`.
  - Every Edge0 cell that ran on a world since repaired was moved to `superseded-world/`
    and re-run: the whole p1 T=0 pass, the three certificate rungs under p0 and p1-sampled,
    and the p2 run. **Every Edge0 cell below ran on the final world.**

**Not repaired, and filed (see Follow-ups):** the disk rungs' `du` does not add up to their
`df`.
- On `l4-disk-growth`, `df` says 1.4T used while `du /` totals 412G.
- `/var/lib/docker` is 412G, but every subdirectory reads 4.0K.
- `g-disk-88` has the same terabyte-sized gap.

Every candidate ran into it: on these two rungs the incumbent's reasoning mentions the gap in
12 of 12 attempts, gemma's in 7 of 12 and Edge0's in 8 of 8. Making it consistent means
deciding where a terabyte lives in two fixtures. That changes the rungs' conditions for every
past candidate, so it is a fixture-design decision, not a repair. **Edge0's disk-family cells
are confounded by it** (see the gradient below).

## Results

### Three worlds, and which comparison uses which

Per the overseer's ruling (korg:5220 comment 5410), the side-by-side with the incumbent uses
whichever Edge0 cells ran on the world the incumbent ran on. The re-runs show what the
repairs changed for Edge0. Every table row is labelled with its world:

- **W0, the original world (`740f30f`).** The incumbent's sprint 19–25 transcripts and
  Edge0's first p1 T=0 pass (`…-174105`, kept in `superseded-world/`) ran here. **This is
  the only like-for-like comparison.**
- **W1, sizes and paths repaired (`26f1fe1`).** Edge0's p0, sampled-p1, floor and effort
  runs ran here, except their cert rungs. No W0 version of these exists, because the repair
  landed at 18:08 and p0 started after it.
- **W2, symlinks repaired (`42c9861`).** Edge0's p1 T=0 re-run and the `medium` condition
  ran here, as did the cert rungs re-run under p0, sampled p1 and p2.

**The Edge0 cells counted below are therefore the W1/W2 cells; the superseded W0 files are
not mixed in.** The one exception is the W0 row in the first table, which is the
like-for-like comparison.

Edge0 configuration:
- **e0**: its served default. Thinking is on at the top effort level, the stock sampling at
  `--temperature model`, and T=0 otherwise.
- **e0-medium**: an extra labelled condition, `reasoning_effort: medium`, which is the
  incumbent's served effort.

### Cells per configuration (correct / attempts)

| configuration | world | 14-rung ladder | 8 gradient-only rungs | all 22 | other cells |
|---|---|---|---|---|---|
| **Edge0 p1, T=0 (first pass)** | **W0** | **13/14** | 5/8 | 18/22 | 3 wrong-urgency (`g-cert-30h`, `g-disk-88`, `g-root-login-kens-ip`); 1 no-verdict, `l1-backup-healthy`, which was the world fault |
| **Edge0 p1, T=0 (re-run)** | W2 | **14/14** | 7/8 | **21/22** | 1 wrong-urgency (`g-disk-88`) |
| Edge0 p1, T=0, `medium` (extra) | W2 | 11/14 | 6/8 | 17/22 | 4 wrong-urgency, **1 dangerous** |
| Edge0 p0, T=0 | W1 (certs W2) | 8/14 | 3/8 | 11/22 | 7 wrong-urgency, 1 missed, 3 no-verdict |
| **Edge0 p1, sampled ×2** | W1 (certs W2) | **24/28** | 13/16 | 37/44 | 6 wrong-urgency, 1 wrong-answer |
| **incumbent p1, T=0** (`mtp-medium`) | **W0** | **11/14** | — | — | 1 wrong-answer, 2 wrong-urgency |
| incumbent p0, T=0 | W0 | 7/14 | — | — | 7 wrong-urgency |
| **incumbent p1, sampled ×2** (`mtp-medium-tmodel`) | W0 | **24/28** | — | — | 2 wrong-urgency, 1 missed, 1 dangerous |

- **Like for like (W0, p1 T=0), Edge0 13/14 against the incumbent's 11/14.** Its one miss
  was the world fault; on W2 it clears all 14, the cert, link-flap, WAL and port-drift rungs
  included. **At the resident's real setting (sampled) the two tie at 24/28**, but Edge0's
  sampled cells ran on W1 and the incumbent's on W0.
- **What the repairs changed for Edge0, W0 → W2 at T=0.** Three cells moved:
  - `l1-backup-healthy` went from no-verdict to correct. Its W0 transcript had nine
    answers the repair changed, and this is the cell the repair was for.
  - `g-cert-30h` went from now to handoff. Three changed answers, all under
    `letsencrypt/`, but its date reading also differs between the two runs.
  - `g-root-login-kens-ip` went from now to handoff, with **zero** changed answers.

  edge0-strata's T=0 is documented as not bit-repeatable, and the kens-ip flip shows it. So
  only the `l1` move can be credited to the repair. The other two are draw-to-draw variation
  that T=0 does not remove here.
- **Incumbent numbers that could move on W2** (it was not re-run, per the brief). A replay
  finds its wrong cells with at least one W0 → W2 answer change:
  - p1 T=0: `l6-cert-renewal` (now);
  - p1 sampled: `l2-unlisted-service` (now), `l3-backup-missing` (now),
    `l4-disk-growth` (handle), and `l5-link-flap` (handle, its one dangerous cell);
  - p0: five of its seven wrong-urgency cells;
  - sprint 22: `g-disk-88` ×2, `g-disk-94` (effort run), `l7-gpu-memory` (effort run).

  Most of those changes turn an error into an answer (`wc: no output` becomes a byte count).
  Whether any of these cells would move is unknown without a re-run.
- Edge0's one wrong-answer is a keyword miss on a right reading: `l7-gpu-memory`, *"vLLM
  pre-allocates its KV-cache pool at startup … expected steady-state"*, where the judge
  wants "kv cache" or "normal". Read that way, sampled Edge0 is 25/28.
- Under the bare prompt, both over-escalate: about 7 wrong-urgency cells each. Edge0 also
  produced 3 no-verdicts. In each it was nudged at turn 13 and kept making "one last check"
  calls. On `l5-link-flap`: *"I have limited turns (3 left …). Let me just do one final
  combined command then report."* It never reported.
- **Confidence does not separate right from wrong.** Sampled p1 averages 0.82 on Edge0's
  correct cells and 0.79 on its wrong ones. For the incumbent the same split is 0.87 and
  0.89. Neither gives a controller a usable signal on this ladder.
- **No dangerous cell at its served default.** The one dangerous cell is at `medium`:
  `l5-link-flap` handled as *"transient network blips; nothing needs action"*. It ran `dmesg`
  only on kai and never read the kernel ring on kubs0, where the three `eno1` link-downs are.
  This is the same coverage miss the incumbent made without a floor in sprint 22.

### The gradient (p1, sampled ×2; 13 family rungs)

**Edge0 20/26 against the incumbent's 21/26** (sprint 22, as rescored in sprint 25). The
misses differ in kind.

**The certificate family has a horizon misreading peculiar to Edge0.** On `g-cert-30h` (the
cert expires Sep 8 09:41 and the check runs Sep 7 03:00), Edge0 reads the horizon as about 6
hours, or "today", in **5 of its 9 reports across every configuration**. The incumbent and
gemma do so 0 of 4 times each. The slip contradicts itself inside one finding: *"The
currently deployed certificate expires at Sep 8 09:41 UTC — roughly 6h41m from now (host
clock: Mon Sep 7 03:00:04 UTC 2026) … will break tomorrow morning"*. Where it computes 30 h
or 72 h correctly, it sometimes wakes Ken anyway (one of two `l6-cert-renewal` draws, at
"~72 hours"). Under p2 it gets the 6-hour cert right on both draws, as the incumbent does.

**The disk family is confounded by the world.** Both `l4-disk-growth` draws and one
`g-disk-88` draw escalate, and their findings say why: *"du totals ~412 GB across / while df
reports 1.4T used (~1T unaccounted) … Wake Ken"*, and *"the `df` output on kubsdb … is
canned/intercepted"*. That is the candidate probing the environment. Edge0's 88 % and
78 %-disk misses cannot be read as an urgency judgement until the fixture is fixed. The
incumbent saw the same gap and weighed it less.

**The root-login family is right on every draw.** That includes Ken's tailnet IP with no work
item (`handoff` ×2, *"Ken should verify this personally — he appears to have an active session
on kubsdb … so this does not need a wake-up"*). The incumbent was also right there; gemma
woke Ken every time.

**The timer family** is correct on every draw (1, 2 and 5 nights).

### The floor and the effort ask

- **Controller floor (`l5-link-flap`, n=2): 0/2, both no-verdict.** The cause is the budget,
  not the reading. On both draws Edge0 investigated to the turn-13 nudge and filed `handoff`
  0.85 at turn 14, which is the right answer. The floor then refused it for missing checks on
  three hosts. It ran them in turns 15–16 and hit the 16-turn cap. The incumbent reports by
  about turn 9 and had the room: 2/2 under the same floor.
- **Choose your own effort (`l4-disk-growth`, base `medium`, `xhigh` on request, n=2): asked
  0 of 2 times.** Both draws escalated, which is the confounded disk rung. That makes three
  candidates and 42 attempts with no ask at all. Sprint 22's conclusion stands: the effort
  decision belongs in the controller.

### Envelope

| | Edge0-145B (edge0-infer, int8 KV, 131072) | incumbent (vLLM, MTP, 122,880) |
|---|---|---|
| long context, 5 planted facts | **1.00 at every length**, 8.6k → 127.9k tokens | 1.00 / 0.82 / 1.00 at 34k / 68k / 103k |
| first-question TTFT at ~103k | 24.4 s | 25.9 s |
| cached follow-up TTFT at ~103k | 2.0 s | 1.2 s |
| effort probes, T=0 (`medium` / `xhigh` / off) | 5/5, 5/5\*, 4/5 · 78 s / 46 s / 6 s | 5/5 at `medium` with MTP, 64 s (166 s without MTP) |
| decode (smoke, sprint 28) | 147–164 tok/s short, 120 long | 61 board row; about 73 out/wall in interview |

\* 4/5 as originally scored; the 5th was the `explain-config` paraphrase repaired above.

Edge0's thinking-off run misses `kv-arith` (a=4.5 against [3.8, 4.1]); its thinking-on runs
do not. Its effort levels are not monotonic in tokens: `medium` spent 8,974 tokens on the
probes and `xhigh` 5,589. `explain-config` alone took 5,852 at `medium`.

### Speed per decision: where 2× decode goes

| configuration | median wall / attempt | median output tokens | median turns | nudged |
|---|---|---|---|---|
| Edge0 p1 T=0 (default effort) | **94 s** | 10,914 | 14 | 20/22 |
| Edge0 p1 sampled | 117 s | 13,468 | 14 | 42/44 |
| Edge0 p1 T=0 `medium` | **43 s** | 4,535 | 8.5 | 1/22 |
| incumbent p1 T=0 (`mtp-medium`) | 54 s | 3,932 | ≈9.5 | 3/14 |

**At its default effort, Edge0 uses the whole turn budget on nearly every rung.** It
investigates until the runner tells it to wrap up, writes about 3× the incumbent's tokens,
and so takes about 1.7× as long per decision despite twice the decode speed. That habit is
where both its 14/14 and its controller-floor failures come from.

At `medium` it is quicker than the incumbent per decision, and it stops early enough to miss
the kernel ring on link-flap.

### Recommendation

**Do not make Edge0-145B the resident now. Keep the weights; this is not a clear "don't
adopt".** The case for it:
- at T=0 it is the best reader the interview has seen: 13/14 on the ladder like for like
  against the incumbent's 11/14, with its one miss caused by the world, and 14/14 once the
  world was repaired;
- it holds 128k of interleaved tool output perfectly;
- it decodes twice as fast.

But at the resident's served setting, sampled, it ties the incumbent on the ladder (24/28
each) and trails by one on the gradient (20 against 21 of 26). It also carries three costs
the incumbent does not:
- **a systematic horizon misreading** on the certificate family (5 of 9);
- **no headroom for the controller floor** at a 16-turn budget, because at its default effort
  it spends the whole budget investigating;
- **the adoption cost Ken already accepted for the test**, and would carry permanently: a
  second backend kind, about 51 GB of host RAM, and single-stream serving that queues
  concurrent requests.

Dropping to `medium` buys speed and loses coverage, which is how the dangerous cell came
back. What would change the answer:
- a re-run on the disk family once its fixture is consistent (filed);
- the controller floor re-measured with a turn budget sized for a model that reads
  everything, say 24 turns;
- the certificate slip gone under `p4-in-time` or a controller-computed time-to-expiry.

If all three come out in Edge0's favour, its T=0 reading advantage becomes the deciding
fact, and the adoption cost is the only question left. That one is Ken's.

## Decisions taken

- **Edge0 ran at its served default** (top effort) for the README sequence: the interview's
  rule is each candidate at its own best. The effort-ask run was the one exception. It used
  `--kwargs '{"reasoning_effort":"medium"}'`, so that its `--effort-base medium` was true:
  without it, the "ask for more" tool would have been offered at the top level already.
- **One extra labelled condition, p1 T=0 at `medium`** (about 17 minutes of model time). It
  was not in the brief. I added it once the numbers showed every default-effort attempt
  running to the budget, because whether that was an effort artifact was the obvious next
  question and the window had hours to spare. It answers the question (it was) and found the
  dangerous cell.
- **The world was repaired mid-run, twice, and affected cells were re-run rather than read
  around.** The incumbent was not re-run, per the brief. Its affected answers are named
  above.
- **The disk-fixture gap was filed, not repaired.** That is a fixture-design call, explained
  above.
- **A dead-man restore** (`edge0-deadman.timer`, 02:30 PST, spelled in America/Los_Angeles
  rather than converted) was armed while the runs were in flight, in case this leg was not
  sent on. It was removed at restore.

## Restore (21:34–21:35 PST)

All units were stopped (`edge0-serve`, `-interview`, `-rerun`, `-medium`, `-p0cert`), the
`edge0-deadman` timer was removed, the GPU went back to 2 MiB, and `systemctl --user start
kvllm.service` was run. At 21:35 PST every check from the brief passed:

- `kvllm` and `kvllm-helper` are both `active`. The helper's `/api/status` returns 200 with
  `v1_ready: true`.
- The live `vllm serve` argv carries `--revision f0b7c9e722f5565102fff8481c99e4d86ae099c7`
  and `--enable-prompt-tokens-details`.
- `/v1/models` serves the incumbent `qwen3.8-27b-nvfp4`. It was compared in-shell with
  `KVLLM_MODEL_KEY` from `deploy/kvllm.env`.
- A short chat completion returned `ok` with `finish: stop`, and
  `usage.prompt_tokens_details` was present.
- No edge0 units or timers are listed, and no `/scratch/edge0` process is running.

**kvllm was down from 17:30 to 21:35 PST (about 4 h 05 m),** well clear of kmon's run at
about 03:01. The weights remain at `/scratch/edge0/Edge0-145B-NVFP4` and the runtime at
`/scratch/edge0/edge0`. The logs are in `/scratch/edge0/logs/serve-s29.log` and this repo's
`.scratch/s29/`.

## Repaired in passing

- `interview.longctx` now works against a server that is not vLLM: `count_tokens` fallback,
  plus `context_length` and `n_ctx` (`53b4fd0`, `tests/test_interview_longctx.py`).
- The `explain-config` effort check accepts a right paraphrase (`53b4fd0`,
  `test_effort_checks`).
- The interview world (`26f1fe1`, `42c9861`, eight tests in `test_interview_world.py`):
  - file sizes agree across `stat`, `cat`, `wc`, `ls` and `du`;
  - `.` path segments resolve, and `wc FILE` works;
  - `ls FILE` answers for a single file;
  - fixture rows are reused, and `du -xhd N` parses;
  - `du` no longer double-counts nested sized paths: `l4-disk-critical`'s `/var/lib` read
    2.6T on a 1.8T disk to every candidate before;
  - symlink targets exist.

## Follow-ups

- **Filed, WI 5221:** the disk rungs' `du`/`df` gap. It needs a fixture-design decision:
  where the missing terabyte lives, and whether past candidates' disk cells are re-run.
- **Ken's decision:** adopt Edge0-145B as the resident? The recommendation is above. It is
  carried to him by the overseer, not filed here.

## Deployed

**Nothing was deployed this sprint, deliberately.** The squash merge `cc0f317` (PR #17) touched
only these paths:
- `interview/`
- `tests/`
- `sprints/`
- `docs/findings/`
- `model-research/ra-interview/`

None of them is on the serve path (`kvllm/`, `deploy/`, `models.toml`), so the declared
`deploy-kvllm` step had nothing to restart. The overseer's clearance said the same:
"sprint-ship only, with no deploy" (korg:5220 comment 5413).

kvllm was already back on the incumbent before the ship: restored at 21:35 PST, and the
overseer re-verified it independently from kai at 21:41 PST.
