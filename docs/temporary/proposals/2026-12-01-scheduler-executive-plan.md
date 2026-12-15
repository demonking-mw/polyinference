# Scheduler pilot investment plan

**Decision requested · revised 15 December 2026.** Fund an opt-in batch pilot to test whether more deadline-sensitive work finishes on time using the same model capacity and spending limits. Today, an agent can finish a model turn and spend minutes waiting for a tool. Another agent may be ready to use a different resource. Our runtime already overlaps some of this work. The investment is in choosing which eligible work should run next when several objectives compete.

Each program can choose how much freedom to give the runtime.

| Selection | What the program gets |
| --- | --- |
| Specific model | Only the requested model. If every authorized account is busy or out of quota, wait until capacity returns or the deadline passes. |
| Model set | Any approved member of a supplied or user-defined set that meets the needs of the current step. |
| Auto (default) | Use available capacity across the models qualified for this step. Favor a choice that keeps other ready work moving. |

Suppose two ChatGPT accounts serve Sol and one Claude account serves Opus. One ChatGPT account is out of quota. An Auto job can use either model and another job requires Sol. Running Auto on Opus leaves Sol available for the second job. If both ChatGPT accounts are exhausted, the Sol-only job waits. The pilot uses a fixed capacity rule. Training or running a model to judge task difficulty is outside scope.

| Milestone | What leadership should see |
| --- | --- |
| Establish the baseline | Run the same mix of urgent and routine work through the current batch runner. Record which objectives finish before their deadlines, how long routine work waits, and how many provider attempts each accepted result costs. |
| Make the batch usable from one queue | Preview eligible providers, billing method, limits and deadlines without sending anything. Identify why a question waits before it gets a process. Change its priority and retrieve the answer while other work continues. |
| Demonstrate safe interruption | Show a routine workflow yielding at a safe point, an urgent workflow proceeding, and the original workflow resuming after a restart. Count external actions at the tool itself. A purchase or booking submitted before interruption must occur only once. |
| Prove responsiveness under load | Submit a cloud question while two local jobs compete for one GPU. The cloud answer must arrive before the blocked local job can start. Report time to first useful response and the longest wait alongside typical waits. |
| Qualify recovery and private inputs | Restart after an interrupted tool call. Independent work completes while the affected request shows its blocker and how to recover. Verify zero duplicate effects, completion with the accepted input revision, zero project content sent to a public-only destination and zero local-only content sent to cloud, including summaries. |
| Prove the model choices | Demonstrate both jobs starting in the example above. Repeat with the single-model request behind an older flexible sibling. Each objective counts once. Verify zero unauthorized substitutions, including through retries and restarts. |
| Decide whether to expand | First hold model choices fixed in both runs. With identical capacity, budgets and workloads, require at least one additional on-time accepted objective in the contention scenario, no loss of accepted routine objectives, all mandatory quality checks passing, zero duplicate timed actions and zero dispatches above enforceable limits. Review routine wait times and attempts per accepted result alongside the gain. |

The first pilot covers one coordinator running a batch of agents. Every model choice remains subject to data permissions, budget and all applicable account limits. A hard token ceiling requires a verified bound for the entire call. The cloud examples use scripted providers until real adapters can establish that bound and the permitted account. When subscription availability is unknown, defer work or use an explicitly configured conservative allowance. Tools and models sharing a metered account share its limits. Account-backed Search has a reproduced failure after an ambiguous send. Both automatic and explicit use depend on proving safe recovery. Reject only affected requests. Charge every child and retry to its original objective, with a separate ceiling available for background work. Prove that removing the scheduler leaves direct concurrent execution usable. Losing policy during a managed batch must stop new starts while the OS collects outstanding results.

The first comparison uses a fixed manifest. Its CLI and SDK can release work at different times. A finish target guides priority. Users can separately stop new requests at a chosen time and still receive an earlier answer while the objective remains open. Changing priority leaves the original spending class intact.

The next decision is whether to support interactive additions and browser controls. The test is practical. Can a developer add a standup question during a long review, see why it waits and use its answer without restarting the review? Can they correct a queued request without accidentally buying another turn? Require explicit consent before converting an unsupported correction into a new request. Use one queue with details on demand. Defer saved preferences, bulk actions and alerts until that workflow works. Customer latency, cost savings and commercial return need representative trials.
