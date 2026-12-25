# Fix history and design principles

This is the repository's durable record of fixes and the reasoning they must
preserve. Every agent must read it before starting repository work and update it
before finishing or handing off. The root agent instructions (`AGENTS.md`)
establish that requirement for this repository.

## Maintenance rules

- Append an entry for each independent fix. For work that only investigates an
  issue, record its findings and explicitly say no implementation changed.
- Use the next unused `FIX-NNNN` ID, an ISO date, a descriptive title, and a status.
  Use the user's local date when available. Keep stable IDs and existing anchors.
- Explain the symptom, root cause, implementation, and design principle
  separately. A file list or "fixed the bug" is not an explanation.
- State which layer owns the decision. Keep application policy in its agent;
  give the OS generic mechanisms and guarantees that other agent types can use.
  Recoverable application errors should reach the responsible agent as evidence
  for a bounded recovery decision. Progress does not authorize bypassing grants,
  user constraints, data preservation, or execution-certainty guarantees.
- Search this history for related fixes. If a problem recurs, link the earlier
  entry, describe the uncovered trigger or regression, and say how verification
  now addresses it. Do not assume similar symptoms have the same root cause.
- Record exact verification and its limits. Separate checks run for this change
  from results quoted from older investigations. Link evidence instead of
  inventing a previous implementation or claiming unperformed validation.
- Preserve earlier entries. Add an explicit correction or superseding entry
  when the explanation or design changes. Do not erase failed approaches or
  unresolved limits that are needed to understand a recurrence.
- Put open tasks under `development-docs/current-iter-issues.md`. Keep detailed
  investigations in dated notes under `docs/temporary/` and cite their paths here.
  Use same-note links for related FIX entries and repo-relative code spans for
  other notes, so evidence citations do not add edges to the Obsidian tree.

FIX-0001 through FIX-0004 were established from this chat on 2026-10-19.
The historical backfill in FIX-0005 through FIX-0041 was added afterward from
20 earlier repository chats (85 retained turns). IDs reflect recording order,
not implementation chronology. Each historical entry names its source and
distinguishes design-only work, completed implementation, investigation, and
later supersession. Historical test results were not rerun for the backfill.

See [the source-chat audit](CHAT_HISTORY.md) for coverage, exact chat titles/IDs,
verification limitations, and unresolved findings. It confirms an earlier
missing-directory startup relaxation (FIX-0017), followed by an in-place
repository migration (FIX-0040) and the later nested-directory repair (FIX-0001).
The recurring startup principle is established; the earlier implementation did
not cover the later provider's enclosing-repository trigger.

## Index

| ID | Date | Fix |
| --- | --- | --- |
| [FIX-0001](#FIX-0001%20%E2%80%94%202026-10-19%20%E2%80%94%20Start%20a%20selected%20project%20inside%20an%20enclosing%20repository) | 2026-10-19 | Start a selected project inside an enclosing repository |
| [FIX-0002](#FIX-0002%20%E2%80%94%202026-10-19%20%E2%80%94%20Let%20the%20coding%20agent%20correct%20recoverable%20Git%20setup%20errors) | 2026-10-19 | Let the coding agent correct recoverable Git setup errors |
| [FIX-0003](#FIX-0003%20%E2%80%94%202026-10-19%20%E2%80%94%20Let%20the%20coding%20agent%20repair%20failed%20dependency%20preparation) | 2026-10-19 | Let the coding agent repair failed dependency preparation |
| [FIX-0004](#FIX-0004%20%E2%80%94%202026-10-19%20%E2%80%94%20Require%20agents%20to%20read%20and%20maintain%20a%20durable%20fix%20history) | 2026-10-19 | Require agents to read and maintain a durable fix history |
| [FIX-0005](#FIX-0005%20%E2%80%94%202026-10-16%20%E2%80%94%20Preserve%20the%20editable%20graph%20while%20clarifying%20views%20and%20labels) | 2026-10-16 | Preserve the editable graph while clarifying views and labels |
| [FIX-0006](#FIX-0006%20%E2%80%94%202026-10-17%20%E2%80%94%20Recover%20graph%20information%20lost%20across%20design%20versions) | 2026-10-17 | Recover graph information lost across design versions |
| [FIX-0007](#FIX-0007%20%E2%80%94%202026-10-17%20%E2%80%94%20Define%20portable%20contracts%20and%20close%20agent%2FOS%20handoff%20gaps) | 2026-10-17 | Define portable contracts and close agent/OS handoff gaps |
| [FIX-0008](#FIX-0008%20%E2%80%94%202026-10-17%20%E2%80%94%20Make%20design%20review%20inspectable%20and%20keep%20translations%20as%20data) | 2026-10-17 | Make design review inspectable and keep translations as data |
| [FIX-0009](#FIX-0009%20%E2%80%94%202026-10-17%20%E2%80%94%20Build%20the%20agent%20against%20replaceable%20runtime%20and%20provider%20interfaces) | 2026-10-17 | Build the agent against replaceable runtime and provider interfaces |
| [FIX-0010](#FIX-0010%20%E2%80%94%202026-10-17%20%E2%80%94%20Expose%20run%20processes%2C%20project%20selection%2C%20exports%2C%20costs%2C%20and%20steering) | 2026-10-17 | Expose run processes, project selection, exports, costs, and steering |
| [FIX-0011](#FIX-0011%20%E2%80%94%202026-10-17%20%E2%80%94%20Correct%20worker%20bindings%20and%20short%20demonstration%20budgets) | 2026-10-17 | Correct worker bindings and short demonstration budgets |
| [FIX-0012](#FIX-0012%20%E2%80%94%202026-10-17%20%E2%80%94%20Give%20setup%20and%20senior%20coders%20the%20tools%20needed%20for%20prerequisite%20work) | 2026-10-17 | Give setup and senior coders the tools needed for prerequisite work |
| [FIX-0013](#FIX-0013%20%E2%80%94%202026-10-17%20%E2%80%94%20Load%20saved%20provider%20credentials%20without%20executing%20environment%20files) | 2026-10-17 | Load saved provider credentials without executing environment files |
| [FIX-0014](#FIX-0014%20%E2%80%94%202026-10-17%20%E2%80%94%20Capture%20OS%20inspection%20evidence%20in%20live%20and%20saved%20views) | 2026-10-17 | Capture OS inspection evidence in live and saved views |
| [FIX-0015](#FIX-0015%20%E2%80%94%202026-10-18%20%E2%80%94%20Keep%20generated%20projects%20and%20runtime%20history%20out%20of%20version%20control) | 2026-10-18 | Keep generated projects and runtime history out of version control |
| [FIX-0016](#FIX-0016%20%E2%80%94%202026-10-18%20%E2%80%94%20Use%20one%20serializer%20for%20manual%20save%20and%20rolling%20run%20archives) | 2026-10-18 | Use one serializer for manual save and rolling run archives |
| [FIX-0017](#FIX-0017%20%E2%80%94%202026-10-18%20%E2%80%94%20Relax%20the%20existing-directory%20prerequisite%20for%20starting%20a%20project) | 2026-10-18 | Relax the existing-directory prerequisite for starting a project |
| [FIX-0018](#FIX-0018%20%E2%80%94%202026-10-18%20%E2%80%94%20Make%20successful%20and%20failed%20launches%20visible%20and%20exportable) | 2026-10-18 | Make successful and failed launches visible and exportable |
| [FIX-0019](#FIX-0019%20%E2%80%94%202026-10-18%20%E2%80%94%20Let%20the%20coding%20agent%20discover%20an%20omitted%20check%20command) | 2026-10-18 | Let the coding agent discover an omitted check command |
| [FIX-0020](#FIX-0020%20%E2%80%94%202026-10-18%20%E2%80%94%20Report%20core%20run%20and%20task%20events%20in%20the%20UI%20server%20terminal) | 2026-10-18 | Report core run and task events in the UI server terminal |
| [FIX-0021](#FIX-0021%20%E2%80%94%202026-10-18%20%E2%80%94%20Deliver%20accepted%20artifacts%20instead%20of%20leaving%20results%20only%20in%20private%20state) | 2026-10-18 | Deliver accepted artifacts instead of leaving results only in private state |
| [FIX-0022](#FIX-0022%20%E2%80%94%202026-10-18%20%E2%80%94%20Allow%20processes%20to%20finish%20without%20code%2C%20Git%2C%20or%20coding%20reports) | 2026-10-18 | Allow processes to finish without code, Git, or coding reports |
| [FIX-0023](#FIX-0023%20%E2%80%94%202026-10-18%20%E2%80%94%20Represent%20phase%20transitions%20as%20current%20host%20requests) | 2026-10-18 | Represent phase transitions as current host requests |
| [FIX-0024](#FIX-0024%20%E2%80%94%202026-10-18%20%E2%80%94%20Retain%20structured%20provider%20failure%20facts) | 2026-10-18 | Retain structured provider failure facts |
| [FIX-0025](#FIX-0025%20%E2%80%94%202026-10-18%20%E2%80%94%20Preserve%20effective%20authority%20and%20full%20requirements%20through%20task%20handoffs) | 2026-10-18 | Preserve effective authority and full requirements through task handoffs |
| [FIX-0026](#FIX-0026%20%E2%80%94%202026-10-18%20%E2%80%94%20Stop%20non-actionable%20planning%20and%20repeated%20known%20failures) | 2026-10-18 | Stop non-actionable planning and repeated known failures |
| [FIX-0027](#FIX-0027%20%E2%80%94%202026-10-18%20%E2%80%94%20Recover%20a%20known%20failed%20model%20operation%20with%20a%20new%20linked%20intent) | 2026-10-18 | Recover a known failed model operation with a new linked intent |
| [FIX-0028](#FIX-0028%20%E2%80%94%202026-10-19%20%E2%80%94%20Bound%20retained%20native%20telemetry%20without%20aborting%20healthy%20generation) | 2026-10-19 | Bound retained native telemetry without aborting healthy generation |
| [FIX-0029](#FIX-0029%20%E2%80%94%202026-10-19%20%E2%80%94%20Keep%20reporting%20failures%20from%20replacing%20execution%20outcomes) | 2026-10-19 | Keep reporting failures from replacing execution outcomes |
| [FIX-0030](#FIX-0030%20%E2%80%94%202026-10-19%20%E2%80%94%20Recover%20bounded%20incomplete%20model%20output%20without%20executing%20partial%20JSON) | 2026-10-19 | Recover bounded incomplete model output without executing partial JSON |
| [FIX-0031](#FIX-0031%20%E2%80%94%202026-10-19%20%E2%80%94%20Keep%20tool%20home%2Fcache%20housekeeping%20outside%20source%20authority) | 2026-10-19 | Keep tool home/cache housekeeping outside source authority |
| [FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch) | 2026-10-19 | Move coding grammar and policy out of generic OS dispatch |
| [FIX-0033](#FIX-0033%20%E2%80%94%202026-10-19%20%E2%80%94%20Validate%20agent%20lifecycle%20updates%20and%20preserve%20long%20diagnostic%20notes) | 2026-10-19 | Validate agent lifecycle updates and preserve long diagnostic notes |
| [FIX-0034](#FIX-0034%20%E2%80%94%202026-10-19%20%E2%80%94%20Separate%20declared%20build%20outputs%20from%20protected%20source) | 2026-10-19 | Separate declared build outputs from protected source |
| [FIX-0035](#FIX-0035%20%E2%80%94%202026-10-19%20%E2%80%94%20Preserve%20dependencies%20across%20workspace%20generations) | 2026-10-19 | Preserve dependencies across workspace generations |
| [FIX-0036](#FIX-0036%20%E2%80%94%202026-10-19%20%E2%80%94%20Verify%20native%20harness%20permissions%20and%20detect%20unbrokered%20edits) | 2026-10-19 | Verify native harness permissions and detect unbrokered edits |
| [FIX-0037](#FIX-0037%20%E2%80%94%202026-10-19%20%E2%80%94%20Separate%20OS%20monitoring%20from%20agent%20task%20and%20review%20history) | 2026-10-19 | Separate OS monitoring from agent task and review history |
| [FIX-0038](#FIX-0038%20%E2%80%94%202026-10-19%20%E2%80%94%20Provide%20generic%20durable%20agent-to-user%20messages) | 2026-10-19 | Provide generic durable agent-to-user messages |
| [FIX-0039](#FIX-0039%20%E2%80%94%202026-10-19%20%E2%80%94%20Request%20evidence-based%20sprint%20briefs%20and%20working-commit%20claims) | 2026-10-19 | Request evidence-based sprint briefs and working-commit claims |
| [FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default) | 2026-10-19 | Work and integrate in the user's actual repository by default |
| [FIX-0041](#FIX-0041%20%E2%80%94%202026-10-19%20%E2%80%94%20Record%20remaining%20run-quality%20and%20generalization%20findings%20without%20calling%20them%20fixed) | 2026-10-19 | Record remaining run-quality and generalization findings without calling them fixed |
| [FIX-0042](#FIX-0042%20%E2%80%94%202026-10-19%20%E2%80%94%20Backfill%20the%20fix%20ledger%20from%20past%20repository%20chats) | 2026-10-19 | Backfill the fix ledger from past repository chats |
| [FIX-0043](#FIX-0043%20%E2%80%94%202026-10-19%20%E2%80%94%20Diagnose%20a%20completed%20model%20response%20with%20no%20visible%20text) | 2026-10-19 | Diagnose a completed model response with no visible text |
| [FIX-0044](#FIX-0044%20%E2%80%94%202026-10-20%20%E2%80%94%20Retain%20facts%20for%20unusable%20completed%20model%20responses) | 2026-10-20 | Retain facts for unusable completed model responses |
| [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries) | 2026-10-20 | Filter safe one-off model failures with durable OS retries |
| [FIX-0046](#FIX-0046%20%E2%80%94%202026-10-20%20%E2%80%94%20Scope%20permanent-failure%20containment%20to%20the%20request%20being%20repaired) | 2026-10-20 | Scope permanent-failure containment to the request being repaired |
| [FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances) | 2026-10-20 | Keep OS retries separate from application recovery allowances |
| [FIX-0048](#FIX-0048%20%E2%80%94%202026-10-20%20%E2%80%94%20Document%20the%20Codex%20and%20serial%20Haiku%20tester%20setup) | 2026-10-20 | Document the Codex and serial Haiku tester setup |
| [FIX-0049](#FIX-0049%20%E2%80%94%202026-10-20%20%E2%80%94%20Diagnose%20context-packing%20overflow%20after%20gameplay%20recovery) | 2026-10-20 | Diagnose context-packing overflow after gameplay recovery |
| [FIX-0050](#FIX-0050%20%E2%80%94%202026-10-20%20%E2%80%94%20Audit%20input%20and%20output%20cap%20safeguards%20across%20inference%20adapters) | 2026-10-20 | Audit input and output cap safeguards across inference adapters |
| [FIX-0051](#FIX-0051%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20bounded%20OS%20recovery%20for%20inference%20overflow) | 2026-10-20 | Propose bounded OS recovery for inference overflow |
| [FIX-0052](#FIX-0052%20%E2%80%94%202026-10-20%20%E2%80%94%20Separate%20OS%20overflow%20guarantees%20from%20reusable%20agent%20recovery%20policy) | 2026-10-20 | Separate OS overflow guarantees from reusable agent recovery policy |
| [FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction) | 2026-10-20 | Propose agent-controlled OS context handling and optional compaction |
| [FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent) | 2026-10-20 | Defer the shared library and assign current fixes to OS or agent |
| [FIX-0055](#FIX-0055%20%E2%80%94%202026-10-20%20%E2%80%94%20Implement%20OS%20context%20and%20output%20recovery%3B%20final%20verification%20pending) | 2026-10-20 | Implement OS context and output recovery; final verification pending |
| [FIX-0056](#FIX-0056%20%E2%80%94%202026-10-20%20%E2%80%94%20Consolidate%20exported%20OS%20settings%20and%20coding%20configuration) | 2026-10-20 | Consolidate exported OS settings and coding configuration |
| [FIX-0057](#FIX-0057%20%E2%80%94%202026-10-20%20%E2%80%94%20Preserve%20interrupted%20coding%20edits%20and%20improve%20scope%2Fevidence%20handling) | 2026-10-20 | Preserve interrupted coding edits and improve scope/evidence handling |
| [FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification) | 2026-10-20 | Complete OS I/O safety and compaction verification |
| [FIX-0059](#FIX-0059%20%E2%80%94%202026-10-20%20%E2%80%94%20Finish%20the%20unified%20OS%20settings%20reference%20and%20grouped%20validation) | 2026-10-20 | Finish the unified OS settings reference and grouped validation |
| [FIX-0060](#FIX-0060%20%E2%80%94%202026-10-20%20%E2%80%94%20Verify%20interrupted-source%20handoff%20and%20consecutive%20correction%20policy) | 2026-10-20 | Verify interrupted-source handoff and consecutive correction policy |
| [FIX-0061](#FIX-0061%20%E2%80%94%202026-10-20%20%E2%80%94%20Research%20concurrent%20Claude%20requests%20for%20local%20inference%20simulation) | 2026-10-20 | Research concurrent Claude requests for local inference simulation |
| [FIX-0062](#FIX-0062%20%E2%80%94%202026-10-20%20%E2%80%94%20Inspect%20UI%20memory%20visibility%20and%20propose%20an%20OS%20context%20drawer) | 2026-10-20 | Inspect UI memory visibility and propose an OS context drawer |
| [FIX-0063](#FIX-0063%20%E2%80%94%202026-10-20%20%E2%80%94%20Design%20a%20launch-scoped%20UI%20batch%20simulation%20flag) | 2026-10-20 | Design a launch-scoped UI batch simulation flag |
| [FIX-0064](#FIX-0064%20%E2%80%94%202026-10-20%20%E2%80%94%20Design%20OS%20memory%20and%20effective-context%20inspection%20for%20this%20version) | 2026-10-20 | Design OS memory and effective-context inspection for this version |
| [FIX-0065](#FIX-0065%20%E2%80%94%202026-10-20%20%E2%80%94%20Clarify%20Codex%20proxy%20authentication%20and%20plan%20usage) | 2026-10-20 | Clarify Codex proxy authentication and plan usage |
| [FIX-0066](#FIX-0066%20%E2%80%94%202026-10-20%20%E2%80%94%20Audit%20current%20memory%20implementation%20and%20management%20ownership) | 2026-10-20 | Audit current memory implementation and management ownership |
| [FIX-0067](#FIX-0067%20%E2%80%94%202026-10-20%20%E2%80%94%20Trace%20coding-agent%20concurrency%20and%20OS%20admission%20ownership) | 2026-10-20 | Trace coding-agent concurrency and OS admission ownership |
| [FIX-0068](#FIX-0068%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20an%20interrupted%20native%20inventory%20repair%20and%20retained%20progress) | 2026-10-20 | Analyze an interrupted native inventory repair and retained progress |
| [FIX-0069](#FIX-0069%20%E2%80%94%202026-10-20%20%E2%80%94%20Assess%20single-thread%20compatibility%20and%20find%20inconsistent%20worker-cap%20routing) | 2026-10-20 | Assess single-thread compatibility and find inconsistent worker-cap routing |
| [FIX-0070](#FIX-0070%20%E2%80%94%202026-10-20%20%E2%80%94%20Measure%20historical%20memory%20pressure%20and%20OS%20context%20interventions) | 2026-10-20 | Measure historical memory pressure and OS context interventions |
| [FIX-0071](#FIX-0071%20%E2%80%94%202026-10-20%20%E2%80%94%20Record%20a%20current-version%20OS%20concurrency%20and%20deadlock%20audit) | 2026-10-20 | Record a current-version OS concurrency and deadlock audit |
| [FIX-0072](#FIX-0072%20%E2%80%94%202026-10-20%20%E2%80%94%20Align%20current%20OS%20and%20agent%20documentation%20with%20justified%20revisions) | 2026-10-20 | Align current OS and agent documentation with justified revisions |
| [FIX-0073](#FIX-0073%20%E2%80%94%202026-10-20%20%E2%80%94%20Record%20automatic%20and%20explicit%20memory%20management%20for%20this%20version) | 2026-10-20 | Record automatic and explicit memory management for this version |
| [FIX-0074](#FIX-0074%20%E2%80%94%202026-10-20%20%E2%80%94%20Confirm%20the%20current%20UI%20setting%20for%20two%20Claude%20requests) | 2026-10-20 | Confirm the current UI setting for two Claude requests |
| [FIX-0075](#FIX-0075%20%E2%80%94%202026-10-20%20%E2%80%94%20Raise%20Haiku%20generation%20and%20OS%20output%20limits%20to%2032k) | 2026-10-20 | Raise Haiku generation and OS output limits to 32k |
| [FIX-0076](#FIX-0076%20%E2%80%94%202026-10-20%20%E2%80%94%20Triple%20the%20UI%20and%20mixed-example%20sprint%20allowance) | 2026-10-20 | Triple the UI and mixed-example sprint allowance |
| [FIX-0077](#FIX-0077%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20the%20first%20two-slot%20run%20and%20record%20recovery%2Fconcurrency%20findings) | 2026-10-20 | Analyze the first two-slot run and record recovery/concurrency findings |
| [FIX-0078](#FIX-0078%20%E2%80%94%202026-10-20%20%E2%80%94%20Locate%20and%20summarize%20the%20current-version%20implementation%20tracker) | 2026-10-20 | Locate and summarize the current-version implementation tracker |
| [FIX-0079](#FIX-0079%20%E2%80%94%202026-10-20%20%E2%80%94%20Assess%20evidence%2C%20implementation%20readiness%20and%20ownership%20of%20seven%20backlog%20items) | 2026-10-20 | Assess evidence, implementation readiness and ownership of seven backlog items |
| [FIX-0080](#FIX-0080%20%E2%80%94%202026-10-20%20%E2%80%94%20Add%20concise%20module%20docs%20and%20a%20complete%20human%2Fagent%20navigation%20tree) | 2026-10-20 | Add concise module docs and a complete human/agent navigation tree |
| [FIX-0081](#FIX-0081%20%E2%80%94%202026-10-21%20%E2%80%94%20Reassess%20unfinished%20older%20backlog%20items%20against%20current%20implementation) | 2026-10-21 | Reassess unfinished older backlog items against current implementation |
| [FIX-0082](#FIX-0082%20%E2%80%94%202026-10-21%20%E2%80%94%20Preserve%20a%20tested%20current-version%20checkpoint%20and%20schedule%20sequential%20fixes) | 2026-10-21 | Preserve a tested current-version checkpoint and schedule sequential fixes |
| [FIX-0083](#FIX-0083%20%E2%80%94%202026-10-21%20%E2%80%94%20Wait%20at%20the%20effective%20coding-worker%20capacity) | 2026-10-21 | Wait at the effective coding-worker capacity |
| [FIX-0084](#FIX-0084%20%E2%80%94%202026-10-21%20%E2%80%94%20Retain%20cancelled%20development%20starts%20in%20accounting%20and%20allocation) | 2026-10-21 | Retain cancelled development starts in accounting and allocation |
| [FIX-0085](#FIX-0085%20%E2%80%94%202026-10-21%20%E2%80%94%20Preserve%20caller%20grammar%20in%20generic%20output%20recovery) | 2026-10-21 | Preserve caller grammar in generic output recovery |
| [FIX-0086](#FIX-0086%20%E2%80%94%202026-10-21%20%E2%80%94%20Separate%20setup%20prerequisites%20from%20final%20product%20acceptance) | 2026-10-21 | Separate setup prerequisites from final product acceptance |
| [FIX-0087](#FIX-0087%20%E2%80%94%202026-10-21%20%E2%80%94%20Record%20future%20learned%20routing%20and%20quota-aware%20task%20scheduling) | 2026-10-21 | Record future learned routing and quota-aware task scheduling (ID corrected from duplicate 0085) |
| [FIX-0088](#FIX-0088%20%E2%80%94%202026-10-21%20%E2%80%94%20Declare%20shared-check%20preparation%20owners%20before%20parallel%20dispatch) | 2026-10-21 | Declare shared-check preparation owners before parallel dispatch |
| [FIX-0089](#FIX-0089%20%E2%80%94%202026-10-21%20%E2%80%94%20Make%20explicit%20retained-source%20handoff%20actionable%20during%20planning) | 2026-10-21 | Make explicit retained-source handoff actionable during planning |
| [FIX-0090](#FIX-0090%20%E2%80%94%202026-10-21%20%E2%80%94%20Separate%20inherited%20ancestry%20from%20accepted%20task%20contributions) | 2026-10-21 | Separate inherited ancestry from accepted task contributions |
| [FIX-0091](#FIX-0091%20%E2%80%94%202026-10-21%20%E2%80%94%20Inspect%20retained%20original%20and%20effective%20OS%20context%20with%20provenance) | 2026-10-21 | Inspect retained original and effective OS context with provenance |
| [FIX-0092](#FIX-0092%20%E2%80%94%202026-10-21%20%E2%80%94%20Add%20an%20invocation-only%20remote%20Haiku%20simulation%20preset) | 2026-10-21 | Add an invocation-only remote Haiku simulation preset |
| [FIX-0093](#FIX-0093%20%E2%80%94%202026-10-21%20%E2%80%94%20Verify%20and%20close%20the%20nine-item%20current-version%20implementation%20queue) | 2026-10-21 | Verify and close the nine-item current-version implementation queue |
| [FIX-0094](#FIX-0094%20%E2%80%94%202026-10-21%20%E2%80%94%20Recheck%20queue%20documentation%20and%20correct%20missed%20overview%2Fsettings%20references) | 2026-10-21 | Recheck queue documentation and correct missed overview/settings references |
| [FIX-0095](#FIX-0095%20%E2%80%94%202026-10-21%20%E2%80%94%20Propose%20optional%20local-inference%20latency%20and%20fault%20simulation) | 2026-10-21 | Propose optional local-inference latency and fault simulation |
| [FIX-0096](#FIX-0096%20%E2%80%94%202026-10-21%20%E2%80%94%20Add%20opt-in%20shared-TPS%20and%20fault%20simulation%20without%20changing%20normal%20launches) | 2026-10-21 | Add opt-in shared-TPS and fault simulation without changing normal launches |
| [FIX-0097](#FIX-0097%20%E2%80%94%202026-10-21%20%E2%80%94%20Recover%20the%20exact%20saved%20Minecraft%20test%20prompt) | 2026-10-21 | Recover the exact saved Minecraft test prompt |
| [FIX-0098](#FIX-0098%20%E2%80%94%202026-10-21%20%E2%80%94%20Confirm%20automatic%20project%20documentation%20instructions%20and%20their%20limits) | 2026-10-21 | Confirm automatic project documentation instructions and their limits |
| [FIX-0099](#FIX-0099%20%E2%80%94%202026-10-21%20%E2%80%94%20Create%20a%20source-backed%20illustrated%20developer%20onboarding%20guide) | 2026-10-21 | Create a source-backed illustrated developer onboarding guide |
| [FIX-0100](#FIX-0100%20%E2%80%94%202026-10-21%20%E2%80%94%20Diagnose%20a%20Haiku%20timeout%20boundary%20after%20a%20retained%20foundation%20handoff) | 2026-10-21 | Diagnose a Haiku timeout boundary after a retained foundation handoff |
| [FIX-0101](#FIX-0101%20%E2%80%94%202026-10-21%20%E2%80%94%20Lead%20developer%20onboarding%20with%20the%20project%20vision%20and%20impact) | 2026-10-21 | Lead developer onboarding with the project vision and impact |
| [FIX-0102](#FIX-0102%20%E2%80%94%202026-10-21%20%E2%80%94%20Resume%20a%20selected%20paused%20process%20with%20optional%20steering%20from%20the%20UI) | 2026-10-21 | Resume a selected paused process with optional steering from the UI |
| [FIX-0103](#FIX-0103%20%E2%80%94%202026-10-21%20%E2%80%94%20Verify%20the%20implemented%20scope%20of%20endpoint%20retries%20and%20UI%20recovery) | 2026-10-21 | Verify the implemented scope of endpoint retries and UI recovery |
| [FIX-0104](#FIX-0104%20%E2%80%94%202026-10-21%20%E2%80%94%20Explain%20the%20local-cloud%20Agent%20OS%20premise%20and%20shorten%20developer%20onboarding) | 2026-10-21 | Explain the local-cloud Agent OS premise and shorten developer onboarding |
| [FIX-0105](#FIX-0105%20%E2%80%94%202026-10-21%20%E2%80%94%20Expose%20resume%20beside%20the%20selected%20paused%20run) | 2026-10-21 | Expose resume beside the selected paused run |
| [FIX-0106](#FIX-0106%20%E2%80%94%202026-10-22%20%E2%80%94%20Preserve%20the%20agent-router%20distillation%20tutorial%20and%20link%20both%20version%20trackers) | 2026-10-22 | Preserve the agent-router distillation tutorial and link both version trackers |
| [FIX-0107](#FIX-0107%20%E2%80%94%202026-10-22%20%E2%80%94%20Add%20a%20navigable%20HTML%20learning%20guide%20for%20router%20distillation%20and%20RLAIF) | 2026-10-22 | Add a navigable HTML learning guide for router distillation and RLAIF |
| [FIX-0108](#FIX-0108%20%E2%80%94%202026-10-22%20%E2%80%94%20Compare%20Flash-Next%20Coder%20with%20the%20earlier%20coding%20shortlist) | 2026-10-22 | Compare Flash-Next Coder with the earlier coding shortlist |
| [FIX-0109](#FIX-0109%20%E2%80%94%202026-10-22%20%E2%80%94%20Estimate%20Coder%20memory%2C%20speed%20and%20batching%20on%20the%20reported%20laptop) | 2026-10-22 | Estimate Coder memory, speed and batching on the reported laptop |
| [FIX-0110](#FIX-0110%20%E2%80%94%202026-10-23%20%E2%80%94%20Design%20one-click%20run%20resume%20across%20frontend%2C%20agent%20and%20OS) | 2026-10-23 | Design one-click run resume across frontend, agent and OS |
| [FIX-0111](#FIX-0111%20%E2%80%94%202026-10-23%20%E2%80%94%20Make%20Resume%20run%20directly%20through%20frontend%2C%20agent%20and%20OS) | 2026-10-23 | Make Resume run directly through frontend, agent and OS |
| [FIX-0112](#FIX-0112%20%E2%80%94%202026-10-23%20%E2%80%94%20Count%20retries%20and%20assess%20the%20saved%20Haiku%20timeout%20pause) | 2026-10-23 | Count retries and assess the saved Haiku timeout pause |
| [FIX-0113](#FIX-0113%20%E2%80%94%202026-10-23%20%E2%80%94%20Explain%20recurring%20Claude%20pauses%20against%20official%20transport%20guidance) | 2026-10-23 | Explain recurring Claude pauses against official transport guidance |
| [FIX-0114](#FIX-0114%20%E2%80%94%202026-10-23%20%E2%80%94%20Propose%20portable%20endpoint%20resilience%20and%20faster%20failure%20testing) | 2026-10-23 | Propose portable endpoint resilience and faster failure testing |
| [FIX-0115](#FIX-0115%20%E2%80%94%202026-10-23%20%E2%80%94%20Split%20endpoint%20resilience%20into%20agent%20policy%20and%20independent%20OS%20mechanisms) | 2026-10-23 | Split endpoint resilience into agent policy and independent OS mechanisms |
| [FIX-0116](#FIX-0116%20%E2%80%94%202026-10-23%20%E2%80%94%20Establish%20shared%20human%20and%20agent%20onboarding%20with%20required%20project%20memory) | 2026-10-23 | Establish shared human and agent onboarding with required project memory |
| [FIX-0117](#FIX-0117%20%E2%80%94%202026-10-23%20%E2%80%94%20Implement%20bounded%20streaming%20lifecycle%20and%20native%2Fcaller%20retry%20policy) | 2026-10-23 | Implement bounded streaming lifecycle and native/caller retry policy |
| [FIX-0118](#FIX-0118%20%E2%80%94%202026-10-23%20%E2%80%94%20Add%20explicit%20endpoint%20profiles%2C%20generic%20warm-up%20and%20timing%20inspection) | 2026-10-23 | Add explicit endpoint profiles, generic warm-up and timing inspection |
| [FIX-0119](#FIX-0119%20%E2%80%94%202026-10-23%20%E2%80%94%20Move%20workspace%20scope%20errors%20to%20the%20public%20agent%2FOS%20port) | 2026-10-23 | Move workspace scope errors to the public agent/OS port |
| [FIX-0127](#FIX-0127%20%E2%80%94%202026-10-26%20%E2%80%94%20Integrate%20reliability%20fixes%20into%20the%20simple%20OS%20branch) | 2026-10-26 | Integrate reliability fixes into the simple OS branch |
| [FIX-0128](#FIX-0128%20%E2%80%94%202026-10-26%20%E2%80%94%20Establish%20real%20local%20Strata%20setup%20and%20mixed-lane%20capacity%20evidence) | 2026-10-26 | Establish real local Strata setup and mixed-lane capacity evidence |
| [FIX-0129](#FIX-0129%20%E2%80%94%202026-10-27%20%E2%80%94%20Correct%20documentation%20drift%20and%20assess%20retained%20workflow%20reliability) | 2026-10-27 | Correct documentation drift and assess retained workflow reliability |
| [FIX-0130](#FIX-0130%20%E2%80%94%202026-10-27%20%E2%80%94%20Explain%20long-run%20stopping%20rules%20and%20management%20qualification%20gates) | 2026-10-27 | Explain long-run stopping rules and management qualification gates |
| [FIX-0131](#FIX-0131%20%E2%80%94%202026-10-27%20%E2%80%94%20Verify%20preserved%20cloud-resolution%20fixes%20and%20distinguish%20review%20from%20repair) | 2026-10-27 | Verify preserved cloud-resolution fixes and distinguish review from repair |
| [FIX-0132](#FIX-0132%20%E2%80%94%202026-10-27%20%E2%80%94%20Make%20local%20stalls%20transfer%20to%20bounded%20cloud%20coding%20and%20narrow%20planner%20assignments) | 2026-10-27 | Make local stalls transfer to bounded cloud coding and narrow planner assignments |
| [FIX-0133](#FIX-0133%20%E2%80%94%202026-10-27%20%E2%80%94%20Plan%20remaining%20reliability%20fixes%20by%20ownership%20and%20map%20historical%20failure%20coverage) | 2026-10-27 | Plan remaining reliability fixes by ownership and map historical failure coverage |
| [FIX-0134](#FIX-0134%20%E2%80%94%202026-10-27%20%E2%80%94%20Enforce%20static%20process%20data%2Fallocation%20policy%20and%20uniform%20limits) | 2026-10-27 | Enforce static process data/allocation policy and uniform limits |
| [FIX-0135](#FIX-0135%20%E2%80%94%202026-10-27%20%E2%80%94%20Retain%20paused%20residency%20until%20explicit%20safe%20hibernation) | 2026-10-27 | Retain paused residency until explicit safe hibernation |
| [FIX-0136](#FIX-0136%20%E2%80%94%202026-10-27%20%E2%80%94%20Preserve%20bounded%20worker%20state%20and%20condition%20response%20repair%20on%20real%20errors) | 2026-10-27 | Preserve bounded worker state and condition response repair on real errors |
| [FIX-0137](#FIX-0137%20%E2%80%94%202026-10-27%20%E2%80%94%20Retarget%20unstarted%20recovery%20consumers%20without%20new%20resource%20accounts) | 2026-10-27 | Retarget unstarted recovery consumers without new resource accounts |
| [FIX-0138](#FIX-0138%20%E2%80%94%202026-10-27%20%E2%80%94%20Add%20reproducible%20workflow%20qualification%20and%20physical-attempt%20metrics) | 2026-10-27 | Add reproducible workflow qualification and physical-attempt metrics |
| [FIX-0139](#FIX-0139%20%E2%80%94%202026-10-27%20%E2%80%94%20Validate%20maintained%20HTML%2Fsettings%20and%20correct%20smoke%2Fbaseline%20fixtures) | 2026-10-27 | Validate maintained HTML/settings and correct smoke/baseline fixtures |
| [FIX-0140](#FIX-0140%20%E2%80%94%202026-10-27%20%E2%80%94%20Remove%20conflicting%20native%20startup%20effort%20from%20the%20UI%20preset) | 2026-10-27 | Remove conflicting native startup effort from the UI preset |
| [FIX-0141](#FIX-0141%20%E2%80%94%202026-10-27%20%E2%80%94%20Bound%20replacement%20host%20drivers%20by%20the%20original%20account%20deadline) | 2026-10-27 | Bound replacement host drivers by the original account deadline |
| [FIX-0142](#FIX-0142%20%E2%80%94%202026-10-27%20%E2%80%94%20Preflight%20browser%20qualification%20in%20the%20actual%20check%20environment) | 2026-10-27 | Preflight browser qualification in the actual check environment |
| [FIX-0143](#FIX-0143%20%E2%80%94%202026-10-27%20%E2%80%94%20Trigger%20qualification%20interruption%20after%20settled%20patch%20operations) | 2026-10-27 | Trigger qualification interruption after settled patch operations |
| [FIX-0144](#FIX-0144%20%E2%80%94%202026-10-27%20%E2%80%94%20Include%20direct%20native%20worker%20effects%20in%20physical%20job%20reporting) | 2026-10-27 | Include direct native worker effects in physical job reporting |
| [FIX-0145](#FIX-0145%20%E2%80%94%202026-10-27%20%E2%80%94%20Keep%20bounded%20worker-state%20eviction%20replay%20idempotent) | 2026-10-27 | Keep bounded worker-state eviction replay idempotent |
| [FIX-0146](#FIX-0146%20%E2%80%94%202026-10-27%20%E2%80%94%20Keep%20endpoint%20probing%20compatible%20with%20mandatory%20placement%20policy) | 2026-10-27 | Keep endpoint probing compatible with mandatory placement policy |
| [FIX-0147](#FIX-0147%20%E2%80%94%202026-10-27%20%E2%80%94%20Prepare%20the%20scheduled%20real-local%20Minecraft%20test%20without%20early%20inference) | 2026-10-27 | Prepare the scheduled real-local Minecraft test without early inference |
| [FIX-0148](#FIX-0148%20%E2%80%94%202026-10-28%20%E2%80%94%20Record%20the%20scheduled%20live%20result%20and%20preserve%20checked%20partial%20delivery) | 2026-10-28 | Record the scheduled live result and preserve checked partial delivery |
| [FIX-0149](#FIX-0149%20%E2%80%94%202026-10-28%20%E2%80%94%20Isolate%20Minecraft%20live%20failures%20against%20frozen%20source%20and%20canonical%20evidence) | 2026-10-28 | Isolate Minecraft live failures against frozen source and canonical evidence |
| [FIX-0150](#FIX-0150%20%E2%80%94%202026-10-28%20%E2%80%94%20Verify%20no-edit%20task%20necessity%20and%20trace%20current%20context%20and%20worker-state%20behavior) | 2026-10-28 | Verify no-edit task necessity and trace current context and worker-state behavior |

| [FIX-0151](#FIX-0151%20%E2%80%94%202026-10-28%20%E2%80%94%20Existing%20browser%20keyboard%20isolation%20and%20real%20regression%20coverage) | 2026-10-28 | Repair existing browser keyboard isolation and actual regression coverage |
| [FIX-0152](#FIX-0152%20%E2%80%94%202026-10-28%20%E2%80%94%20Agent-selected%20provider%20fallback%20with%20durable%20OS%20routing) | 2026-10-28 | Agent-selected provider fallback with durable OS routing |
| [FIX-0153](#FIX-0153%20%E2%80%94%202026-10-28%20%E2%80%94%20Focus%20local%20implementation%20and%20bound%20diagnostic%20source%20access) | 2026-10-28 | Focus local implementation and bound diagnostic source access |
| [FIX-0154](#FIX-0154%20%E2%80%94%202026-10-28%20%E2%80%94%20Separate%20context%20tokens%2C%20bytes%20and%20actual%20output%20reservation) | 2026-10-28 | Separate context tokens, bytes and actual output reservation |
| [FIX-0155](#FIX-0155%20%E2%80%94%202026-10-28%20%E2%80%94%20Hand%20clean%20unusable%20output%20to%20existing%20semantic%20recovery) | 2026-10-28 | Hand clean unusable output to existing semantic recovery |
| [FIX-0156](#FIX-0156%20%E2%80%94%202026-10-28%20%E2%80%94%20Retire%20resolved%20worker%20errors%20without%20replay%20resurrection) | 2026-10-28 | Retire resolved worker errors without replay resurrection |
| [FIX-0157](#FIX-0157%20%E2%80%94%202026-10-28%20%E2%80%94%20Audit%20simple-OS%20branch%20ancestry%20and%20unmerged%20profile%20work) | 2026-10-28 | Audit simple-OS branch ancestry and unmerged profile work |
| [FIX-0158](#FIX-0158%20%E2%80%94%202026-10-28%20%E2%80%94%20Start%20the%20scheduled%20local%20Minecraft%20continuation%20with%20measured%20context) | 2026-10-28 | Start the scheduled local Minecraft continuation with measured context |
| [FIX-0159](#FIX-0159%20%E2%80%94%202026-10-28%20%E2%80%94%20Measure%20recent%20local%20TPS%20without%20changing%20live%20inference) | 2026-10-28 | Measure recent local TPS without changing live inference |
| [FIX-0160](#FIX-0160%20%E2%80%94%202026-10-29%20%E2%80%94%20Finalize%20the%20single%20local%20continuation%20and%20retain%20its%20failed%20acceptance%20evidence) | 2026-10-29 | Finalize the single local continuation and retain its failed acceptance evidence |
| [FIX-0161](#FIX-0161%20%E2%80%94%20One%20source%20for%20OS%20constants%2Fdefaults%20and%20validated%20operational%20tuning) | 2026-10-29 | Centralize OS defaults and operational tuning |
| [FIX-0162](#FIX-0162%20%E2%80%94%202026-10-29%20%E2%80%94%20Require%20explicit%20single-file%20local%20coding%20contracts) | 2026-10-29 | Require explicit single-file local coding contracts |
| [FIX-0163](#FIX-0163%20%E2%80%94%202026-10-29%20%E2%80%94%20Make%20tuning%20immutable%20and%20propagate%20operational%20settings) | 2026-10-29 | Make tuning immutable and propagate operational settings |
| [FIX-0164](#FIX-0164%20%E2%80%94%202026-10-29%20%E2%80%94%20Preserve%20required%20cloud%20coding%20placement) | 2026-10-29 | Preserve required cloud coding placement |
| [FIX-0165](#FIX-0165%20%E2%80%94%202026-10-29%20%E2%80%94%20Separate%20provider%20completion%20from%20local%20budget%20violations) | 2026-10-29 | Separate provider completion from local budget violations |
| [FIX-0166](#FIX-0166%20%E2%80%94%202026-10-29%20%E2%80%94%20Carry%20exact-source%20passing%20and%20failing%20check%20evidence) | 2026-10-29 | Carry exact-source passing and failing check evidence |
| [FIX-0169](#FIX-0169%20%E2%80%94%202026-11-02%20%E2%80%94%20Automatically%20start%20the%20configured%20Strata%20engine%20with%20the%20UI) | 2026-11-02 | Automatically start the configured Strata engine with the UI |
| [FIX-0170](#FIX-0170%20%E2%80%94%202026-11-02%20%E2%80%94%20Investigate%20a%20native%20setup%20interruption%20at%20the%20cloud%20timeout) | 2026-11-02 | Investigate a native setup interruption at the cloud timeout |
| [FIX-0171](#FIX-0171%20%E2%80%94%202026-11-02%20%E2%80%94%20Make%20cloud%20agent%20endpoint%20timeouts%20warning-only%20by%20default) | 2026-11-02 | Make cloud agent endpoint timeouts warning-only by default |
| [FIX-0172](#FIX-0172%20%E2%80%94%202026-11-02%20%E2%80%94%20Keep%20coding%20presets%20warning-only%20with%20a%201800-second%20cloud%20timeout) | 2026-11-02 | Keep coding presets warning-only with a 1800-second cloud timeout |
| [FIX-0173](#FIX-0173%20%E2%80%94%202026-11-02%20%E2%80%94%20Use%20a%20112K%20input%20and%2016K%20output%20coding%20preference%20within%20128K) | 2026-11-02 | Use a 112K input and 16K output coding preference within 128K |
| [FIX-0174](#FIX-0174%20%E2%80%94%202026-11-02%20%E2%80%94%20Clean%20up%20UI-owned%20Strata%20runtimes%20on%20exit%20and%20process%20death) | 2026-11-02 | Clean up UI-owned Strata runtimes on exit and process death |
| [FIX-0175](#FIX-0175%20%E2%80%94%202026-11-04%20%E2%80%94%20Expose%20planner%20allowances%20and%20default%20senior%20source%20retrieval%20to%2016%20ranges) | 2026-11-04 | Expose planner allowances and default senior source retrieval to 16 ranges |
| [FIX-0176](#FIX-0176%20%E2%80%94%202026-11-04%20%E2%80%94%20Record%20the%20revised%20agent%20prompting%20proposal%20and%20first%20current%20implementation%20issue) | 2026-11-04 | Record the revised agent prompting proposal and first current implementation issue |
| [FIX-0177](#FIX-0177%20%E2%80%94%202026-11-04%20%E2%80%94%20Audit%20the%20prompting%20proposal%20against%20prior%20fixes%20and%20correct%20unsafe%20workflow%20shortcuts) | 2026-11-04 | Audit the prompting proposal against prior fixes and correct unsafe workflow shortcuts |
| [FIX-0178](#FIX-0178%20%E2%80%94%202026-11-04%20%E2%80%94%20Support%20test-only%20assignments%20without%20implementation%20or%20result%20files) | 2026-11-04 | Support test-only assignments without implementation or result files |
| [FIX-0179](#FIX-0179%20%E2%80%94%202026-11-06%20%E2%80%94%20Set%20the%20Haiku%20worker%20preset%20to%2096K%20input%2F32K%20output%20and%20trace%20input-failure%20escalation) | 2026-11-06 | Set Haiku worker allowances and trace input-failure escalation |
| [FIX-0180](#FIX-0180%20%E2%80%94%202026-11-08%20%E2%80%94%20Design%20standalone%20scheduling%20and%20identify%20required%20shared%20OS%20mechanisms) | 2026-11-08 | Design standalone scheduling and identify required shared OS mechanisms |
| [FIX-0181](#FIX-0181%20%E2%80%94%202026-11-08%20%E2%80%94%20Restore%20scheduler%20research%20and%20Haiku%20settings%20onto%20the%20simple%20OS%20branch) | 2026-11-08 | Restore scheduler research and Haiku settings onto the simple OS branch |
| [FIX-0182](#FIX-0182%20%E2%80%94%202026-11-09%20%E2%80%94%20Audit%20scheduler%20OS%20support%20against%20current%20execution%20and%20prior%20fixes) | 2026-11-09 | Audit scheduler OS support against current execution and prior fixes |
| [FIX-0183](#FIX-0183%20%E2%80%94%202026-11-09%20%E2%80%94%20Limit%20scheduler%20authority%20to%20individual-process%20admission%20and%20preemption) | 2026-11-09 | Limit scheduler authority to individual-process admission and preemption |
| [FIX-0168](#FIX-0168%20%E2%80%94%202026-11-02%20%E2%80%94%20Persist%20machine-local%20Qwen%2FStrata%20UI%20defaults) | 2026-11-02 | Persist machine-local Qwen/Strata UI defaults |
| [FIX-0167](#FIX-0167%20%E2%80%94%202026-10-29%20%E2%80%94%20Unify%20local%20token%20settings%20and%20remove%20cloud%20per-call%20caps) | 2026-10-29 | Unify local token settings and remove cloud per-call caps |
| [FIX-0184](#FIX-0184%20%E2%80%94%202026-11-12%20%E2%80%94%20Make%20the%20documentation%20an%20Obsidian%20reading%20tree) | 2026-11-12 | Make the documentation an Obsidian reading tree |
| [FIX-0185](#FIX-0185%20%E2%80%94%202026-11-12%20%E2%80%94%20Separate%20active%20tasks%20from%20historical%20notes%20and%20retire%20a%20one-off%20script) | 2026-11-12 | Separate active tasks from historical notes and retire a one-off script |
| [FIX-0186](#FIX-0186%20%E2%80%94%202026-11-13%20%E2%80%94%20Assess%20OS%20V1%20compatibility%20with%20LangChain%20agents) | 2026-11-13 | Assess OS V1 compatibility with LangChain agents |
| [FIX-0187](#FIX-0187%20%E2%80%94%202026-11-13%20%E2%80%94%20Open%20the%20WSL%20checkout%20in%20Linux%20Obsidian) | 2026-11-13 | Open the WSL checkout in Linux Obsidian |
| [FIX-0188](#FIX-0188%20%E2%80%94%202026-11-13%20%E2%80%94%20Select%20native%20Wayland%20for%20Obsidian%20on%20WSLg) | 2026-11-13 | Select native Wayland for Obsidian on WSLg |
| [FIX-0189](#fix-0189) | 2026-11-13 | Mark scheduler OS support against current code |
| [FIX-0190](#fix-0190) | 2026-11-13 | Design MCP admission, execution and recovery boundaries |
| [FIX-0191](#fix-0191) | 2026-11-13 | Organize the Obsidian graph by module and reading route |
| [FIX-0192](#fix-0192) | 2026-11-15 | Ship four small LangGraph agents through the OS V1 boundary |
| [FIX-0193](#fix-0193) | 2026-11-16 | Locate UI design evidence and propose a chat workspace |
| [FIX-0194](#fix-0194) | 2026-11-16 | Specify the workspace navigation and process monitor |
| [FIX-0195](#fix-0195) | 2026-11-16 | Put the workspace selector in the top header |
| [FIX-0196](#fix-0196) | 2026-11-16 | Specify role-aware model selection in chat |
| [FIX-0197](#fix-0197) | 2026-11-16 | Launch the general-agent workspace with OS-backed monitoring |
| [FIX-0198](#fix-0198) | 2026-11-16 | Launch the workspace with a remote Haiku local stand-in |
| [FIX-0199](#fix-0199) | 2026-11-16 | Explain the workspace Cloud binding and native Codex gap |
| [FIX-0200](#fix-0200) | 2026-11-16 | Standardize application Cloud on the Codex subscription |
| [FIX-0201](#fix-0201) | 2026-11-16 | Show the entire workspace in OS Monitoring |
| [FIX-0202](#fix-0202) | 2026-11-16 | Explain the Research run's Haiku temperature rejection |
| [FIX-0203](#fix-0203) | 2026-11-16 | Omit temperature from general-agent Anthropic requests |
| [FIX-0204](#fix-0204) | 2026-11-16 | Document the Haiku workspace preset and request settings |
| [FIX-0205](#fix-0205) | 2026-11-16 | Launch the v2 workspace with two Haiku slots |
| [FIX-0206](#fix-0206) | 2026-11-17 | Qualify general-agent concurrency and distinguish shared endpoint limits |
| [FIX-0207](#fix-0207) | 2026-11-18 | Rerun the concurrent workflows on one kernel |
| [FIX-0208](#fix-0208) | 2026-11-18 | Host a concurrent general-agent batch on one kernel |
| [FIX-0209](#fix-0209) | 2026-11-18 | Bound Research plan validation and correction |
| [FIX-0210](#fix-0210) | 2026-11-18 | Return evidence around matching terms |
| [FIX-0211](#fix-0211) | 2026-11-18 | Identify where agent graphs spend cloud turns |
| [FIX-0212](#fix-0212) | 2026-11-18 | Define the questions for an OS syscall surface over MCP |
| [FIX-0213](#fix-0213) | 2026-11-18 | Specify agent-initiated MCP and scheduler integration |
| [FIX-0214](#fix-0214) | 2026-11-18 | Return the MCP design for four contract decisions |
| [FIX-0215](#fix-0215) | 2026-11-18 | Resolve MCP write identity, classification, session ownership and last-slot recovery |
| [FIX-0216](#fix-0216) | 2026-11-18 | Approve the revised MCP design for engineering |
| [FIX-0217](#fix-0217) | 2026-11-18 | Identify upstream reuse for the MCP implementation |
| [FIX-0218](#fix-0218) | 2026-11-18 | Select verified upstream components for MCP |
| [FIX-0219](#fix-0219) | 2026-11-18 | Specify how to integrate and qualify the selected MCP dependencies |
| [FIX-0220](#fix-0220) | 2026-11-18 | Implement process-bound MCP tools and durable outbound dispatch |
| [FIX-0221](#fix-0221) | 2026-11-18 | Specify the key-free built-in web search default |
| [FIX-0222](#fix-0222) | 2026-11-19 | Specify installation, SDK behavior and acceptance for built-in search |
| [FIX-0223](#fix-0223) | 2026-11-19 | Verify coding file and shell compatibility after MCP integration |
| [FIX-0224](#fix-0224) | 2026-11-19 | Clarify MCP pool capacity and process concurrency |
| [FIX-0225](#fix-0225) | 2026-11-19 | Inventory the process-visible MCP tools |
| [FIX-0226](#fix-0226) | 2026-11-19 | Ship and qualify anonymous MCP web search |
| [FIX-0227](#fix-0227) | 2026-11-19 | Verify MCP progress under multi-process contention |
| [FIX-0232](#fix-0232) | 2026-11-19 | Verify a third-party ChatGPT web CLI from Windows |
| [FIX-0234](#fix-0234) | 2026-11-19 | Specify account-backed ChatGPT Search as a second MCP provider |
| [FIX-0240](#fix-0240) | 2026-11-20 | Verify ChatGPT Search setup and the offline terminal path |
| [FIX-0241](#fix-0241) | 2026-11-20 | Prepare ChatGPT sign-in in ordinary Ubuntu Chrome |
| [FIX-0242](#fix-0242) | 2026-11-20 | Verify standalone ChatGPT CLI with the saved Ubuntu session |
| [FIX-0243](#fix-0243) | 2026-11-20 | Trace the standalone CLI and live MCP Search boundaries |
| [FIX-0244](#fix-0244) | 2026-11-20 | Reuse the signed-in Linux Chrome profile for MCP Search |
| [FIX-0245](#fix-0245) | 2026-11-20 | Require approval of the exact MCP ChatGPT Search prompt |
| [FIX-0246](#fix-0246) | 2026-11-20 | Diagnose the live MCP browser interstitial before Send |
| [FIX-0247](#fix-0247) | 2026-11-20 | Document the standalone ChatGPT CLI request and result flow |
| [FIX-0248](#fix-0248) | 2026-11-20 | Clarify the scope of the ChatGPT Search documentation |
| [FIX-0249](#fix-0249) | 2026-11-20 | Use the standalone CLI flow for ChatGPT Search MCP |
| [FIX-0250](#fix-0250) | 2026-11-20 | Specify native snapshot settlement and an elapsed MCP deadline |
| [FIX-0251](#fix-0251) | 2026-11-20 | Add the ChatGPT Search MCP setup route |
| [FIX-0252](#fix-0252) | 2026-11-20 | Use the caller's deadline for MCP tool exchanges |
| [FIX-0253](#fix-0253) | 2026-11-20 | Remove the MCP-only prompt approval hook |
| [FIX-0254](#fix-0254) | 2026-11-20 | Verify the MCP deadline fix and the open native snapshot regression |
| [FIX-0255](#fix-0255) | 2026-11-20 | Refine the native snapshot settlement proposal |
| [FIX-0256](#fix-0256) | 2026-11-20 | Settle verified disposable native workspace violations |
| [FIX-0266](#fix-0266) | 2026-11-24 | Qualify concurrent users and retain the scheduler test handoff |
| [FIX-0267](#fix-0267) | 2026-11-24 | Exercise concurrent recovery, search evidence and coding readiness |
| [FIX-0268](#fix-0268) | 2026-11-24 | Qualify workspace history, private documents and monitoring under load |
| [FIX-0269](#fix-0269) | 2026-12-14 | Reopen and verify ChatGPT Search sign-in |
| [FIX-0270](#fix-0270) | 2026-12-14 | Use GPT-6.2 Instant for ChatGPT Search |
| [FIX-0271](#fix-0271) | 2026-12-14 | Preserve Search keyring access and reopen sign-in |
| [FIX-0272](#fix-0272) | 2026-12-24 | Investigate MCP issues #23–#27 |
| [FIX-0273](#fix-0273) | 2026-12-24 | Enforce project classification for workspace tools and MCP egress |
| [FIX-0274](#fix-0274) | 2026-12-24 | Ignore disabled command grants when classifying MCP requests |
| [FIX-0275](#fix-0275) | 2026-12-24 | Drain workspace turns and reconcile stopped inference offline |
| [FIX-0276](#fix-0276) | 2026-12-24 | Release the Search account after verified setup failure |
| [FIX-0277](#fix-0277) | 2026-12-24 | Settle malformed synchronous MCP read replies |
| [FIX-0278](#fix-0278) | 2026-12-25 | Schedule general programs at process checkpoints |
| [FIX-0279](#fix-0279) | 2026-12-25 | Preserve authority across graph, batch and live submission boundaries |
| [FIX-0280](#fix-0280) | 2026-12-25 | Route across providers without multiplying capacity or quota |
| [FIX-0281](#fix-0281) | 2026-12-25 | Measure each candidate with its actual provider input |
| [FIX-0282](#fix-0282) | 2026-12-25 | Recheck retries and retain the last successful repair |
| [FIX-0283](#fix-0283) | 2026-12-25 | Yield a resident worker safely during a supervised read |
| [FIX-0284](#fix-0284) | 2026-12-25 | Separate calendar capacity, activation and final expiry |
| [FIX-0285](#fix-0285) | 2026-12-25 | Recover recurring turns with the original inputs |
| [FIX-0286](#fix-0286) | 2026-12-25 | Keep independent and older work visible under calendar load |
| [FIX-0287](#fix-0287) | 2026-12-25 | Estimate contention and protect eligible scheduled quota |
| [FIX-0288](#fix-0288) | 2026-12-25 | Preserve direct execution without bypassing managed ownership |
| [FIX-0289](#fix-0289) | 2026-12-25 | Preserve the target across a Queue and start race |
| [FIX-0290](#fix-0290) | 2026-12-25 | Promote the accepted chat during a pending Send |
| [FIX-0291](#fix-0291) | 2026-12-25 | Use a registered role for evidence lookups before extraction |
| [FIX-0292](#fix-0292) | 2026-12-25 | Show the actual input and distinguish task outcomes from attempts |
| [FIX-0293](#fix-0293) | 2026-12-25 | Return a one-shot workspace blocked on external account evidence |
| [FIX-0294](#fix-0294) | 2026-12-25 | Rank all presented Top tickets and rotate parallel submissions |
| [FIX-0295](#fix-0295) | 2026-12-25 | Recover dormant credit and interrupted batch evidence |
| [FIX-0296](#fix-0296) | 2026-12-25 | Check projected quota and OS limits before choosing a route |
| [FIX-0297](#fix-0297) | 2026-12-25 | Honor the debug switch before a managed SDK launch |
| [FIX-0298](#fix-0298) | 2026-12-25 | Yield one-shot writers when only external evidence can help |
| [FIX-0299](#fix-0299) | 2026-12-25 | Commit waiting-time clocks with the pause receipt |
| [FIX-0300](#fix-0300) | 2026-12-25 | Keep requested finish times visible through admission |
| [FIX-0301](#fix-0301) | 2026-12-25 | Protect a scheduled call through its first route claim |
| [FIX-0302](#fix-0302) | 2026-12-25 | Separate quota review times from projected service |
| [FIX-0303](#fix-0303) | 2026-12-25 | Test shared run limits before and after usage settlement |
| [FIX-0304](#fix-0304) | 2026-12-25 | Reuse expiry arithmetic when projecting several waiting requests |
| [FIX-0305](#fix-0305) | 2026-12-25 | Distinguish cloud billing and time labels in the workspace |
| [FIX-0306](#fix-0306) | 2026-12-25 | Resume manual policies after losing a lease or activation receipt |
| [FIX-0307](#fix-0307) | 2026-12-25 | Present older Top contenders when provider access returns |
| [FIX-0308](#fix-0308) | 2026-12-25 | Replace scheduled quota forecasts with actual and projected claims |
| [FIX-0309](#fix-0309) | 2026-12-25 | Index confirmed usage independently of unresolved operations |
| [FIX-0310](#fix-0310) | 2026-12-25 | Project contention after reset for distinct prompts and multiple slots |
| [FIX-0311](#fix-0311) | 2026-12-25 | Recover indexes at startup and check changed keys between queue polls |
| [FIX-0312](#fix-0312) | 2026-12-25 | Wait for a credible prepaid release before buying overflow service |
| [FIX-0313](#fix-0313) | 2026-12-25 | Plan prepaid starts across shared accounts, hosts and workers |
| [FIX-0314](#fix-0314) | 2026-12-25 | Recover polling after temporary schema loss and fail closed on interrupted activation |
| [FIX-0315](#fix-0315) | 2026-12-25 | Retain short service gaps and earlier renewals in deep queues |
| [FIX-0316](#fix-0316) | 2026-12-25 | Keep projected renewals and route pressure independent of lookup order |
| [FIX-0317](#fix-0317) | 2026-12-25 | Separate pending Top requests and explain follow-up delays |
| [FIX-0318](#fix-0318) | 2026-12-25 | Isolate accepted workspace data and inherit prior restrictions |
| [FIX-0319](#fix-0319) | 2026-12-25 | Publish batch progress together and detach live receipts |
| [FIX-0320](#fix-0320) | 2026-12-25 | Let a Top graph present its next step or publish its result |
| [FIX-0321](#fix-0321) | 2026-12-25 | Rotate peers when a completed step releases parallel branches |
| [FIX-0322](#fix-0322) | 2026-12-25 | Choose a permitted OS process role for pure calculations |
| [FIX-0323](#fix-0323) | 2026-12-25 | Propagate known prerequisite classifications before batch dispatch |
| [FIX-0324](#fix-0324) | 2026-12-25 | Limit setup latency in large batches without hiding eligible work |
| [FIX-0325](#fix-0325) | 2026-12-25 | Honor earlier Top starts across promotion and recovery |
| [FIX-0326](#fix-0326) | 2026-12-25 | Clarify scheduled starts and running steps without a forecast |
| [FIX-0327](#fix-0327) | 2026-12-25 | Commit one preparation pass before starting batch drivers |
| [FIX-0328](#fix-0328) | 2026-12-25 | Preserve published answers and expose batch cleanup failures |
| [FIX-0329](#fix-0329) | 2026-12-25 | Fence waiting grants and unsent calls when a coordinator stops |
| [FIX-0330](#fix-0330) | 2026-12-25 | Honor a second interrupt during standalone workspace drain |
| [FIX-0331](#fix-0331) | 2026-12-25 | Allow independent calculations and models past a blocked tool pool |
| [FIX-0332](#fix-0332) | 2026-12-25 | Account for real slot openings and overlapping forecast reservations |
| [FIX-0333](#fix-0333) | 2026-12-25 | Limit competing setup during Top reply publication by remaining slack |
| [FIX-0334](#fix-0334) | 2026-12-25 | Keep the selected priority and series cancellation scope visible in chat |
| [FIX-0335](#fix-0335) | 2026-12-25 | Support recurring shift intervals and preview later starts |
| [FIX-0336](#fix-0336) | 2026-12-25 | Order equal-time account observations and new usage by receipt revision |
| [FIX-0337](#fix-0337) | 2026-12-25 | Recover the pending managed Search lookup after verified settlement |
| [FIX-0338](#fix-0338) | 2026-12-25 | Carry elapsed limits to every process and distinguish collection from a new send |
| [FIX-0339](#fix-0339) | 2026-12-25 | Revalidate calendar controls and identify the real successor at recovery |
| [FIX-0340](#fix-0340) | 2026-12-25 | Preserve the last reserved unit when a due calendar poll is delayed |
| [FIX-0341](#fix-0341) | 2026-12-25 | Retain eligible wait after offline expiry and hide unavailable edits |
| [FIX-0342](#fix-0342) | 2026-12-25 | Present a due Top start before the next resource grant |
| [FIX-0343](#fix-0343) | 2026-12-25 | Reattach a provably unsent graph action after an interrupted workspace run |
| [FIX-0344](#fix-0344) | 2026-12-25 | Commit managed inference charges with their submission marker |
| [FIX-0345](#fix-0345) | 2026-12-25 | Recover a dead coordinator’s worker without consuming its pending action |
| [FIX-0346](#fix-0346) | 2026-12-25 | Settle a retained text response before restarting its graph |
| [FIX-0347](#fix-0347) | 2026-12-25 | Validate inherited broker tickets before either host reattaches |
| [FIX-0348](#fix-0348) | 2026-12-25 | Finish a waiting process after verified reply publication |
| [FIX-0349](#fix-0349) | 2026-12-25 | Offer a due Top dependency, branch or follow-up at release |
| [FIX-0350](#fix-0350) | 2026-12-25 | Clear only the proven wait for a published local read or failed query |
| [FIX-0351](#fix-0351) | 2026-12-25 | Keep the Top turn in order when a document lookup finishes |
| [FIX-0352](#fix-0352) | 2026-12-25 | Expose scheduled reply dependencies and account for time after a reply |
| [FIX-0353](#fix-0353) | 2026-12-25 | Preserve Top order when a linked chat moves from publication to admission |
| [FIX-0354](#fix-0354) | 2026-12-25 | Bind follow-ups to the selected occurrence across missed starts |
| [FIX-0355](#fix-0355) | 2026-12-25 | Release protected allowance when a required answer becomes impossible |
| [FIX-0356](#fix-0356) | 2026-12-25 | Preserve managed reply restrictions when the direct host is selected |
| [FIX-0357](#fix-0357) | 2026-12-25 | Compare credible paid openings with immediate completion and price |
| [FIX-0358](#fix-0358) | 2026-12-25 | Preserve a peer’s only timely route during provider comparison |
| [FIX-0359](#fix-0359) | 2026-12-25 | Fence uncertain workspace commands before the next grant |
| [FIX-0360](#fix-0360) | 2026-12-25 | Count a paid alternative only when it protects an achievable opening |
| [FIX-0361](#fix-0361) | 2026-12-25 | Distinguish the next provider poll from estimated service |
| [FIX-0362](#fix-0362) | 2026-12-25 | Keep the selected reply visible after queueing a follow-up |
| [FIX-0363](#fix-0363) | 2026-12-25 | Distinguish a completed document lookup from a matching one |
| [FIX-0364](#fix-0364) | 2026-12-25 | Offer a completed replacement after a skipped follow-up |
| [FIX-0365](#fix-0365) | 2026-12-25 | Wait for a fresh scheduler snapshot when reopening a monitor |
| [FIX-0366](#fix-0366) | 2026-12-25 | Keep disconnected drafts editable without queueing a stale link |
| [FIX-0367](#fix-0367) | 2026-12-25 | Withdraw a cancelled tool handoff before transport |
| [FIX-0368](#fix-0368) | 2026-12-25 | Choose an approved lookup role when the default is excluded |
| [FIX-0369](#fix-0369) | 2026-12-25 | Fence ambiguous live batch writes before another grant |
| [FIX-0370](#fix-0370) | 2026-12-25 | Preserve the original step across running and answer write faults |
| [FIX-0371](#fix-0371) | 2026-12-25 | Release a failed outer journal transaction before settlement |
| [FIX-0372](#fix-0372) | 2026-12-25 | Count each parallel step’s wait up to its own grant |
| [FIX-0373](#fix-0373) | 2026-12-25 | Explain retained managed work before a direct send |
| [FIX-0374](#fix-0374) | 2026-12-25 | Wait for a busy Search account before the first managed handoff |
| [FIX-0375](#fix-0375) | 2026-12-24 | Trace ChatGPT Search failures to Chrome's socket path |
| [FIX-0376](#fix-0376) | 2026-12-24 | Shorten the live Search launcher's temporary path |
| [FIX-0377](#fix-0377) | 2026-12-24 | Release a definitively rejected HTTP MCP cancellation |
| [FIX-0378](#fix-0378) | 2026-12-24 | Trace three Simple follow-up failures in the V2 workspace |
| [FIX-0379](#fix-0379) | 2026-12-25 | Make V2 request outcomes and chat state visible |
| [FIX-0380](#fix-0380) | 2026-12-25 | Merge V2 chat and monitoring while preserving managed model brackets |


## Entry template

Copy this template, assign the next ID, and add its index row. Replace every
placeholder. Link earlier entries for related or recurring problems.

```markdown
<a id="fix-NNNN"></a>
## FIX-NNNN — YYYY-MM-DD — Descriptive title

Status: implemented / investigated / reverted / superseded
Related history: earlier fix IDs or detailed investigation links, if applicable.

### Problem
Observed behavior, trigger, and impact.

### What was wrong
Root cause, faulty assumption, and responsible layer. Mark hypotheses as such.

### How it was fixed
Concrete changes and affected paths. For investigation-only work, state that no
implementation changed and describe what was established or remains open.

### Design principle enforced or reconstructed
The general rule restored by the edit and why it belongs in this layer.

### Verification
Checks actually performed, results, evidence, and limits. Identify historical
results separately. For a recurrence, explain the added regression coverage.
```

<a id="fix-0001"></a>
## FIX-0001 — 2026-10-19 — Start a selected project inside an enclosing repository

Status: implemented.
Related history: in-place repository implementation (`docs/temporary/incidents/2026-10-19-repository-and-os-boundary.md#in-place-coding-repositories--2026-10-19`)
and runtime/agent boundary (`design-docs/simplified-os/boundary/repository.md#in-place-coding-repositories`).

Historical cross-reference added during backfill: [FIX-0017](#FIX-0017%20%E2%80%94%202026-10-18%20%E2%80%94%20Relax%20the%20existing-directory%20prerequisite%20for%20starting%20a%20project) records
the earlier request and implementation to relax missing-folder startup.
[FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default) later changed repository providers and exposed this distinct
enclosing-root guard. Preserve the earlier setup invariant across provider changes;
the nested-project regression here covers the gap that the earlier tests missed.

### Problem

A run for `/home/mawa/projects/testing/minecraft-v9` stopped immediately with
`Choose the actual repository root: /home/mawa/projects/testing`. The selected
project had no local Git repository, and no setup engineer received the objective.

### What was wrong

The coding agent treated the result of `git rev-parse --show-toplevel` as a
requirement on the selected directory. Git discovers enclosing repositories, so
a legitimate new project inside an existing checkout was rejected. The same
discovery could also supply an unrelated parent branch or commit as its baseline.
This was coding-agent repository policy, not an OS execution failure.

### How it was fixed

[agent/repository.py](../src/polyinference/agent/repository.py) treats a different
enclosing root as context, initializes Git at the selected project path, and
records a startup note for the setup engineer. It does not inherit the enclosing
repository's HEAD or branch. The common Git-directory lease is acquired for the
selected project's actual repository rather than for its enclosing repository.
The existing root, branch, and index preservation checks still protect integration.

### Design principle enforced or reconstructed

The user's selected project directory defines the coding application's project
boundary. Ambient Git discovery must not replace that choice. The coding agent
owns initialization and baseline policy; the OS supplies generic execution,
directory authority, and resource coordination. A general agent must not need
Git or a coding workspace to run.

### Verification

`test_fresh_project_setup_writes_and_commits_at_requested_path` in
[test_in_place_repository.py](../tests/test_in_place_repository.py) covers new
projects both outside and inside another repository. It verifies setup reaches
the engineer, the requested `pi-dev` branch and project files exist locally,
parent files are absent from the new history, and the parent's HEAD and branch
are unchanged. See the shared verification record below. This reproduces the
directory trigger using disposable repositories; no live game-building run was
performed.

<a id="fix-0002"></a>
## FIX-0002 — 2026-10-19 — Let the coding agent correct recoverable Git setup errors

Status: implemented.
Related history: [FIX-0001](#FIX-0001%20%E2%80%94%202026-10-19%20%E2%80%94%20Start%20a%20selected%20project%20inside%20an%20enclosing%20repository) and
earlier agent/OS separation (`docs/temporary/incidents/2026-10-19-repository-and-os-boundary.md#coding-policy-separated-from-the-existing-os-functions--2026-10-19`).

### Problem

An existing branch name, a missing requested branch, or an invalid Git policy
could stop startup before development. A policy attention note could also reject
ordinary local development instead of reaching the setup engineer.

### What was wrong

The coding agent applied its initial policy once and treated validation or Git
command errors as terminal. The reasoning agent had no correction turn containing
the failed selection and the available local branches. The application also
raised immediately on the policy's `blocker` field.

### How it was fixed

[agent/repository.py](../src/polyinference/agent/repository.py) observes local
branches and sends recoverable policy/branch errors back to the senior process.
Correction requests include `setup_error` and, when available, the previous
policy. Startup permits up to three policy/setup attempts with distinct durable
request identities. The successful policy becomes the run's recorded policy.
Attention notes are retained under `coding/startup-notes` and supplied to setup
through [agent/services.py](../src/polyinference/agent/services.py).

### Design principle enforced or reconstructed

Recoverable application failures are inputs to the responsible agent's decision
loop. Retry policy and Git choices belong to the coding agent, using generic OS
capabilities and records. Recovery is bounded and preserves explicit user
constraints. It does not grant forbidden actions or weaken protection of existing
edits, an active Git operation, or uncertain execution.

### Verification

`test_repository_setup_sends_recoverable_errors_back_to_agent` covers branch
collisions, missing branches, and invalid policy. It verifies the agent receives
the failure and branch observations and selects a working policy.
`test_policy_attention_note_reaches_setup_instead_of_rejecting_start` verifies
an attention note does not reject startup. Both are in
[test_in_place_repository.py](../tests/test_in_place_repository.py). See the
shared verification record below. Exhausting correction attempts or encountering
a data-preservation/authority condition can still stop a run.

<a id="fix-0003"></a>
## FIX-0003 — 2026-10-19 — Let the coding agent repair failed dependency preparation

Status: implemented.
Related history: [FIX-0002](#FIX-0002%20%E2%80%94%202026-10-19%20%E2%80%94%20Let%20the%20coding%20agent%20correct%20recoverable%20Git%20setup%20errors) and
dependency preparation ownership (`design-docs/simplified-os/boundary/repository.md#in-place-coding-repositories`).

### Problem

A failed prerequisite command could interrupt a worker before configured checks
and assessment, preventing the agent from diagnosing and repairing its setup.

### What was wrong

The coding agent raised a runtime exception when automatic dependency preparation
failed. This conflated a known unsuccessful prerequisite command with an inability
to continue execution. Its output did not reach the engineer as a repairable
observation.

### How it was fixed

[agent/repository.py](../src/polyinference/agent/repository.py) retains failed
preparation output in `coding/dependencies/<workspace>` and allows configured
checks to run. [agent/services.py](../src/polyinference/agent/services.py) supplies
each worker with preparation issues for its own workspace and supplies the senior
with the broader diagnostic view. [agent/prompts.py](../src/polyinference/agent/prompts.py)
directs engineers to repair prerequisites and request rechecks. Failed preparation
is retried on later check attempts; successful preparation clears the active
diagnostic. Unknown execution termination still stops further mutation.

### Design principle enforced or reconstructed

Keep execution facts separate from application judgments. The OS enforces grants,
executes commands, and retains outcomes; the coding agent chooses dependencies,
repair work, and acceptance policy. A failed setup command is evidence for repair,
not proof that useful work is impossible. Continuing must not manufacture passing
check evidence or allow one worker's environment error to redirect another worker.

### Verification

`test_failed_dependency_preparation_reaches_agent_and_can_be_retried` in
[test_in_place_repository.py](../tests/test_in_place_repository.py) exercises a
failed prerequisite and failed check, agent-directed shell repair, a repair/recheck
cycle, task completion, and cleared diagnostics. It also checks that unrelated
workspaces do not receive the issue. See the shared verification record below.
These are local scripted-agent tests; package-manager network installation was
not validated.

### Shared verification for FIX-0001 through FIX-0003

Performed during the implementation in this chat, before the documentation-only
FIX-0004 task:

- **79 passed:** `.venv-linux/bin/python -m pytest tests/test_in_place_repository.py tests/test_setup_tools.py tests/test_capability_boundary.py tests/test_ui.py tests/test_user_briefs.py -q`.
- **2 passed:** `.venv-linux/bin/python -m pytest tests/test_runtime_general.py -q`.
  These verify non-coding agents can finish without Git, coding tasks, or a file
  workspace.
- **1 focused check passed** after the final workspace-diagnostic scoping edit:
  `.venv-linux/bin/python -m pytest tests/test_in_place_repository.py::test_failed_dependency_preparation_reaches_agent_and_can_be_retried -q`.
- Ruff passed for the three changed agent modules and the repository regression
  file. `git diff --check` passed with the existing CRLF normalization notice for
  `tests/test_setup_tools.py`.

The fix added no OS runtime code, OS configuration field, wire contract, or
coding-specific runtime hook. Existing general capability and non-coding agent
tests were used to check that boundary. These results are targeted verification,
not a claim that the complete repository test suite or live providers were run.

<a id="fix-0004"></a>
## FIX-0004 — 2026-10-19 — Require agents to read and maintain a durable fix history

Status: implemented.
Related history: [FIX-0001](#FIX-0001%20%E2%80%94%202026-10-19%20%E2%80%94%20Start%20a%20selected%20project%20inside%20an%20enclosing%20repository), [FIX-0002](#FIX-0002%20%E2%80%94%202026-10-19%20%E2%80%94%20Let%20the%20coding%20agent%20correct%20recoverable%20Git%20setup%20errors), and
[FIX-0003](#FIX-0003%20%E2%80%94%202026-10-19%20%E2%80%94%20Let%20the%20coding%20agent%20repair%20failed%20dependency%20preparation).

### Problem

The user recalled requesting a similar fix previously and wanted subsequent
agents to retain both the implementation history and the design ideas behind it.

### What was wrong

Detailed investigations existed in development notes, but no root `AGENTS.md`
required agents to read them before starting or to record each fix consistently.
There was no required structure separating symptoms, causes, implementation, and
design principles, or requiring recurring problems to be linked to earlier fixes.
This gap made prior reasoning easier to miss; it does not prove the cause of a
particular earlier regression.

### How it was fixed

Added `AGENTS.md` requiring agents to read this history before work,
review the boundary guide for agent/OS changes, pass these requirements to any
delegated agents, and update the history before finishing. Established this file
with stable IDs, an entry template, recurrence and verification rules, and records
of the fixes from this chat. Linked it from `README.md` and
`development-docs/current-iter-issues.md` so the existing reading routes
lead here.

### Design principle enforced or reconstructed

Preserve why a fix exists alongside what changed. Repository maintenance needs a
shared, discoverable history and explicit ownership of keeping it current.
Recurring defects should refine the explanation and regression coverage instead
of accumulating disconnected patches or silently erasing prior decisions.

### Verification

Documentation-only change. Checked the required reading/update instructions,
entry structure, index anchors, relative links, and patch whitespace. No runtime
behavior changed and no implementation tests were rerun for this documentation
task. Earlier implementation results are recorded separately above.

<a id="fix-0005"></a>

## FIX-0005 — 2026-10-16 — Preserve the editable graph while clarifying views and labels

Status: Implemented in design artifacts; not runtime behavior.
Source: Refine polyinference agent graph (`development-docs/CHAT_HISTORY.md#chat-01`)

### Problem

The early agent diagram combined workflow states, crowded arrows with labels and group boxes, and left detailed views inconsistent with the user's edited full architecture.

### What was wrong

Presentation revisions mixed changes to the diagram's meaning with changes to the editor. Secondary views and movable labels did not consistently preserve the user's chosen layout.

### How it was fixed

Refined the existing `references/docs/polyinference-agent-v1.html` and `polyinference-agent-v1-1.html` in place. Updated cloud, local, and recovery views from the approved full architecture; added an independent edge-free memory view; made pipeline labels draggable with separate saved positions and undo/redo; removed the oversized banner.

### Design principle enforced or reconstructed

Keep the author's design authoritative and preserve editing controls while improving its representation. Derived views must reflect the same workflow without silently changing the source view.

### Verification

Historical chat reports offline graph checks passed and all five tabs remained usable. Some local-file browser previews were blocked; those turns did not establish full visual/download correctness.

<a id="fix-0006"></a>

## FIX-0006 — 2026-10-17 — Recover graph information lost across design versions

Status: Implemented in design artifacts.
Source: Merge agent graph designs (`development-docs/CHAT_HISTORY.md#chat-04`)

### Problem

The AI-generated execution graph had useful connections, while the user's version had the preferred node layout and memory model. Versioning had lost information between them.

### What was wrong

Neither revision alone preserved all required content. A wholesale replacement would have discarded approved layout or memory relationships.

### How it was fixed

Merged execution descriptions and connections while preserving the user's node names and positions and keeping the memory model byte-for-byte unchanged. Repository provenance is in `design-docs/polyinference-design/merged-agent-design-notes.md` and the adjacent merged HTML/JSON.

### Design principle enforced or reconstructed

Reconcile versions by explicit ownership of each part of the design. Preserve approved content and provenance rather than treating a generated revision as automatically authoritative.

### Verification

Historical record reports 23 nodes, 57 arrows, preserved memory bytes, and layout/routing checks. Browser interaction testing was blocked; no runtime implementation was verified.

<a id="fix-0007"></a>

## FIX-0007 — 2026-10-17 — Define portable contracts and close agent/OS handoff gaps

Status: Implemented in design documents and validators; runtime followed later.
Source: Design OS-independent LangGraph (`development-docs/CHAT_HISTORY.md#chat-03`); Audit OS and agent designs (`development-docs/CHAT_HISTORY.md#chat-05`)

### Problem

The approved graph, merged execution graph, agent proposal, and OS proposal disagreed about publication, review, restart, authority, and completion.

### What was wrong

Missing cross-layer invariants permitted stale-plan publication, incorrectly attributed resumed deltas, deadlocked capacity, fake worker reports for senior reverts, and inconsistent steering/evidence semantics.

### How it was fixed

Updated the LangGraph and simplified-OS designs, typed contracts, examples, and semantic validators. Adopted the merged graph's contract-2.0 baseline, then added review/acceptance barriers, attributable resume, explicit publication receipts, separate worker/control capacity, scoped delta rules, subordinate callbacks, and feasible static role maps. See `design-docs/INTEGRATION_AUDIT.md`.

### Design principle enforced or reconstructed

An agent owns workflow and success judgments; the OS owns execution guarantees and resource mechanisms. Encode the handoff invariants explicitly, using public LangGraph interfaces rather than a framework fork.

### Verification

Historical design validation progressed from 35 example records/29 rejected combinations to 76 invalid combinations rejected and 159 graph routes checked. These results validate design artifacts, not a running OS. Earlier proposal choices were superseded by the merged graph and later runtime decisions.

<a id="fix-0008"></a>

## FIX-0008 — 2026-10-17 — Make design review inspectable and keep translations as data

Status: Implemented in design-reader artifacts.
Source: Audit OS and agent designs (`development-docs/CHAT_HISTORY.md#chat-05`)

### Problem

Scattered designs were hard to review visually, and the English/Mandarin implementation initially duplicated content in language-specific Python modules.

### What was wrong

The review surface lacked an interactive reading route, and translation data was coupled to duplicated implementation files.

### How it was fixed

Added interactive `design-docs/visuals/agent-design.html` and `os-design.html`, diagrams, scenarios, review-note export, printing, and responsive styles. Added an English/Simplified-Chinese switch preserving selections/notes, then replaced `content_zh.py` and `ui_zh.py` with `zh-CN.json` and rebuilt both readers.

### Design principle enforced or reconstructed

Make architecture review accessible without altering its semantics. Localize content as data over shared behavior instead of maintaining parallel code implementations.

### Verification

Historical initial readers were browser-checked at desktop/phone widths. Later translation/build/JavaScript checks passed; the bilingual visual preview was blocked by local-file policy. Those are separate verification scopes.

<a id="fix-0009"></a>

## FIX-0009 — 2026-10-17 — Build the agent against replaceable runtime and provider interfaces

Status: Implemented; original placeholder runtime later expanded.
Source: Build LangGraph agent (`development-docs/CHAT_HISTORY.md#chat-06`); Connect LangGraph to ChatGPT (`development-docs/CHAT_HISTORY.md#chat-02`)

### Problem

The designs needed an executable agent without coupling its graph to a particular OS implementation or treating an agentic Codex job as a plain model call.

### What was wrong

There was no implemented portable process/query/effect boundary or complete provider path for testing the planned graphs.

### How it was fixed

Implemented deterministic controller, senior-query, and reusable worker graphs over runtime ports, with OpenAI/Gemini/local-model adapters and brokered Codex jobs. Added Anthropic support afterward and documented setup in `design-docs/implementation/PROVIDER_SETUP.md`. The earlier proxy brief was research/documentation, not proof that a third-party proxy was installed.

### Design principle enforced or reconstructed

Separate orchestration from execution and distinguish raw inference from an agent runtime with its own tools. Keep credentials external to source/configuration values.

### Verification

Historical initial implementation reported 47 tests plus design/source checks. Provider follow-up reported 64 tests and a real disposable Codex coding task. Live Anthropic access initially returned 401 for the supplied placeholder and was explicitly not claimed as working in that setup turn.

<a id="fix-0010"></a>

## FIX-0010 — 2026-10-17 — Expose run processes, project selection, exports, costs, and steering

Status: Implemented; monitor layout later superseded by FIX-0037.
Source: Build LangGraph agent (`development-docs/CHAT_HISTORY.md#chat-06`)

### Problem

Testing required inspecting internal state, and users lacked a simple way to choose a project, inspect node prompts/results, save diagnostics, or steer a running objective.

### What was wrong

The first backend implementation had no adequate user-facing run/inspection controls.

### How it was fixed

Added a loopback test UI with fresh-run selection, process/node detail inspection, repository input and folder picker, JSON process export, approximate provider costs, and atomic steering ingress. Expanded README setup/testing instructions.

### Design principle enforced or reconstructed

Expose durable execution evidence and effective run inputs through a small inspection interface. User steering must enter through the same recorded authority path as CLI updates.

### Verification

Historical UI foundation reported 68 passing tests and a live Codex UI run; project/export/cost/steering follow-up reported 77 tests and browser checks. These counts belong to those revisions, not today's code.

<a id="fix-0011"></a>

## FIX-0011 — 2026-10-17 — Correct worker bindings and short demonstration budgets

Status: Implemented as coding-application defaults.
Source: Build LangGraph agent (`development-docs/CHAT_HISTORY.md#chat-06`); Configure OS models (`development-docs/CHAT_HISTORY.md#chat-07`)

### Problem

The Haiku cost remained zero because both nominal local/cloud lanes actually used Codex, and the three-sprint greeting-demo allowance stopped larger tasks early.

### What was wrong

Lane names were mistaken for provider identities, and demonstration routing/limits were being used for general development.

### How it was fixed

Routed junior workers to Anthropic Haiku and seniors to Codex, increased the UI sprint limit from 3 to 9 and associated senior-query allowance from 9 to 27, and updated mixed-provider defaults. A later explicit user request changed Codex reasoning from medium to low.

### Design principle enforced or reconstructed

Treat provider bindings and budgets as explicit application configuration. Diagnose effective routing from recorded backend identity; do not change cost counters to conceal an unused provider.

### Verification

Historical routing/budget change reported 78 tests, including completion beyond the old cap. Subsequent model-default updates are configuration changes, not a guarantee of account model availability. No historical quota percentage is recorded here as current.

<a id="fix-0012"></a>

## FIX-0012 — 2026-10-17 — Give setup and senior coders the tools needed for prerequisite work

Status: Implemented; Git location policy later superseded by FIX-0040.
Source: Build LangGraph agent (`development-docs/CHAT_HISTORY.md#chat-06`)

### Problem

Runs needed Git initialization, user-requested branch/prerequisite handling, and some senior coding work before ordinary development could proceed.

### What was wrong

Cloud management queries did not provide the same bounded file/check/shell execution interface as junior coding workers, and setup/allocation were incomplete.

### How it was fixed

Added the first cloud setup pass using the ordinary worker protocol, branch selection and optional structured base branch, shared bounded tools for cloud coding, and a cumulative approximately 10% senior/90% junior development allocation excluding setup/management. Relevant coverage remains in `tests/test_setup_tools.py`.

### Design principle enforced or reconstructed

Separate management reasoning from executable coding assignments, but use the same granted tool boundary for every engineer. User Git instructions outrank application defaults.

### Verification

Historical record reports 86 tests and a live Codex branch-and-shell setup check. That revision used private Git; FIX-0040 changed the default repository layout. Do not copy the old private-repository behavior into a new OS requirement.

<a id="fix-0013"></a>

## FIX-0013 — 2026-10-17 — Load saved provider credentials without executing environment files

Status: Implemented.
Source: Configure OS models (`development-docs/CHAT_HISTORY.md#chat-07`)

### Problem

The user had saved an Anthropic key file, but new application launches checked only inherited shell variables and did not load it automatically.

### What was wrong

Credential setup instructions and application startup behavior were inconsistent.

### How it was fixed

Added startup loading of `~/.config/polyinference/anthropic.env` in `cli.py`, with existing environment values taking precedence, and updated README plus `tests/test_saved_credentials.py`. File parsing accepts assignments rather than executing shell code; repository `.env` files are not automatically loaded.

### Design principle enforced or reconstructed

Make credential sourcing explicit, predictable, and separate from project-controlled source. Never put credentials or their pasted values into a fix history.

### Verification

Historical follow-up reports six credential-loading checks passed. This documentation backfill did not read, copy, replace, or revalidate any credential.

<a id="fix-0014"></a>

## FIX-0014 — 2026-10-17 — Capture OS inspection evidence in live and saved views

Status: Implemented; visible layout later superseded by FIX-0037.
Source: Configure OS models (`development-docs/CHAT_HISTORY.md#chat-07`); Inspect frontend save data (`development-docs/CHAT_HISTORY.md#chat-09`)

### Problem

The viewer omitted scheduling, reservations, critical-section ownership, cancellation, and retained execution details; Save needed to preserve the same evidence.

### What was wrong

The original UI exposed process/node output without a complete OS-state projection or shared comprehensive snapshot.

### How it was fixed

Added OS inspection projections for kernel/process/admission/resource/workspace records, durable timing/history data, and comprehensive JSON export/reopen using retained records, events, effects, artifacts, and checkpoints. `ui_os.py` and `snapshots.py` retain these responsibilities.

### Design principle enforced or reconstructed

Inspection must report recorded OS facts and distinguish live, retained, missing, and pruned data. A diagnostic export is not automatically a restorable repository backup.

### Verification

Historical implementation reported 111 tests, lint/JavaScript checks, and browser save/reopen verification. The separate save-data inspection changed no code and explicitly noted capture-time consistency limits and that private Git objects were not embedded.

<a id="fix-0015"></a>

## FIX-0015 — 2026-10-18 — Keep generated projects and runtime history out of version control

Status: Implemented.
Source: Build LangGraph agent (`development-docs/CHAT_HISTORY.md#chat-06`); Add rolling runtime history (`development-docs/CHAT_HISTORY.md#chat-08`)

### Problem

Disposable agent-built projects and automatically generated runtime/history files could clutter staging or enter commits.

### What was wrong

Ignore coverage did not explicitly include the requested testing-project location and custom/nested history archives.

### How it was fixed

Updated `.gitignore` for `/testing/`, runtime state, and rolling-history paths, including custom archive directories. Kept the real `tests/` suite tracked and eligible for changes.

### Design principle enforced or reconstructed

Version source and intentional artifacts, not transient executions, credentials, or disposable generated projects. Ignore rules are version-control hygiene, not an authority boundary for source edits.

### Verification

Historical chats report ignore-rule checks, no history files tracked, and a staging dry run excluding disposable locations. They did not authorize staging or committing later work.

<a id="fix-0016"></a>

## FIX-0016 — 2026-10-18 — Use one serializer for manual save and rolling run archives

Status: Implemented.
Source: Add rolling runtime history (`development-docs/CHAT_HISTORY.md#chat-08`)

### Problem

Persistent runtime databases existed, but there was no automatic rolling diagnostic archive shared with the frontend's Save format.

### What was wrong

Manual export and runtime completion had no common archive lifecycle or 30-day retention cleanup.

### How it was fixed

Added `history.py` archives for UI/CLI completions, failures, and resumes using the same snapshot serializer as manual Save. Completion prunes archive snapshots older than 30 days; recovery databases and manual downloads have independent lifetimes.

### Design principle enforced or reconstructed

Share the serialization path to prevent export drift. Prune only the explicitly managed diagnostic archive, preserving operational recovery state.

### Verification

Historical record reports 118 passing tests plus lint and whitespace checks, with coverage in `tests/test_history.py`. The earlier interrupted request was not counted as a second completed implementation.

<a id="fix-0017"></a>

## FIX-0017 — 2026-10-18 — Relax the existing-directory prerequisite for starting a project

Status: Implemented historically; related startup regression addressed by FIX-0001.
Source: Add rolling runtime history (`development-docs/CHAT_HISTORY.md#chat-08`)

### Problem

Startup already handled Git setup, but required the input directory to exist before the agent could begin. The UI picker also rejected a new directory.

### What was wrong

Filesystem/UI preconditions ran before setup, preventing the setup stage from doing the work it was meant to handle.

### How it was fixed

Allowed nonexistent paths in UI/CLI, created missing directories/parents when setup is enabled, initialized private Git in that revision, and passed the full objective/path to the first setup engineer. Setup completion persists on resume; `prepare_repository: false` is an explicit opt-out.

### Design principle enforced or reconstructed

A setup stage must receive underspecified but recoverable project input instead of demanding all prerequisites first. The responsible agent owns setup policy.

### Verification

Historical record reports 122 regression tests plus four targeted startup/UI checks. This covered missing/plain directories in the legacy private-copy path. It did not cover a later in-place provider discovering an enclosing repository; FIX-0040 introduced that provider and FIX-0001 adds that missing nested-project regression.

<a id="fix-0018"></a>

## FIX-0018 — 2026-10-18 — Make successful and failed launches visible and exportable

Status: Implemented.
Source: Add rolling runtime history (`development-docs/CHAT_HISTORY.md#chat-08`)

### Problem

Clicking Start run appeared to do nothing. A blank check rejected launch, polling erased the error, and failed startup had no useful selected process/run to save.

### What was wrong

UI selection and error lifetime were not tied to launch identity, and diagnostics assumed an agent had initialized.

### How it was fixed

Select a newly started run immediately. Assign run/process IDs to rejected startups, retain submitted inputs and exact errors, keep the failed run selected, and include it in Save even when no agent nodes ran. Changes span `ui.py`, `ui.html`, `history.py`, and `snapshots.py`.

### Design principle enforced or reconstructed

Failure to launch is still an observable execution outcome. Preserve identity and diagnostics independently of how far the application got.

### Verification

Historical record reports 126 tests passed, one skipped, and four JavaScript checks run separately. The blocking check requirement itself was subsequently relaxed in FIX-0019; visibility remains useful for genuine launch failures.

<a id="fix-0019"></a>

## FIX-0019 — 2026-10-18 — Let the coding agent discover an omitted check command

Status: Implemented; policy ownership later clarified by FIX-0032.
Source: Improve testing context inference (`development-docs/CHAT_HISTORY.md#chat-11`)

### Problem

The UI demanded a check command that the AI agent could infer from the user's objective or project, including a new project.

### What was wrong

Launch/configuration treated missing check input as an unrecoverable validation error rather than a setup responsibility.

### How it was fixed

Made the check field optional when setup can discover checks. The setup engineer chooses a meaningful command from user requirements/manifests, registers it, and retains the selection for subsequent verification/resume. Missing checks still cannot establish success.

### Design principle enforced or reconstructed

Ask the agent to resolve recoverable missing information while retaining evidence requirements. Check selection and product acceptance are coding-application policy, not universal OS prerequisites.

### Verification

Historical source reports regression tests and lint passed without an exact count. Existing setup tests cover automatic check selection and refusal to publish success with missing checks. This does not resolve the separate prerequisite-versus-final-acceptance gap listed in the source audit.

<a id="fix-0020"></a>

## FIX-0020 — 2026-10-18 — Report core run and task events in the UI server terminal

Status: Implemented; reporting resilience later strengthened by FIX-0029.
Source: Show core UI task events (`development-docs/CHAT_HISTORY.md#chat-10`)

### Problem

Launching `polyinference ui` gave little terminal indication of task progress or issues.

### What was wrong

Durable lifecycle changes were displayed in the browser but not projected into concise terminal events.

### How it was fixed

Added timestamped run/task starts, completion, interruption, issue, and error messages in `ui.py`, driven by recorded changes rather than a separate task state machine.

### Design principle enforced or reconstructed

Project the same recorded execution facts into each viewing surface. Keep a small reporting feature separate from workflow control.

### Verification

Historical source reports all 16 UI tests and lint passed. The later null-result/reporting incident showed why telemetry must also tolerate partial failure; FIX-0029 records that correction.

<a id="fix-0021"></a>

## FIX-0021 — 2026-10-18 — Deliver accepted artifacts instead of leaving results only in private state

Status: Implemented; default coding delivery later superseded by FIX-0040.
Source: Diagnose 2D Minecraft run (`development-docs/CHAT_HISTORY.md#chat-12`)

### Problem

Users could not find output in the selected project even when accepted work existed in private run storage.

### What was wrong

Private workspace/commit publication did not itself copy an accepted result to a user-visible destination.

### How it was fixed

Added generic explicit artifact-file delivery with destination/baseline conflict checks, durable intent/receipt, and replay-safe recovery in `runtime/outputs.py`. The coding agent selected only finally accepted output: new projects used their selected folder; existing repositories defaulted to `STATE/result` in that revision.

### Design principle enforced or reconstructed

Execution artifacts and delivered results have separate lifecycles. The OS can deliver explicit files; the agent decides which result is acceptable. Delivery must preserve destination edits and never imply failed/private work was accepted.

### Verification

Historical implementation reported 157 tests passed/one skipped, with five frontend checks passing separately on Node 22. `test_outputs.py` and incident tests cover conflicts, binary/mode preservation, replay, interrupted delivery, and new steering. In-place coding now integrates directly; the delivery capability remains available for other workflows.

<a id="fix-0022"></a>

## FIX-0022 — 2026-10-18 — Allow processes to finish without code, Git, or coding reports

Status: Implemented in the runtime; further separation recorded in FIX-0032.
Source: Diagnose 2D Minecraft run (`development-docs/CHAT_HISTORY.md#chat-12`)

### Problem

The runtime was intended for future non-coding agents, but coding configuration, cancellation/drain rules, and output expectations were mixed into its normal lifecycle.

### What was wrong

The first bundled application and placeholder runtime evolved together, leaving application assumptions on generic process paths.

### How it was fixed

Separated `RuntimeConfig` from coding `AgentConfig`, supported generic process registration/termination and caller-selected native protocols, and moved coding cancellation-drain policy into the application. Added HTTP/native artifact-only fixtures in `tests/test_runtime_general.py`.

### Design principle enforced or reconstructed

Successful process execution does not require writing code, producing a commit, or satisfying a coding task protocol. An optional workspace must remain optional throughout the call chain.

### Verification

Covered by the historically reported 157-pass suite and non-coding fixtures. This was an initial separation, not a claim that every coupling was already removed; the later audit and FIX-0032 document remaining hard-coded tool/grammar/publication assumptions.

<a id="fix-0023"></a>

## FIX-0023 — 2026-10-18 — Represent phase transitions as current host requests

Status: Implemented.
Source: Diagnose 2D Minecraft run (`development-docs/CHAT_HISTORY.md#chat-12`); Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`)

### Problem

Workers could write a candidate but every first reconciliation request failed with Anthropic HTTP 400.

### What was wrong

Historical assistant `candidate` messages were appended after the pinned current instructions, leaving the request ending with an assistant turn. The provider fixture accepted this unsupported framing, concealing the defect. The incident discarded the original provider error body, so its exact complaint remained inferred.

### How it was fixed

Added an explicit current host request after history for reconciliation/assessment and repair transitions, preserved message roles/trust, and tightened the Anthropic transport/integration fixtures to reject unsupported request shapes.

### Design principle enforced or reconstructed

A workflow state transition must become an explicit current request, rather than relying on stale assistant history. Provider adapters and tests must enforce real wire constraints without reclassifying untrusted data as instructions.

### Verification

Historical implementation's 157-pass suite included strict Anthropic and HTTP integration coverage. The documented incident reconstruction supports the diagnosis; it was not a recovered verbatim provider explanation.

<a id="fix-0024"></a>

## FIX-0024 — 2026-10-18 — Retain structured provider failure facts

Status: Implemented; further fault-scope generalization remains an audit follow-up.
Source: Diagnose 2D Minecraft run (`development-docs/CHAT_HISTORY.md#chat-12`); Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`)

### Problem

The stack reduced distinct provider failures to `Endpoint HTTP 400`, losing the information needed to diagnose them or select a safe recovery.

### What was wrong

Transport exceptions discarded bounded response details/request IDs, and failure paths did not preserve attempted backend identity or useful retry classification.

### How it was fixed

Retained sanitized error messages/categories, HTTP status, request IDs, attempted model/backend, and recovery metadata through inference, kernel settlement, exports, and agent handling.

### Design principle enforced or reconstructed

Adapters report facts and execution certainty; applications interpret them. Do not erase evidence, expose credentials, or infer that a missing successful-backend field means no request was submitted.

### Verification

Historical provider/incident coverage was included in the 157-pass suite. Later generalization analysis warned that a circuit grouping different request errors can block a healthy endpoint; this history does not mark that broader fault-scope redesign complete.

<a id="fix-0025"></a>

## FIX-0025 — 2026-10-18 — Preserve effective authority and full requirements through task handoffs

Status: Implemented; setup authority was further clarified in FIX-0032/FIX-0033.
Source: Diagnose 2D Minecraft run (`development-docs/CHAT_HISTORY.md#chat-12`); Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`)

### Problem

A project-wide game request repeatedly became README-only tasks, and one roadmap drifted from requested 2D gameplay to first-person rendering.

### What was wrong

Planning context exposed an initial path seed without its project-scope meaning, while workers received bounded assignments without the full user objective and correctly ordered updates.

### How it was fixed

Added effective `write_scope`/authority descriptions to planning and setup inputs, the original objective and pinned user amendments to worker requests, and prompts preserving product constraints. Kept individual worker grants bounded.

### Design principle enforced or reconstructed

A narrow assignment must not replace user intent, and a path seed must not masquerade as the full grant. Convey actual authority without weakening the OS's enforcement of that authority.

### Verification

Historical 157-pass suite included application-file creation/delivery and requirement-watermark regressions. Later 317-character interruption analysis found another setup-context gap, addressed by the capability/authority wiring recorded below.

<a id="fix-0026"></a>

## FIX-0026 — 2026-10-18 — Stop non-actionable planning and repeated known failures

Status: Implemented within the recorded basic runtime and agent.
Source: Diagnose 2D Minecraft run (`development-docs/CHAT_HISTORY.md#chat-12`); Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`)

### Problem

Renamed replacement tasks and rewritten memory kept the run cycling after repeated infrastructure failures and empty senior plans.

### What was wrong

The no-progress fingerprint counted narrative memory as progress, and stopped drivers/permanent failures did not reliably close dispatch and terminate the control loop.

### How it was fixed

Excluded rewritten memory from meaningful progress comparison, stopped non-actionable plans, paused on known model failures, drained started workers, detected stopped drivers, and added bounded permanent-failure protection plus queued-cancellation/deadline coverage.

### Design principle enforced or reconstructed

Distinguish new evidence from rewritten narration. Let the application choose recovery work while the OS bounds effects and residency. Respect already started workers' finish paths instead of tearing down their runtime.

### Verification

Historical 157-pass suite covered empty plans despite memory changes, stopped drivers, known-failure drain, queued cancellation, and non-coding deadlines. The later fault-scope audit remains relevant: request-specific errors should not be mistaken for a globally broken endpoint.

<a id="fix-0027"></a>

## FIX-0027 — 2026-10-18 — Recover a known failed model operation with a new linked intent

Status: Implemented.
Source: Diagnose 2D Minecraft run (`development-docs/CHAT_HISTORY.md#chat-12`); Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`)

### Problem

Resuming a failed model step replayed its durable failure; replacement tasks often repeated work instead of continuing the retained private edits.

### What was wrong

Immutable replay correctly deduplicated the old intent, but the application lacked an explicit way to request a distinct corrected attempt with provenance.

### How it was fixed

Added explicit linked `retry-model` recovery after confirmed termination, preserving workspace/trajectory and rebuilding phase state. Kept original requests/results immutable, bounded allowances and program pins, and atomically updated process/task/attempt/run activation. Added output-delivery retry and receipt recovery on its own path.

### Design principle enforced or reconstructed

Retry is a new authorized intent, not alteration of history. Execution certainty gates safe recovery, and idempotent replay must not silently resubmit a remote operation.

### Verification

Historical 157-pass suite covered known versus uncertain failure, retained edits, interruption between checkpoint preparation and activation, receipt recovery, and steering during delivery. Historical runs were not silently migrated.

<a id="fix-0028"></a>

## FIX-0028 — 2026-10-19 — Bound retained native telemetry without aborting healthy generation

Status: Implemented; initial verification limit later superseded.
Source: Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`)

### Problem

A senior native job stopped after ordinary streaming traffic exceeded 2,000 events/4 MB before a terminal result.

### What was wrong

The adapter counted disposable text deltas against a fatal job limit alongside tool/lifecycle/terminal evidence and lost useful diagnostics on failure.

### How it was fixed

Bounded retained event data by discarding/coalescing expendable streaming deltas, while preserving final output, usage, callbacks, and terminal state. Added event-count/byte/recent-type diagnostics and transport cleanup coverage in `test_native_events.py` and endpoint tests.

### Design principle enforced or reconstructed

Lossy telemetry retention must not become loss of completion state or cause a healthy execution to fail. Preserve unknown-execution ownership until termination is established.

### Verification

Initial WSL tests were blocked by approval-service capacity; local/browser probes passed. Later output-limit work ran the Linux suite with 178 passed/one skipped, superseding that limitation. The older 'Linux unverified' reply describes the earlier point in time, not the final validation state.

<a id="fix-0029"></a>

## FIX-0029 — 2026-10-19 — Keep reporting failures from replacing execution outcomes

Status: Implemented.
Source: Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`)

### Problem

The UI displayed a `NoneType` error as failed even though the durable run was paused for a native execution issue.

### What was wrong

Terminal logging called `.get` on a legitimate null operation result, and reporting exceptions could override the original run outcome/blocker.

### How it was fixed

Made uncertain-result access null-safe, isolated reporting failures, retained reporting diagnostics separately, and preferred durable run status/original errors in UI and exports. Updated logger, snapshot, UI, and browser regressions.

### Design principle enforced or reconstructed

Telemetry observes execution; it must not become a new control-plane failure that rewrites the outcome. Preserve the original diagnostic even if a secondary viewing surface breaks.

### Verification

Historical local logger/adapter probes and six browser checks passed initially. The later 178-pass/one-skipped Linux suite covered these regressions; preserve both stages of evidence rather than rewriting the initial limitation.

<a id="fix-0030"></a>

## FIX-0030 — 2026-10-19 — Recover bounded incomplete model output without executing partial JSON

Status: Implemented for eligible raw model queries.
Source: Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`)

### Problem

An 8,000-token Haiku response cutoff paused the whole run and lost usage/stop details before a development write.

### What was wrong

Output exhaustion was treated as a generic terminal provider error rather than a classified, confirmed-stopped generation that the coding agent could adapt.

### How it was fixed

Normalized incomplete-generation facts across HTTP protocols, retained partial visible text/usage/limits without treating it as actionable output, and settled resource accounting. The coding agent creates bounded new linked requests with progressively smaller complete-response guidance, preserving budgets and final-phase reserve. Native jobs and uncertain execution do not inherit this automatic retry rule.

### Design principle enforced or reconstructed

The OS reports resource and completion facts; response decomposition belongs to the application. Valid-looking partial JSON is still incomplete and must never execute.

### Verification

Historical full suite: 178 passed, one skipped; all 11 output-limit cases rerun after the final guidance edit. Coverage includes thinking-only cutoffs, replay, exhaustion, accounting, and no partial tool execution. No live model cutoff was newly induced.

<a id="fix-0031"></a>

## FIX-0031 — 2026-10-19 — Keep tool home/cache housekeeping outside source authority

Status: Implemented; persistent process-owned tool state remains a separate follow-up.
Source: Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`)

### Problem

An unsuccessful `npm test` generated `.npm` log/notifier files inside the private source tree, causing a false scope violation and pause.

### What was wrong

The command runner set HOME to the source workspace, then interpreted tool housekeeping as user-source edits.

### How it was fixed

Added `runtime/tool_environment.py` and routed checks/shell commands through isolated temporary home/cache directories outside source. Cleanup covers success, failure, timeout, cancellation, and unavailable executables; source changes still face normal scope enforcement.

### Design principle enforced or reconstructed

Source, execution environment, and disposable scratch have different lifetimes and authority. Isolate runtime housekeeping rather than hiding arbitrary source paths from enforcement.

### Verification

Historical Linux suite: 188 passed, including a real npm-without-manifest regression. Sandbox mount construction was checked, not a live bubblewrap execution. Later audit noted fresh HOME per command loses cross-command config; that process-owned lifetime redesign was not established as implemented.

<a id="fix-0032"></a>

## FIX-0032 — 2026-10-19 — Move coding grammar and policy out of generic OS dispatch

Status: Implemented for the current basic function set.
Source: Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`)

### Problem

The earlier general-agent support still exposed fixed coding tools/reply grammar and read coding task/setup/publication records inside generic runtime decisions.

### What was wrong

Mechanisms and the bundled agent's application policy remained coupled at registration, grants, callback replay, publication, and lifecycle handoffs.

### How it was fixed

Added generic typed capability/protocol registration and explicit process/workspace grants. Moved check selection, reply grammar, verdict/publication rules, and management/cancellation policy into the calling agent. Persisted required publication-policy registration across restart, preserved non-workspace callback arguments, and enforced workspace preconditions before custom handlers. See `design-docs/simplified-os/RUNTIME_BOUNDARY.md`.

### Design principle enforced or reconstructed

Like an OS syscall boundary, the runtime authenticates and executes granted operations without understanding the calling program's workflow. Other agents must not impersonate coding workers to use tools or finish.

### Verification

Historical full suite: 201 passed; 14 focused boundary/transition/UI cases also passed. Non-coding HTTP/native/custom-tool and workspace-none fixtures were included. Live providers and live bubblewrap were not freshly exercised; new ABI state was required, not silently migrated.

<a id="fix-0033"></a>

## FIX-0033 — 2026-10-19 — Validate agent lifecycle updates and preserve long diagnostic notes

Status: Implemented.
Source: Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`)

### Problem

Setup stored a 317-character explanation in a 256-character `TaskAttempt.stop_reason`; retiring that task later crashed before a valid replacement plan activated.

### What was wrong

Application `model_copy` updates bypassed validation, and prose diagnostics were put into a bounded reason-code field. Generic storage correctly did not validate the coding application's schema.

### How it was fixed

Introduced agent-owned validated attempt transitions, bounded reason codes, and full diagnostic artifacts linked by `polyinference/stop-detail`. Applied the boundary across park, exception, cancellation, retirement, publication, setup, and recovery; normalized old invalid records during retirement. Also exposed effective setup authority.

### Design principle enforced or reconstructed

Validate application state transitions where their semantics are known. Keep generic storage responsible for versions/atomicity and separate machine reason codes from human explanations.

### Verification

Historical 201-pass suite and `tests/test_agent_transitions.py` cover long notes, injected legacy-invalid records, replacement activation, retained diagnostics, and replay without duplicate activation. This fixes a family of writes, not only the observed string.

<a id="fix-0034"></a>

## FIX-0034 — 2026-10-19 — Separate declared build outputs from protected source

Status: Implemented.
Source: Diagnose early agent pause (`development-docs/CHAT_HISTORY.md#chat-14`)

### Problem

A successful Vite build produced `dist/` files that invalidated check evidence and exceeded the setup worker's source grant.

### What was wrong

Scanning used fixed exclusions and treated generated build files as source; project-wide permission did not make every generated file an assigned source edit.

### How it was fixed

Added declared check `output_paths` applied consistently to fingerprints, deltas, scope checks, and commits. Tracked/granted source takes precedence, declarations cannot cover existing source, and genuine source-changing checks remain inconclusive. Scope errors report offending paths/grants and allow bounded application repair.

### Design principle enforced or reconstructed

Distinguish execution output from source authority explicitly. `.gitignore` is not a capability boundary, and granting build output must not hide protected source.

### Verification

Historical full suite: 210 passed, two skipped; final affected tests: 58 passed including previously skipped npm/frontend checks. `tests/test_workspace_outputs.py` covers output exclusion and source precedence. Original paused state was preserved.

<a id="fix-0035"></a>

## FIX-0035 — 2026-10-19 — Preserve dependencies across workspace generations

Status: Implemented.
Source: Diagnose early agent pause (`development-docs/CHAT_HISTORY.md#chat-14`)

### Problem

Adding an authorized file or expanding a workspace view lost `node_modules`, producing later missing-Vite/module errors.

### What was wrong

New generations copied only the source snapshot, although installed dependencies are execution state deliberately excluded from source.

### How it was fixed

Retained private dependency state across grant/closure/setup/integration/abort views only when dependency manifests and locks match. Preserve internal executable links without shared mutable files, account for storage, invalidate on input changes, and retain source/dependency identity across reopening.

### Design principle enforced or reconstructed

Workspace authority changes should not accidentally destroy a compatible execution environment. Source snapshots and dependency environments need distinct identities and lifecycles.

### Verification

Historical 210-pass/two-skipped suite and subsequent 58 affected tests cover environment preservation and invalidation. Later in-place dependency preparation (FIX-0040) addresses fresh worker/review roots; FIX-0003 handles preparation failures as agent observations.

<a id="fix-0036"></a>

## FIX-0036 — 2026-10-19 — Verify native harness permissions and detect unbrokered edits

Status: Implemented.
Source: Diagnose early agent pause (`development-docs/CHAT_HISTORY.md#chat-14`)

### Problem

A native Codex harness could potentially edit files outside the host's recorded tool calls, even though raw inference APIs do not have that executor.

### What was wrong

Read-only policy was requested but not independently confirmed, prompts did not fully explain competing native tools, and there was no complete native-view mutation comparison.

### How it was fixed

Required returned read-only/no-network/never-approval policy before a turn, supplied a separate immutable native input view, required brokered tools in prompts, and checked input and observed source views before callbacks and after completion, including retired generations. Never copy the native view back to source.

### Design principle enforced or reconstructed

Authority depends on effective execution and observed effects, not prompt promises or 'local/cloud' labels. A model's allowed source path does not authorize bypassing the broker.

### Verification

Historical local app-server permission handshake sent no inference turn and confirmed the expected policy. Regression counts were 210 passed/two skipped then 58 affected passes. The incident's 19 callbacks matched 19 child effects, but the notes correctly avoid treating telemetry alone as proof that no direct edits happened.

<a id="fix-0037"></a>

## FIX-0037 — 2026-10-19 — Separate OS monitoring from agent task and review history

Status: Implemented.
Source: Locate the UI task queue (`development-docs/CHAT_HISTORY.md#chat-15`)

### Problem

The UI repeated runtime facts across three panels while hiding the task lifecycle and retained completed/resolved task details.

### What was wrong

Process execution, task verdict, and senior resolution were not projected as distinct concepts; users had to join raw records manually.

### How it was fixed

Added OS and Agents tabs, a persistent task/history table with separate execution/verdict/review state and notes, project acceptance, shared record drawers, and snapshot-aware projections in `ui_agents.py`, `ui_os.py`, `ui-monitor.js`, and `snapshots.py`. Prompt/steering controls were preserved.

### Design principle enforced or reconstructed

Present each layer's actual concepts without conflating process completion, successful assessment, senior acceptance, and project completion. Retained results must remain inspectable.

### Verification

Historical source reports 35 backend tests and 13 frontend checks passed, one skipped, plus browser checks using recorded runs. This was a viewer change, not a change to execution or acceptance policy.

<a id="fix-0038"></a>

## FIX-0038 — 2026-10-19 — Provide generic durable agent-to-user messages

Status: Implemented as an OS capability.
Source: Add sprint updates and agent output (`development-docs/CHAT_HISTORY.md#chat-17`)

### Problem

Agents needed to communicate with the user through both UI and terminal, including future non-coding programs.

### What was wrong

UI task-event logging was not an explicitly granted general message capability with durable delivery/replay semantics.

### How it was fixed

Added generic `user.notify`, persisted plain-text messages, exposed them in UI/snapshots and terminal during UI or CLI runs, and kept delivery replay-safe with terminal-failure handling. Coding progress content remains supplied by the application.

### Design principle enforced or reconstructed

The OS transports granted messages; it must not invent sprint semantics, commit claims, or a coding-only output grammar. Preserve user-visible content and avoid duplicate delivery on replay.

### Verification

Historical focused capability/user-brief/frontend checks and last-failed rerun passed, with lint. The inspected chat also records an initial failed full-suite run; it does not establish a fresh all-green full suite at that point. Later suites provide broader verification.

<a id="fix-0039"></a>

## FIX-0039 — 2026-10-19 — Request evidence-based sprint briefs and working-commit claims

Status: Implemented in the coding agent only.
Source: Add sprint updates and agent output (`development-docs/CHAT_HISTORY.md#chat-17`)

### Problem

Sprint-manager invocations did not consistently give the user progress or identify the latest commit actually vetted as working.

### What was wrong

The senior prompt/proposal/controller path lacked a required brief and an explicit rule separating a provisional commit from a verified working result.

### How it was fixed

Added required senior `user_brief` content, prior-brief context, and delivery through generic `user.notify` on every invocation. Prompts require a vetted commit hash or an explicit statement that none is verified, whether the work came from a junior or senior coder.

### Design principle enforced or reconstructed

The application owns progress meaning and evidence-backed claims; the OS only delivers the supplied message. A recorded commit is not automatically a working product.

### Verification

Historical focused user-brief/capability/frontend tests passed for both launch modes and saved views. See FIX-0038 for the full-suite limitation in that source chat; do not infer a clean complete-suite result from its final prose.

<a id="fix-0040"></a>

## FIX-0040 — 2026-10-19 — Work and integrate in the user's actual repository by default

Status: Implemented; nested-project startup regression corrected by FIX-0001.
Source: Analyze latest run (`development-docs/CHAT_HISTORY.md#chat-16`)

### Problem

Actual writes and commits existed only inside run storage, so the user could not locate ongoing work in the selected project. Replacement workers also struggled to reuse failed private candidates.

### What was wrong

The private bare-repository/copy-back model delayed project-visible integration, and failed-candidate source was not an ordinary reusable task baseline. Fresh independent check environments also lacked reproducible dependency preparation.

### How it was fixed

Added the coding agent's `RepositoryWorkspaces` provider for real integration/task branches and linked worktrees, verified root fast-forward integration, explicit instruction precedence/serial no-branch mode, failed-candidate handoff, dependency preparation, and repository summaries. The OS added generic attached-directory authority/locks and non-destructive scope failure behavior. Legacy isolated mode remains explicit.

### Design principle enforced or reconstructed

Keep the chosen project authoritative while preserving user files and provenance. The agent owns Git workflow; the OS provides optional directory/effect mechanisms that do not require other agent types to use Git.

### Verification

Historical source reports 248 passing tests followed by 27 native/boundary tests after a final guard change, using local fixtures. No live provider/npm-network validation was claimed. New state was required. The original 'choose actual repository root' precondition missed the earlier lax-start invariant; FIX-0017 and FIX-0001 record that recurrence.

<a id="fix-0041"></a>

## FIX-0041 — 2026-10-19 — Record remaining run-quality and generalization findings without calling them fixed

Status: Investigated; several findings remain open or only partly addressed.
Source: Diagnose 2D Minecraft run (`development-docs/CHAT_HISTORY.md#chat-12`); Explain why the process failed (`development-docs/CHAT_HISTORY.md#chat-13`); Analyze latest run (`development-docs/CHAT_HISTORY.md#chat-16`); Expose Codex usage stats (`development-docs/CHAT_HISTORY.md#chat-18`)

### Problem

Past reports combined proposed repairs with completed work, making it easy to assume prerequisite checks proved product completion or every analysis item had been implemented.

### What was wrong

The Minecraft traces exposed multiple independent faults and design gaps. Some were explicitly deferred; similar symptoms later had different causes, and task-specific output could remain unverified.

### How it was fixed

Recorded investigation results and follow-up status in the chat source audit and linked existing issue/run-analysis documents. No implementation was changed by this backfill. In-place integration and dependency preparation address some later-run findings, but do not prove playable gameplay, comprehensive final acceptance, general protocol-output recovery, or correct historical-start accounting.

### Design principle enforced or reconstructed

Separate observation, inference, proposal, implementation, and verification. Preserve unresolved work and changing diagnoses rather than retroactively turning an investigation into a successful fix.

### Verification

Cross-read the source chats and existing investigation documents. No live providers, gameplay run, account-quota implementation, new MCP platform, or shutdown-recovery implementation was performed. The source audit below records the specific unresolved and research-only items.

<a id="fix-0042"></a>

## FIX-0042 — 2026-10-19 — Backfill the fix ledger from past repository chats

Status: Implemented as documentation only.
Source: This chat, documentation backfill requested by the user.

### Problem

The initial ledger covered only the current chat and did not capture earlier fixes, design decisions, or the antecedent of the repeated startup requirement.

### What was wrong

Earlier work was distributed across chat histories and development notes rather than the required maintenance ledger.

### How it was fixed

Reviewed 20 prior repository-path chats and exhausted the older-turn cursors for the two long chats. Added FIX-0005 through FIX-0041, source-chat IDs/titles/dates, historical verification and supersession notes, and a coverage/open-findings audit in `CHAT_HISTORY.md`. Linked the missing-directory startup fix, later in-place migration, and nested-project repair.

### Design principle enforced or reconstructed

Maintenance history must be traceable to evidence and explain recurrence. Backfilled historical work is not newly executed code or newly repeated testing; source limitations and unresolved findings remain visible.

### Verification

Checked entry/index consistency, required sections, relative links/anchors, source coverage, and whitespace. Only documentation changed in this task. The supported recent-thread listing and archive inventory define the reviewed scope; this is not a claim to have searched inaccessible/deleted chats or all account history.

<a id="fix-0043"></a>

## FIX-0043 — 2026-10-19 — Diagnose a completed model response with no visible text

Status: investigated; implementation remains unchanged.
Related history: [FIX-0024](#FIX-0024%20%E2%80%94%202026-10-18%20%E2%80%94%20Retain%20structured%20provider%20failure%20facts), [FIX-0026](#FIX-0026%20%E2%80%94%202026-10-18%20%E2%80%94%20Stop%20non-actionable%20planning%20and%20repeated%20known%20failures),
[FIX-0027](#FIX-0027%20%E2%80%94%202026-10-18%20%E2%80%94%20Recover%20a%20known%20failed%20model%20operation%20with%20a%20new%20linked%20intent), [FIX-0030](#FIX-0030%20%E2%80%94%202026-10-19%20%E2%80%94%20Recover%20bounded%20incomplete%20model%20output%20without%20executing%20partial%20JSON), [FIX-0041](#FIX-0041%20%E2%80%94%202026-10-19%20%E2%80%94%20Record%20remaining%20run-quality%20and%20generalization%20findings%20without%20calling%20them%20fixed).
Detailed evidence: run d434799ad8e4 analysis (`docs/temporary/investigations/2026-10-19-run-d434799ad8e4.md`).

### Problem

The Minecraft v10 run paused with `Endpoint returned no text` on its first world
worker's ninth raw model query, after three successful source writes. An earlier
malformed reply had already been repaired successfully through validation feedback.

### What was wrong

The Anthropic adapter's normal-completion path extracted no nonblank text and
raised a plain `EndpointError`, losing the response ID, stop reason, content
summary, and usage. Generic kernel settlement retained only an error and attempted
backend. The coding agent automatically recovers token-cutoff results only, so
this error bypassed its two-recovery allowance and reached run-level pause.
The lost upstream details prevent distinguishing empty content, thinking-only
content, and whitespace; none is established as the original provider response.

### How it was fixed

No implementation changed. Added the linked investigation with the timeline,
owning layers, preserved-work locations, diagnostic limits, and proposed repair.
The snapshot retains three uncommitted files in the worker checkout; only setup
had been committed and build-checked. No world-task or final acceptance was run.

### Design principle enforced or reconstructed

Normalize and retain provider completion/usage facts in the transport and OS;
let the calling agent choose bounded recovery with a new linked intent after
known termination. Reject unusable output without discarding its evidence or
silently replaying a submitted call. FIX-0030 covers explicit output-token stops;
its thinking-only cutoff coverage does not cover an accepted completion with no
visible text. Existing empty-response transport coverage requires rejection, not
diagnostic preservation or agent recovery. This uncovered scope remains open.

### Verification

Parsed the supplied snapshot (1,629 retained events, 58 effects, one failed
effect); inspected contexts, task/run/configuration/repository evidence; matched
the current agent-module hash to its recorded graph digest. Five offline adapter
probes reproduced normal text, empty, thinking-only, whitespace, and token-cutoff
behavior using actual source and an in-memory transport stub. A source-extracted
agent recovery probe confirmed one execution followed by `ModelOperationFailure`
despite two configured recoveries. No live provider, game verification, run resume,
full repository suite, or implementation repair was performed. Documentation
structure, links, and whitespace were checked for these two added records.

<a id="fix-0044"></a>

## FIX-0044 — 2026-10-20 — Retain facts for unusable completed model responses

Status: implemented; focused verification passed; final full-suite review pending.
Related history: [FIX-0024](#FIX-0024%20%E2%80%94%202026-10-18%20%E2%80%94%20Retain%20structured%20provider%20failure%20facts), [FIX-0030](#FIX-0030%20%E2%80%94%202026-10-19%20%E2%80%94%20Recover%20bounded%20incomplete%20model%20output%20without%20executing%20partial%20JSON),
[FIX-0043](#FIX-0043%20%E2%80%94%202026-10-19%20%E2%80%94%20Diagnose%20a%20completed%20model%20response%20with%20no%20visible%20text). See the pause audit (`docs/temporary/investigations/2026-10-20-pause-and-retry.md`)
and handoff (`docs/temporary/handoffs/2026-10-20-retry-and-pause-handoff.md`).

### Problem

An empty completed model response paused run d434799ad8e4 with no surviving
provider stop reason, response/request identity, content summary or usage.
Malformed JSON/shape and unexpected response content had similar evidence loss.

### What was wrong

The HTTP adapter raised a plain exception after receiving the response. Kernel
settlement retained rich output/usage only for token cutoffs and structured HTTP
rejections. FIX-0024/FIX-0030 therefore did not cover this completion trigger.

### How it was fixed

`runtime/inference.py` adds `ModelResponseError` with bounded normalized response
facts, IDs, stop/content types and usage, excluding hidden reasoning. It classifies
malformed/empty responses and unexpected content without executing it.
`runtime/kernel.py` retains the failed response, attempted/actual backend and
accounting facts. Unknown usage remains conservatively charged.

### Design principle enforced or reconstructed

The adapter/OS preserves execution facts and privacy independently of application
grammar. Rejecting unusable output must not erase the evidence needed to recover.
The coding agent still decides response decomposition and product acceptance.

### Verification

Included in the final **39-pass** focused run recorded below. New cases cover
four HTTP protocols on both bindings, thinking-only/blank and malformed replies,
unexpected tool content, retained accounting and absent hidden reasoning. No live
provider/original-run reproduction. Lint passed for changed code. Added-document
structure/links and effort-only patch whitespace were checked at handoff. See
FIX-0045 for the incomplete full-suite result.

<a id="fix-0045"></a>

## FIX-0045 — 2026-10-20 — Filter safe one-off model failures with durable OS retries

Status: implemented; focused verification passed; work stopped at user request
before final full-suite verification/review.
Related history: [FIX-0026](#FIX-0026%20%E2%80%94%202026-10-18%20%E2%80%94%20Stop%20non-actionable%20planning%20and%20repeated%20known%20failures), [FIX-0027](#FIX-0027%20%E2%80%94%202026-10-18%20%E2%80%94%20Recover%20a%20known%20failed%20model%20operation%20with%20a%20new%20linked%20intent),
[FIX-0028](#FIX-0028%20%E2%80%94%202026-10-19%20%E2%80%94%20Bound%20retained%20native%20telemetry%20without%20aborting%20healthy%20generation), [FIX-0030](#FIX-0030%20%E2%80%94%202026-10-19%20%E2%80%94%20Recover%20bounded%20incomplete%20model%20output%20without%20executing%20partial%20JSON), [FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch),
[FIX-0036](#FIX-0036%20%E2%80%94%202026-10-19%20%E2%80%94%20Verify%20native%20harness%20permissions%20and%20detect%20unbrokered%20edits), [FIX-0043](#FIX-0043%20%E2%80%94%202026-10-19%20%E2%80%94%20Diagnose%20a%20completed%20model%20response%20with%20no%20visible%20text), [FIX-0044](#FIX-0044%20%E2%80%94%202026-10-20%20%E2%80%94%20Retain%20facts%20for%20unusable%20completed%20model%20responses).
Detailed inventory: pause audit (`docs/temporary/investigations/2026-10-20-pause-and-retry.md`).
Remaining work: handoff (`docs/temporary/handoffs/2026-10-20-retry-and-pause-handoff.md`).

### Problem

One empty reply, temporary HTTP service/rate-limit failure, full inference queue,
or safe native terminal failure could reach the driver and pause the whole run.
Retryable flags did not provide OS backoff/retry behavior. All HTTP connection
errors also became uncertain, including known pre-submission failures.

### What was wrong

FIX-0026 correctly stopped endless replacement loops, and FIX-0027 added explicit
linked recovery after known termination. FIX-0030 added application adaptation for
token cutoffs. The intervening generic OS strategy for safely retryable one-off
failures was missing. Repeating a mutating/uncertain job would be a different bug.

### How it was fixed

New `runtime/model_retries.py` filters model results before escalation. Defaults
allow one extra safe attempt on either binding, with bounded exponential delay,
Retry-After, durable new identities, per-attempt charging/reservations and retained
outcomes. Concurrent/restarted/replayed calls follow the same recorded chain.
`config.py` exposes retry/wait bounds; `kernel.py` preserves normal authority,
cancellation, limits and finishing reserves and negotiates the retry feature.

`inference.py` distinguishes known-unsubmitted connect/pool/admission failures
from submitted disconnects, settling unsubmitted budget at zero. `codex.py` and
the kernel exclude permission/cancellation/mutation violations and native jobs
with any brokered effect from blind retries, checking native views on known
failure too. `agent/services.py` links an adaptive output retry to the actual
failed attempt after an OS retry. `tests/test_runtime.py` changes the known-stopped
native call-count expectation while preserving unknown-execution retention.
Current RUNTIME_BOUNDARY.md/RUNBOOK.md describe these explicitly requested rules;
core schemas and frozen proposals were not rewritten. New configuration needs
fresh state; no historical runs were migrated/resumed.

### Design principle enforced or reconstructed

The OS may filter transient inference faults using generic known-effect facts;
application grammar, coding work and output decomposition stay with the caller.
Each new submission is a distinct durable intent. Original per-attempt results
remain immutable; public model replay projects the retained effective attempt.
No retry can bypass grants, repeat uncertain/tool-bearing jobs, erase adverse
evidence, reset budgets or consume protected finishing reserves.

### Verification

Final focused run: **39 passed in 9.62 seconds**, covering 36 new retry cases,
the two native known/unknown cases and earlier explicit circuit recovery:
`.venv-linux/bin/python -m pytest tests/test_model_retries.py tests/test_runtime.py::test_native_terminal_failure_releases_resources_but_unknown_retains_them tests/test_incident_fixes.py::test_os_stops_repeated_permanent_failures_and_allows_explicit_recovery -q`.
Coverage includes both bindings/four HTTP protocols, restart during backoff,
exhaustion/replay/concurrency, Retry-After, cancellation/shutdown/deadlines,
token/spend/call/reserve bounds, native effects/policy/unbrokered mutation and
composition with FIX-0030. Lint passed for all changed code/test files.

The first full run reported **280 passed, two skipped, one failed**: the old
single-attempt assertion for a known-stopped native failure. Its corrected
expectation passes the final focused run. The second full run was deliberately
stopped at the user's request; no final full-suite success is claimed. Earlier
focused failures and their corrections are retained in the handoff/audit.
Documentation links/sections and effort-only patch whitespace were checked. No
live provider, game check, network installation, commit, push or run migration.

<a id="fix-0046"></a>

## FIX-0046 — 2026-10-20 — Scope permanent-failure containment to the request being repaired

Status: implemented; focused verification passed; final full-suite review pending.
Related history: [FIX-0024](#FIX-0024%20%E2%80%94%202026-10-18%20%E2%80%94%20Retain%20structured%20provider%20failure%20facts), [FIX-0026](#FIX-0026%20%E2%80%94%202026-10-18%20%E2%80%94%20Stop%20non-actionable%20planning%20and%20repeated%20known%20failures),
[FIX-0027](#FIX-0027%20%E2%80%94%202026-10-18%20%E2%80%94%20Recover%20a%20known%20failed%20model%20operation%20with%20a%20new%20linked%20intent), [FIX-0041](#FIX-0041%20%E2%80%94%202026-10-19%20%E2%80%94%20Record%20remaining%20run-quality%20and%20generalization%20findings%20without%20calling%20them%20fixed), [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries).

### Problem

Two different invalid inputs could accumulate in the same role/model/endpoint
bucket and prevent a later healthy request from being submitted.

### What was wrong

FIX-0026's permanent-failure protection scoped its counter to routing/phase/config
but omitted the request intent. The broader fault-scope issue was already noted
in FIX-0024/FIX-0041. Simply adding intent also initially left the old counter
blocked after explicit correction, which the existing regression caught.

### How it was fixed

`runtime/kernel.py` includes the pinned intent fingerprint in the circuit key;
successful explicit recovery clears the repaired original intent's counter.
`inference.py` reports fault scope. New and existing tests verify unrelated-input
independence, repeated-identical-input containment and explicit recovery/reset.

### Design principle enforced or reconstructed

An invalid caller input is not evidence that every operation at that endpoint is
broken. Contain equivalent failures without disabling healthy requests, and clear
only the failure evidence actually repaired. Preserve immutable original failures.

### Verification

The new input-isolation case and existing repeated-permanent-failure/explicit
recovery regression pass in FIX-0045's final 39-case run. Lint and added-record
documentation checks passed. Full-suite and live-provider limits are recorded
there and in the handoff; no global endpoint-health redesign is claimed.

<a id="fix-0047"></a>

## FIX-0047 — 2026-10-20 — Keep OS retries separate from application recovery allowances

Status: implemented and verified with the full local suite and focused regressions.
Related history: [FIX-0027](#FIX-0027%20%E2%80%94%202026-10-18%20%E2%80%94%20Recover%20a%20known%20failed%20model%20operation%20with%20a%20new%20linked%20intent), [FIX-0030](#FIX-0030%20%E2%80%94%202026-10-19%20%E2%80%94%20Recover%20bounded%20incomplete%20model%20output%20without%20executing%20partial%20JSON),
[FIX-0044](#FIX-0044%20%E2%80%94%202026-10-20%20%E2%80%94%20Retain%20facts%20for%20unusable%20completed%20model%20responses), [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries), [FIX-0046](#FIX-0046%20%E2%80%94%202026-10-20%20%E2%80%94%20Scope%20permanent-failure%20containment%20to%20the%20request%20being%20repaired).
Detailed inventory: pause audit (`docs/temporary/investigations/2026-10-20-pause-and-retry.md`).
Resumption record: handoff (`docs/temporary/handoffs/2026-10-20-retry-and-pause-handoff.md#resumed-work--2026-10-20`).

### Problem

After the agent adapted a token-cutoff response, a one-off service error on that
new request could exhaust recovery allowance before the OS submitted its retry.
With a larger allowance, the same sequence succeeded but incorrectly counted an
extra application recovery.

### What was wrong

The OS retry retained the originating request's `polyinference/recovery-of`
provenance. Kernel authorization treated that inherited provenance as a new
application recovery before validating the separately issued OS retry intent.
FIX-0045 tested transient retry followed by output adaptation; it did not test
the reverse order, adaptation followed by transient retry. This was an OS
authorization/accounting composition defect, not an agent response-strategy defect.

### How it was fixed

`runtime/kernel.py` validates a retained OS-issued retry through its OS retry
authorization path. A fresh application recovery still uses its existing separate
authorization/allowance path. Normal scope, process, grant, limits, deadline,
ownership and workspace guards remain in force for both.

`tests/test_model_retries.py` adds the reverse composition with one and two allowed
application recoveries, checking exactly one recovery record, three submissions,
unchanged adapted input on the OS retry, and replay without new submission. A
third test rejects an unissued OS retry carrying recovery provenance, including
when the caller's recovery allowance is zero.

### Design principle enforced or reconstructed

Recovery provenance and the authority to submit a specific new attempt are
distinct. OS transport retries must consume their own bounded retry allowance
and real resource budgets, without consuming or bypassing application recovery
authorization. Retain every attempt and validate its actual issued intent.
This restores the existing boundary guide's documented separation; no new design
rule, schema change or historical-run migration is needed.

### Verification

Reproduced both defects before the correction: the one-recovery case raised
`Model recovery allowance exhausted`; the two-recovery case stored two caller
recovery records instead of one. After correction, **50 focused cases passed**
across `test_model_retries.py`, `test_output_limits.py` and the earlier explicit
permanent-failure recovery regression. That run predates the third authorization
regression; final full-suite verification below includes it.

The resumed pre-correction full suite passed **289 tests, two skipped**, in
297.55 seconds. Windows Node separately passed all **14 frontend checks**; Linux
has Node v12.22.9, below the frontend test's Node 18 minimum. The other Linux skip
needs a supported native Linux Node/npm pair to reproduce npm housekeeping.
Lint passed for the complete changed implementation/test file set.

Final post-correction full suite: **292 passed, two skipped, in 292.39 seconds**
with `.venv-linux/bin/python -m pytest -q -rs`, including all three new regressions.
The two skips are the Linux environment cases described above; the frontend
checks were separately exercised by the 14-pass Windows Node run. Added-record
links, stable IDs, required sections and resumed-patch whitespace were checked.
This completion supersedes the pending verification statements in FIX-0044
through FIX-0046 and the original handoff; their earlier results remain historical
evidence. No live provider, original Minecraft run, native Linux npm reproduction,
network installation, commit or deployment was performed.

<a id="fix-0048"></a>
## FIX-0048 — 2026-10-20 — Document the Codex and serial Haiku tester setup

Status: implemented as documentation only.
Related history: [FIX-0009](#FIX-0009%20%E2%80%94%202026-10-17%20%E2%80%94%20Build%20the%20agent%20against%20replaceable%20runtime%20and%20provider%20interfaces), [FIX-0011](#FIX-0011%20%E2%80%94%202026-10-17%20%E2%80%94%20Correct%20worker%20bindings%20and%20short%20demonstration%20budgets),
[FIX-0013](#FIX-0013%20%E2%80%94%202026-10-17%20%E2%80%94%20Load%20saved%20provider%20credentials%20without%20executing%20environment%20files), [FIX-0036](#FIX-0036%20%E2%80%94%202026-10-19%20%E2%80%94%20Verify%20native%20harness%20permissions%20and%20detect%20unbrokered%20edits), [FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default).

### Problem

New testers who start at the README need one concrete setup route for Codex
senior work and Haiku acting as local inference with batch size 1, plus a clear
place to report findings.

### What was wrong

The README contains general setup and provider alternatives, but no dedicated
onboarding guide for this experiment. Calling the cloud path a reverse proxy
could also direct testers to the separate, query-only HTTP adapter. This is a
documentation/discoverability issue, not an established runtime defect.

### How it was fixed

Added root `codex-haiku-setup.md` with installation, same-host Codex login,
Anthropic credentials, an explicit `POLYINFERENCE_LOCAL_BATCH_SIZE=1` launch,
UI smoke testing, project testing, troubleshooting and reporting instructions.
Explained the checked-in `codex_app_server` integration and the separate
`codex_proxy` limitation, and distinguished the local lane from physical hosting
and request concurrency from worker count. Added a visible tester note at the
top of `README.md`. Linked all three existing finding destinations:
`current-iter-issues.md`, `next-iteration.md` and `general-issues.md`.
No implementation, configuration example or test code changed.

### Design principle enforced or reconstructed

Document the effective provider binding and execution path rather than inferring
behavior from lane names or historical proxy research. Keep credentials outside
source, preserve the brokered tool boundary, and make tester evidence discoverable
through the repository's existing issue triage workflow.

### Verification

Cross-read the guide against `ui.py` defaults, `config.py` capacity overrides and
role validation, `cli.py` credential/config loading, the mixed example and README.
Checked official Codex installation/authentication documentation. Checked local
Markdown link targets, required setup/reporting content and patch whitespace.
No live provider requests, package installation, smoke run or implementation test
suite were performed for this documentation-only task. The Git status command
against the WSL checkout was limited by host filesystem interoperability; no
unrelated working-tree changes are claimed.

<a id="fix-0049"></a>
## FIX-0049 — 2026-10-20 — Diagnose context-packing overflow after gameplay recovery

Status: investigated; no implementation changed.
Related history: [FIX-0030](#FIX-0030%20%E2%80%94%202026-10-19%20%E2%80%94%20Recover%20bounded%20incomplete%20model%20output%20without%20executing%20partial%20JSON), [FIX-0034](#FIX-0034%20%E2%80%94%202026-10-19%20%E2%80%94%20Separate%20declared%20build%20outputs%20from%20protected%20source),
[FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default), [FIX-0041](#FIX-0041%20%E2%80%94%202026-10-19%20%E2%80%94%20Record%20remaining%20run-quality%20and%20generalization%20findings%20without%20calling%20them%20fixed), [FIX-0044](#FIX-0044%20%E2%80%94%202026-10-20%20%E2%80%94%20Retain%20facts%20for%20unusable%20completed%20model%20responses),
[FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries), [FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances).
Detailed evidence: run 2de3d5c5ab9b analysis (`docs/temporary/investigations/2026-10-20-run-2de3d5c5ab9b.md`).

### Problem

Minecraft v11 paused at `worker-3-recover_playable_foundation/model-44` with
`Required context does not fit; no silent pin removal`, immediately after a
passing production build. The first gameplay worker had previously generated
an undeclared test bundle and needed replacement.

### What was wrong

The coding agent packs whole history entries using their canonical byte sizes
plus a fixed 2,000-byte margin. The OS checks the serialized message array, whose
outer escaping/framing is larger. The saved request estimates 93,391 bytes but
measures 96,529 against a 96,000 allowance. Required messages alone are 14,421;
all 44 history entries were included. Omitting the two oldest optional pairs
would reduce the serialized input to 95,719 without removing required pins.
The failed effect records `submitted=false`; this is a local accounting defect,
not an observed provider context-window rejection.

The earlier shell command created `.test-build/foundation.test.mjs` outside its
grant and declared outputs, correctly triggering the attached-workspace block.
The replacement had no candidate commit to resume and reconstructed the modules
from the scaffold. These are separate task-output planning and unfinished-work
handoff gaps, not evidence that the OS should ignore scope violations.

### How it was fixed

No implementation, configuration, tests or generated game files changed.
Added the linked investigation with exact measurements, timeline, owning layers,
preserved-work locations and proposed follow-ups. The replacement's historical
output reports 10 passing gameplay tests and its final explicit build check
passes, but no gameplay commit/publication or final acceptance completes.

### Design principle enforced or reconstructed

The calling agent must pack context against the same representation the OS
actually bounds, retaining mandatory instructions and complete tool pairs.
Known input-size mismatch needs a smaller authorized request, not an identical
transport retry. FIX-0030/FIX-0044 through FIX-0047 address output/transport
failures and did not cover this serialization mismatch. FIX-0034's declared
`dist` output does not cover an undeclared test bundle; FIX-0040's committed
candidate handoff does not cover pre-candidate uncommitted work.

### Verification

Parsed the supplied export (6,601 events, 235 effects, 631 artifacts, two reports),
read relevant source/regressions and matched the current agent-module hash to
the recorded graph digest. An offline Python probe executed the actual extracted
context-builder and canonical-serializer definitions with saved inputs and
in-memory stubs. It reproduced the exact saved messages, overflow and fitting
two-pair omission; assertions passed. Independent JavaScript sizing agreed.
Checked documentation links, stable ID/index/required sections and whitespace.
No live inference, run resume, game playtest, dependency installation or
implementation test suite was performed. Historical game checks are explicitly
separated from these new probes. No implementation fix or new regression coverage
is claimed; unrelated existing working-tree changes were left untouched.

<a id="fix-0050"></a>
## FIX-0050 — 2026-10-20 — Audit input and output cap safeguards across inference adapters

Status: investigated; no implementation changed.
Related history: [FIX-0028](#FIX-0028%20%E2%80%94%202026-10-19%20%E2%80%94%20Bound%20retained%20native%20telemetry%20without%20aborting%20healthy%20generation), [FIX-0030](#FIX-0030%20%E2%80%94%202026-10-19%20%E2%80%94%20Recover%20bounded%20incomplete%20model%20output%20without%20executing%20partial%20JSON),
[FIX-0044](#FIX-0044%20%E2%80%94%202026-10-20%20%E2%80%94%20Retain%20facts%20for%20unusable%20completed%20model%20responses), [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries), [FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances),
[FIX-0049](#FIX-0049%20%E2%80%94%202026-10-20%20%E2%80%94%20Diagnose%20context-packing%20overflow%20after%20gameplay%20recovery).
Detailed evidence: cap safeguards audit (`docs/temporary/investigations/2026-10-20-inference-cap-safeguards.md`).

### Problem

The user asked which issues the Minecraft v11 run exposed and whether input
overflow or truncated output receives proper fallback on both inference lanes.
The run showed a safe local rejection that still ended useful work prematurely.

### What was wrong

Shared input preflight checks configured bounds but does not rebuild oversized
contexts. Raw HTTP output-token stops have structured detection and bounded
application adaptation; native Codex does not receive the configured per-call
output-token limit or use that same cutoff recovery. Reported byte-limit failures
also follow different paths. Chat-compatible responses without a finish reason
are accepted, and endpoint-side silent input/output truncation cannot be reliably
established from the retained completion contract. Anthropic context-window
stops become generic retryable response errors instead of input adaptation.

The existing output adaptation appends feedback without repacking: a fitting
95,719-byte context derived from the saved run becomes 96,327 after feedback,
exceeding the 96,000 cap. This is an offline counterexample, not a claimed run
event. These gaps were outside FIX-0030's raw cutoff handling and FIX-0045's safe
transient retry coverage; binding symmetry does not imply adapter parity.

### How it was fixed

No implementation, configuration, tests or game files changed. Added the linked
audit with a failure-mode inventory, source ownership, observed-versus-probed
distinctions, existing safeguards and proposed repair direction. The original
run's context, output-declaration, unfinished-work handoff and evidence-quality
findings remain recorded in FIX-0049 and its detailed investigation.

### Design principle enforced or reconstructed

The OS owns accurate resource bounds, completion/termination facts and safe
effect handling across endpoints. Calling agents own authorized context reduction
and smaller-response/task strategies. Detection, safe stopping and automatic
recovery are distinct guarantees. Never execute explicitly incomplete output,
discard mandatory constraints, silently move data between inference locations,
or blindly repeat native jobs that may already have effects.

### Verification

Read relevant kernel/adapter/retry/application paths and existing tests. Offline
Python probes executed AST-extracted source to confirm four-protocol cutoff
rejection and the missing finish-reason, context-window classification, reported
output-token overage, native token-parameter and application byte-cap findings.
All six checks completed; the final coroutine harness avoids Windows event-loop
startup, which stalled the first attempts. JavaScript sizing confirmed feedback
can overflow a near-full request. Checked documentation links, stable IDs,
required sections and whitespace. No live inference, run resume, full test suite
or implementation repair was performed; no new regression coverage is claimed.

<a id="fix-0051"></a>
## FIX-0051 — 2026-10-20 — Propose bounded OS recovery for inference overflow

Status: investigated; design proposal only, no implementation changed.
Related history: [FIX-0030](#FIX-0030%20%E2%80%94%202026-10-19%20%E2%80%94%20Recover%20bounded%20incomplete%20model%20output%20without%20executing%20partial%20JSON), [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries),
[FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances), [FIX-0049](#FIX-0049%20%E2%80%94%202026-10-20%20%E2%80%94%20Diagnose%20context-packing%20overflow%20after%20gameplay%20recovery), [FIX-0050](#FIX-0050%20%E2%80%94%202026-10-20%20%E2%80%94%20Audit%20input%20and%20output%20cap%20safeguards%20across%20inference%20adapters).
Proposal: OS overflow safety (`docs/temporary/proposals/2026-10-20-os-overflow-proposal.md`).

### Problem

The user asked how input-too-long and truncated-output recovery should work in
the OS. Existing rejection and selected raw-output recovery do not provide a
uniform continuation path across adapters, particularly when the failing input
cannot itself fit another model invocation.

### What was wrong

FIX-0049/FIX-0050 establish mismatched sizing, missing input adaptation and
different raw/native cap guarantees. A design that sends the full oversized
prompt back for recovery would repeat the original problem; blindly restarting
native work can duplicate effects. These are requirements motivating a proposal,
not additional failures claimed to have occurred in the historical run.

### How it was fixed

No implementation, configuration, tests or game files changed. Recorded a
proposed generic contract for prepared-request measurement, caller-authorized
optional-group reduction, bounded host control events, structured overflow facts,
strict completion handling and linked smaller-output recovery. Required-only
overflow parks with preserved state; uncertain termination requires reconciliation.
The proposal includes a verification matrix but adds no executable regressions.

### Design principle enforced or reconstructed

The OS owns accurate resource/completion/effect guarantees and generic bounded
recovery orchestration. Applications declare what may be omitted and how work
is decomposed or continued. A recovery control event must remain deliverable
without the oversized model prompt. Preserve mandatory constraints, complete
tool pairs, settled effects, authority and real budgets across both bindings.

### Verification

Cross-read the proposal against the existing boundary guide and FIX-0050 audit.
Checked documentation links, stable ID/index, required sections and whitespace.
No implementation checks, live inference, game changes or run resume occurred.
The proposed safeguards and test matrix remain unimplemented and unverified as
runtime behavior; historical probe results are not claimed as new verification.

<a id="fix-0052"></a>
## FIX-0052 — 2026-10-20 — Separate OS overflow guarantees from reusable agent recovery policy

Status: investigated; design proposal only, no implementation changed.
Related history: [FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch), [FIX-0049](#FIX-0049%20%E2%80%94%202026-10-20%20%E2%80%94%20Diagnose%20context-packing%20overflow%20after%20gameplay%20recovery),
[FIX-0050](#FIX-0050%20%E2%80%94%202026-10-20%20%E2%80%94%20Audit%20input%20and%20output%20cap%20safeguards%20across%20inference%20adapters), [FIX-0051](#FIX-0051%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20bounded%20OS%20recovery%20for%20inference%20overflow).
Proposal: agent/OS responsibility split (`docs/temporary/proposals/2026-10-20-overflow-responsibility-proposal.md`).

### Problem

The user requested a responsibility split that keeps the OS general and simple
while making agents easy to design. The previous proposal allowed kernel-side
optional context selection and registration of response-recovery strategies,
which could grow the OS's application-policy surface unnecessarily.

### What was wrong

FIX-0051 established execution-safety requirements but left reusable caller policy
too close to the kernel. Duplicating packing/recovery in every agent is also
undesirable. This is a design placement refinement, not a new observed runtime
failure or an implemented correction.

### How it was fixed

No implementation, configuration or tests changed. Added a three-layer proposal:
the OS provides prepared-request measurement/enforcement and normalized durable
outcomes; an optional shared agent library supplies packing and bounded adaptation
defaults; applications supply required inputs, response protocols and semantic
decisions. Added an explicit refinement link to FIX-0051's proposal rather than
rewriting its original design silently. Normal operation results and existing
continuations can carry recovery without a new kernel policy registry.

### Design principle enforced or reconstructed

Keep resource, authority, effect-certainty and replay guarantees mandatory at
the OS boundary. Share useful agent policies in ordinary optional caller-side
code. Agent authors should declare inputs and protocols rather than reimplement
provider-specific recovery; direct and non-coding callers still receive the same
OS guarantees. Coding acceptance, Git handoff and task decomposition remain
application responsibilities.

### Verification

Cross-read the current runtime boundary, public ports and prior overflow analyses/
proposal. Checked stable ID/index, required sections, documentation links and
whitespace. No runtime or implementation tests, live provider requests, generated
game changes or run resume were performed. The proposed responsibility split and
its conformance matrix remain unimplemented and unverified as runtime behavior.

<a id="fix-0053"></a>
## FIX-0053 — 2026-10-20 — Propose agent-controlled OS context handling and optional compaction

Status: investigated; design proposal only, no implementation changed.
Related history: [FIX-0049](#FIX-0049%20%E2%80%94%202026-10-20%20%E2%80%94%20Diagnose%20context-packing%20overflow%20after%20gameplay%20recovery), [FIX-0050](#FIX-0050%20%E2%80%94%202026-10-20%20%E2%80%94%20Audit%20input%20and%20output%20cap%20safeguards%20across%20inference%20adapters),
[FIX-0051](#FIX-0051%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20bounded%20OS%20recovery%20for%20inference%20overflow), [FIX-0052](#FIX-0052%20%E2%80%94%202026-10-20%20%E2%80%94%20Separate%20OS%20overflow%20guarantees%20from%20reusable%20agent%20recovery%20policy).
Proposal: optional OS context service (`docs/temporary/proposals/2026-10-20-optional-os-context-proposal.md`).

### Problem

The user wanted agents to opt into OS handling of long contexts through a setting,
disable it to reveal native agent-design problems, and choose manual memory
management, OS automatic compaction or a mix. They also asked whether automatic
OS compaction already exists.

### What was wrong

The previous responsibility proposal placed common adaptation in a caller-side
library, which did not meet this requested direct OS-service interface. Current
code has coding-agent history selection and senior-written working summaries,
but no implemented general OS automatic compaction or context-policy switch.
Treating every memory/artifact block as implicitly safe to summarize would also
confuse caller-owned semantics with execution authority.

### How it was fixed

No implementation, configuration or tests changed. Recorded a revised proposal
for an optional generic OS context service, process defaults/request overrides,
separate automatic-context and automatic-compaction permissions, and manual,
automatic and hybrid use. Required before/after diagnostics expose successful
interventions; originals stay immutable and summaries are derived input views.
Added an explicit superseding-placement note to FIX-0052's proposal while
preserving that historical document.

### Design principle enforced or reconstructed

Agents own supplied memory, artifacts and semantic transformation permissions.
The OS owns accurate bounds and unconditional execution safety, and may offer
optional generic assistance without taking ownership of an agent's memory store.
Optional automation must be observable and disableable; it cannot weaken grants,
trust, protected inputs, budgets or termination/effect certainty. Compaction
services remain usable by non-coding agents and independent of a shared library.

### Verification

Inspected actual agent memory/context assembly, senior memory updates, context/
memory contracts and runtime/configuration/ports search results. Cross-read the
boundary guide and earlier proposals. Checked documentation links, ID/index,
required sections and whitespace. No implementation tests, inference, actual
compaction or run resume occurred. The settings, OS service, compaction receipts
and conformance matrix are proposed only and remain unimplemented.

<a id="fix-0054"></a>
## FIX-0054 — 2026-10-20 — Defer the shared library and assign current fixes to OS or agent

Status: implemented as planning documentation only; no runtime implementation changed.
Related history: [FIX-0049](#FIX-0049%20%E2%80%94%202026-10-20%20%E2%80%94%20Diagnose%20context-packing%20overflow%20after%20gameplay%20recovery), [FIX-0052](#FIX-0052%20%E2%80%94%202026-10-20%20%E2%80%94%20Separate%20OS%20overflow%20guarantees%20from%20reusable%20agent%20recovery%20policy),
[FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction).

### Problem

The user considered a third shared-agent-library layer premature and requested
that it be recorded for the next stage, with current fixes assigned to either
the OS or the agent.

### What was wrong

The earlier three-layer proposal remained visible and could be mistaken for a
current prerequisite. The revised optional-context proposal also needed one
explicit ownership table covering I/O, memory and the other run-exposed issues.
This was plan ambiguity, not an additional observed runtime failure.

### How it was fixed

Recorded the optional shared library in the existing
next iteration backlog (`development-docs/next-iteration.md#shared-agent-support-library`), which
was previously empty. Marked the earlier responsibility proposal historical and
deferred. Updated the current plan (`docs/temporary/proposals/2026-10-20-optional-os-context-proposal.md`)
with six OS and five agent items, preserving direct agent-facing automatic-context
and optional-compaction settings. No code, configuration or tests changed.

### Design principle enforced or reconstructed

Keep this stage to OS mechanisms/services and application policy. Optional OS
assistance is directly available to agents, while context semantics, coding
workflow and acceptance remain agent-owned. Defer reusable library extraction
until real reuse justifies the extra surface. Preserve earlier proposals with
explicit supersession rather than silently rewriting design history.

### Verification

Confirmed README identifies `development-docs/next-iteration.md` as the next-stage
backlog and checked the file was empty before adding the deferred idea. Checked
all added/updated plan links, explicit backlog anchor, ownership IDs, stable fix
ID/index, required sections and whitespace. No runtime tests, live inference,
implementation changes or run resume were performed.

<a id="fix-0055"></a>
## FIX-0055 — 2026-10-20 — Implement OS context and output recovery; final verification pending

Status: implemented in working tree; incomplete, stopped at the user's request.
Related history: [FIX-0030](#FIX-0030%20%E2%80%94%202026-10-19%20%E2%80%94%20Recover%20bounded%20incomplete%20model%20output%20without%20executing%20partial%20JSON), [FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances),
[FIX-0049](#FIX-0049%20%E2%80%94%202026-10-20%20%E2%80%94%20Diagnose%20context-packing%20overflow%20after%20gameplay%20recovery), [FIX-0050](#FIX-0050%20%E2%80%94%202026-10-20%20%E2%80%94%20Audit%20input%20and%20output%20cap%20safeguards%20across%20inference%20adapters), [FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction).
Handoff: I/O implementation stop point (`docs/temporary/handoffs/2026-10-20-io-safety-handoff.md`).

### Problem

Agent-side context estimates could produce an oversized OS request, and output
limits had inconsistent detection and recovery across HTTP/native adapters.
Optional OS context/compaction assistance was unavailable.

### What was wrong

The application and kernel measured different representations. Output recovery
was application-owned and appended unbudgeted feedback; native preparation,
missing completion metadata and complete-but-oversized output had different
handling. Repeated transport submission cannot repair these size mismatches.

### How it was fixed

Added `runtime/context.py`, prepared HTTP/native request construction, context
receipts, caller-selected optional packing/compaction and durable derived views.
Moved bounded smaller-output attempts into `runtime/model_retries.py` with separate
OS-issued identities; original outcomes and caller recovery remain distinct.
Kernel checks final prepared representations, records typed input failure and
rejects oversized complete replies. HTTP completion/context classification was
tightened. Removed conflicting agent history estimates/output adaptation and
exposed memory as a separately compactable block. See the handoff for exact
paths, implementation limits and unfinished coverage/documentation.

### Design principle enforced or reconstructed

OS mechanisms enforce resource/completion/effect guarantees; agents declare
context semantics and optional transformations. Preserve originals, trust,
complete tool groups, authority, real budgets and uncertainty across both lanes.
The optional service requires no shared agent library or coding semantics.

### Verification

The last affected run passed 103 tests in 108.87 seconds; final Ruff passed all
changed modules/tests. Early failures and corrections are recorded in the linked
handoff. The last small additions postdate that test run and have lint coverage
only. Full-suite, native edge cases, documentation consolidation and live-provider
verification remain pending. No original run was resumed and no completion of
the full fix is claimed.

<a id="fix-0056"></a>
## FIX-0056 — 2026-10-20 — Consolidate exported OS settings and coding configuration

Status: implemented in working tree; settings reference and final verification pending.
Related history: [FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch), [FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction),
[FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent), [FIX-0055](#FIX-0055%20%E2%80%94%202026-10-20%20%E2%80%94%20Implement%20OS%20context%20and%20output%20recovery%3B%20final%20verification%20pending).

### Problem

The user required exported OS settings, their documentation and coding-agent
configuration to be located together instead of scattered across layers/files.

### What was wrong

The generic settings class, coding defaults and UI endpoint/resource choices
were mixed across `config.py`, agent behavior and UI construction. New context
and I/O policy would otherwise add more scattered switches.

### How it was fixed

Added `system_settings.py` as the complete OS settings schema location and
`agent/system_settings.py` as the adjacent coding defaults/UI configuration
location. `config.py` retains application policy and compatibility exports.
All five agent example JSON files now use one `system` object; legacy flat input
is accepted and duplicate locations are rejected. UI uses the grouped block.
New context and inference safety fields live together. The final consolidated
reference was not completed before the user requested stopping; its full field
inventory and next steps are in the handoff (`docs/temporary/handoffs/2026-10-20-io-safety-handoff.md`).

### Design principle enforced or reconstructed

Keep the OS's developer-facing configuration discoverable and explicit, with
one schema and nearby application choices. Optional automation must be visible
and configurable without weakening mandatory safety or adding a third layer.

### Verification

Grouped input/default validation and affected UI checks are included in the
103-pass run in FIX-0055. Final Ruff passed. A full exported-settings inventory
was inspected to prepare the reference, but no documentation-completeness check
or final full-suite run is claimed. Stop-point limitations remain open.

<a id="fix-0057"></a>
## FIX-0057 — 2026-10-20 — Preserve interrupted coding edits and improve scope/evidence handling

Status: implemented in working tree; final added regressions not yet run.
Related history: [FIX-0033](#FIX-0033%20%E2%80%94%202026-10-19%20%E2%80%94%20Validate%20agent%20lifecycle%20updates%20and%20preserve%20long%20diagnostic%20notes), [FIX-0034](#FIX-0034%20%E2%80%94%202026-10-19%20%E2%80%94%20Separate%20declared%20build%20outputs%20from%20protected%20source),
[FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default), [FIX-0049](#FIX-0049%20%E2%80%94%202026-10-20%20%E2%80%94%20Diagnose%20context-packing%20overflow%20after%20gameplay%20recovery), [FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent).

### Problem

The run generated an undeclared test bundle, blocked a worker, then reconstructed
its uncommitted modules in a replacement. Malformed replies inflated history and
piped test commands could mask failing exit status.

### What was wrong

Committed-candidate reuse did not cover interruption before a candidate existed.
Task output planning and evidence interpretation needed stronger application
guidance; scope failure facts were not fully returned to the agent.

### How it was fixed

The coding repository provider now snapshots authorized interrupted source into
`coding/interrupted/` references and restores explicitly selected references
with scope/base conflict checks. Agent driver/park paths expose retained source.
OS shell scope outcomes include offending paths/grants; coding opts into a
generic shell fail-fast setting. Agent prompts require declared generated outputs,
full chunked inspection and truthful evidence; worker validation has a bounded
consecutive-correction allowance. No Git workflow was added to the OS.

### Design principle enforced or reconstructed

Preserving source is distinct from accepting or publishing it. Reuse only
authorized retained deltas without copying unexpected files, bypassing scope
guards or fabricating checks. Keep coding policy in the agent and generic
execution facts/settings in the OS.

### Verification

Existing affected repository/UI tests passed in the 103-case run. New explicit
uncommitted-handoff and pipeline regressions were added afterward and have final
lint verification only; they remain first checks for tomorrow. No live game,
original-run resume, full suite, commit or push occurred. See the
handoff (`docs/temporary/handoffs/2026-10-20-io-safety-handoff.md`) for the exact restart point and remaining risks.

<a id="fix-0058"></a>
## FIX-0058 — 2026-10-20 — Complete OS I/O safety and compaction verification

Status: implemented and verified in the working tree.
Related history: [FIX-0055](#FIX-0055%20%E2%80%94%202026-10-20%20%E2%80%94%20Implement%20OS%20context%20and%20output%20recovery%3B%20final%20verification%20pending), [FIX-0056](#FIX-0056%20%E2%80%94%202026-10-20%20%E2%80%94%20Consolidate%20exported%20OS%20settings%20and%20coding%20configuration),
[FIX-0057](#FIX-0057%20%E2%80%94%202026-10-20%20%E2%80%94%20Preserve%20interrupted%20coding%20edits%20and%20improve%20scope%2Fevidence%20handling); responsibility decisions [FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction),
[FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent).

### Problem

The run exposed serialized input overflow, repeated output cutoffs and missing
cross-adapter guarantees. FIX-0055 was deliberately left unfinished at the user's
stop request; its added edge cases and full-suite verification remained open.

### What was wrong

OS preparation, recovery and adapter capability handling needed one consistent
boundary. Resume review found proxy hard-coded limits, missing native terminal
byte-cutoff adaptation, incomplete generation-overage checks and a summary-child
retry path that could not satisfy its durable-child authorization.

### How it was fixed

Completed prepared-payload/limit forwarding for the proxy; native terminal
cutoffs and reported native/Gemini generation overages now enter classified OS
output handling. The native retry guard distinguishes summary children from
actual brokered capability effects. Summary children have no nested recovery tree, uncertain
preparation cannot submit the parent, and receipts link original/derived views
and child calls. Runtime/design ContextPart.compactable definitions and the
generated schema now agree. Main paths: runtime/context.py, runtime/kernel.py,
runtime/model_retries.py, runtime/inference.py, runtime/codex.py, contracts.py
and design-docs/langgraph-agent contracts/schema. See the
completion report (`development-docs/io-safety-verification-2026-10-20.md`).

### Design principle enforced or reconstructed

The OS measures and bounds its known wire input, withholds incomplete output,
owns generic bounded adaptation and preserves effect certainty. Optional context
assistance cannot change authority, routing, canonical memory or finishing
reserves. Native unsupported hard limits must be exposed or rejected, never
silently promised. Coding semantics remain agent-owned.

### Verification

Final full suite: **327 passed, 2 skipped**. The two last corrections were
verified afterward by **73 passing context/recovery cases**. Frontend: **14/14**
with Windows Node; final Ruff and whitespace checks passed. Canonical-LF design
validation passed 35 records/41 invalid combinations. The completion report (`development-docs/io-safety-verification-2026-10-20.md`) records exact final
suite, lint and frontend results, prior failed checks and material limits.
New coverage includes local/cloud manual/assisted input, whole groups, immutable
memory/trust, overrides, unissued child rejection, failed/cancelled/uncertain/
budget-limited compaction, restart without duplicate summaries, remeasured output
feedback, tool-free native compaction, native terminal cutoffs, proxy selected
limits and strict native rejection. This entry supersedes FIX-0055's pending
verification status; it does not claim live provider or original-run validation.

<a id="fix-0059"></a>
## FIX-0059 — 2026-10-20 — Finish the unified OS settings reference and grouped validation

Status: implemented and verified in the working tree.
Related history: [FIX-0055](#FIX-0055%20%E2%80%94%202026-10-20%20%E2%80%94%20Implement%20OS%20context%20and%20output%20recovery%3B%20final%20verification%20pending), [FIX-0056](#FIX-0056%20%E2%80%94%202026-10-20%20%E2%80%94%20Consolidate%20exported%20OS%20settings%20and%20coding%20configuration),
[FIX-0057](#FIX-0057%20%E2%80%94%202026-10-20%20%E2%80%94%20Preserve%20interrupted%20coding%20edits%20and%20improve%20scope%2Fevidence%20handling); responsibility decisions [FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction),
[FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent).

### Problem

Agent developers needed one place to find, document and configure every exported
OS preference. FIX-0056 centralized definitions/defaults but stopped before
finishing the reference. Grouped configuration also had two validation gaps.

### What was wrong

AgentConfig assumed system was a dictionary, and RuntimeConfig's environment
override could inject a duplicate flat local endpoint alongside grouped system
settings. The boundary guide still assigned output adaptation to the agent.

### How it was fixed

Validated non-object system input, applied the environment override within the
selected grouped settings without mutating caller data, and completed
design-docs/simplified-os/AGENT_SETTINGS.md. It inventories RuntimeConfig,
Endpoint, Limits/PhaseReserve, ContextPolicy, InferenceSafety and Check fields,
defaults/units, precedence, coding overrides, context modes, receipts and native
limitations. README, boundary, original proposal and historical handoff link the
current reference. Definitions remain in system_settings.py and coding defaults/
UI choices remain adjacent in agent/system_settings.py; config.py keeps workflow
policy/compatibility exports and examples use one system block.

### Design principle enforced or reconstructed

An OS interface should be discoverable and configured together. Optional
automation must be explicit and observable; disabling it reveals agent input
construction problems while mandatory safety remains active. Keep the current
architecture to OS and agent.

### Verification

Schema-to-reference field coverage and all five grouped examples pass.
Both RuntimeConfig and AgentConfig reject non-object system values and preserve
the local batch-size environment override. Duplicate placements remain rejected.
See the completion report (`development-docs/io-safety-verification-2026-10-20.md`) for exact checks.
This completes FIX-0056's unfinished reference and corrects the old boundary
statement rather than silently changing its historical fix entry.

<a id="fix-0060"></a>
## FIX-0060 — 2026-10-20 — Verify interrupted-source handoff and consecutive correction policy

Status: implemented and verified in the working tree.
Related history: [FIX-0055](#FIX-0055%20%E2%80%94%202026-10-20%20%E2%80%94%20Implement%20OS%20context%20and%20output%20recovery%3B%20final%20verification%20pending), [FIX-0056](#FIX-0056%20%E2%80%94%202026-10-20%20%E2%80%94%20Consolidate%20exported%20OS%20settings%20and%20coding%20configuration),
[FIX-0057](#FIX-0057%20%E2%80%94%202026-10-20%20%E2%80%94%20Preserve%20interrupted%20coding%20edits%20and%20improve%20scope%2Fevidence%20handling); responsibility decisions [FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction),
[FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent).

### Problem

FIX-0057's new source-handoff and fail-fast regressions had not run when the user
stopped. Resume review also found valid tool actions retained an old grammar-error
streak, and unrelated shell capture errors could receive a scope-violation label.

### What was wrong

The agent reset its protocol counter for final replies but returned early for
valid actions without resetting it. Shell scope details were attached by a broad
exception handler even when the failure was unrelated to unauthorized changes.

### How it was fixed

Valid Action replies now reset protocol_errors in agent/worker.py. Shell scope
facts are attached only when offending paths were observed. Verified the retained
authorized-source mechanism in agent/repository.py and driver/park integration:
replacement work uses explicit preserved_source_ref/resume_from, excludes
unauthorized files and rejects insufficient grants or a conflicting integrated
base before copying any retained delta. Prompts/evidence policy and canonical
memory remain in the coding agent.

### Design principle enforced or reconstructed

Consecutive correction limits count consecutive invalid replies. Preserving
unfinished authorized source is distinct from accepting/publishing it, and neither
a generated output nor a recovery attempt expands source authority. Return
truthful generic execution facts while repository workflow stays agent-owned.

### Verification

Pending source handoff, strict-cap and pipeline regressions passed in the resumed
106-test run. Both new grant/base-conflict refusal cases passed, and the
valid-action/error-reset regression passed. The
completion report (`development-docs/io-safety-verification-2026-10-20.md`) records final suite
coverage and limits. This completes FIX-0057's pending verification; no original
Minecraft run, live gameplay, commit or push is claimed.

<a id="fix-0061"></a>
## FIX-0061 — 2026-10-20 — Research concurrent Claude requests for local inference simulation

Status: investigated; no implementation or configuration changed.
Related history: [FIX-0009](#FIX-0009%20%E2%80%94%202026-10-17%20%E2%80%94%20Build%20the%20agent%20against%20replaceable%20runtime%20and%20provider%20interfaces), [FIX-0011](#FIX-0011%20%E2%80%94%202026-10-17%20%E2%80%94%20Correct%20worker%20bindings%20and%20short%20demonstration%20budgets),
[FIX-0048](#FIX-0048%20%E2%80%94%202026-10-20%20%E2%80%94%20Document%20the%20Codex%20and%20serial%20Haiku%20tester%20setup), [FIX-0059](#FIX-0059%20%E2%80%94%202026-10-20%20%E2%80%94%20Finish%20the%20unified%20OS%20settings%20reference%20and%20grouped%20validation).

### Problem

The user requested research into two Claude API conversations to emulate local
continuous batching, explicitly excluding implementation at this stage.

### What was wrong

No new runtime defect was established. The tester UI deliberately sets both
local.max_inflight and max_workers to 1. Raising only the environment-controlled
inference capacity cannot create a second worker. Message Batches is an offline
bulk API, which is a different mechanism from interactive continuous batching.

### How it was fixed

Research only. HTTPInference already uses httpx.AsyncClient and ordinary
POST /v1/messages with stream:false. Admission permits concurrent requests and
independently releases capacity after known completion. The proposed setup sets
system.max_workers:2 and system.local.max_inflight:2, preserves provider/model
routing and adequate reserved_context_tokens, and uses a fresh run via ui --config.
The mixed example already has two local slots and inherits max_workers:2; its
128000 per-context allowance and 256000 aggregate reservation support two such
allowances. POLYINFERENCE_LOCAL_BATCH_SIZE overrides local.max_inflight only;
remove a lingering value of 1 or set it to 2. Separate conversations keep separate
caller-owned histories. Actual overlap needs independent ready tasks and a Git
policy allowing task worktrees; disabling task branches limits editors to one.
A second key, OS threads and an SDK replacement are unnecessary for this setup.
Only this required history record changed; no implementation, example, test or
launch configuration was edited.

### Design principle enforced or reconstructed

Agents own task readiness and coding/Git policy. The OS owns generic admission
and execution facts. The inference server owns GPU scheduling. Concurrent Claude
calls approximate two active generations and independent slot refill; they do
not reproduce local token-step scheduling, KV memory, contention or throughput.
Streaming changes incremental delivery and is unnecessary for overlapping calls.

### Verification

Read current configuration/environment overrides, UI loading, HTTP adapter,
admission/kernel reservations, controller dispatch, repository worker caps and
mixed example. Inspected the existing two-request overlap regression in
[test_endpoints.py](../tests/test_endpoints.py); it was not rerun in this task.
Consulted official Anthropic documentation for
[stateless Messages](https://platform.claude.com/docs/en/build-with-claude/working-with-messages),
[batch processing](https://platform.claude.com/docs/en/build-with-claude/batch-processing),
[streaming](https://platform.claude.com/docs/en/build-with-claude/streaming) and
[rate limits](https://platform.claude.com/docs/en/api/rate-limits).
Requests/input/output token limits apply to aggregate organization usage; a second
API key does not provide a separate organization quota. Checked entry/index,
required sections and added-line whitespace. No live request, account-limit
lookup, concurrency benchmark, implementation tests or runtime change occurred.
Existing unrelated working-tree edits are not claimed.

<a id="fix-0062"></a>
## FIX-0062 — 2026-10-20 — Inspect UI memory visibility and propose an OS context drawer

Status: investigated; proposal only, no implementation changed.
Related history: [FIX-0014](#FIX-0014%20%E2%80%94%202026-10-17%20%E2%80%94%20Capture%20OS%20inspection%20evidence%20in%20live%20and%20saved%20views), [FIX-0037](#FIX-0037%20%E2%80%94%202026-10-19%20%E2%80%94%20Separate%20OS%20monitoring%20from%20agent%20task%20and%20review%20history),
[FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction), [FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0059](#FIX-0059%20%E2%80%94%202026-10-20%20%E2%80%94%20Finish%20the%20unified%20OS%20settings%20reference%20and%20grouped%20validation).

### Problem

The user asked whether the UI shows the current agent's memory on the OS side
and requested a simple OS edit if that visibility is missing.

### What was wrong

Visibility is partial. Agents > Shared notes & hazards shows memory/working and
uncovered memory-note/ handoffs. Process execution history exposes node state and
recorded prompts; Inspect records can open retained context and artifact records.
There is no dedicated OS process memory/context view. snapshots.detail normally
reconstructs Prompt from the original effect request's context.parts, rather
than context-prepared/<operation_id>.context. Native userMessage evidence may
override that prompt when retained, but this is not a uniform effective-context
projection. FIX-0037 predates the optional preparation added in FIX-0058; the
current context regressions verify runtime preservation, not this viewer join.
This is an OS inspection gap, not evidence of lost canonical agent memory.

### How it was fixed

No implementation changed. Proposed a read-only Memory / context action in the
OS process drawer in src/polyinference/ui-monitor.js. Reuse existing /api/record
and /api/artifact readers and the savedDocument records/artifacts equivalents;
no new runtime store, agent API, configuration or coding-memory convention is
needed. Let the user choose the process and model operation, defaulting to an
active caller invocation or its latest retained invocation, while identifying
retry attempts and compaction child calls separately.

Show the original ContextView from effect/<operation_id>, the effective prepared
ContextView from context-prepared/<operation_id>, and its context-receipt/ record.
List ordered part IDs, kinds, trust, source, required/compactable flags and
on-demand full artifact content. Display measured bytes/allowance, omitted parts,
summary source/derived links and capture/operation identity. Label preparation
and recorded submission evidence separately: a prepared context or the receipt's
submitted_bytes field alone does not establish provider submission. Missing or
legacy preparation must say unavailable and label original input as such.
For consistency, a follow-up viewer change in snapshots.py should make node
Prompt distinguish original input from effective prepared input as well.

### Design principle enforced or reconstructed

The OS exposes generic retained inputs, transformations and provenance. The
calling agent owns canonical memory and its semantics; an inspector must not
assume memory/working or agent-memory exists for other agents. An invocation's
context is a time-stamped input snapshot, not the provider's hidden reasoning,
native internal session state, or every record the agent might read next.

### Verification

Read fix history, runtime boundary guide, UI/backend/snapshot paths, agent memory
assembly and runtime preparation/submission paths. Ran existing focused checks:
`.venv-linux/bin/python -m pytest tests/test_ui_agents.py tests/test_ui_os.py tests/test_context_safety.py -q`
through WSL: **45 passed in 9.37 seconds**. These confirm existing behavior, not
the proposed drawer. Checked the added history index/ID, required sections, local
source references and whitespace. No live UI/provider inspection, implementation,
new regression tests or run resume occurred. Only this required history entry
and its index row were edited for this task.

<a id="fix-0063"></a>
## FIX-0063 — 2026-10-20 — Design a launch-scoped UI batch simulation flag

Status: investigated; design recorded, implementation deferred by user request.
Related history: [FIX-0061](#FIX-0061%20%E2%80%94%202026-10-20%20%E2%80%94%20Research%20concurrent%20Claude%20requests%20for%20local%20inference%20simulation), [FIX-0048](#FIX-0048%20%E2%80%94%202026-10-20%20%E2%80%94%20Document%20the%20Codex%20and%20serial%20Haiku%20tester%20setup),
[FIX-0059](#FIX-0059%20%E2%80%94%202026-10-20%20%E2%80%94%20Finish%20the%20unified%20OS%20settings%20reference%20and%20grouped%20validation).
Design: SIM-01 in current iteration issues (`docs/temporary/incidents/2026-10-21-inference-simulation.md#sim-batch-ui`).

### Problem

The user wants polyinference ui --sim-batch 2 to configure Claude-backed local
inference and worker capacity for that invocation without affecting the next
normal launch, and requested research/design stored for this version only.

### What was wrong

There is no CLI flag/plumbing. Default UI settings cap both workers and local
requests at one. Repeated configuration validation can reapply the legacy
capacity environment override; partial endpoint replacement can lose the model,
URL and credential reference. These are design hazards, not newly reproduced
live startup failures. Existing concurrency support does not supply launch scope.

### How it was fixed

No implementation or configuration changed. Followed README's current-version
tracker link and added SIM-01, covering flag lifetime/range, complete Haiku
endpoint construction, per-instance settings, explicit CLI precedence across
validation, worker/slot/reservation sizing, custom config behavior, credential
and provider startup handling, saved-run evidence and concrete acceptance checks.
The earlier research remains preserved and linked; implementation is deferred.

### Design principle enforced or reconstructed

CLI/UI and the coding agent own this simulation preset. The OS receives ordinary
validated limits and preserves admission, budgets and uncertainty. Provider GPU
scheduling remains remote. Invocation preferences cannot become persistent
settings; saved effective run config is evidence, not a default for new launches.
Preserve complete provider identity and secrets handling across every rebuild.

### Verification

Read the history additions since the earlier research, README tracker mapping,
runtime boundary, CLI/UI/settings/admission/kernel paths and relevant existing
UI, grouped-settings and Anthropic regression sources. Consulted official
Anthropic Messages/authentication/model/rate-limit documentation linked in SIM-01.
Checked new anchors, history ID/index, required sections, local document links,
added-line whitespace and preservation of existing issue/history text. No runtime
tests, live API/model-access checks, implementation, default/config edits or run
resume occurred. Planned test requirements are not claimed as completed checks.

<a id="fix-0064"></a>
## FIX-0064 — 2026-10-20 — Design OS memory and effective-context inspection for this version

Status: investigated; design recorded for this version, implementation remains open.
Related history: [FIX-0062](#FIX-0062%20%E2%80%94%202026-10-20%20%E2%80%94%20Inspect%20UI%20memory%20visibility%20and%20propose%20an%20OS%20context%20drawer), [FIX-0037](#FIX-0037%20%E2%80%94%202026-10-19%20%E2%80%94%20Separate%20OS%20monitoring%20from%20agent%20task%20and%20review%20history),
[FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0059](#FIX-0059%20%E2%80%94%202026-10-20%20%E2%80%94%20Finish%20the%20unified%20OS%20settings%20reference%20and%20grouped%20validation).
Design: MEM-01 in current iteration issues (`docs/temporary/incidents/2026-10-20-context-inspector-design.md#os-memory-context-inspector`).

### Problem

The user requested implementation research and a concrete design for OS-side
agent-memory visibility, stored in the README-designated current-version tracker.

### What was wrong

FIX-0062 identified partial visibility and original-versus-prepared prompt drift
but left only a short sketch in the history. Research also found that the
operation projection omits retry/compaction relationships, model-node matching
misses retries with changed logical steps, and separate live record reads cannot
claim transaction-wide consistency. Submission and preparation need independent
labels. These are source-established design gaps, not newly reproduced live
provider failures or lost agent memory.

### How it was fixed

No implementation changed. Followed README to current-iter-issues.md and added
MEM-01 with source findings, ownership, exact data mapping, default invocation/
attempt selection, nested retry and compaction handling, original/effective
views, lazy live/saved readers, stale-response invalidation, missing-data states,
unit/submission semantics, snapshot compatibility, node Prompt correction,
affected files, implementation order and an explicit acceptance matrix.
The refined design keeps existing endpoints/storage and uses a small OS
operation-metadata projection; no agent API or memory-store change is needed.

### Design principle enforced or reconstructed

The OS exposes retained input, provenance and preparation facts; agents own
canonical memory and its semantics. An invocation snapshot is not the provider's
hidden state or all future-readable application records. Observers must preserve
operation identity, uncertainty, original evidence and missing-data distinctions
without triggering execution, rewriting history or imposing coding conventions.

### Verification

Reviewed README routing, new history additions, runtime boundary, context
contracts, agent memory assembly, OS preparation/submission and retry code,
UI/cache/readers, shared snapshots and existing regression sources. Consulted
the browser API references linked in MEM-01. Checked new anchors, stable
history/index/sections, relative links, added whitespace and preservation of
prior issue/history text. FIX-0062's earlier 45-test result is identified as
historical; no tests were rerun for this documentation-only follow-up.
No implementation, settings, new regression tests, provider/UI execution or
run resume occurred. Only MEM-01 and this required history/index update changed.

<a id="fix-0065"></a>
## FIX-0065 — 2026-10-20 — Clarify Codex proxy authentication and plan usage

Status: investigated; no implementation changed.
Related history: [FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification) (proxy prepared payload and output limits).

### Problem

The user asked whether the current PolyInference Codex proxy method uses their
ChatGPT Codex plan and whether its consumption rate matches the 5-hour/weekly
allowances.

### What was wrong

The phrase “Codex proxy” can mean either the repository's optional HTTP adapter
or the native `codex app-server` subscription path. They have different
authentication owners and cannot be treated as interchangeable. The adapter
code does not determine what a separately installed HTTP proxy does with its
upstream credentials.

### How it was fixed

No implementation changed. Established that `codex_proxy` sends a prepared
request through `HTTPInference` to a configured HTTP endpoint, optionally using
the endpoint's `api_key_env` bearer credential. It does not start Codex CLI or
use its ChatGPT login itself. A separate proxy could forward to some Codex
subscription-backed service, but that behavior is outside this repository.
The normal `codex_app_server` integration launches the signed-in Codex CLI.
Recorded the account-usage distinction in this history entry.

### Design principle enforced or reconstructed

Keep transport and authentication claims tied to the code path that owns them.
An HTTP adapter cannot promise subscription-metering behavior from a compatible
third-party service whose implementation and account identity it does not
control.

### Verification

Read the required fix history, `CodexProxy` and `HTTPInference`, the proxy test,
README provider notes, and the Codex/Haiku setup guide. Consulted current
[OpenAI Codex plan usage guidance](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)
and [usage credits guidance](https://help.openai.com/en/articles/12642688-using-credits-for-flexible-usage-in-chatgpt-personal-plans).
No tests were run because no implementation changed. No local proxy endpoint,
credentials, account usage meter, or live request was inspected; actual upstream
metering for a separately installed proxy remains unverified.

<a id="fix-0066"></a>
## FIX-0066 — 2026-10-20 — Audit current memory implementation and management ownership

Status: investigated; no implementation changed.
Related history: [FIX-0026](#FIX-0026%20%E2%80%94%202026-10-18%20%E2%80%94%20Stop%20non-actionable%20planning%20and%20repeated%20known%20failures), [FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction),
[FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0059](#FIX-0059%20%E2%80%94%202026-10-20%20%E2%80%94%20Finish%20the%20unified%20OS%20settings%20reference%20and%20grouped%20validation), [FIX-0062](#FIX-0062%20%E2%80%94%202026-10-20%20%E2%80%94%20Inspect%20UI%20memory%20visibility%20and%20propose%20an%20OS%20context%20drawer),
[FIX-0064](#FIX-0064%20%E2%80%94%202026-10-20%20%E2%80%94%20Design%20OS%20memory%20and%20effective-context%20inspection%20for%20this%20version).
Report: current memory implementation (`docs/temporary/investigations/2026-10-20-memory-implementation.md`).

### Problem

The user requested a report on implemented memory and who manages it. Shared
agent memory, execution persistence, optional OS compaction and richer memory
contracts can otherwise be mistaken for a single implemented memory subsystem.

### What was wrong

No new runtime defect was established. Current ownership and scope needed a
source-backed explanation: the senior chooses canonical summary text, workers
supply assessment notes, the coding controller/application persists and selects
them, and the OS provides storage and optional derived context preparation.
MemoryQuery/tier/snapshot contracts do not establish an active retrieval service.
The earlier viewer investigations cover visibility rather than this full lifecycle.

### How it was fixed

No implementation or configuration changed. Added the linked report covering
note publication, optional summary replacement and coverage, per-process history,
required/compactable prompt memory, current defaults, compaction role routing,
state-directory storage, absent cross-run/semantic retrieval and viewer limits.
Distinguished canonical senior consolidation from optional OS summary calls and
identified accumulation/required-input limits without claiming a new reproduced
live incident. Only the report and this required history/index update changed.

### Design principle enforced or reconstructed

Agents own canonical memory, relevance and semantic consolidation. The OS owns
durability, immutable evidence, execution bounds and explicitly permitted derived
context transformations. Contracts, proposals and inspection surfaces must not
be represented as implemented memory-management behavior.

### Verification

Read the fix history and runtime boundary, traced current application/runtime/
storage/contracts/settings/viewer paths and inspected existing memory/context
regressions. Offline probes executed actual AST-extracted memory_view, history
and append_history methods with in-memory stubs; empty/populated views, covered
note exclusion with retained originals, paired history and stable-ID deduplication
passed. Source assertions confirmed generic defaults and coding memory flags.
Checked the added report's relative links, stable history/index/sections and
added-text whitespace with UTF-8 Python checks. Windows Git inspection did not
complete reliably against the WSL filesystem (`Function not implemented`); no
completed Git diff check or reliable whole-working-tree status is claimed.
Existing integration/context tests were not rerun; no live
provider, UI execution, run resume or full-suite validation occurred. No unrelated
working-tree changes or historical test outcomes are claimed as this task's work.

<a id="fix-0067"></a>
## FIX-0067 — 2026-10-20 — Trace coding-agent concurrency and OS admission ownership

Status: investigated; no implementation changed.
Related history: [FIX-0009](#FIX-0009%20%E2%80%94%202026-10-17%20%E2%80%94%20Build%20the%20agent%20against%20replaceable%20runtime%20and%20provider%20interfaces), [FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch),
[FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default), [FIX-0048](#FIX-0048%20%E2%80%94%202026-10-20%20%E2%80%94%20Document%20the%20Codex%20and%20serial%20Haiku%20tester%20setup), [FIX-0061](#FIX-0061%20%E2%80%94%202026-10-20%20%E2%80%94%20Research%20concurrent%20Claude%20requests%20for%20local%20inference%20simulation),
[FIX-0063](#FIX-0063%20%E2%80%94%202026-10-20%20%E2%80%94%20Design%20a%20launch-scoped%20UI%20batch%20simulation%20flag).

### Problem

The user asked whether the current coding agent explicitly programs concurrent
workers or whether the OS independently makes local workers concurrent, and
requested analysis without implementation.

### What was wrong

No new defect was established. Task dispatch, resident worker capacity, endpoint
admission and provider execution are distinct decisions. Treating the OS as an
automatic task parallelizer would conceal the agent's explicit dispatch loop;
treating concurrent workers as guaranteed simultaneous generations would conceal
endpoint limits and serialized application phases.

### How it was fixed

No implementation, configuration or tests changed. Traced agent/controller.py:
ready selects pending tasks whose dependencies have senior keep resolutions;
dispatch fills app.worker_limit while starts remain open; launch supplies a worker
graph continuation to processes.start without awaiting its completion. The controller
waits for FIRST_COMPLETED and can refill available slots. Each worker graph follows
sequential model/tool/phase transitions rather than parallel graph branches.

The OS's runtime/processes.py starts an asyncio driver only when explicitly asked
and enforces resident capacity. runtime/inference.py admits already-requested calls
under endpoint inflight and aggregate reservation limits; it does not interpret the
coding task dependency graph. The agent explicitly acquires verification/project
before integration/reconciliation/checks/assessment/publication and releases it at
the end. Review closes starts and drains active workers before senior review.

The standard UI preset sets max_workers and both endpoint max_inflight values to
one; generic settings default those counts to two. Git policy without task branches
further limits the coding application to one editor. Worker count covers coding
workers across bindings; ordinary juniors bind to local and specialists to cloud.
These are source findings, not measurements of an active run or GPU concurrency.
Only this required history entry and index row were added for this investigation.

### Design principle enforced or reconstructed

The agent owns decomposition, dependencies, start/stop policy and application
serialization. The OS owns explicit process execution, resource admission and
exclusive-resource guarantees. The inference provider owns token/GPU scheduling.
Concurrent execution requires both independently runnable agent continuations
and sufficient runtime/provider capacity; an available inference slot cannot
create a worker or override application dependencies and review barriers.

### Verification

Read the fix history and runtime boundary, traced current controller/worker,
repository policy, service role bindings, process drivers, admission/kernel and
settings paths. Inspected existing two-request admission overlap, four-worker
drain/replan and in-place concurrent/serial repository regression sources; none
were rerun and their historical results are not claimed as new verification.
Checked the new entry's ID/index, required sections, local references and added
whitespace. No live inference, concurrency benchmark, run/config change or
implementation test execution occurred. Existing unrelated working-tree changes
were left untouched.

<a id="fix-0068"></a>
## FIX-0068 — 2026-10-20 — Analyze an interrupted native inventory repair and retained progress

Status: investigated; no implementation changed.
Related history: [FIX-0028](#FIX-0028%20%E2%80%94%202026-10-19%20%E2%80%94%20Bound%20retained%20native%20telemetry%20without%20aborting%20healthy%20generation), [FIX-0037](#FIX-0037%20%E2%80%94%202026-10-19%20%E2%80%94%20Separate%20OS%20monitoring%20from%20agent%20task%20and%20review%20history),
[FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default), [FIX-0041](#FIX-0041%20%E2%80%94%202026-10-19%20%E2%80%94%20Record%20remaining%20run-quality%20and%20generalization%20findings%20without%20calling%20them%20fixed), [FIX-0049](#FIX-0049%20%E2%80%94%202026-10-20%20%E2%80%94%20Diagnose%20context-packing%20overflow%20after%20gameplay%20recovery),
[FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0060](#FIX-0060%20%E2%80%94%202026-10-20%20%E2%80%94%20Verify%20interrupted-source%20handoff%20and%20consecutive%20correction%20policy).
Detailed evidence: run eb66fc618354 analysis (`docs/temporary/investigations/2026-10-20-run-eb66fc618354.md`).

### Problem

The Minecraft v12 run paused during its fifth sprint's native inventory-transfer
job without a terminal Codex event. The user requested an export/codebase audit
to establish what completed and whether the run exposed bugs.

### What was wrong

The final native operation was active until shortly before its interruption and
retained 30 brokered effects. The runtime applies the endpoint's 180-second
allowance to the entire tool-using native job; its adapter sends an interrupt but
does not drain a terminal acknowledgement. The durable error conflates timeout
and task cancellation. The recorded wall interval is about 174 seconds, so the
whole-job timeout is the leading explanation, not conclusively established as
the original trigger. The safe uncertain pause itself is correct.

Separate findings: 31 malformed raw-worker replies consumed correction effort;
build-only configured checks left final regression execution ad hoc; a dirty
replacement worktree was labelled `merged: true` because its unchanged HEAD was
already an integration ancestor; and senior prompts contain conflicting legacy
and in-place descriptions of uncertain publication. Only the metadata/prompt
inconsistencies and the code/probe timeout behavior are established code findings;
no bad merge, complete-game acceptance, or newly reproduced gameplay defect is
claimed. FIX-0058's context/output safeguards worked in this run, so this is not
a recurrence of FIX-0049's unrecovered input overflow.

### How it was fixed

No implementation, configuration, game files, branches, or run state changed.
Added the linked investigation with task/commit locations, interruption facts,
owner-specific follow-ups and verification limits. Established that setup,
terrain and movement reached `pi-dev`, while inventory remained private and
save/load was pending. A new temporary-copy check passed the preserved final
inventory source's production build and four regression suites after its last
recorded test patch. This new evidence does not publish the uncertain operation.

### Design principle enforced or reconstructed

The OS owns timeout provenance, effect certainty, bounded termination handling,
and immutable execution evidence. Coding agents own reply grammar, task sizing,
Git publication projections, and meaningful product acceptance. Ongoing progress
does not authorize replaying a job with uncertain remote execution. Branch-tip
ancestry, dirty source, passing compilation, accepted increments, and objective
completion must remain distinct. Preserve the previous safeguards instead of
weakening them to avoid a pause.

### Verification

Parsed 395 effects, 1,025 artifacts, 545 checkpoints and 10,000 retained events;
matched the current agent source hash to the recorded graph digest; matched 13
preserved files to saved reads/writes/patches. An offline native stdio probe
reproduced interruption during continuous progress and the absent terminal-drain
path. Temporary-copy `tsc --noEmit`, Vite build and all four game suites passed
with Node v22.17.1. An initial copy-probe dependency lookup was corrected to use
the same ancestor dependencies resolved by the run; it was a harness error.

Focused repository checks: **83 passed in 19.64 seconds**, covering native events,
known/unknown native settlement, model retries, and context safety. Exact command
and probe results are in the investigation. Checked new documentation links,
stable ID/index, required sections, and whitespace. The temporary probe source
was removed. No live inference, run resume/reconciliation, browser playtest,
dependency installation, full suite, implementation fix, commit or push occurred.
Existing unrelated working-tree changes are unclaimed; no new regression coverage
is represented as an implemented repair.

<a id="fix-0069"></a>
## FIX-0069 — 2026-10-20 — Assess single-thread compatibility and find inconsistent worker-cap routing

Status: investigated; no implementation changed; worker-cap routing issue remains open.
Related history: [FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default), [FIX-0061](#FIX-0061%20%E2%80%94%202026-10-20%20%E2%80%94%20Research%20concurrent%20Claude%20requests%20for%20local%20inference%20simulation),
[FIX-0067](#FIX-0067%20%E2%80%94%202026-10-20%20%E2%80%94%20Trace%20coding-agent%20concurrency%20and%20OS%20admission%20ownership).

### Problem

The user asked whether concurrent coding workers conflict with an OS that has
one local thread. A single coordinator thread, one inference slot, one resident
worker and the single filesystem executor are different constraints.

### What was wrong

Async worker continuations do not inherently require multiple coordinator threads
or simultaneous inference. Process drivers, admission waits and exclusive-lock
waits yield asynchronously. One local inference slot queues requested calls;
the single BlockingIO executor serializes filesystem work off the event loop.
Long synchronous record/artifact operations can still delay that loop, and queued
work consumes wall-time allowance. Neither is a newly measured failure here.

A concrete coding-agent inconsistency was found: controller.tick compares active
workers with app.config.max_workers, but ProjectAgent.dispatch uses app.worker_limit.
Repository policy can reduce the latter to one when task branches are forbidden.
With configured capacity two, effective capacity one, one active worker and another
ready task, tick chooses dispatch even though dispatch immediately does nothing.
This permits repeated unnecessary controller transitions until worker/task state
changes. It is not proof of deadlock or of a failed real run. FIX-0067 traced
ownership and dispatch but did not compare these two capacity predicates. The
existing serial-repository regression checks completion, not absence of no-op
dispatch/checkpoint cycles.

### How it was fixed

No implementation, configuration or tests changed. Established the compatibility
distinctions from runtime/processes.py, inference.py, exclusive.py, blocking.py,
commands.py, shell.py and storage.py. Traced effective worker limits in the
coding services/repository and compared controller tick/dispatch decisions.
An offline probe of the actual AST-extracted tick and dispatch functions reproduced
three consecutive dispatch decisions with unchanged active workers under the
two-versus-one mismatch; setting both limits to one selected wait instead.
The owning layer for aligning those predicates is the coding agent. Only this
required investigation entry and index row were added; the issue remains unfixed.

### Design principle enforced or reconstructed

Agents supply independent continuations without assuming simultaneous execution.
The OS may interleave them on one event-loop thread and admit fewer inference
calls than there are resident workers. Scheduling decisions within an application
must use the same effective capacity as its actual dispatcher, so an intentional
serial policy leads to waiting rather than futile dispatch. Runtime thread/slot
limits do not justify changing coding dependencies, grants or review barriers.

### Verification

Read history additions since FIX-0067 and reused the previously read runtime
boundary. Inspected existing one-slot admission deadline/cancellation/fairness
and filesystem cancellation/nonblocking-loop regressions without rerunning them.
The source-extracted controller probe passed on Windows Python 3.13 and changed
no files or runtime state. It uses in-memory stubs and directly settles these
non-suspending coroutine paths; it does not measure LangGraph scheduling, extra
checkpoint cost, starvation or recursion-limit failure. An attempted separate
Windows asyncio admission/filesystem probe produced no output and was stopped;
no successful concurrency test is claimed from it. Checked the new ID/index,
required sections, referenced paths and added whitespace. No live inference,
full graph/repository tests, benchmark, run resume or implementation repair occurred.
Existing unrelated working-tree changes remain unclaimed.

<a id="fix-0071"></a>
## FIX-0071 — 2026-10-20 — Record a current-version OS concurrency and deadlock audit

Status: investigated; follow-up documented, no implementation changed.
Related history: [FIX-0067](#FIX-0067%20%E2%80%94%202026-10-20%20%E2%80%94%20Trace%20coding-agent%20concurrency%20and%20OS%20admission%20ownership), [FIX-0069](#FIX-0069%20%E2%80%94%202026-10-20%20%E2%80%94%20Assess%20single-thread%20compatibility%20and%20find%20inconsistent%20worker-cap%20routing).
Follow-up: CONC-01 (`docs/temporary/incidents/2026-10-20-concurrency-audit.md#os-concurrency-audit`).

### Problem

The user requested a note in the current-version issue document to double-check
OS deadlocks and related progress issues under multiple workers/thread settings.

### What was wrong

The prior concurrency investigation established asynchronous compatibility and a
coding-agent capacity mismatch, but the current-version tracker had no explicit
OS audit covering resource ordering, admission, starvation and lifecycle waits.
No OS deadlock was established by this documentation task.

### How it was fixed

Followed README's tracker mapping and added open CONC-01 to current-iter-issues.md.
It covers worker/inference capacity combinations, thread/executor distinctions,
lock ordering, native callbacks, compaction/retries, cancellation/deadlines,
drain/shutdown/restart, blocking storage and diagnostic evidence. It requests
bounded progress tests for generic and coding agents, links the existing agent
finding and explicitly leaves implementation and audit verification open.
Only that note and this required history/index update changed.

### Design principle enforced or reconstructed

Record current-version verification work without presenting hypotheses or earlier
test passes as proof. The OS owns resource/lifecycle guarantees; coding-specific
capacity and Git policy remain with the agent. Concurrency recovery must preserve
authority, budgets, durable outcomes and uncertain-effect ownership.

### Verification

Read README's current-version routing, relevant tracker sections and history
updates. Checked the new note/history anchors, IDs, required sections, local links
and added whitespace. Documentation only: no tests, runtime/provider execution,
configuration change or implementation repair occurred. The expanded audit and
the FIX-0069 agent correction remain open; unrelated changes are unclaimed.

<a id="fix-0070"></a>
## FIX-0070 — 2026-10-20 — Measure historical memory pressure and OS context interventions

Status: investigated; no product implementation changed.
Related history: [FIX-0049](#FIX-0049%20%E2%80%94%202026-10-20%20%E2%80%94%20Diagnose%20context-packing%20overflow%20after%20gameplay%20recovery), [FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction),
[FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0066](#FIX-0066%20%E2%80%94%202026-10-20%20%E2%80%94%20Audit%20current%20memory%20implementation%20and%20management%20ownership), [FIX-0068](#FIX-0068%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20an%20interrupted%20native%20inventory%20repair%20and%20retained%20progress).
Report: historical memory audit (`docs/temporary/investigations/2026-10-20-memory-records.md`).

### Problem

The user requested past-run evidence for memory overwhelming context and how
often the OS compressed it, explicitly excluding agent-written summaries.

### What was wrong

No new implementation defect was established. Shared-memory content, accumulated
conversation/tool history, optional-history omission and OS model summaries need
separate measurements. The earlier implementation report traced ownership but
did not measure historical executions; counting senior memory_update proposals
or every intervened receipt as OS summarization would answer the wrong question.

### How it was fixed

No product implementation, settings or run state changed. Parsed 28 local run
exports/archives and deduplicated them to 15 runs, 13 containing 546 model effects.
Decoded 537 explicit shared-memory views; their peak content was 4,977 bytes.
Independently remeasured v11's confirmed 96,529/96,000-byte local rejection:
shared memory was 1,681 bytes while optional history added 82,108 bytes.
In v12, 32/181 preparations omitted optional history, 31 originals exceeded
their allowance, and no input overflow was recorded. All 32 belonged to one
long-running worker. Zero OS summary calls, cached summaries or applied summaries
were found; v12 explicitly disabled compaction and earlier runs predate it.
Added the linked report, serialized evidence and a link from the implementation
report. A local ignored analysis helper retains the counting method.

### Design principle enforced or reconstructed

Count interventions from retained provenance, distinguish canonical agent memory
from derived prompt views, and preserve execution/version/measurement boundaries.
OS context reduction is not automatically model-based compression. A byte-bound
preflight failure is not evidence that a provider exhausted its physical window;
disabled compaction cannot establish that compaction would never be useful.

### Verification

All 28 snapshots parsed without errors. Checked unique run selection, receipt/
prepared-record equality and bounds for all 181 v12 preparations, optional-only
omissions and complete pairs for all 32 interventions, and absent OS summary
markers. Verified size/digest integrity for 1,025 v12 artifacts, 631 v11 artifacts
and 749 artifacts in the peak-memory run export. Reconstructed saved full/required
message sizes and compared key measurements with earlier investigations.
Checked report/evidence links, history ID/index/sections and added whitespace.
This saved-record sample has incomplete early/provider-internal evidence; no
live inference, run resume, UI execution or product suite was performed. Earlier
test results and unrelated working-tree edits are not claimed as this task's work.


<a id="fix-0072"></a>
## FIX-0072 — 2026-10-20 — Align current OS and agent documentation with justified revisions

Status: implemented as documentation only; verification recorded below.
Related history: [FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch), [FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default),
[FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances), [FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction), [FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent),
[FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0059](#FIX-0059%20%E2%80%94%202026-10-20%20%E2%80%94%20Finish%20the%20unified%20OS%20settings%20reference%20and%20grouped%20validation), [FIX-0060](#FIX-0060%20%E2%80%94%202026-10-20%20%E2%80%94%20Verify%20interrupted-source%20handoff%20and%20consecutive%20correction%20policy),
[FIX-0061](#FIX-0061%20%E2%80%94%202026-10-20%20%E2%80%94%20Research%20concurrent%20Claude%20requests%20for%20local%20inference%20simulation), [FIX-0065](#FIX-0065%20%E2%80%94%202026-10-20%20%E2%80%94%20Clarify%20Codex%20proxy%20authentication%20and%20plan%20usage).
Decision ledger: current design revisions (`design-docs/simplified-os/DESIGN_REVISIONS.md`).

### Problem

The documentation audit found that justified implementation changes still
contradicted active OS/agent prose and launch instructions. In particular,
partial copies, provisional publication of every verdict, sole-parent task
commits, mandatory physical-memory admission and caller-owned output adaptation
could be read as current requirements despite later explicit decisions.
The user requested alignment with reasons marked at strong contradictions.

### What was wrong

Current implementation guidance, historical source contracts and future
interface sketches were interleaved without a consistent precedence/status
notice. FIX-0059 corrected the settings reference and recovery ownership, but
did not reconcile all older workspace, publication, setup and reading-route
claims. Preserving a frozen graph's provenance does not make all of its behavior
a current implementation guarantee. Conversely, ignored process constraints
cannot become approved simplifications just by editing their requirements away.

### How it was fixed

Added DESIGN_REVISIONS.md with fourteen accepted revisions, evidence, ownership
and five explicit open implementation gaps. Aligned the simplified OS and agent
specifications, runbook, implementation decisions, source consolidation, runtime
boundary, settings reference and root/design reading routes. Added dated
"edited because" markers for strong reversals and historical-status notices to
the original audit, implementation notes and static-reader guide.

Current default coding uses full tracked worktrees in the actual project,
integrates only successful verified candidates, preserves real task ancestry and
retains failed/uncertain candidates privately; explicit legacy behavior stays
distinguished. Documented generic process/capability services, bounded OS retries,
optional context preparation, interrupted-source reuse, execution-state/output
classification, provider limits, deferred physical resources/GC/migration,
serial bring-up versus concurrent admission, trust/uncertainty boundaries and
central settings with the shared library deferred.

No implementation, example configuration, schema, generated reader or source
graph changed. Data-policy and hard-allocation enforcement, process-limit
authority, paused-worker residency and generic JSON recovery wording remain
unfixed and visible. The preceding audit's memory-only observations are linked
as prior evidence, not claimed as new runtime fixes or full-suite validation.

### Design principle enforced or reconstructed

Keep current promises tied to accepted behavior and the layer that owns it.
OS execution/resource mechanisms support applications without coding workflow.
Agents retain Git policy, context semantics, canonical memory, grammar and
acceptance. Preserve historical evidence with explicit supersession; distinguish
approved scope reductions from unimplemented hard guarantees.

### Verification

Checked the applied documentation's local paths/anchors, rationale coverage,
balanced code fences and added-line whitespace. All 71 pre-existing fix entries
were preserved; the new index/entry uses the next unused ID. The existing
read-only exported-settings inventory and all five grouped-example validation
check passed. Git diff --check passed for the edited tracked documentation.
SHA-256 comparisons confirmed all 123 baseline implementation/test/example/
schema/graph/reader files unchanged. These are this task's checks; prior audit
probes and historical runtime test counts are not new validation here.

No runtime suite, live provider, hardware benchmark, run migration, commit or
push occurred. Historical FIX-0058–0060 results retain their original timing and
limits.

<a id="fix-0073"></a>
## FIX-0073 — 2026-10-20 — Record automatic and explicit memory management for this version

Status: investigated; current-version implementation work documented only.
Related history: [FIX-0053](#FIX-0053%20%E2%80%94%202026-10-20%20%E2%80%94%20Propose%20agent-controlled%20OS%20context%20handling%20and%20optional%20compaction), [FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent),
[FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0059](#FIX-0059%20%E2%80%94%202026-10-20%20%E2%80%94%20Finish%20the%20unified%20OS%20settings%20reference%20and%20grouped%20validation), [FIX-0064](#FIX-0064%20%E2%80%94%202026-10-20%20%E2%80%94%20Design%20OS%20memory%20and%20effective-context%20inspection%20for%20this%20version),
[FIX-0066](#FIX-0066%20%E2%80%94%202026-10-20%20%E2%80%94%20Audit%20current%20memory%20implementation%20and%20management%20ownership), [FIX-0070](#FIX-0070%20%E2%80%94%202026-10-20%20%E2%80%94%20Measure%20historical%20memory%20pressure%20and%20OS%20context%20interventions), [FIX-0072](#FIX-0072%20%E2%80%94%202026-10-20%20%E2%80%94%20Align%20current%20OS%20and%20agent%20documentation%20with%20justified%20revisions).
Issue: MEM-02 (`docs/temporary/incidents/2026-10-20-memory-management-modes.md#memory-management-modes`).

### Problem

After the historical memory audit, the user requested two items in the current
version's to-fix document: OS automatic memory management and explicit agent-side
memory-management support, using C memory management as an analogy. They expressly
requested documentation without implementation.

### What was wrong

Existing context preparation and optional compaction do not constitute a complete
agent memory lifecycle interface. The tracker covered a read-only inspector but
did not capture these two requested deliverables together. History growth, active
memory selection and persistent semantic consolidation require distinct ownership;
turning every omission into a compaction count would misrepresent the evidence.
No additional runtime defect was reproduced during this documentation task.

### How it was fixed

Followed README's current-version tracker mapping and added open MEM-02. It
requests a selectable automatic OS mode with reusable bounded context views and
an explicit agent interface for allocation, versioned updates, selection/paging,
pinning and release. Defined C-inspired ownership/lifetime semantics without
promising a native heap, physical memory scheduling or deletion of retained
evidence. Recorded coding-agent integration, manual/automatic/hybrid behavior,
separate intervention metrics and acceptance work. Existing services/settings
are identified as foundations, and the shared library remains deferred.
Only the tracker entry and this required history/index update changed.

### Design principle enforced or reconstructed

Agent programs own canonical memory meaning and explicit lifetimes; the OS
provides generic scoped handles, durability, bounds and optional authorized
transformations. Releasing active memory must not erase referenced execution
evidence. Planning requirements must remain distinct from implemented guarantees.

### Verification

Read relevant fix history additions, README routing, the updated runtime boundary,
current design revisions and existing MEM-01/context proposals. Reused the prior
audit's measurements as explicitly historical evidence; no snapshots were
reanalyzed and no tests were rerun. Checked new anchors, links, stable ID/index,
required sections and added-text whitespace. No implementation, configuration,
runtime/provider execution, memory API or new regression coverage was added.

<a id="fix-0074"></a>
## FIX-0074 — 2026-10-20 — Confirm the current UI setting for two Claude requests

Status: investigated; no implementation changed.
Related history: [FIX-0061](#FIX-0061%20%E2%80%94%202026-10-20%20%E2%80%94%20Research%20concurrent%20Claude%20requests%20for%20local%20inference%20simulation), [FIX-0063](#FIX-0063%20%E2%80%94%202026-10-20%20%E2%80%94%20Design%20a%20launch-scoped%20UI%20batch%20simulation%20flag),
[FIX-0067](#FIX-0067%20%E2%80%94%202026-10-20%20%E2%80%94%20Trace%20coding-agent%20concurrency%20and%20OS%20admission%20ownership).

### Problem

The user asked for the UI flag for two Claude requests, supplied an unrecognized
`--sim-batch 2` error, and requested launch code that does not persist capacity two.

### What was wrong

The CLI still accepts only --port, --config and --state for ui. SIM-01 remains a
design, not an implemented flag. POLYINFERENCE_LOCAL_BATCH_SIZE changes endpoint
admission alone; the normal UI preset still limits coding workers to one.
This confirms the previously documented limitation rather than a new regression.

### How it was fixed

No implementation or saved configuration changed. Established a process-only
Python launch recipe: set the environment override for that child command, wrap
agent.system_settings.ui_system_settings in memory to select max_workers:2 and
local.max_inflight:2, then call ui.serve. greeting_config imports that function
when building each new run, preserving the normal project picker and scope logic.
The existing 256000 reservation supports two 128000 contexts. A subsequent normal
launch retains its original defaults and inherited environment. Only this required
history entry/index changed; SIM-01 remains unimplemented.

### Design principle enforced or reconstructed

Application launch preferences belong to the UI/coding agent. The OS receives
ordinary admission and worker limits; it does not create independent tasks.
Invocation-only overrides must not become source defaults or shell preferences.
Actual overlap still needs independent ready work and task-branch permission.

### Verification

Read current CLI, UI configuration/project-selection paths, settings validators,
mixed example and SIM-01. An offline Windows Python 3 configuration probe used
the actual settings and AgentConfig classes: two workers, two Anthropic slots,
adequate reservation, and repeated validation passed; the original settings
function still returned one worker and one slot. No UI server, inference request,
runtime run or test suite was started. Windows Git status encountered dubious
ownership and WSL status was denied; no global Git setting was changed and no
whole-tree status or unrelated edits are claimed.

<a id="fix-0075"></a>
## FIX-0075 — 2026-10-20 — Raise Haiku generation and OS output limits to 32k

Status: implemented; targeted checks passed.
Related history: [FIX-0011](#FIX-0011%20%E2%80%94%202026-10-17%20%E2%80%94%20Correct%20worker%20bindings%20and%20short%20demonstration%20budgets), [FIX-0030](#FIX-0030%20%E2%80%94%202026-10-19%20%E2%80%94%20Recover%20bounded%20incomplete%20model%20output%20without%20executing%20partial%20JSON),
[FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0059](#FIX-0059%20%E2%80%94%202026-10-20%20%E2%80%94%20Finish%20the%20unified%20OS%20settings%20reference%20and%20grouped%20validation).

### Problem

The supplied terminal reported a Haiku response reaching its 8000-token
`max_tokens` limit. The user requested 32k for both Claude generation and OS
enforcement.

### What was wrong

The coding UI preset and mixed-provider example still selected an 8000-token
per-call OS limit. The Anthropic adapter already forwards that allowance directly
as `max_tokens`; there is no separate provider cap to raise in the transport.
The Anthropic-only example inherited a 4000-token allowance and 32000-token total
endpoint contexts. Earlier output-recovery fixes bounded incomplete responses
but intentionally retained the configured ceilings; their 8000-token cutoff
fixtures did not verify this newly requested larger default.

### How it was fixed

Changed `agent/system_settings.py` and `examples/agent.mixed.json` to select
`max_output_tokens_per_call: 32000`. Gave `examples/agent.anthropic.json` the same
96000 input / 32000 output allowances and 128000-token endpoint contexts with
256000-token aggregate reservations. Updated the current settings reference.
The existing API mapping now sends `max_tokens: 32000` from the same OS limit;
no provider-specific constant or generic runtime default was added.

Extended the existing UI/Haiku integration test to check the API payload, exported
configuration and durable operation limits, and accept completed responses
reporting 9000 output tokens. Updated another UI test's transport substitution
to preserve the UI context envelope rather than replace it with a smaller fixture.
Changes apply to fresh runs after relaunch; retained runs/configuration pins and
unrelated working-tree changes were not modified.

### Design principle enforced or reconstructed

Keep provider selection and application resource preferences together in the
coding configuration. The generic OS enforces the declared allowance and its
adapter forwards that same value to Claude. Reserve input plus output within the
endpoint context envelope; raising generation capacity must not bypass completion,
budget, byte-limit or recovery guards. Other agents retain their own OS settings.

### Verification

`.venv-linux/bin/python -m pytest tests/test_ui.py tests/test_anthropic.py tests/test_output_limits.py tests/test_context_safety.py -q`:
**79 passed in 47.89 seconds** under WSL. The initial run had 78 passes and one
failure because the repository-picker test substituted a 32000-total-context
endpoint; preserving the UI envelope corrected that fixture. The final run covers
the new API/OS assertions and existing cutoff, context and recovery behavior.

Ruff passed for both changed Python files. An offline probe validated all five
example configurations and confirmed the UI plus all three example Haiku
endpoints prepare `max_tokens: 32000` with matching OS allowances and adequate
context/reservations. No live provider request, server restart, historical-run
resume, full-suite run, commit or push occurred.

<a id="fix-0076"></a>
## FIX-0076 — 2026-10-20 — Triple the UI and mixed-example sprint allowance

Status: implemented; targeted verification passed.
Related history: [FIX-0011](#FIX-0011%20%E2%80%94%202026-10-17%20%E2%80%94%20Correct%20worker%20bindings%20and%20short%20demonstration%20budgets), [FIX-0075](#FIX-0075%20%E2%80%94%202026-10-20%20%E2%80%94%20Raise%20Haiku%20generation%20and%20OS%20output%20limits%20to%2032k).
Evidence: run a1859f8644a5 analysis (`docs/temporary/investigations/2026-10-20-run-a1859f8644a5.md`).

### Problem

The two-worker Minecraft v13 run stopped at sprint 9 with `Sprint/query limit`.
The user requested triple the budget while limiting other work to analysis and
issue documentation. It had used 11,138,203 of 64,000,000 run tokens; the token
budget was not the exhausted resource.

### What was wrong

The coding UI and mixed-provider example still used the nine-sprint allowance
established in FIX-0011. The controller stops before another senior review when
sprint reaches max_sprints, or senior_queries reaches three times that value.
This is application workflow configuration, not OS admission failure. Increasing
output limits in FIX-0075 does not change this independent sprint ceiling.

### How it was fixed

Changed max_sprints from 9 to 27 in src/polyinference/ui.py and
examples/agent.mixed.json. The unchanged controller formula raises the associated
senior-query ceiling from 27 to 81. Updated the existing exported-configuration
assertion in tests/test_ui.py and README's budget table. Generic AgentConfig's
eight-sprint default and custom configurations retain their own values. Existing
32k output, token, timeout, worker and inference limits were preserved.
Fresh UI runs after relaunch use the new allowance; retained state/configuration
pins were not edited or resumed.

### Design principle enforced or reconstructed

Raise the resource actually exhausted, at the application layer that owns it.
Explicit workflow budgets must not weaken OS grants, reservations, completion
checks, uncertainty handling or evidence requirements. More sprints permit more
work; they do not correct the separate recovery findings or establish completion.

### Verification

UI and three focused concurrency/integration regressions: **20 passed in 48.70 s**
under WSL. The exact command is in the linked analysis. Ruff passed for both
changed Python files. An AST/configuration probe confirmed UI/mixed max_sprints
27, derived ceiling 81, preserved 32k output/64m run-token allowances, and unchanged
generic default 8. This is targeted default/configuration coverage, not a live
27-sprint workload. No live inference, historical-run mutation, full suite,
commit or push. Existing working-tree changes were inspected before editing
and are not claimed as this task's work.

<a id="fix-0077"></a>
## FIX-0077 — 2026-10-20 — Analyze the first two-slot run and record recovery/concurrency findings

Status: investigated; findings remain open, no concurrency/recovery implementation changed.
Related history: [FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default), [FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification),
[FIX-0060](#FIX-0060%20%E2%80%94%202026-10-20%20%E2%80%94%20Verify%20interrupted-source%20handoff%20and%20consecutive%20correction%20policy), [FIX-0067](#FIX-0067%20%E2%80%94%202026-10-20%20%E2%80%94%20Trace%20coding-agent%20concurrency%20and%20OS%20admission%20ownership), [FIX-0068](#FIX-0068%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20an%20interrupted%20native%20inventory%20repair%20and%20retained%20progress),
[FIX-0069](#FIX-0069%20%E2%80%94%202026-10-20%20%E2%80%94%20Assess%20single-thread%20compatibility%20and%20find%20inconsistent%20worker-cap%20routing), [FIX-0071](#FIX-0071%20%E2%80%94%202026-10-20%20%E2%80%94%20Record%20a%20current-version%20OS%20concurrency%20and%20deadlock%20audit), [FIX-0075](#FIX-0075%20%E2%80%94%202026-10-20%20%E2%80%94%20Raise%20Haiku%20generation%20and%20OS%20output%20limits%20to%2032k).
Report: run analysis (`docs/temporary/investigations/2026-10-20-run-a1859f8644a5.md`).
Measurements: [evidence JSON](../docs/temporary/investigations/run-a1859f8644a5-evidence.json).
Follow-ups: RUN13-01 through RUN13-06 (`docs/temporary/incidents/2026-10-20-two-slot-run-findings.md#run-a1859f8644a5-findings`).

### Problem

The first two-local-inference-slot test ended before producing accepted gameplay
or user-facing save/load. The user requested concurrency-focused analysis and
current-version issue recording, without implementation beyond the budget increase
recorded separately in FIX-0076.

### What was wrong

No OS deadlock was established. Durable reservations show local concurrency two
for 230.444 s, sub-half-second admission delays and no retained active reservation
or uncertain effect at capture. The contested verification lock cleared in 6.693 s.
The controller's 59 nodes do not show FIX-0069's no-op dispatch pattern.

Agent planning instead omitted a shared test-discovery prerequisite for independent
workers, repeatedly named private commits without selecting explicit resume_from,
and bundled implementation/browser evidence into tasks that did not converge.
Seven candidates stayed private; later sprints started only one worker each.
The senior prompt contradiction and ancestry-only merged label from FIX-0068
remain open. Existing handoff tests cover explicit source reuse, not planner use;
the summary recurrence here involves a clean worker with no new commit.

The retained tail is dominated by installation-wide shell/Git ownership events
(6,960/10,000), while early concurrency journal history was pruned. This proves
serialization/churn, not a measured throughput defect. Sixty-seven malformed
application replies and 21 recovered 8k cutoffs added correction effort during
both concurrent and serial work. No causal history-mixing finding is established.

### How it was fixed

Investigation only: added the detailed analysis and measurement JSON and followed
README's current-version routing to add six open findings in current-iter-issues.md,
with owners and proposed regression requirements. No concurrency, recovery,
prompt, tool, acceptance, generated-game or retained-state implementation changed.
FIX-0076 is the only implementation change made in this task. FIX-0075's existing
32k setting is explicitly separated from the historical export's 8k configuration.

### Design principle enforced or reconstructed

Agents own task dependencies, shared coding prerequisites, source-reuse selection,
grammar and meaningful bounded acceptance. The OS owns admission, exclusive-resource
progress, execution certainty and durable evidence. Distinguish free capacity from
ready work, reservation overlap from GPU concurrency, and uncertain application
verdicts from unknown remote execution. Preserve failed/private source without
silently accepting it. An investigation must separate observed defects, metadata
semantics, historical checks and performance hypotheses.

### Verification

Parsed the 165,672,779-byte export with 790 effects, 396 model calls, 11 reports,
1,175 checkpoints and 10,000 retained events; verified size/SHA-256 for all 1,920
artifacts. Swept complete durable reservation intervals, checked history-reference
ownership, counted correction nodes/output recovery targets, and read task/plan/
assessment/lock evidence and owning source. Substituting the former 8k value into
current agent settings reproduces the recorded agent-source digest exactly.
This is not a complete historical runtime hash match. The first 24,313 journal
events are unavailable, limiting early shell-contention analysis.

The new **20-pass** local-fixture run is shared with FIX-0076; it does not fix or
fully cover these open findings. Lint/configuration checks are recorded there.
Historical project build/browser observations were inspected, not rerun. No live
provider/GPU benchmark, game verification, full suite, run resume, new concurrency
tests, implementation repair, commit or push was performed. Documentation links,
stable IDs/sections, preservation of existing entries, added whitespace and
effort-only implementation scope were checked before handoff.

<a id="fix-0078"></a>
## FIX-0078 — 2026-10-20 — Locate and summarize the current-version implementation tracker

Status: investigated; no implementation changed.
Related history: [FIX-0041](#FIX-0041%20%E2%80%94%202026-10-19%20%E2%80%94%20Record%20remaining%20run-quality%20and%20generalization%20findings%20without%20calling%20them%20fixed), [FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent),
[FIX-0063](#FIX-0063%20%E2%80%94%202026-10-20%20%E2%80%94%20Design%20a%20launch-scoped%20UI%20batch%20simulation%20flag), [FIX-0064](#FIX-0064%20%E2%80%94%202026-10-20%20%E2%80%94%20Design%20OS%20memory%20and%20effective-context%20inspection%20for%20this%20version), [FIX-0069](#FIX-0069%20%E2%80%94%202026-10-20%20%E2%80%94%20Assess%20single-thread%20compatibility%20and%20find%20inconsistent%20worker-cap%20routing),
[FIX-0071](#FIX-0071%20%E2%80%94%202026-10-20%20%E2%80%94%20Record%20a%20current-version%20OS%20concurrency%20and%20deadlock%20audit), [FIX-0073](#FIX-0073%20%E2%80%94%202026-10-20%20%E2%80%94%20Record%20automatic%20and%20explicit%20memory%20management%20for%20this%20version), [FIX-0077](#FIX-0077%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20the%20first%20two-slot%20run%20and%20record%20recovery%2Fconcurrency%20findings).

### Problem

The user requested the current-version fixes/issues file and a brief on its
items, explicitly excluding implementation and the next-version backlog.

### What was wrong

The current tracker combines open implementation designs, investigation work,
completed incident fixes and historical architecture findings. Reading an old
repair direction as an outstanding defect would misstate current status. This
is a navigation/status review, not a newly reproduced runtime defect.

### How it was fixed

No implementation, configuration or tracker content changed. Confirmed README's
mapping to `development-docs/current-iter-issues.md`, distinct from
next-iteration.md. Reviewed its ten explicitly open IDs: CONC-01, RUN13-01 through
RUN13-06, MEM-01, MEM-02 and SIM-01. MEM-02 has separate automatic and explicit
memory-management deliverables. Identified older open acceptance/accounting work
and residual generalization follow-ups, separating them from completed fixes
and superseded recovery proposals in the user-facing summary.

### Design principle enforced or reconstructed

Distinguish requested work, investigation evidence, implemented behavior and
historical proposals. The OS owns generic execution/resource guarantees and
optional context mechanisms; agents own task planning, canonical memory, Git
policy and product acceptance. Summarizing a backlog does not authorize its
implementation or move deferred library work into this version.

### Verification

Read the fix history, full current tracker, README routing, repository instructions
and runtime boundary. Cross-checked statuses against later history entries,
including completed capability/lifecycle separation and OS I/O recovery.
Confirmed the tracker SHA-256 stayed unchanged. Checked the new index/entry ID,
required sections, local links, preservation of earlier history and patch
whitespace directly. Windows Git inspection reported existing unrelated changes
and filesystem interoperability errors; no reliable whole-tree diff or Git
whitespace result is claimed. WSL launch was denied; no WSL checks are claimed.
No implementation tests, live inference, UI execution, run mutation, commit or
push occurred. Only this required investigation entry/index was added.

<a id="fix-0079"></a>
## FIX-0079 — 2026-10-20 — Assess evidence, implementation readiness and ownership of seven backlog items

Status: investigated; no implementation changed.
Related history: [FIX-0060](#FIX-0060%20%E2%80%94%202026-10-20%20%E2%80%94%20Verify%20interrupted-source%20handoff%20and%20consecutive%20correction%20policy), [FIX-0063](#FIX-0063%20%E2%80%94%202026-10-20%20%E2%80%94%20Design%20a%20launch-scoped%20UI%20batch%20simulation%20flag),
[FIX-0064](#FIX-0064%20%E2%80%94%202026-10-20%20%E2%80%94%20Design%20OS%20memory%20and%20effective-context%20inspection%20for%20this%20version), [FIX-0068](#FIX-0068%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20an%20interrupted%20native%20inventory%20repair%20and%20retained%20progress), [FIX-0070](#FIX-0070%20%E2%80%94%202026-10-20%20%E2%80%94%20Measure%20historical%20memory%20pressure%20and%20OS%20context%20interventions),
[FIX-0073](#FIX-0073%20%E2%80%94%202026-10-20%20%E2%80%94%20Record%20automatic%20and%20explicit%20memory%20management%20for%20this%20version), [FIX-0077](#FIX-0077%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20the%20first%20two-slot%20run%20and%20record%20recovery%2Fconcurrency%20findings), [FIX-0078](#FIX-0078%20%E2%80%94%202026-10-20%20%E2%80%94%20Locate%20and%20summarize%20the%20current-version%20implementation%20tracker).

### Problem

The user requested which of RUN13-01/02/04/06, MEM-01/02 and SIM-01 have both
sufficient supporting evidence and a clear implementation scope, including the
agent/OS split. They expressly excluded implementation.

### What was wrong

The selected backlog mixes observed application defects, requested features,
performance investigations and a broader memory lifecycle design. Their common
open status does not establish equal readiness. Current context pressure evidence
shows successful history omission after the earlier overflow fix; it does not
establish that the full proposed memory allocator/lifecycle API is necessary to
repair a remaining overflow. Command-event volume likewise does not establish a
throughput bottleneck. These are assessment findings, not new runtime failures.

### How it was fixed

No implementation, configuration or tracker content changed. Assessed RUN13-01,
RUN13-02's existing explicit handoff, RUN13-06, MEM-01 and SIM-01 as sufficiently
evidenced and scoped. Recorded the concrete change and owning layer in the reply.
RUN13-04 is ready as an audit, not a selected optimization. MEM-02 has clear goals
and acceptance requirements, but its shared automatic/manual ownership, sharing,
versioning and lifetime contract needs design before the whole item is ready.
Arbitrary selective multi-candidate recovery is not implied by RUN13-02's readiness.

### Design principle enforced or reconstructed

Planning dependencies, explicit source reuse and accepted-contribution semantics
belong to the coding agent. Generic context inspection belongs to the OS viewer
and projections, without changing canonical agent memory. Simulation preferences
belong to CLI/UI and coding configuration; a generic settings-precedence mechanism
may need adjustment, but no new OS scheduler or Claude-specific kernel policy is
justified. Separate audit readiness, requested feature value and proven defects.

### Verification

Cross-read the tracker, run-a1859f8644a5 analysis, historical memory audit, relevant
fix history and runtime boundary. Inspected current repository handoff/summary,
senior prompts, command lock, snapshot prompt projection, UI/CLI and settings
validation source, plus the existing explicit-handoff regression source.
Checked the tracker hash remained unchanged, earlier history preservation, new
ID/index/sections/links and added-text whitespace directly. No tests were rerun,
exports reanalyzed, performance measured or live providers invoked. Historical
measurements and test results remain attributed to their original reports.
Only this required investigation entry/index was added; no implementation,
configuration, run state, commit or push changed.


<a id="fix-0080"></a>
## FIX-0080 — 2026-10-20 — Add concise module docs and a complete human/agent navigation tree

Status: implemented; documentation/navigation tooling verified.
Related history: [FIX-0004](#FIX-0004%20%E2%80%94%202026-10-19%20%E2%80%94%20Require%20agents%20to%20read%20and%20maintain%20a%20durable%20fix%20history), [FIX-0048](#FIX-0048%20%E2%80%94%202026-10-20%20%E2%80%94%20Document%20the%20Codex%20and%20serial%20Haiku%20tester%20setup),
[FIX-0059](#FIX-0059%20%E2%80%94%202026-10-20%20%E2%80%94%20Finish%20the%20unified%20OS%20settings%20reference%20and%20grouped%20validation), [FIX-0072](#FIX-0072%20%E2%80%94%202026-10-20%20%E2%80%94%20Align%20current%20OS%20and%20agent%20documentation%20with%20justified%20revisions), [FIX-0076](#FIX-0076%20%E2%80%94%202026-10-20%20%E2%80%94%20Triple%20the%20UI%20and%20mixed-example%20sprint%20allowance).
Reading route: developer onboarding (`dev-readme.md`),
documentation index (`docs/README.md`), maintenance contract (`docs/maintenance.md`).

### Problem

The README mixed onboarding, operation, architecture and development instructions
in more than 800 lines. Modules lacked concise ownership guides, and no complete
human/agent file map guaranteed that every maintained file could be found from
the README. The existing history rule required FIX entries but did not explicitly
require all affected documentation to accompany every implementation change.

### What was wrong

Repository documentation had no complete inventory, primary-doc ownership contract
or checked navigation projection. Earlier reading-route work in FIX-0072 aligned
current design promises but did not cover all source/research files or prevent
future navigation drift. Several older design links still named moved targets;
FIX-0076 updated the sprint budget but left the tester guide's nine-sprint prose.
These are developer-documentation concerns, not OS execution-policy defects.

### How it was fixed

Reduced README.md to a 15-line introduction and clear routes. Added setup.md,
dev-readme.md, focused operation/setup guides, concise module guides naming every
owned code file, and development/design/reference/test indexes. Offloaded export
and state-layout procedures separately. Preserved detailed historical designs and
evidence at stable paths; repaired their broken links without changing semantics.
The tester checklist now links shared procedures and states the current 27 sprints.

docs/file-tree.json is the authored feature/document hierarchy: every leaf has
one primary Markdown doc plus explicit related files. scripts/project_docs.py
renders docs/file-tree.html with embedded JSON and static links, enhanced by
local search/expand/collapse in docs/tree.js and docs/tree.css. The offline HTML
needs no fetch/server to operate. Validation rejects uncovered/duplicate files,
missing primary docs or code references, broken local Markdown paths/anchors,
unreachable files and stale HTML. .github/workflows/docs.yml runs it on push/PR.
tests/test_project_docs.py covers navigation and invalid-state regressions.

AGENTS.md now installs the documentation completion rule as persistent Codex
project instructions. README, onboarding, module guides, indexes, maintenance
and the HTML tree repeat it: update all affected module/setup/usage/settings/
design/issue docs and navigation in the same task, plus this ledger. The Codex
project reminder uses the repository's supported AGENTS.md mechanism.

### Design principle enforced or reconstructed

Documentation is part of implementing behavior. Give each feature one primary
explanation, make all maintained files reachable through short routes, and derive
human navigation from the same JSON agents consume. Explicit external boundaries
preserve upstream ownership; ignored state/secrets/builds/download sidecars are
not project source. Keep navigation/checking in developer tooling, outside the OS
and coding-agent runtime. Module guides preserve generic process/capability/
storage/resource/effect guarantees while Git policy, canonical memory, grammar
and acceptance remain agent-owned. Historical proposals and open gaps stay marked.

### Verification

Documentation validation/generation passed for **256 files and 116 feature/doc
leaves**, including source references, local Markdown links/anchors, README
reachability and stale-output checks. **20 documentation regressions passed**
with `.venv-linux/bin/python -m pytest tests/test_project_docs.py -q`. Ruff passed
for scripts/project_docs.py and tests/test_project_docs.py; Windows Node's
`node --check docs/tree.js` passed. Browser inspection verified the desktop tree,
filename search, automatic branch opening and the no-match state on loopback.

All **99 pre-existing implementation/test/example files** matched the task-start
SHA-256 baseline. The 56 new/reorganized overview/module guides are at most 80
lines. Task documentation diff and new-file whitespace checks passed. Concurrent
FIX-0078/0079 were read and preserved, not claimed as this task's work; the
pre-append ledger is retained for byte-preservation verification of prior text.
No application/OS behavior changed, so the full runtime suite and live providers
were not run. Code-reference/link checks do not establish semantic correctness
of every prose claim; original runtime validation records retain their own limits.
The historical live-smoke script's isolated-mode assertion is documented as a
limit rather than silently repaired or claimed as newly executed.

<a id="fix-0081"></a>
## FIX-0081 — 2026-10-21 — Reassess unfinished older backlog items against current implementation

Status: investigated; no implementation changed.
Related history: [FIX-0029](#FIX-0029%20%E2%80%94%202026-10-19%20%E2%80%94%20Keep%20reporting%20failures%20from%20replacing%20execution%20outcomes), [FIX-0031](#FIX-0031%20%E2%80%94%202026-10-19%20%E2%80%94%20Keep%20tool%20home%2Fcache%20housekeeping%20outside%20source%20authority),
[FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch), [FIX-0033](#FIX-0033%20%E2%80%94%202026-10-19%20%E2%80%94%20Validate%20agent%20lifecycle%20updates%20and%20preserve%20long%20diagnostic%20notes), [FIX-0041](#FIX-0041%20%E2%80%94%202026-10-19%20%E2%80%94%20Record%20remaining%20run-quality%20and%20generalization%20findings%20without%20calling%20them%20fixed),
[FIX-0046](#FIX-0046%20%E2%80%94%202026-10-20%20%E2%80%94%20Scope%20permanent-failure%20containment%20to%20the%20request%20being%20repaired), [FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0069](#FIX-0069%20%E2%80%94%202026-10-20%20%E2%80%94%20Assess%20single-thread%20compatibility%20and%20find%20inconsistent%20worker-cap%20routing),
[FIX-0072](#FIX-0072%20%E2%80%94%202026-10-20%20%E2%80%94%20Align%20current%20OS%20and%20agent%20documentation%20with%20justified%20revisions), [FIX-0079](#FIX-0079%20%E2%80%94%202026-10-20%20%E2%80%94%20Assess%20evidence%2C%20implementation%20readiness%20and%20ownership%20of%20seven%20backlog%20items), [FIX-0080](#FIX-0080%20%E2%80%94%202026-10-20%20%E2%80%94%20Add%20concise%20module%20docs%20and%20a%20complete%20human%2Fagent%20navigation%20tree).

### Problem

The user extended the backlog-readiness review to older unfinished sections,
retaining the criteria of sufficient evidence and a clear implementation scope.
The earlier instruction to perform no implementation remains in force.

### What was wrong

Historical generalization proposals mix remaining gaps with capability/lifecycle,
provider retry/isolation and output-recovery changes already implemented later.
Current source still reuses setup-selected checks for final acceptance, drops
cancelled started tasks from accounting/allocation, and gives generic output
recovery JSON-specific wording. The separate tick/dispatch worker-cap mismatch
also remains. These findings do not establish an OS deadlock, missing current
cutoff recovery or a need for a new broad fault taxonomy.

### How it was fixed

No implementation, configuration or tracker content changed. Assessed the older
report item 3 (prerequisite/task/final check separation), OSAG-07 (durable started
task accounting) and the remaining audit-item-5/U05 grammar-neutral output
feedback as ready for bounded implementation. Reconfirmed FIX-0069's concrete
agent capacity correction alongside CONC-01; the wider OS audit remains open.
Persistent tool-state lifetimes, broader diagnostic-cause contracts, residual
fault-policy redesign and additional phase-specific output strategies need more
design or evidence before treating their whole proposals as ready fixes.

### Design principle enforced or reconstructed

The coding agent owns check purpose, objective acceptance, task-start accounting
and effective dispatch policy. The OS executes granted checks and preserves
source-bound evidence; generic output assistance must preserve caller grammar.
Existing safeguards and later accepted revisions supersede historical proposals
without erasing their evidence. Readiness of a bounded correction does not imply
readiness of an entire lifecycle or fault-policy redesign.

### Verification

Read the older tracker sections, later fix history, runtime boundary and revision
ledger; used file-tree.json to review workflow, commands, retries and inspection
primary guides. Inspected current check selection/acceptance, allocation/review,
tick/dispatch, command environments, retry feedback, failure-key and summary code.
A new in-memory probe executed the actual routing functions: cancelling a started
specialist changed the reported started count from 1 to 0 and changed the next
role from worker to specialist at a 0.5 fraction. This is a function-level
counterexample, not a full cancellation/dispatch or historical-run replay.
Another source-function probe confirmed tick selects dispatch with configured
capacity two, while actual dispatch starts nothing at effective capacity one.

Checked the new entry/index, links, whitespace and earlier-history preservation;
the ordinary documentation command failed on four Windows-reencoded
Zone.Identifier sidecar names. Generation and check then passed for 256 files
and 116 leaves in an in-memory compatibility wrapper excluding only those four
download-metadata files, consistent with the documented inventory boundary.
The checker source was not changed. The current tracker and navigation contents
remain unchanged. Adjacent module/setup/settings/issue documentation needs no
behavior update because this task changes no interface, setting, path or
implementation status. No runtime suite, live provider, historical export
reanalysis, state mutation, commit or push occurred. Historical verification is
not claimed as new testing. Only this investigation entry/index was added.

<a id="fix-0082"></a>
## FIX-0082 — 2026-10-21 — Preserve a tested current-version checkpoint and schedule sequential fixes

Status: implemented for baseline preservation and scheduling only; the nine
authorized fixes remain queued, not implemented by this entry.
Related history: [FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0060](#FIX-0060%20%E2%80%94%202026-10-20%20%E2%80%94%20Verify%20interrupted-source%20handoff%20and%20consecutive%20correction%20policy),
[FIX-0079](#FIX-0079%20%E2%80%94%202026-10-20%20%E2%80%94%20Assess%20evidence%2C%20implementation%20readiness%20and%20ownership%20of%20seven%20backlog%20items), [FIX-0080](#FIX-0080%20%E2%80%94%202026-10-20%20%E2%80%94%20Add%20concise%20module%20docs%20and%20a%20complete%20human%2Fagent%20navigation%20tree), [FIX-0081](#FIX-0081%20%E2%80%94%202026-10-21%20%E2%80%94%20Reassess%20unfinished%20older%20backlog%20items%20against%20current%20implementation).
Queue: authorized current-version work (`docs/temporary/incidents/2026-10-21-completed-implementation-queue.md#authorized-implementation-queue`).

### Problem

The user requested a commit of the current tested version before sequential
implementation of every item assessed as sufficiently evidenced and scoped.
They required one commit after each verified fix, the new documentation contract,
preservation of earlier fixes and distinct agent/OS responsibilities. Their final
start time is 2026-10-21 01:55 America/Toronto, superseding the earlier times.

### What was wrong

The current implementation and documentation accumulated after existing HEAD
0f73c5ccd7512b94d99504cbb4ab0a8e8ac15154 on codex/simple-os-v1, with no staged
changes or checkpoint commit for this complete state. A historical passing suite
alone does not establish today's baseline. The earlier ready-only assessments
also needed a durable ordered scope for an unattended, delayed continuation.
This is release/work scheduling preparation, not a newly reproduced runtime bug.

### How it was fixed

Recorded nine sequential items and their owners in current-iter-issues.md:
effective worker capacity, historical starts, grammar-neutral OS feedback,
separate check purposes, RUN13-01/02/06, MEM-01 and SIM-01. Each item must receive
its own regression verification, related documentation and appended FIX entry,
then its own commit before the next item starts. Broader audits, MEM-02 and other
unsettled proposals remain excluded.

Created the native one-time in-chat heartbeat
implement-verified-fixes-at-1-55-a-m for 01:55:00 EDT (05:55:00 UTC), with an explicit
no-early-implementation clock guard, the full queue, baseline requirement and
preservation/verification instructions. Its schedule has a single occurrence;
computer/app availability can delay actual execution, which must be recorded
truthfully. Prepared the current source/docs for a local checkpoint commit named
chore: checkpoint verified simple-os v1 before queued fixes. No queued behavior,
default, provider request or retained run state changed during preparation.

### Design principle enforced or reconstructed

Preserve a verified recovery point before independent changes. Application task,
Git, canonical-memory and acceptance policy stays in the agent; generic authority,
resource, execution-certainty, durability and context/inspection mechanisms stay
in the OS. Every fix includes current documentation and actual checks, preserving
prior entries and recurrence evidence. A requested future start authorizes
preparation now, not early implementation or false claims of exact execution.

### Verification

New baseline full suite under WSL:
.venv-linux/bin/python -m pytest -q -rs — 349 passed, 2 skipped in 284.93 seconds.
The skips require native Linux Node/npm and Node 18+ respectively. Windows Node
separately passed all 14 tests in tests/ui_start.test.cjs; the Linux npm-specific
housekeeping regression was not rerun successfully on that platform.

Ruff passed for src, tests and scripts/project_docs.py. Native Linux documentation
generation/check passed for 256 files and 116 feature/doc leaves; no Windows
metadata compatibility wrapper was needed. The tracked patch's Git diff --check
passed. After staging previously untracked baseline files, the full staged
whitespace check reported existing extra EOF blank lines in docs/architecture.md,
docs/testing.md, setup.md, snapshots.py and system_settings.py. These five
formatting findings were preserved and recorded rather than changing the tested
baseline source before the time gate. Git also reported existing CRLF
normalization notices. SHA-256 checks confirmed all 101 baseline
implementation/test/example files unchanged before the time gate and preserved
all preceding history bytes after removing this entry/index. The queue and this
entry are the only task-authored source-document edits. Existing implementation
changes are checkpointed as prior work, not claimed as new fixes in this task.

Read the latest history, AGENTS.md, developer onboarding, maintenance/testing
guides and existing issue/ownership documents. Reviewed adjacent guides; no
behavior/settings/module documentation update is needed before implementation.
No live inference, run resume, historical-state migration, push or queued fix
implementation occurred. Future work must verify its own changes and outcomes.

<a id="fix-0083"></a>
## FIX-0083 — 2026-10-21 — Wait at the effective coding-worker capacity

Status: implemented; queue item 1.
Related history: [FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default), [FIX-0069](#FIX-0069%20%E2%80%94%202026-10-20%20%E2%80%94%20Assess%20single-thread%20compatibility%20and%20find%20inconsistent%20worker-cap%20routing), [FIX-0082](#FIX-0082%20%E2%80%94%202026-10-21%20%E2%80%94%20Preserve%20a%20tested%20current-version%20checkpoint%20and%20schedule%20sequential%20fixes).

### Problem

With two configured workers but a no-task-branches policy allowing one editor,
the controller repeatedly selected dispatch while the dispatcher started nothing.
The scheduled wakeup actually began at 09:14:29 EDT, not the requested 01:55;
baseline cb02d02 and a clean tree were verified before implementation.

### What was wrong

Agent controller tick compared active workers with config.max_workers, while
dispatch used the lower effective app.worker_limit. Existing serial-repository
coverage established completion, not the wait decision while another task is ready.

### How it was fixed

agent/controller.py now uses app.worker_limit in tick as dispatch already does.
The real-repository regression holds one worker at a model barrier, leaves another
task ready, checks repeated wait decisions, then releases the worker and verifies
both tasks complete on the user's serial checkout. Updated the workflow guide
and current tracker; the wider OS concurrency audit remains open.

### Design principle enforced or reconstructed

Application scheduling and dispatch must agree on effective capacity. Git policy
and task readiness belong to the coding agent; no OS scheduler, grant or resource
limit was changed. Waiting preserves the running worker's finish path.

### Verification

The new regression failed before correction with dispatch instead of wait.
Afterward tests/test_in_place_repository.py and tests/test_regressions.py passed:
38 passed in 82.39 seconds. Documentation generation/check, affected-file Ruff
and patch whitespace checks passed. Reviewed adjacent repository/settings/boundary
guides; no interface/default/navigation change requires further edits. Earlier
history is preserved. Tests use disposable repositories and local transports;
no live provider, historical run mutation, migration or push occurred.

<a id="fix-0084"></a>
## FIX-0084 — 2026-10-21 — Retain cancelled development starts in accounting and allocation

Status: implemented; queue item 2 / OSAG-07.
Related history: [FIX-0041](#FIX-0041%20%E2%80%94%202026-10-19%20%E2%80%94%20Record%20remaining%20run-quality%20and%20generalization%20findings%20without%20calling%20them%20fixed), [FIX-0081](#FIX-0081%20%E2%80%94%202026-10-21%20%E2%80%94%20Reassess%20unfinished%20older%20backlog%20items%20against%20current%20implementation), [FIX-0083](#FIX-0083%20%E2%80%94%202026-10-21%20%E2%80%94%20Wait%20at%20the%20effective%20coding-worker%20capacity).

### Problem

Superseding a started task removed its historical start and specialist allocation,
allowing recovery churn to change both displayed work and subsequent role choice.

### What was wrong

Agent routing and senior inputs filtered by current cancellation state. Review
also removed every task being retired before calculating replacement allocation,
even when it had started. Pending quota reservations and executed history were
not distinguished. Prior lifecycle validation preserved valid records but did
not preserve their accounting meaning.

### How it was fixed

Dispatch atomically records started_at. Shared routing helpers retain those
starts, recognize legacy immutable :started specs, and exclude never-started
cancellations. Allocation includes pending reservations separately; reporting
counts only starts. Senior inputs expose started/reserved flags, and retiring
started tasks remain in allocation history. No OS storage schema was changed.
Updated workflow/budget/test guides and tracker status.

### Design principle enforced or reconstructed

Execution history survives later application disposition. Count distinct started
development tasks rather than resumes, and keep future reservations distinct
from executed work. Coding-agent policy owns these definitions; generic OS
records continue to provide atomicity without interpreting tasks.

### Verification

Both new timestamp/legacy-spec cases failed before correction. The final focused
setup, transition, pending-cancellation and agent-UI run passed 28 tests in 55.90
seconds. A complete scripted run parks and retires a started specialist, checks
the replacement is a worker, and verifies two starts after completion/replay.
Existing never-started cancellation and setup-exclusion coverage passed.
Documentation generation/check, changed-file Ruff and patch whitespace passed.
Reviewed inspection and runtime-boundary guides: interfaces remain unchanged.
No historical records were rewritten, live providers called or commits pushed.

<a id="fix-0085"></a>
## FIX-0085 — 2026-10-21 — Preserve caller grammar in generic output recovery

Status: implemented; queue item 3 / U05.
Related history: [FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0072](#FIX-0072%20%E2%80%94%202026-10-20%20%E2%80%94%20Align%20current%20OS%20and%20agent%20documentation%20with%20justified%20revisions), [FIX-0081](#FIX-0081%20%E2%80%94%202026-10-21%20%E2%80%94%20Reassess%20unfinished%20older%20backlog%20items%20against%20current%20implementation).

### Problem

An ordinary non-coding plain-text caller received OS cutoff-recovery instructions
requesting visible JSON despite retaining its own response protocol.

### What was wrong

The generalized OS recovery moved from the coding agent in FIX-0058 but retained
a JSON-specific phrase. Previous tests covered safety and coding responses, not
the generic feedback's effect on unrelated response grammars.

### How it was fixed

runtime/model_retries.py now requests bounded visible response content under the
same declared protocol. Added raw non-coding fixtures for plain text and JSON on
both bindings, including immutable failed attempts, replay and released admission.
Updated retry/boundary/settings guides, the revision ledger and current queue.

### Design principle enforced or reconstructed

OS assistance may adapt response size without choosing application grammar.
Callers retain semantic strategy; existing linked-intent, effect-certainty,
budget, reserve and context-remeasurement guards remain unchanged.

### Verification

All four new cases failed with the old wording. The final retry/output/context
run passed 88 tests in 20.91 seconds. Documentation generation/check, affected
Ruff and patch whitespace checks passed. No API/default/schema/navigation change
was needed; adjacent provider guides remain accurate. No live inference,
historical-state mutation, migration or push occurred. An unrelated edit in
next-iteration.md remains untouched and excluded from this commit.

<a id="fix-0086"></a>
## FIX-0086 — 2026-10-21 — Separate setup prerequisites from final product acceptance

Status: implemented; focused and full-suite verification passed.
Related history: [FIX-0019](#FIX-0019%20%E2%80%94%202026-10-18%20%E2%80%94%20Let%20the%20coding%20agent%20discover%20an%20omitted%20check%20command), [FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch), [FIX-0041](#FIX-0041%20%E2%80%94%202026-10-19%20%E2%80%94%20Record%20remaining%20run-quality%20and%20generalization%20findings%20without%20calling%20them%20fixed),
[FIX-0081](#FIX-0081%20%E2%80%94%202026-10-21%20%E2%80%94%20Reassess%20unfinished%20older%20backlog%20items%20against%20current%20implementation). Queue item 4 / older report item 3.

### Problem

A setup-discovered environment-only command could satisfy final acceptance even
when the requested product was absent. Distinct product checks were not selected
or run separately from prerequisite/task checks.

### What was wrong

The agent used one setup/checks selection for every phase. Successful execution
of a check was conflated with that check having authority to establish product
completion. The OS correctly retained evidence for the requested commands; the
missing purpose and acceptance policy belonged to the coding application.

### How it was fixed

AgentConfig adds top-level prerequisite_checks and acceptance_checks. Explicit
legacy checks stay combined task/final criteria unless overridden. The agent's
CheckSelection capability adds prerequisite/task/acceptance purpose, pins initial
discovery per purpose and refuses replacement of explicit criteria. Unlabelled
discovery defaults to task and never implicitly acquires final authority.
AgentServices selects setup, task and final criteria independently; senior
assignments cannot use prerequisite-only checks. Final completion refuses missing
criteria and runs only final checks against the reviewed tree. Updated prompts,
module/configuration/boundary guides and tracker. Generic OS Check, registry,
execution/evidence and publication contracts remain unchanged. Fresh state is
required for the changed application capability schema; no old runs are migrated.

### Design principle enforced or reconstructed

The agent chooses what checks mean and what proves the objective. The OS enforces
grants and faithfully binds execution evidence to source/environment identity.
Labels do not make weak checks meaningful; setup must choose real behavior tests.
Preserve explicit user configuration while preventing automatic promotion of
discovered prerequisites into completion authority.

### Verification

Both new regressions failed before correction: an environment-only selection and
a passing syntax check each allowed premature acceptance. The affected setup,
transition and real-repository suites passed 53 tests in 111.13 seconds after
correction, including explicit product failure before implementation and success
afterward, native check selection/replay and refusal to replace pinned commands.
Full suite: 359 passed, 2 environment skips in 343.56 seconds. The additional
brokered purpose-selection/sealing regression was added after collection and
passed separately (1 passed in 1.11 seconds). Full source/test Ruff, all five
example validations and documentation generation/check passed. The skips retain
the baseline Linux Node/npm limitations; frontend coverage was exercised in the
preceding baseline and will be rerun with the later UI work. No live providers, historical-state
mutation or push occurred. Existing unrelated next-iteration edits are excluded.

<a id="fix-0087"></a>
## FIX-0087 — 2026-10-21 — Record future learned routing and quota-aware task scheduling

ID correction (2026-10-21, FIX-0088): concurrent documentation assigned this
entry FIX-0085 after that ID was already allocated to output recovery. Only this
duplicate identifier/index was corrected to the next unused ID; its findings
and future proposals are preserved. This investigation is separate concurrent work.

Status: investigated; future proposals documented, no implementation changed.
Related history: [FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent), [FIX-0061](#FIX-0061%20%E2%80%94%202026-10-20%20%E2%80%94%20Research%20concurrent%20Claude%20requests%20for%20local%20inference%20simulation),
[FIX-0067](#FIX-0067%20%E2%80%94%202026-10-20%20%E2%80%94%20Trace%20coding-agent%20concurrency%20and%20OS%20admission%20ownership), [FIX-0083](#FIX-0083%20%E2%80%94%202026-10-21%20%E2%80%94%20Wait%20at%20the%20effective%20coding-worker%20capacity).
Proposals: learned routing (`development-docs/next-iteration.md#learned-agent-routing`) and
quota-aware scheduling (`development-docs/next-iteration.md#quota-aware-task-scheduler`).

### Problem

The user requested two ideas be retained for the next version, explicitly outside
the current version: a fine-tuned agent/settings router and a task scheduler
that submits or delays tasks according to task settings and cloud quotas.

### What was wrong

The future backlog did not capture these ideas. This was a documentation gap,
not evidence of a current runtime defect. Application selection and scheduling
policy must remain distinct from generic OS admission and execution mechanisms.

### How it was fixed

Added two dated proposals to next-iteration.md. Routing takes all agent
descriptions, available settings and the prompt, then selects an agent and its
settings. Scheduling considers all tasks, priority, fidelity, time sensitivity
and provider quota/reset windows, and requests task submission or timed deferral
through the OS. The user's five-hour/weekly Codex example is recorded as a
planning example, not a verified account entitlement. No implementation changed;
training, evaluation, timing, quota and safe interruption contracts remain open.

### Design principle enforced or reconstructed

Future proposals do not expand current-version requirements. Keep task meaning,
agent selection and scheduling policy above the OS; generic authority, resource
admission, timing and execution facts belong to OS mechanisms. Preserve support
for agents with no coding workflow and distinguish deferred starts from stopping
already-running work.

### Verification

Reviewed the future backlog, navigation, documentation maintenance, runtime
boundary, revision ledger and adjacent workflow/inference/provider guides.
Those guides and the current tracker need no edit because current behavior,
interfaces, settings and implementation scope are unchanged. Existing navigation
already owns and links the backlog; no file or feature leaf was added or moved.
Documentation generation/check and scoped whitespace checks passed under WSL.
No runtime tests or live providers were used for these documentation-only ideas.
Concurrent current-version fixes and their history entries are separate work.

<a id="fix-0088"></a>
## FIX-0088 — 2026-10-21 — Declare shared-check preparation owners before parallel dispatch

Status: implemented. Related: [FIX-0077](#FIX-0077%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20the%20first%20two-slot%20run%20and%20record%20recovery%2Fconcurrency%20findings), [FIX-0086](#FIX-0086%20%E2%80%94%202026-10-21%20%E2%80%94%20Separate%20setup%20prerequisites%20from%20final%20product%20acceptance)
and `docs/temporary/incidents/2026-10-20-two-slot-run-findings.md#run13-01`.

### Problem

Disjoint feature writers could require test discovery supplied only by another
worker's private candidate. Passing direct tests did not establish that the
configured shared runner exercised them.

### What was wrong

Planning received check names without commands/runner previews, and no explicit
shared-check preparation ownership contract. Scope isolation did not express this
dependency. Earlier Git isolation and check evidence fixes could not choose it.

### How it was fixed

AgentServices now prioritizes bounded manifest/check-argv source previews and
includes immutable check definitions in repository_context. Setup/senior prompts
require inspecting discovery, preparing it once or assigning one owner. The
agent-only SeniorProposal.check_preparations declaration names that owner; senior
validation refuses other users of the check without an explicit dependency,
using the existing bounded correction path. Existing keep-gated readiness supplies
the runtime order. Generic OS scheduling/check contracts and grants are unchanged.
Updated worker/workflow guides and tracker; configuration/setup/usage and boundary
guides were reviewed and need no new settings or OS instructions. No files moved.

Explicit history correction: concurrent future-proposal documentation reused
FIX-0085. Its identifier/index alone is corrected to FIX-0087 with a visible note;
its substantive text is retained. It was concurrent work, not this queue's fix.

### Design principle enforced or reconstructed

The coding agent owns dependency and verification policy. Private/unaccepted
infrastructure cannot be an implicit prerequisite. Grant isolation and OS command
success do not prove product behavior or test discovery. Model planning must still
identify preparation honestly; declarations cannot automatically prove arbitrary
runner semantics.

### Verification

Real-repository regression rejects an omitted runner dependency, observes the
actionable correction, accepts preparation before two separate worktrees start,
and verifies the configured runner executes both newly added tests after
integration. Affected repository/transition run: 29 passed and one final assertion
failed because history payloads live in artifacts, not record bodies; corrected
the assertion to inspect the actual model correction, then that regression passed
(1 passed, 6.19 seconds). Ruff and documentation generation/check passed; scoped
whitespace passed. No live model, historical-state mutation or push. Unrelated
next-iteration edits remain outside this commit.

<a id="fix-0089"></a>
## FIX-0089 — 2026-10-21 — Make explicit retained-source handoff actionable during planning

Status: implemented. Related: [FIX-0040](#FIX-0040%20%E2%80%94%202026-10-19%20%E2%80%94%20Work%20and%20integrate%20in%20the%20user%27s%20actual%20repository%20by%20default), [FIX-0060](#FIX-0060%20%E2%80%94%202026-10-20%20%E2%80%94%20Verify%20interrupted-source%20handoff%20and%20consecutive%20correction%20policy),
[FIX-0068](#FIX-0068%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20an%20interrupted%20native%20inventory%20repair%20and%20retained%20progress), [FIX-0077](#FIX-0077%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20the%20first%20two-slot%20run%20and%20record%20recovery%2Fconcurrency%20findings),
`docs/temporary/incidents/2026-10-20-two-slot-run-findings.md#run13-02`.

### Problem

Repeated replacement plans named private source in prose but left resume_from
unset; replacements therefore started from shared source without retained edits.
Legacy and in-place prompt paragraphs contradicted each other about uncertainty.

### What was wrong

Earlier coverage proved provider materialization only after manual selection.
Planning lacked actionable changed-path/conflict offers and pre-dispatch source
validation. The legacy provisional-uncertain rule leaked into in-place prompts.

### How it was fixed

RepositoryWorkspaces.source_offer reads retained private candidates or interrupted
snapshots and reports exact references, required grants, conflicts and availability.
Controller review supplies these offers; senior validation rejects unavailable
references and incomplete grants through its existing bounded correction path.
Actual creation retains its independent grant/conflict checks. Prompts require
explicit references and append the actual mode's publication rule; in-place
uncertain candidates remain private. No arbitrary multi-candidate recovery, new
Git tool, automatic reconstruction or OS interface is introduced. Updated primary
repository/worker guides, boundary and tracker. Setup/usage/settings were reviewed
and need no new configuration; navigation ownership is unchanged.

### Design principle enforced or reconstructed

Preservation is distinct from publication. The coding agent chooses source and
replacement scope; the OS enforces ordinary grants and execution certainty. A
planning preflight cannot authorize stale writes, so materialization rechecks the
current head. Unavailable reuse needs an actionable bounded correction or blocker.

### Verification

Affected in-place, agent and recovery suites: 38 passed in 104.57 seconds.
The two new senior-to-replacement cases correct unavailable references or missing
grants once, read the retained implementation through files.read, and complete
without reconstructing it or publishing the original uncertain report. Existing
interrupted-source grant/conflict refusal tests remain passing; added planning
offer assertions passed separately (2 passed, 2.27 seconds). Ruff, scoped
whitespace and documentation generation/check passed. No live provider, run-state
migration or push; unrelated next-iteration edits are excluded.

<a id="fix-0090"></a>
## FIX-0090 — 2026-10-21 — Separate inherited ancestry from accepted task contributions

Status: implemented. Related: [FIX-0068](#FIX-0068%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20an%20interrupted%20native%20inventory%20repair%20and%20retained%20progress), [FIX-0077](#FIX-0077%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20the%20first%20two-slot%20run%20and%20record%20recovery%2Fconcurrency%20findings),
`docs/temporary/incidents/2026-10-20-two-slot-run-findings.md#run13-06`.

### Problem

An untouched or dirty interrupted worker inherited an integrated HEAD and was
labelled merged:true despite contributing no accepted source. Private, empty and
accepted work could not be distinguished from ancestry alone.

### What was wrong

The coding summary called merge-base ancestry merged and counted it as finished
work. Prior publication safety was correct but did not validate this projection.

### How it was fixed

Repository summaries replace merged with explicit tip/candidate ancestry, dirty
changes, code location, report/review, contribution paths and publication facts.
Publication requires matching report, generic receipt and coding integration
record. Accepted contribution additionally needs keep, current ancestry and a
nonempty candidate delta. Deterministic messages report these distinctions and
inspection needs. The UI renders them separately and labels legacy summaries as
ancestry-only/unverified. Historical records and source are not rewritten.
Updated repository/inspection/boundary guides and tracker. Archive/results/setup
and settings references were reviewed; format-v2 snapshots, commands and settings
are unchanged, so no edits/navigation changes were needed there.

### Design principle enforced or reconstructed

The agent owns Git meaning and task acceptance projections. An inherited commit,
source delta, recorded publication, senior acceptance and product completion are
separate facts. Read-only inspection must preserve that distinction.

### Verification

Five new real-Git cases passed: untouched inherited tip, dirty interrupted source,
private failed candidate, accepted nonempty change and published empty change.
Affected repository/UI projection suites: 38 passed in 79.97 seconds. Windows
Node frontend: 15/15 passed, including cautious legacy rendering. Ruff, scoped
whitespace and native documentation generation/check passed. No live provider,
historical-state rewrite or push; concurrent next-iteration edits are excluded.

<a id="fix-0091"></a>
## FIX-0091 — 2026-10-21 — Inspect retained original and effective OS context with provenance

Status: implemented. Related: [FIX-0037](#FIX-0037%20%E2%80%94%202026-10-19%20%E2%80%94%20Separate%20OS%20monitoring%20from%20agent%20task%20and%20review%20history), [FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification),
[FIX-0062](#FIX-0062%20%E2%80%94%202026-10-20%20%E2%80%94%20Inspect%20UI%20memory%20visibility%20and%20propose%20an%20OS%20context%20drawer), [FIX-0070](#FIX-0070%20%E2%80%94%202026-10-20%20%E2%80%94%20Measure%20historical%20memory%20pressure%20and%20OS%20context%20interventions),
MEM-01 (`docs/temporary/incidents/2026-10-20-context-inspector-design.md#os-memory-context-inspector`).

### Problem

The OS exposed no dedicated invocation-context inspector. Node prompts normally
showed original parts and could be silently overridden by native transport text,
even when OS preparation had omitted or summarized input. Newer compaction calls
and retries made a newest-effect heuristic misleading.

### What was wrong

Viewer joins predated context preparation and explicit retry relationships.
Runtime context tests protected originals but did not validate inspection parity.
This was a visibility gap, not canonical-memory loss or a missing memory store.

### How it was fixed

ui_os projects small artifact-free context, retry, outcome and helper metadata.
ui-monitor adds Memory / context from process/model-operation drawers, explicit
attempt selection, transitive same-process retry grouping with cycle/missing-chain
diagnostics, outstanding/outcome selection and separate compaction helpers.
Shared live/saved readers fetch exact effect/prepared/receipt records independently;
embedded matching receipts identify effective views, with explicit original fallback.
Ordered parts, trust, required/compactable flags, omissions, opaque references,
summary/source provenance and byte metrics remain inspectable. Full artifact text
loads on demand. Submission/uncertainty are separately labelled. Generation and
source-identity guards discard stale detail/content/error reads after navigation.

snapshots.detail follows model retry provenance, labels original/effective origin
and selected attempt, retains original messages separately and treats native
messages as observed transport evidence. Missing artifact blocks no longer hide
all node evidence. Live node details, manual Save and archives share this code.
Schema version 2, existing endpoints, validation/host checks and runtime/context
policy are unchanged. No canonical memory manager, agent convention or OS scheduler
was added. Updated README, UI/inspection/context guides, runtime boundary and tracker.
Reviewed settings/setup/archive guides: no new settings, storage or commands.
No files/features moved, so authored navigation remains current.

### Design principle enforced or reconstructed

The OS faithfully inspects retained explicit input and transformations; the agent
owns canonical memory and meaning. Prepared size is not submission, a dispatch
marker is not remote receipt, and neither proves termination or hidden state.
Historical records remain immutable; absent or inconsistent evidence stays visible.

### Verification

Affected UI, OS/agent projection, context, retry and history suites: 115 passed in
58.43 seconds. Windows Node frontend: 19/19 passed. Coverage includes nested
transport/output retries, malformed/cyclic/cross-process provenance, helpers,
omission pairs, prepared/original origin, lazy literal long text, overflow/no
prepared view, unsubmitted/unknown states, unchanged-checkpoint refresh, absent
records, offline saved data and stale responses after close/Back/selection/run/
snapshot changes. Missing prompt artifacts remain local errors. Ruff, scoped
whitespace and native documentation generation/check passed.

A local non-coding fixture without Git/coding records or checkpoints was inspected
through the browser in live and saved JSON modes:
effective summary, receipt/provenance, original Unicode and literal markup were
visible. The disposable loopback server/tab were closed; no provider was contacted.

<a id="fix-0092"></a>
## FIX-0092 — 2026-10-21 — Add an invocation-only remote Haiku simulation preset

Status: implemented. Related: [FIX-0061](#FIX-0061%20%E2%80%94%202026-10-20%20%E2%80%94%20Research%20concurrent%20Claude%20requests%20for%20local%20inference%20simulation), [FIX-0074](#FIX-0074%20%E2%80%94%202026-10-20%20%E2%80%94%20Confirm%20the%20current%20UI%20setting%20for%20two%20Claude%20requests),
[FIX-0075](#FIX-0075%20%E2%80%94%202026-10-20%20%E2%80%94%20Raise%20Haiku%20generation%20and%20OS%20output%20limits%20to%2032k), [FIX-0083](#FIX-0083%20%E2%80%94%202026-10-21%20%E2%80%94%20Wait%20at%20the%20effective%20coding-worker%20capacity),
SIM-01 (`docs/temporary/incidents/2026-10-21-inference-simulation.md#sim-batch-ui`).

### Problem

Testing N overlapping local-stand-in requests required custom JSON/environment
changes. The legacy capacity environment setting changed inference slots only,
not worker capacity, and could undo an explicit selection during revalidation.

### What was wrong

The UI lacked invocation-scoped orchestration of full provider settings, workers
and aggregate context reservations. RuntimeConfig.system revalidated against the
ambient environment instead of providing a view of resolved values. Earlier
provider/admission fixes did not supply this coding UI launch policy.

### How it was fixed

UI-only --sim-batch N validates 1..16 and flows through serve/TestUI. The coding
settings module shares one complete Haiku endpoint factory and applies a pure
validated overlay: worker/local binding, N workers/slots, and reservation at least
N maximum contexts. Complete custom Anthropic fields and other role/provider
settings survive; other local protocols visibly select the full Haiku preset.
No per-call limit, budget, finishing reserve, grant or Git ordering is weakened.

Generic validation context can skip only the legacy capacity environment overlay;
base loading, merged UI validation and resolved system views preserve that choice.
No simulation setting is serialized and os.environ/default files are unchanged.
New runs save effective config; imported history/pins are read unchanged. Opening
the UI makes no billed call. Start checks a nonempty referenced credential and
retains sanitized failures through the normal startup/export path. Launch/UI
labels identify remote model, limits and task-readiness dependence. Generic
admission and Anthropic framing/retry semantics remain unchanged.

Updated README, tester/setup/launch/CLI/configuration guides, settings/UI/CLI
module docs, central settings/boundary references and tracker. Added
test_sim_batch.py to tests/README.md and JSON navigation, regenerated HTML.
Reviewed recovery/archive docs; existing exact-config/pin and read-only history
rules still apply, with conflicting ambient overrides addressed in tester docs.

### Design principle enforced or reconstructed

Provider simulation and coding task readiness belong to the application. The OS
enforces generic slots, context reservations, evidence and execution certainty.
Concurrent remote calls approximate admission/refill, not GPU batching or KV
performance. Invocation preferences cannot silently alter later launches or old runs.

### Verification

Affected simulation/UI/credential/Anthropic/endpoint/context suites: 116 passed in
58.89 seconds. Additional simulation/navigation run (including imported-history
immutability and persisted-config validation) passed 50 tests in 11.37 seconds.
One/two-slot blocking transports prove overlap limits, independent histories and
immediate refill while another slot remains held. A normal two-assignment coding
run completes through the real Anthropic adapter, and effective settings survive
Start/export. CLI 1/2/16, invalid inputs, separate launches, custom/grouped
endpoints, absent/stale/malformed ambient settings, missing/blank credentials
and sanitized 401/404/429 startup errors are covered. Full Ruff, scoped whitespace
and documentation generation/check passed (257 files, 116 leaves). Final broad
integration verification follows the per-fix commit.
Official [Haiku documentation](https://platform.claude.com/docs/en/models/haiku-5-5/overview)
was rechecked. With existing backend credentials, a read-only Models API request
returned 200 and the exact selected ID. Two concurrently issued live requests,
each capped at 16 output tokens, completed (22 and 20 total tokens respectively).
This is bounded provider readiness evidence, not a performance benchmark.

An initial test scaffold incorrectly used the default ignored state path. Its
new creation times and absence of app/effect/report history were verified; only
those new files/directories were retained under the ignored inspector fixture.
Tests now use disposable state throughout. No historical run was modified.

<a id="fix-0093"></a>
## FIX-0093 — 2026-10-21 — Verify and close the nine-item current-version implementation queue

Status: verified and complete; this closing pass changes documentation only.
Related: [FIX-0082](#FIX-0082%20%E2%80%94%202026-10-21%20%E2%80%94%20Preserve%20a%20tested%20current-version%20checkpoint%20and%20schedule%20sequential%20fixes), authorized queue (`docs/temporary/incidents/2026-10-21-completed-implementation-queue.md#authorized-implementation-queue`)
and the implementation entries below.

### Problem

The authorized fixes needed integrated regression verification, preservation of
earlier history, distinct ownership and a closed one-time schedule after completion.

### What was wrong

Per-fix checks alone did not establish that all nine changes worked together.
The heartbeat was still marked active after its single occurrence. No new runtime
defect was found in the closing verification pass.

### How it was fixed

Verified the existing baseline cb02d02704136be0293c4f69f4b7b5a28ab6ff97 on
codex/simple-os-v1, then implemented in the authorized order. Each implementation
received its own regression, related documentation, history entry and local commit:

| Queue item | Commit | Owning layer / implementation record |
| --- | --- | --- |
| Effective worker limit | d2d48aa | Agent control flow, [FIX-0083](#FIX-0083%20%E2%80%94%202026-10-21%20%E2%80%94%20Wait%20at%20the%20effective%20coding-worker%20capacity) |
| OSAG-07 historical starts | 0ea4750 | Agent allocation/accounting, [FIX-0084](#FIX-0084%20%E2%80%94%202026-10-21%20%E2%80%94%20Retain%20cancelled%20development%20starts%20in%20accounting%20and%20allocation) |
| U05 output feedback | ac08fb2 | Generic OS recovery, [FIX-0085](#FIX-0085%20%E2%80%94%202026-10-21%20%E2%80%94%20Preserve%20caller%20grammar%20in%20generic%20output%20recovery) |
| Separate check purposes | 82c4e8c | Agent check/acceptance policy, [FIX-0086](#FIX-0086%20%E2%80%94%202026-10-21%20%E2%80%94%20Separate%20setup%20prerequisites%20from%20final%20product%20acceptance) |
| RUN13-01 prerequisites | 06a21b6 | Agent planning/dependencies, [FIX-0088](#FIX-0088%20%E2%80%94%202026-10-21%20%E2%80%94%20Declare%20shared-check%20preparation%20owners%20before%20parallel%20dispatch) |
| RUN13-02 source handoff | 9a21e17 | Agent source/grant planning, [FIX-0089](#FIX-0089%20%E2%80%94%202026-10-21%20%E2%80%94%20Make%20explicit%20retained-source%20handoff%20actionable%20during%20planning) |
| RUN13-06 contribution facts | cd9ccd8 | Agent repository/UI projection, [FIX-0090](#FIX-0090%20%E2%80%94%202026-10-21%20%E2%80%94%20Separate%20inherited%20ancestry%20from%20accepted%20task%20contributions) |
| MEM-01 inspector | 1810e5d | Read-only OS inspection, [FIX-0091](#FIX-0091%20%E2%80%94%202026-10-21%20%E2%80%94%20Inspect%20retained%20original%20and%20effective%20OS%20context%20with%20provenance) |
| SIM-01 launch preset | aa7140b | Agent CLI/UI policy; generic resolved validation, [FIX-0092](#FIX-0092%20%E2%80%94%202026-10-21%20%E2%80%94%20Add%20an%20invocation-only%20remote%20Haiku%20simulation%20preset) |

Actual wakeup/start clock was 09:14:29 EDT (13:14:29 UTC), after the requested
01:55:00 EDT. No exact-time start is claimed. After verification, the native
automation tool disabled implement-verified-fixes-at-1-55-a-m with status PAUSED;
the saved status was confirmed by 10:34:18 EDT (14:34:18 UTC). No repeat run should
reapply this queue. Updated the durable queue status; no implementation changed
in this closing pass. Adjacent module/setup/usage/settings/design documents were
updated per fix and reviewed again; no further interface/navigation edits needed.

### Design principle enforced or reconstructed

Keep Git workflow, dependencies, grammar, canonical memory and acceptance in the
agent. Keep generic grants, execution certainty, resource bounds, immutable
evidence, optional context preparation and faithful inspection in the OS.
Evidence must distinguish prior tests, current checks, live readiness and limits.
Preserve old fixes and user work instead of hiding regressions or changing scope.

### Verification

Final native WSL .venv-linux suite: 401 passed, 2 skipped in 379.01 seconds.
The two baseline environment skips remain: native Node/npm housekeeping and the
Node 18+ frontend wrapper. Windows Node independently passed all 19 frontend
tests. Full src/tests/scripts Ruff passed. All five example configs validated.
Documentation generation/check passed for 257 files and 116 leaves. The complete
baseline-to-implementation diff passed Git whitespace checks. The five pre-existing
EOF findings recorded in FIX-0082 were preserved, not silently cleaned up.

A direct comparison confirmed all baseline FIX text and entries unchanged after
removing only new index rows/appended entries; current IDs are unique. FIX-0088
explicitly documents the concurrent new duplicate-ID correction, preserving that
entry's findings. The nine commits were inspected in sequence. The unrelated
development-docs/next-iteration.md working-tree edit remains unstaged and untouched.

MEM-01 also received local live/saved browser inspection; SIM-01 received the
bounded live Models API/two-request readiness check recorded in FIX-0092. No
live end-to-end Codex project run or GPU-performance claim is made. No historical
run migration, new thread, parallel agent work, branch cleanup, push, MEM-02,
RUN13-04 optimization or wider CONC-01 audit was performed.

<a id="fix-0094"></a>
## FIX-0094 — 2026-10-21 — Recheck queue documentation and correct missed overview/settings references

Status: documentation corrected; no implementation changed.
Related: [FIX-0085](#FIX-0085%20%E2%80%94%202026-10-21%20%E2%80%94%20Preserve%20caller%20grammar%20in%20generic%20output%20recovery), [FIX-0086](#FIX-0086%20%E2%80%94%202026-10-21%20%E2%80%94%20Separate%20setup%20prerequisites%20from%20final%20product%20acceptance), [FIX-0093](#FIX-0093%20%E2%80%94%202026-10-21%20%E2%80%94%20Verify%20and%20close%20the%20nine-item%20current-version%20implementation%20queue).

### Problem

The user requested a fresh check that all related documentation, including the
fix history, was updated properly after the nine-item implementation queue.

### What was wrong

All nine implementation entries had the required explanation, ownership and
verification sections, and the primary guides/navigation were updated. However,
the simplified OS overview still described U05's JSON-specific wording as open,
and the central settings reference omitted prerequisite_checks/acceptance_checks
from its coding-field inventory. The design overviews also needed the explicit
check-purpose distinction and provider-correct acceptance-view wording. Link/
inventory checks cannot detect these semantic omissions. This corrects the
overbroad documentation-completeness conclusion in FIX-0093; its historical
verification record and every earlier fix entry remain unchanged.

### How it was fixed

Updated simplified-os/README.md to mark U05 resolved by FIX-0085. Completed the
agent-owned check selection inventory/defaults in simplified-os/AGENT_SETTINGS.md,
including explicit legacy fallback, purpose discovery/sealing and no implicit
promotion of discovered task checks. Aligned the current acceptance descriptions
in simplified-os/README.md and langgraph-agent/README.md with FIX-0086 and the
actual provider views. Dated notes explain these corrections. No frozen diagram,
wire schema, implementation, configuration or historical run changed.

Rechecked all nine changed implementation features through file-tree.json and
their primary module guides. Setup/usage, runtime boundary, current tracker and
other affected module guides already cover the new behavior and need no further
edits. Historical investigation/design proposals remain labelled as historical;
they are not silently rewritten into new implementation claims. Existing files
remain at the same navigation paths; regenerated/checkable HTML stays current.

### Design principle enforced or reconstructed

Documentation correctness includes semantic consistency, not only valid links.
Generic OS commands/evidence do not acquire coding check-purpose or acceptance
policy. Correct current references explicitly while preserving prior fix history
and distinguishing this documentation audit from implementation verification.

### Verification

Fresh documentation generation and --check passed for 257 files and 116 leaves;
all 20 documentation-tool tests passed in 0.26 seconds. Scoped Git whitespace
checks passed. Direct comparison confirmed every earlier FIX entry/text remains
unchanged and all 94 IDs are unique. No runtime tests or live providers were run
for these prose-only corrections; FIX-0093 retains the earlier 401-pass
implementation verification rather than claiming it as new work. The unrelated
next-iteration.md edit remains outside this commit.

<a id="fix-0095"></a>
## FIX-0095 — 2026-10-21 — Propose optional local-inference latency and fault simulation

Status: investigated; proposal only, no implementation or configuration changed.
Related history: [FIX-0061](#FIX-0061%20%E2%80%94%202026-10-20%20%E2%80%94%20Research%20concurrent%20Claude%20requests%20for%20local%20inference%20simulation), [FIX-0063](#FIX-0063%20%E2%80%94%202026-10-20%20%E2%80%94%20Design%20a%20launch-scoped%20UI%20batch%20simulation%20flag),
[FIX-0092](#FIX-0092%20%E2%80%94%202026-10-21%20%E2%80%94%20Add%20an%20invocation-only%20remote%20Haiku%20simulation%20preset), [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries), [FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances).

### Problem

The user finds the Haiku local-inference stand-in too fast and reliable and asks
for three selectable modes: normal, normal and buggy, and slow and buggy, with
TPS, batch capacity and bug rate selected before a run. Implementation is
explicitly deferred.

### What was wrong

The existing invocation-only preset changes worker/slot/context capacity but does
not pace inference or inject faults. HTTPInference sends non-streaming generation
requests and buffers response bytes. Concurrent Haiku calls alone do not model
shared local decoding throughput, variable latency or an intermittently unavailable
server. This is a simulation-fidelity limitation, not a newly established defect
in real local inference or evidence for any particular hardware failure rate.

### How it was fixed

No executable implementation, tests, launch settings or defaults changed. Proposed:

- Normal: preserve the existing provider, latency, concurrency and recovery behavior.
- Normal and buggy: preserve speed, adding configurable fault injection; suggested
  initial bug rate 5% per new inference attempt, an illustrative testing preset.
- Slow and buggy: require positive TPS, batch capacity and a 0..100% bug rate before
  Start; suggested initial values 30 TPS, batch 2 and 5%. Explain that TPS is total
  shared output throughput, not TPS multiplied by batch. Reuse the existing batch
  capacity range/worker-slot-reservation overlay without overriding Git readiness.
- Add an application-installed opt-in provider decorator or simulator transport,
  selected by CLI/UI bootstrap. Keep Haiku choices and simulation scheduling out
  of ordinary OS admission and coding planning. Decorate only the selected local
  lane; actual inference remains remote, with senior/cloud behavior preserved.
- Pace completion using actual output-token usage and an explicit estimated fallback,
  with configurable prefill/startup latency and bounded speed jitter. Target duration
  has a lower bound of startup/prefill plus output_tokens / assigned_TPS, and can
  never beat the actual provider. Share aggregate TPS among active generations,
  reallocating it as requests finish; hold inference capacity until simulated
  completion. Batch 2 at total 30 TPS means approximately 15 TPS each while both
  decode, returning to 30 when one finishes. These are model assumptions, not a
  claim to reproduce GPU continuous batching, KV use or hardware performance.
- The current buffered path can delay delivery and display synthetic progress;
  real incremental token display would require a separate streaming change.
  Use cancellable asynchronous timing, with no sleeping while holding storage locks.
  Keep provider network timeout separate from simulated completion and original
  run deadlines. At 30 TPS, 6000 output tokens take about 200 seconds before
  startup/queuing, exceeding the current 180-second endpoint timeout; merely
  wrapping the existing timeout with a sleep would create unintended failures.
- Choose a weighted fault mix: temporary server unavailable/queue rejection,
  empty or malformed response, and confirmed incomplete output. Add occasional
  endpoint-wide crash/restart episodes with a bounded cooldown so correlated
  failures can survive a retry. Define bug rate as the probability that an eligible
  new attempt starts an incident while healthy; cooldown failures are additional
  consequences, shown separately. Specify fault stage and scope explicitly.
- Inject through existing normalized provider/output outcomes so bounded retries,
  output recovery, budgets and escalation are exercised normally. Do not modify
  files, grants or successful tool results to fabricate bugs. Never execute partial
  output or claim unknown remote work has stopped. Default crash simulation can
  reject before submission; true mid-flight uncertainty is an advanced scenario.
- Record a seed and each operation/attempt's durable fault decision, timing and
  simulator version, distinguishing synthetic evidence from real provider facts.
  Replay uses retained decisions and results; real new retries get new decisions.
  Keep actual API usage/cost even when a received response is discarded or cut off.
  Persist run simulation metadata for inspection/pinning without making it a
  default for later launches or rewriting historical runs.

Reviewed inference/settings/UI/CLI module guides, provider/launch usage, onboarding,
SIM-01 and the runtime boundary. They describe current behavior correctly and need
no edit for an unimplemented proposal. No file/feature paths moved or appeared;
JSON navigation is unchanged. This history entry is the durable design record.

### Design principle enforced or reconstructed

The application selects the test environment; the simulated provider models its
service behavior. The OS retains generic admission, authority, budgets, immutable
outcomes, bounded recovery and execution certainty. Simulation must not become
coding policy or disguise remote inference as measured local performance.

### Verification

Read the existing preset, HTTP buffering/admission/error paths, related fix entries
and primary documentation. No live provider calls, benchmarks or runtime tests
were run. Planned implementation checks: normal-mode parity; shared TPS and refill;
seeded faults with durable replay; retry/cooldown exhaustion; cancellation/deadlines;
real usage versus simulated output; launch isolation and saved-run compatibility.
Documentation generation and --check were attempted using Windows Python with
process-scoped Git safe-directory configuration (no global setting changed). Both
are blocked by four pre-existing Windows-mapped Zone.Identifier paths reported
as uncovered inventory. Native WSL execution is unavailable (E_ACCESSDENIED).
No unrelated files were removed or added to navigation to hide that mismatch.
Verified prior history byte preservation when appending, unique IDs and the five
required entry sections; added-entry whitespace verification passed.

<a id="fix-0096"></a>
## FIX-0096 — 2026-10-21 — Add opt-in shared-TPS and fault simulation without changing normal launches

Status: implemented; final verification results follow below.
Related: [FIX-0095](#FIX-0095%20%E2%80%94%202026-10-21%20%E2%80%94%20Propose%20optional%20local-inference%20latency%20and%20fault%20simulation), [FIX-0092](#FIX-0092%20%E2%80%94%202026-10-21%20%E2%80%94%20Add%20an%20invocation-only%20remote%20Haiku%20simulation%20preset), [FIX-0061](#FIX-0061%20%E2%80%94%202026-10-20%20%E2%80%94%20Research%20concurrent%20Claude%20requests%20for%20local%20inference%20simulation),
[FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries), [FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances),
SIM-02 (`docs/temporary/incidents/2026-10-21-inference-simulation.md#sim-inference-ui`).

### Problem

The user authorized implementation of the three-mode proposal, requiring complete
documentation and unchanged behavior when simulation is not enabled. Existing
--sim-batch controls concurrency only; Haiku remained too fast and reliable for
local-serving stress tests.

### What was wrong

The existing application preset deliberately models admission/refill, not latency
or faults. Pacing inside the ordinary 180-second model timeout would introduce
unintended timeouts, and treating cancelled artificial waits as lost remote work
would retain uncertain ownership even after a real response. These are new service
simulation requirements, not a recurrence of the earlier concurrency defect.

### How it was fixed

Added UI-only --sim-inference with hidden-by-default per-run controls: normal,
normal and buggy, slow and buggy; TPS, batch, bug percentage, optional seed and
advanced startup/prompt/jitter/stall/restart timing. Default active selection is
30 shared TPS, batch 2, 5%. Normal uses the original AgentConfig/client/payload;
no default schema/settings field, config pin, environment or historic state changes.

agent/inference_simulation.py owns a separate optional SimulationAgentConfig,
complete Haiku overlay, shared virtual decoder and version/identity-seeded faults.
Explicit saved simulated configs reload their resolved capacity and reinstall the
adapter in CLI execute; later ordinary launches do not inherit them. Custom
Anthropic fields and default cloud seniors survive; roles already bound local
share that lane. Active selected batch overrides --sim-batch; normal retains it.

The adapter emits existing ProviderError/ModelResponseError/IncompleteGeneration
outcomes, exercising bounded OS retry/output adaptation. Preflight unavailable/
restart makes no provider submission. Restart cooldowns affect subsequent attempts,
while actual in-flight work can complete. Output failures preserve actual usage and
retain a full diagnostic response artifact; partial output never executes. Durable
decisions/progress and simulator-version/settings pins distinguish selected/applied
faults from real provider failures. Replay uses immutable OS outcomes, with no new
fault draw, delay or remote call. Live/saved UI shows settings/seed, incidents and
last recorded virtual progress separately from actual cost and generic queue state.

Generic raw HTTP subclasses can implement generate_operation with full request
identity/prepared input under normal OS guards and the original deadline. Only
this opt-in path uses terminal_call to retrieve cancellation outcomes; the adapter
owns the separate network timeout. A focused Python 3.10 cancellation regression
caught wait_for dropping a child's terminal exception during parent cancellation;
explicit cancellation/retrieval fixes this for the new path without changing
ordinary HTTP/native dispatch. Artificial-wait cancellation after terminal evidence
settles as a known nonretryable failure; live provider interruption remains unknown.

Updated owning simulator/CLI/UI/settings/kernel/inference guides; README, setup,
tester/launch/UI/CLI/configuration usage; architecture/runtime boundary and central
settings reference; SIM-02, tests index and JSON/HTML navigation. New concise primary
module and usage guides cover controls, field bounds, record schema and limits.
Reviewed provider/auth, budget, recovery/retry, archive/export, agent services,
context and frozen design docs: existing interfaces/guarantees remain valid, with
new settings/limits/recovery documented in the linked simulator/current references.
No edits there were necessary. Earlier proposal/history/SIM-01 text stays historical.
The unrelated next-iteration.md edit is excluded; no commit or push was requested.

### Design principle enforced or reconstructed

The application chooses the test environment; the provider adapter owns service
simulation. The OS keeps generic admission, grants, budgets, immutable outcomes,
completion safety, bounded recovery and execution certainty. No Haiku-specific
scheduler, Git/task policy or canonical-memory convention enters the kernel.
Buffered virtual timing is not measured GPU/KV performance or model-quality
simulation. Coordinator loss stays conservatively uncertain despite diagnostic
simulator receipts; they do not authorize automatic reconciliation or re-execution.

### Verification

Native WSL affected suites passed 191 tests in 83.58 seconds, including complete
coding runs with/without the installed simulator. The full suite then passed
443 tests, two environment skips, in 388.22 seconds. Skips remain the baseline
native Linux Node/npm housekeeping and Node 18+ frontend wrapper (Linux has older
Node); Windows Node separately passed all 22 frontend checks, including the final
progress-panel placement. No ordinary provider/config path was changed afterward.

Final review added one known-terminal-rejection/cancellation race and a narrow
adapter correction; the final simulator suite passed all 43 cases in 19.32 seconds.
This focused run follows that correction; the 443-pass full run predates it and is
not claimed as a second full verification of the final adapter. Coverage includes
no-flag/normal canonical-config parity, legacy flags, environment/launch isolation,
field validation, shared TPS/refill, preflight versus received faults, actual usage,
retry/output-recovery exhaustion, persisted replay across restart, original deadlines,
known completion/cancellation versus live uncertainty, saved settings/history and
real coding execute/bootstrap. Original default HTTP/native paths retain the earlier
full-suite coverage and their source behavior.

Full src/tests/scripts Ruff passed. Five example configs validated. Documentation
generation and --check passed natively for 261 files and 118 leaves, with no Windows
Zone.Identifier workaround or inventory changes outside the new feature. Scoped Git
whitespace and new-file whitespace checks passed; existing history preservation and
unique stable IDs were checked. The ordinary and flagged launch screens were visually
inspected in temporary loopback fixtures; the controls were absent in normal launch
and displayed the three modes/defaults in the flagged launch. No run was started;
temporary servers and browser tabs were closed. No provider call, hardware benchmark,
old-state migration, commit or push was performed. Haiku quality, GPU/KV behavior and
exact concurrent timing remain outside this buffered simulation's claims.
No live provider request or hardware benchmark is part of this task.

<a id="fix-0097"></a>
## FIX-0097 — 2026-10-21 — Recover the exact saved Minecraft test prompt

Status: investigated; no implementation changed.
Related history: [FIX-0077](#FIX-0077%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20the%20first%20two-slot%20run%20and%20record%20recovery%2Fconcurrency%20findings).

### Problem

The user requested the exact Minecraft test prompt, rather than a summary of
the game's requirements.

### What was wrong

The run analysis describes the objective but does not reproduce its original
wording. The authoritative evidence for this lookup is the saved application's
config.json objective, not a worker's derived assignment or later interpretation.
No runtime defect was established.

### How it was fixed

Read the saved configurations under .polyinference/ui/runs. All eleven matching
Minecraft game objectives agree, including v13 run a1859f8644a5. Preserved the
original capitalization, spelling and punctuation in the answer:

```text
build me minecraft in 2d. You should implement all features they have until 2020, given that the feature works in 2d. THere should be save/load feature for the world(s) along with your progress. The game itself should have very similiar design to the actual minecraft game, but the menu/other-stuff you should design your own. You are to create a git repo, create a branch called pi-dev, and use that as your working main branch
```

No implementation, saved run or configuration changed. Reviewed the investigation
index, v13 analysis, onboarding and documentation-maintenance/module guides;
their existing behavior descriptions remain accurate and need no edit. No file
or navigation path was added or moved; JSON navigation remains unchanged.

### Design principle enforced or reconstructed

Quote retained user input exactly and distinguish it from agent interpretations.
Reading historical evidence does not authorize executing the quoted objective
or changing the application, OS or saved run.

### Verification

Parsed all twelve saved configurations whose repository names contain minecraft:
eleven contain the identical game prompt; the remaining v8-labelled configuration
contains an unrelated fix-history request and was excluded from that comparison.
No game, provider request or runtime test was run. Exact case-sensitive comparison
confirmed the recorded quote matches v13's saved objective; all 97 fix IDs are
unique and this entry contains the five required sections. Windows Python
documentation generation and --check both failed on the four pre-existing
Windows-mapped Zone.Identifier inventory paths already recorded in FIX-0095.
Native WSL execution returned E_ACCESSDENIED. No unrelated metadata or navigation
was changed to conceal that environment limitation; other working-tree changes
are not this lookup's work.

<a id="fix-0098"></a>
## FIX-0098 — 2026-10-21 — Confirm automatic project documentation instructions and their limits

Status: investigated; no implementation changed.
Related history: [FIX-0004](#FIX-0004%20%E2%80%94%202026-10-19%20%E2%80%94%20Require%20agents%20to%20read%20and%20maintain%20a%20durable%20fix%20history), [FIX-0080](#FIX-0080%20%E2%80%94%202026-10-20%20%E2%80%94%20Add%20concise%20module%20docs%20and%20a%20complete%20human%2Fagent%20navigation%20tree),
[FIX-0094](#FIX-0094%20%E2%80%94%202026-10-21%20%E2%80%94%20Recheck%20queue%20documentation%20and%20correct%20missed%20overview%2Fsettings%20references), [FIX-0097](#FIX-0097%20%E2%80%94%202026-10-21%20%E2%80%94%20Recover%20the%20exact%20saved%20Minecraft%20test%20prompt).

### Problem

The user asked whether project agents automatically receive rules specifying
which documentation to write or update after implementation.

### What was wrong

No missing instruction was established. The distinction needing clarification
was between automatically supplied project guidance, an agent following it,
and structural checks proving documentation is complete and accurate.

### How it was fixed

Confirmed root `AGENTS.md` was supplied to this Codex chat as
project instructions. It requires affected module/setup/usage/configuration/
design/issue documentation, navigation and this history to be maintained in
the same task, adjacent-doc review with reasons for no edits, and actual checks
in the handoff. Delegation must carry the reading/reporting requirements.
Maintenance (`docs/maintenance.md`) and
onboarding (`dev-readme.md`) provide the detailed completion rules.

The [official instruction-loading guide](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
confirms Codex discovers AGENTS.md guidance at run startup. This is persistent
project guidance, not a universal system prompt for every agent product.
Other harnesses need to load or otherwise receive it. Instructions do not
by themselves prove compliance. The [CI workflow](../.github/workflows/docs.yml)
runs the navigation check on push/PR; it checks coverage, ownership, paths,
links, reachability and generated HTML, not semantic accuracy or automatic
writing of the required prose.

No implementation or instruction changed. Reviewed AGENTS.md, maintenance,
onboarding, documentation/development indexes, the documentation module guide,
JSON navigation, checker and CI workflow: their existing descriptions cover
these rules and need no edit. No file appeared or moved; navigation is unchanged.

### Design principle enforced or reconstructed

Keep maintenance obligations discoverable through persistent project guidance.
Distinguish instruction delivery, agent compliance and machine-verifiable
structure; accurate prose still requires review. Repository maintenance belongs
to developer tooling and does not impose coding workflow on the runtime OS.

### Verification

Read the current project instructions, related history, owning documentation,
checker/CI paths and fetched official OpenAI documentation. Windows Python
`python scripts/project_docs.py` and `python scripts/project_docs.py --check`
both exited 1 on the same four pre-existing Windows-mapped Zone.Identifier
inventory paths recorded in FIX-0095/FIX-0097. No unrelated metadata or
navigation was altered to conceal that limitation. Checked unique history IDs,
the five required sections, added-text whitespace and byte preservation of all
prior history. No runtime tests, provider calls or alternative-harness startup
were run; other working-tree changes are not this investigation's work.

<a id="fix-0099"></a>
## FIX-0099 — 2026-10-21 — Create a source-backed illustrated developer onboarding guide

Status: implemented as documentation only.
Related history: [FIX-0004](#FIX-0004%20%E2%80%94%202026-10-19%20%E2%80%94%20Require%20agents%20to%20read%20and%20maintain%20a%20durable%20fix%20history), [FIX-0048](#FIX-0048%20%E2%80%94%202026-10-20%20%E2%80%94%20Document%20the%20Codex%20and%20serial%20Haiku%20tester%20setup),
[FIX-0072](#FIX-0072%20%E2%80%94%202026-10-20%20%E2%80%94%20Align%20current%20OS%20and%20agent%20documentation%20with%20justified%20revisions), [FIX-0080](#FIX-0080%20%E2%80%94%202026-10-20%20%E2%80%94%20Add%20concise%20module%20docs%20and%20a%20complete%20human%2Fagent%20navigation%20tree), [FIX-0094](#FIX-0094%20%E2%80%94%202026-10-21%20%E2%80%94%20Recheck%20queue%20documentation%20and%20correct%20missed%20overview%2Fsettings%20references),
[FIX-0096](#FIX-0096%20%E2%80%94%202026-10-21%20%E2%80%94%20Add%20opt-in%20shared-TPS%20and%20fault%20simulation%20without%20changing%20normal%20launches), [FIX-0098](#FIX-0098%20%E2%80%94%202026-10-21%20%E2%80%94%20Confirm%20automatic%20project%20documentation%20instructions%20and%20their%20limits).

### Problem

New developers had concise setup/module references but no complete HTML learning
route combining the supplied onboarding recording, its whiteboard, LLM background,
stack selection and the repository's contribution/documentation obligations.
The lecture also contains broader scheduling ideas that could be mistaken for
already implemented behavior when presented without current-code qualification.

### What was wrong

This was a developer-documentation and discoverability gap. The recording and
handwritten resource sketch were not a navigable repository guide, and the original
brief/frozen diagrams do not uniformly describe later runtime changes. The owning
layer is repository onboarding, not the application OS or agent control flow.
Earlier navigation work in FIX-0080 supplied ownership/checking but did not include
this lecture-derived learning artifact.

### How it was fixed

Added [docs/onboarding.html](../docs/onboarding.html), a self-contained offline
field guide with twelve chapters, five accessible SVG diagrams and an interactive
resource-handoff diagram. It covers LLM/token/context/serving basics, actual
agent/OS/provider boundaries, six contribution paths, platform/provider setup,
the greeting fixture, checks and acceptance, security/scope/replay/uncertainty,
settings, evidence inspection and first-contribution reporting. Documentation
coverage includes primary-doc ownership, JSON/generated navigation, all five FIX
sections, recurrence/supersession, investigation-only entries, adjacent-doc review,
actual verification and persistent AGENTS.md guidance.

Preserved the roughly 22:26 lecture as timestamped editorial notes plus all 187
automatically transcribed segments, and embedded the supplied whiteboard image.
Current behavior, teaching examples and proposed scheduler/model-swap/auxiliary
endpoint ideas are labelled separately. Local lane versus physical location,
account-dependent quota examples, synthetic inference timing and unresolved U01–U04
guarantees are explicit. The automated transcript remains labelled source material;
editorial text qualifies informal capability/cost/privacy/uniqueness claims.

Updated README.md, dev-readme.md and docs/README.md with entry links. The existing
developer-onboarding leaf owns the HTML under dev-readme.md in file-tree.json;
regenerated file-tree.html. No new Markdown hub or runtime dependency was added.
The page provides local checklist persistence, glossary filtering, copy controls,
responsive layouts and print styling without analytics or network asset loads.

Reviewed maintenance/documentation tooling, setup/install/provider/configuration/
launch/UI/recovery guides, architecture, agent/OS module guides, current designs,
settings, issues and future backlog. Their behavior, interfaces, defaults and
maintenance rules remain unchanged; they need no edits beyond the three navigation
entry points and primary ownership above. Earlier records and unrelated working-tree
implementation/simulator/future-backlog changes remain separate work.

### Design principle enforced or reconstructed

Onboarding should connect an author's explanation to current source without turning
historical vision or a teaching analogy into an implementation promise. Keep coding
workflow, Git, canonical memory and acceptance in the agent; keep generic authority,
resource/effect guarantees and optional context services in the OS. Scheduler policy
and provider GPU scheduling remain separate. Developer navigation/documentation is
maintained in the same task and does not impose coding prerequisites on general OS
agents. Preserve original evidence and make transcription uncertainty visible.

### Verification

Native WSL documentation generation and --check passed for 262 files and 118 leaves;
all 20 tests/test_project_docs.py checks passed in 0.75 seconds. An additional
HTML-specific standard-library check passed 146 local links/anchors, unique IDs,
five SVG title/description references, the interactive diagram, all 187 transcript
segments, embedded JPEG integrity, no unresolved placeholders and one primary owner.
Extracted inline JavaScript passed Windows Node's node --check.

Browser QA on a temporary loopback server verified desktop (1280 viewport) and
390-pixel phone layouts without document horizontal overflow. All six stack
selections, six resource states/reset/end disablement, glossary match/no-match,
command copy and exact clipboard text, checklist reload persistence/reset, and
photo/transcript disclosures passed. Photo loading and retained segment count were
confirmed; the browser reported no warnings/errors. Preview screenshots were saved
outside source. The initial sandboxed preview could not reach local sockets;
an authorized WSL loopback server returned HTTP 200 and enabled successful QA.
Print styling is included, but no exported PDF was independently rendered.

Final navigation generation/check and scoped Git whitespace passed again for
263 files and 119 leaves after concurrent FIX-0100 added its separate investigation
and navigation leaf. That work is preserved and excluded from this task. Direct
comparison preserved all 98 prior FIX bodies/text bytes, confirmed unique IDs,
the complete source transcript and unchanged adjacent prose/navigation after
excluding only the explicit onboarding and concurrent investigation additions.
All 98 implementation/test/example hashes captured for the final handoff remained
unchanged. New HTML/entry-point whitespace passed; the developer hub stays under
80 lines. The five required FIX sections are present. Git only reported its
existing CRLF-to-LF normalization notices, not whitespace errors.

The supplied audio was transcribed with the user-authorized OpenAI API request.
The transcript is automated, not a manually word-audited recording. No PolyInference
live coding/provider workload or full runtime suite was run for this documentation
change. No runtime implementation, retained run, schema, account setting, commit or
push was changed. Prior history byte preservation and final checks are recorded
by the task's direct comparison; concurrent FIX-0097/FIX-0098 are preserved and
are not this onboarding work.

<a id="fix-0100"></a>
## FIX-0100 — 2026-10-21 — Diagnose a Haiku timeout boundary after a retained foundation handoff

Status: investigated; no implementation changed.
Related: [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries), [FIX-0068](#FIX-0068%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20an%20interrupted%20native%20inventory%20repair%20and%20retained%20progress), [FIX-0086](#FIX-0086%20%E2%80%94%202026-10-21%20%E2%80%94%20Separate%20setup%20prerequisites%20from%20final%20product%20acceptance),
[FIX-0088](#FIX-0088%20%E2%80%94%202026-10-21%20%E2%80%94%20Declare%20shared-check%20preparation%20owners%20before%20parallel%20dispatch), [FIX-0089](#FIX-0089%20%E2%80%94%202026-10-21%20%E2%80%94%20Make%20explicit%20retained-source%20handoff%20actionable%20during%20planning), [FIX-0096](#FIX-0096%20%E2%80%94%202026-10-21%20%E2%80%94%20Add%20opt-in%20shared-TPS%20and%20fault%20simulation%20without%20changing%20normal%20launches).
Report: run 7086c575ef94 (`docs/temporary/investigations/2026-10-21-run-7086c575ef94.md`).

### Problem

Minecraft v14 paused in sprint 2 with Endpoint disconnected; execution requires
reconciliation. The user requested diagnosis of the supplied export, not a repair
or execution of the game-building instructions embedded in that evidence.

### What was wrong

A submitted raw Haiku request became uncertain 180.005032 seconds after activation,
matching its 180-second call timeout. Timeout is the leading explanation, but the
HTTP adapter maps read timeout, transport disconnect and cancellation to the same
UnknownExecution message and the saved effect omits the chained cause. Its exact
original trigger cannot be proven. This is not FIX-0068's native tool-job incident;
that prior investigation does not establish the cause of this raw HTTP failure.
Known-ended retry coverage in FIX-0045 intentionally excludes unknown execution.

Earlier, the single foundation owner lacked the four exact tests/acceptance paths
required by its runner. FIX-0088 covers declared preparation owners/dependencies,
not mandatory filenames versus one owner's grant. The next plan corrected those
paths and explicitly restored all eleven retained foundation paths, demonstrating
FIX-0089's handoff worked. Only setup reached pi-dev; direct private tests passed
36/36 historically, but neither development task produced an accepted contribution.
The export has no inference fault/latency simulation configuration or records.

### How it was fixed

No implementation, configuration, game source, Git or retained run state changed.
Added the linked report, current-version follow-ups, investigation index entry and
JSON/HTML navigation. Established the failure timeline, source preservation and
limits; diagnostics and planning improvements remain open. Reviewed adjacent
inference/retry, worker/workflow, repository, inspection/command, configuration/
recovery and simulator guides plus boundary/revision references. They still
accurately describe current behavior and need no interface/settings edits.
Concurrent FIX-0098/FIX-0099 documentation is preserved as separate work.

### Design principle enforced or reconstructed

The OS/adapter owns accurate transport/timeout facts, immutable evidence and
execution certainty; the coding agent owns feasible task grants, check contracts,
source selection and acceptance. Preserve unknown-effect ownership rather than
silently retrying. A preserved or tested private delta is not an accepted product.
Distinguish measured timing, likely cause, confirmed findings and proposed repairs.

### Verification

Parsed 659 records, 3,600 unpruned events, 119 effects, 326 artifacts and 148
checkpoints. All artifact sizes/SHA-256 digests verified; current agent-module
hash matches the saved graph digest, not a complete historical runtime hash.
Reconstructed the 180.005032-second interval and 0.001052-second admission delay.
A three-case source-derived offline probe confirms ReadTimeout, disconnect and
cancellation share the diagnostic; no network/event loop or live provider was used.
No game/playtest, runtime suite, reconciliation, resume, migration, commit or push.
Windows Python documentation generation and --check each exited 1 on the four
pre-existing Windows-mapped Zone.Identifier paths (FIX-0095). Native WSL execution
returned E_ACCESSDENIED. An in-memory compatibility wrapper excluding exactly those
four metadata paths, consistent with the documented inventory boundary, then
regenerated and checked navigation successfully: 263 files, 119 leaves. Checker
source and metadata files were unchanged; ordinary native verification remains
unavailable here. All 98 implementation/test/script/example baseline files retain
their SHA-256 hashes. All prior history bytes, including concurrent FIX-0099, are
preserved after removing this entry/index row. IDs/required sections and scoped
added-text whitespace checks passed. Historical test results are not new tests.

<a id="fix-0101"></a>
## FIX-0101 — 2026-10-21 — Lead developer onboarding with the project vision and impact

Status: implemented as documentation only.
Related history: [FIX-0099](#FIX-0099%20%E2%80%94%202026-10-21%20%E2%80%94%20Create%20a%20source-backed%20illustrated%20developer%20onboarding%20guide), [FIX-0080](#FIX-0080%20%E2%80%94%202026-10-20%20%E2%80%94%20Add%20concise%20module%20docs%20and%20a%20complete%20human%2Fagent%20navigation%20tree).

### Problem

The user found that the onboarding HTML reached stack selection and developer
instructions before sufficiently pitching the project, its vision, potential
impact and general background.

### What was wrong

The opening of FIX-0099's guide prioritized contribution mechanics. Its short
purpose explanation did not first establish why the project should exist or what
its integration ambition could enable. This is editorial sequencing owned by
developer onboarding, not a defect in the agent or OS implementation.

### How it was fixed

Rewrote the hero in [docs/onboarding.html](../docs/onboarding.html) around local
compute, cloud intelligence and one usable system. Added a leading Why PolyInference
chapter covering the workflow/resource problem, longer-term vision, potential
economics/control/access benefits, an illustrative coding workflow, systems
integration as the contribution, measurable success criteria and the current
prototype's position. Grounded the pitch in the project brief and supplied lecture,
with aspirations and illustrative uses distinguished from implemented behavior.

Moved the contribution entry cards behind that introduction, added an explicit
transition into onboarding, updated local chapter navigation/metadata, and removed
duplicate research/product summaries from the following architecture introduction.
Updated the primary dev-readme.md description and refreshed the standalone delivery
copy with links to this checkout. Technical chapters from LLM foundations onward,
all diagrams, the whiteboard, transcript, CSS and interaction script are preserved.

Reviewed README/docs-index routes, setup, architecture/module guides, maintenance
and JSON ownership. Their existing links, behavior, interfaces and rules remain
accurate, so no changes were needed there. No file/feature moved or appeared;
file-tree.json remains byte-identical. Generated/checkable navigation is current.

### Design principle enforced or reconstructed

Explain purpose and intended impact before asking readers to learn implementation
details or follow contribution procedures. A stronger project pitch must still
separate aspiration, research questions and measured/current capabilities. Existing
agent/OS/provider boundaries and contribution obligations remain intact.

### Verification

Documentation generation and --check passed for 263 files and 119 leaves. The
HTML-specific check passed 151 local links/anchors, unique IDs, five accessible
SVGs plus the interactive diagram, all 187 transcript segments, embedded image
integrity and primary ownership. Extracted JavaScript passed node --check.
Byte comparison confirmed every technical chapter from foundations onward and
the CSS/script unchanged from this revision's starting file; JSON ownership is
unchanged and the developer Markdown hub remains under 80 lines. New/edited HTML
and primary-guide whitespace checks passed.

Browser QA verified the revised opening at 1280 and 390 pixels, its new navigation
and the pitch-before-onboarding order, with no page horizontal overflow or browser
warnings/errors. Updated desktop/phone preview images were saved outside source.
The delivery copy preserves the same CSS/script and full embedded transcript.
Earlier FIX-0099 test counts are historical; no runtime suite or provider workload
was run for this editorial-only change. The append preserves all earlier history
bytes; unrelated working-tree changes are not this task's work.

<a id="fix-0102"></a>
## FIX-0102 — 2026-10-21 — Resume a selected paused process with optional steering from the UI

Status: implemented; verification recorded below.
Related: [FIX-0027](#FIX-0027%20%E2%80%94%202026-10-18%20%E2%80%94%20Recover%20a%20known%20failed%20model%20operation%20with%20a%20new%20linked%20intent), [FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch), [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries),
[FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances), [FIX-0092](#FIX-0092%20%E2%80%94%202026-10-21%20%E2%80%94%20Add%20an%20invocation-only%20remote%20Haiku%20simulation%20preset), [FIX-0100](#FIX-0100%20%E2%80%94%202026-10-21%20%E2%80%94%20Diagnose%20a%20Haiku%20timeout%20boundary%20after%20a%20retained%20foundation%20handoff).
Feature: UI-RESUME-01 (`docs/temporary/incidents/2026-10-23-ui-resume-design.md#ui-process-resume`).

### Problem

The frontend could start fresh runs and steer active runs, but selecting a paused
process exposed no control to request continuation, optionally with new instructions.
A plain reopen also cannot clear a paused workflow or safely replay a failed effect.

### What was wrong

There was no frontend/API resume transport or generic durable operator resume
signal. Existing explicit application recovery was reachable only through coding
entry points. UI launch configuration overlays must not replace saved settings,
and starting a new run would discard the user's selected execution identity.
FIX-0027/0045/0047 intentionally preserve original failed/unknown operations; a
button that merely toggled status or resubmitted uncertain work would bypass them.

### How it was fixed

runtime/processes.request_resume validates a paused, noncancelled process and
refuses runtime-wide submitting/active/uncertain effects, then atomically retains
an immutable resume-request and process-control link. It interprets no coding
records or Git policy and does not itself change execution state or grants.

The UI's local-origin POST /api/resume selects the existing run/process, reloads
its exact saved config without new-launch/environment overlays, records the signal
and serializes the background driver with other launches/resumes. An attached
--state can use a matching --config. cli.execute's application adapter validates
program pins and chooses the existing linked model retry, accepted-output recovery
or senior review; optional text enters normal steering. Outcomes and asynchronous
pin/thread failures remain durable/visible, preserving paused state and releasing
the UI's active flag after rejection. Ordinary Start uses the shared driver.

The paused-process drawer supplies optional steering, duplicate-send protection,
per-run/process drafts, visible errors, live eligibility refresh and stale-response
guards. Offline JSON snapshots cannot signal. No configuration schema, agent
module/prompt fingerprint, resource allowance or historical run was changed.
The FIX-0100 run still requires evidence-based reconciliation of its unknown call.

Updated owning UI/inspection/process/CLI guides, UI/recovery/retrying/CLI usage,
the runtime boundary, onboarding feature descriptions, tests index and current
tracker. Reviewed setup, launch, settings, simulator, archive/export, SDK and
agent-workflow/repository guides: existing interfaces/guarantees still apply and
need no additional edits. No file/feature path appeared or moved; JSON ownership
is unchanged and generated navigation is checked below. Concurrent onboarding
FIX-0101 and pre-existing implementation/simulator changes are separate work.

### Design principle enforced or reconstructed

The OS records generic operator intent and enforces execution certainty; the
application owns continuation, coding recovery, steering and acceptance. Resuming
is an explicit new control request, not a change to failed-effect history or proof
of remote termination. Preserve saved authority, source, configuration/program
pins and real budgets; viewing a snapshot cannot authorize execution.

### Verification

Initial new regressions: 8 passed (HTTP controller/worker resume with and without
steering, plus generic non-coding signals). Windows Node passed all 25 frontend
checks, including duplicate sends, drafts, stale replies, live blockers and offline
snapshots. A wider first run had 76 passes and one validation-message failure
caused by Windows default decoding during the UI driver extraction. Restored the
original Unicode; the pre-existing validation test provides the regression check.
Additional coverage retains unknown effects without recording a signal and exposes
program-pin/thread-launch rejection without queuing steering or leaving active UI
ownership behind. No live provider, original-run resume/reconciliation, commit or
push was performed.

Final affected suites passed: 78 tests in 124.62 seconds across test_ui,
test_runtime_general, test_recovery, test_incident_fixes and test_sim_batch.
The final source/test Ruff check passed. The 25-pass Windows Node run exercises
the final frontend source; subsequent changes affected backend failure handling
and documentation only. Native WSL documentation generation and --check passed
for 263 files and 119 leaves without a Windows metadata workaround. Scoped Git
whitespace passed, with only the existing FIXES.md CRLF-normalization notice.

Direct comparison confirms the agent-module fingerprint is unchanged, and all
prior FIX text/bytes (including concurrent FIX-0101) are preserved after removing
this entry/index row. IDs, required sections and task-added whitespace were checked.
Onboarding bytes outside the two UI feature descriptions are preserved. This is
focused recovery/frontend verification, not a full runtime-suite or live-provider
claim. No generated game, real run or provider operation was resumed by these tests.

<a id="fix-0103"></a>
## FIX-0103 — 2026-10-21 — Verify the implemented scope of endpoint retries and UI recovery

Status: investigated; no implementation changed.
Related: [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries), [FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances), [FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification),
[FIX-0085](#FIX-0085%20%E2%80%94%202026-10-21%20%E2%80%94%20Preserve%20caller%20grammar%20in%20generic%20output%20recovery), [FIX-0100](#FIX-0100%20%E2%80%94%202026-10-21%20%E2%80%94%20Diagnose%20a%20Haiku%20timeout%20boundary%20after%20a%20retained%20foundation%20handoff), [FIX-0102](#FIX-0102%20%E2%80%94%202026-10-21%20%E2%80%94%20Resume%20a%20selected%20paused%20process%20with%20optional%20steering%20from%20the%20UI).

### Problem

The user asked whether an implemented feature retries endpoint failure for any
reason, requesting a check of both fix history and current source after the UI
resume feature. Automatic retry, explicit recovery and unknown-execution handling
must not be conflated.

### What was wrong

No new runtime defect was established. FIX-0045 implemented selective, bounded
known-ended inference retries, not unconditional retry. The current kernel calls
ModelRetries after a returned operation result; submitted transport failure or
cancellation instead raises UncertainEffect and bypasses that path. The retry
filter also rejects unknown effects, nonretryable errors, stopped/cancelled
processes, native jobs with brokered effects and exhausted safety allowances.
FIX-0102 preserves these conditions rather than broadening retry eligibility.

### How it was fixed

No implementation, configuration, UI or retained run changed. Traced
runtime/model_retries.py, inference.py, kernel.py, processes.py, cli.apply_resume,
settings and existing tests. ProviderError marks rate_limit, service_unavailable,
connection and admission retryable. HTTP rejection maps 429 and 5xx accordingly;
400/401/403 and other permanent rejections are not blind-retried. Received empty/
malformed output uses retryable ModelResponseError. Known-unsubmitted connect/
pool failures can retry, while other transport errors and cancellation become
UnknownExecution. Default model_call_retries is one extra attempt (allowed 1..3),
with 100 ms exponential base delay, Retry-After, a 60-second maximum wait and
original deadlines/budgets. Output-limit recovery separately asks for smaller
complete content, default at most two eligible adaptations. FIX-0047 keeps OS
retries separate from the application's explicit recovery allowance.

Confirmed the UI Resume adapter requests an existing known-model recovery,
accepted-output recovery or senior review. Its generic OS signal refuses unsettled
execution; it does not automatically reconcile the FIX-0100 Haiku request.
Reviewed retry/inference/CLI/process/UI/recovery/settings guides, runtime boundary
and navigation ownership. They already describe this scope accurately and need
no edit. No files/features appeared or moved; authored navigation is unchanged.
Only this required investigation entry and its index row were added.

### Design principle enforced or reconstructed

Adapters retain completion, submission and failure facts; the OS enforces bounded
recovery and effect certainty. Applications own corrected intents, continuation
and acceptance. A known failure, a usable retry and unknown remote termination
are different facts. An operator resume signal cannot erase original outcomes,
reset budgets or authorize blind replay of uncertain/tool-bearing work.

### Verification

Fresh WSL tests/test_model_retries.py: 43 passed in 9.00 seconds. Coverage includes
empty/malformed replies, 429/503/connect versus disconnect/400/401/403, backoff,
restart/replay, budget/cancellation/deadline guards, native-effect restrictions and
output-adaptation composition. Source inspection additionally confirms the full
5xx mapping and configured defaults; the matrix is not a live provider outage.
No provider request, original-run resume/reconciliation, implementation edit,
full-suite run, commit or push was performed. Native documentation generation
and --check passed for 263 files and 119 leaves. Scoped Git whitespace passed
with the existing CRLF-normalization notice only. Unique IDs, required sections,
added-text whitespace and byte preservation of all prior history were verified.

<a id="fix-0104"></a>
## FIX-0104 — 2026-10-21 — Explain the local-cloud Agent OS premise and shorten developer onboarding

Status: implemented as documentation only.
Related: [FIX-0099](#FIX-0099%20%E2%80%94%202026-10-21%20%E2%80%94%20Create%20a%20source-backed%20illustrated%20developer%20onboarding%20guide), [FIX-0101](#FIX-0101%20%E2%80%94%202026-10-21%20%E2%80%94%20Lead%20developer%20onboarding%20with%20the%20project%20vision%20and%20impact),
[FIX-0102](#FIX-0102%20%E2%80%94%202026-10-21%20%E2%80%94%20Resume%20a%20selected%20paused%20process%20with%20optional%20steering%20from%20the%20UI).

### Problem

The onboarding opening did not directly connect the user's core points: costly
cloud capability, local inference without per-token fees but weaker/slower results,
their complementary roles, tools/docs/MCP, and agents running like programs on
shared resources managed by an OS. The whole guide also felt too long and technical.

### What was wrong

FIX-0101 improved purpose-first sequencing but added a long pitch while retaining
the dense technical chapters from FIX-0099. Earlier link/layout checks could not
establish editorial concision or capture this more specific framing. This is an
onboarding explanation problem, not a runtime or model-routing defect.

### How it was fixed

Rewrote [docs/onboarding.html](../docs/onboarding.html) around local/cloud
complementarity, agents as programs, high concurrency and the OS resource bridge,
leading directly into the architecture. Explained the cost premise as no local
per-token provider fee, with hardware/power still counted; concurrency uses spare
capacity rather than accelerating each call. Retained the current remote-Haiku
stand-in and explicit separation of present behavior from the broader vision.

Shortened every main chapter, the lecture recap, stack paths and glossary. Replaced
technical diagram labels/captions and interactive example wording with plain terms.
Preserved five diagrams, the resource example, all setup command blocks, required
reading, safety/ownership restrictions, documentation obligations and FIX rules.
The original whiteboard and complete 187-segment transcript remain unchanged in
the folded source archive. Updated dev-readme.md's description and refreshed the
standalone delivery copy and desktop/phone previews outside tracked source.

Reviewed README, docs index, architecture, setup/provider references, maintenance,
module ownership and runtime boundary, including FIX-0102's paused-process resume.
These retain the same routes, interfaces, behavior and rules, so they need no edits.
No feature/file path appeared or moved; JSON ownership and generated tree HTML
remain byte-identical. Unrelated working-tree changes are separate work.

### Design principle enforced or reconstructed

Explain the project using concrete resources and agent programs before exposing
implementation terms. Keep policy and final acceptance in the agent, generic
execution in the OS and GPU scheduling in the provider. Shortening onboarding must
preserve the contribution contract and source evidence, not weaken obligations or
present future capabilities as implemented guarantees.

### Verification

Main-guide text before the source appendix fell from 9,103 to 5,343 words (41.3%),
using the same counter excluding SVG/style/script content. Documentation generation
and --check passed for 263 files and 119 leaves. The HTML-specific check passed
128 local links/anchors, unique IDs, five accessible SVGs, embedded JPEG integrity,
all 187 transcript segments and one primary owner. Extracted JS passed node --check.

Preservation checks passed for the photo/transcript, seven setup command blocks,
CSS and interaction logic (only resource-story text changed), JSON/generated tree,
edited-line whitespace and the primary guide's under-80-line length. Browser QA
verified desktop (1280px) and phone (390px) openings without horizontal overflow,
architecture navigation, resource transitions through completion/reset, stack
selection and glossary filtering. No browser warnings/errors were observed; the
temporary viewport was reset. Delivery HTML retains the same embedded assets,
CSS/script and links resolved to the checkout. No runtime suite, provider workload,
commit or push was performed for this editorial-only change. Earlier test results
are historical. Appending this entry/index row preserves all prior history bytes.

<a id="fix-0105"></a>
## FIX-0105 — 2026-10-21 — Expose resume beside the selected paused run

Status: implemented.
Related: [FIX-0100](#FIX-0100%20%E2%80%94%202026-10-21%20%E2%80%94%20Diagnose%20a%20Haiku%20timeout%20boundary%20after%20a%20retained%20foundation%20handoff), [FIX-0102](#FIX-0102%20%E2%80%94%202026-10-21%20%E2%80%94%20Resume%20a%20selected%20paused%20process%20with%20optional%20steering%20from%20the%20UI),
[FIX-0103](#FIX-0103%20%E2%80%94%202026-10-21%20%E2%80%94%20Verify%20the%20implemented%20scope%20of%20endpoint%20retries%20and%20UI%20recovery).
Feature: UI-RESUME-01 (`docs/temporary/incidents/2026-10-23-ui-resume-design.md#ui-process-resume`).

### Problem

The user selected a paused run but could not see a resume button beside its
status. The screenshot showed the run toolbar and steering panel, while the
ambient tab context named a direct file:// HTML preview rather than the live
loopback API address.

### What was wrong

FIX-0102 exposed Resume process only after discovering OS > Processes and opening
a paused process drawer. Its frontend tests opened that drawer directly, leaving
the run-selection entry point unverified. An old backend without resume metadata
also produced an unhelpful availability message. This was a frontend discovery
problem, not evidence that retry or execution-certainty guards should change.

### How it was fixed

src/polyinference/ui.html now shows Resume run beside a paused status and lets the
run toolbar wrap. src/polyinference/ui-monitor.js opens a paused-process chooser,
preferring the blocking process, a failed worker or the controller, and reuses the
existing Resume process form/API. Optional steering drafts survive process
selection. Opening options sends no signal; submission keeps existing duplicate,
snapshot, active-run and unsettled-execution guards. Blocked runs retain the entry
point so the reason is visible. Missing backend support prompts a server restart.

Updated the UI usage guide, UI/inspection module guides, test inventory and current
feature tracker with the toolbar route and HTTP-versus-file preview distinction.
Reviewed CLI, recovery, launch/settings and runtime-boundary documents: their
interfaces, recovery semantics and ownership remain accurate, so no edits were
needed there. No file or feature path appeared or moved; navigation ownership is
unchanged. Concurrent onboarding FIX-0104 and other working-tree changes are
separate work.

### Design principle enforced or reconstructed

Expose continuation where users select and inspect paused execution, and explain
blocking facts without hiding the action's entry point. Presentation must preserve
the OS's generic signal and certainty guarantees and the application's recovery
policy. A visible resume control cannot prove that remote work stopped or make a
saved snapshot executable.

### Verification

Windows Node tests/ui_start.test.cjs: 27 passed in 3.48 seconds. New coverage opens
the control from the paused-run toolbar, selects the blocking worker, retains
per-process steering drafts and submits the selected run/process/text exactly once.
It also checks visible blocker explanations, missing backend support, read-only
snapshots and hiding the entry for completed runs. Existing resume error, duplicate
and late-reply regressions passed in the same run.

Native documentation generation and --check passed for 263 files and 119 leaves.
Scoped Git whitespace passed with the existing CRLF-normalization notice only.
Prior history bytes, unique IDs, required sections and task-added whitespace were
verified. No backend, agent or runtime implementation changed
in this correction; FIX-0102's backend results are historical. No provider request,
original-run resume/reconciliation, backend-suite run, commit or push was performed.
The browser tool rejected file:// acquisition under its URL policy, so no live
browser visual verification is claimed.

<a id="fix-0106"></a>
## FIX-0106 — 2026-10-22 — Preserve the agent-router distillation tutorial and link both version trackers

Status: implemented as documentation only.
Related history: [FIX-0080](#FIX-0080%20%E2%80%94%202026-10-20%20%E2%80%94%20Add%20concise%20module%20docs%20and%20a%20complete%20human%2Fagent%20navigation%20tree), [FIX-0087](#FIX-0087%20%E2%80%94%202026-10-21%20%E2%80%94%20Record%20future%20learned%20routing%20and%20quota-aware%20task%20scheduling), [FIX-0098](#FIX-0098%20%E2%80%94%202026-10-21%20%E2%80%94%20Confirm%20automatic%20project%20documentation%20instructions%20and%20their%20limits).
Tutorial: agent-router distillation (`development-docs/router-distillation-tutorial.md`).

### Problem

The user's step-by-step tutorial existed only in this chat. They requested a
reasonable repository home with references from both current- and next-version
fix records, so future research could find and reproduce the intended workflow.

### What was wrong

FIX-0087 recorded the next-version learned-router idea, but did not include a
training tutorial. This is a research-documentation/discoverability gap, not a
recurrence of a runtime defect or evidence that learned routing is implemented.

### How it was fixed

Added development-docs/router-distillation-tutorial.md with isolated WSL setup,
task/agent/settings contracts, Opus label collection, a 1.5B LoRA student for the
user's reported 16 GB GPU, saved-adapter inference, held-out evaluation and the
separate later RLAIF stage. Recorded the user's reported written research
permission without copying credentials or asserting independent verification.
Marked starter snippets as unexecuted and explained paid-label interruption,
provenance, length validation, authority and the current role-binding boundary.

Linked the guide from current-iter-issues.md, next-iteration.md's existing routing
proposal, both documentation/development indexes and the authored JSON tree.
Regenerated human navigation. The next-version feature remains proposed; no
application/OS implementation, installed dependencies, configuration or run state
changed. Preserved the completed current-version queue and earlier fix history.

Reviewed setup.md, dev-readme.md, docs/guides/providers.md,
docs/modules/agent-workflow.md, docs/modules/documentation.md, docs/maintenance.md,
and the runtime boundary/revision ledger. Their current setup, allocation,
role-binding, OS and navigation contracts remain accurate; they need no edits
because the new tutorial describes an isolated research experiment, not a shipped
training command or router integration. Existing unrelated working-tree changes
are not this task's work.

### Design principle enforced or reconstructed

Keep research instructions discoverable from current records and future plans
without converting proposals into runtime guarantees. Agent-selection and
settings policy belongs above the OS; predictions do not grant authority or
replace generic admission, budgets and execution-certainty guards. Preserve
traceable experiment inputs and distinguish imitation from measured task success.

### Verification

WSL python3 scripts/project_docs.py and its --check mode both passed for 264
files and 120 feature/doc leaves, including local links, single primary ownership,
README reachability and generated navigation. All nine Python blocks parsed with
ast.parse, and the JSON object plus three JSONL examples parsed successfully;
these checks validate syntax, not imports, API behavior or training results.
Reviewed the task's changes against saved pre-edit copies of all seven existing
documentation files. Earlier fix-history bytes are preserved after removing the
new index row/entry and its separator; fix IDs are unique. Scoped Git whitespace
and the new tutorial's whitespace passed, with existing CRLF-normalization
notices only. Adjacent-document review and reasons for no edits are recorded above.
No teacher request, model download, package installation, GPU training/benchmark,
live agent execution or runtime-suite result is claimed for this documentation task.

<a id="fix-0107"></a>
## FIX-0107 — 2026-10-22 — Add a navigable HTML learning guide for router distillation and RLAIF

Status: implemented as documentation only; verification recorded below.
Related history: [FIX-0080](#FIX-0080%20%E2%80%94%202026-10-20%20%E2%80%94%20Add%20concise%20module%20docs%20and%20a%20complete%20human%2Fagent%20navigation%20tree), [FIX-0087](#FIX-0087%20%E2%80%94%202026-10-21%20%E2%80%94%20Record%20future%20learned%20routing%20and%20quota-aware%20task%20scheduling),
[FIX-0099](#FIX-0099%20%E2%80%94%202026-10-21%20%E2%80%94%20Create%20a%20source-backed%20illustrated%20developer%20onboarding%20guide), [FIX-0106](#FIX-0106%20%E2%80%94%202026-10-22%20%E2%80%94%20Preserve%20the%20agent-router%20distillation%20tutorial%20and%20link%20both%20version%20trackers).
Guide: [HTML learning guide](router-training-guide.html), owned by the
Markdown tutorial (`development-docs/router-distillation-tutorial.md`).

### Problem

The saved Markdown tutorial assumed training vocabulary, and later chat discussion
added model choices, thinking, synthetic prompts and conversation summarization.
The user requested one HTML teaching document for readers with general AI knowledge
but no training experience, with skippable sections, practical steps near the end
and links from the current/next-version trackers and Markdown companion.

### What was wrong

FIX-0106 preserved the original code walkthrough, not a complete learning route
for newcomers or the subsequent design discussions. This is a teaching and
discoverability gap; no runtime or model-quality defect was established.

### How it was fixed

Added development-docs/router-training-guide.html with fourteen anchored chapters,
three reading paths, responsive contents, optional detail/code disclosures,
semantic process diagrams, an illustrative reward calculator, print support and
primary-source links. Explained tokens/weights, training/inference, SFT/LoRA,
distillation, preferences versus online RLAIF, Opus's roles, current agent/OS
ownership, students/thinking, real/synthetic data, two-pass summaries and evaluation.

Embedded all fourteen code/file-format blocks from Markdown steps 1–7 in Lab A.
Lab B provides controlled data/summary experiments, preference collection, an
optional unexecuted DPO starter recipe and a clearly labelled online-RLAIF
integration procedure/pseudocode. Research status, reported permission, hardware
estimates, example settings and unperformed training remain explicit.

Updated the Markdown owner with the HTML route/responsibilities; linked the HTML
directly from both version trackers and documentation indexes. Assigned the HTML
to the existing primary-doc leaf in docs/file-tree.json and regenerated navigation.
No external assets, network calls or training are triggered by opening the guide.

Reviewed setup, developer onboarding, provider/workflow/documentation module
guides, maintenance and runtime boundary/revision records. Their current commands,
role bindings, allocation, authority and navigation contracts remain accurate;
no edits are needed because this teaches an isolated research workflow rather
than adding a production training interface or changing OS/agent behavior.
Prior fix entries and unrelated working-tree changes are preserved.

### Design principle enforced or reconstructed

Teach prerequisites before procedures while letting experienced readers choose
their entry point. Distinguish demonstrations, proposed experiments, implemented
behavior and measured evidence. Keep task/agent selection and acceptance above
generic OS execution safeguards; a model prediction cannot grant authority.
Evaluate compression and feedback by downstream task outcomes, not fluent prose
or a reward proxy alone. Maintain discoverable ownership and current navigation.

### Verification

WSL documentation generation and --check passed for 265 files and 120 feature/doc
leaves, including ownership, local references, reachability and generated HTML.
HTML-specific checks passed fourteen chapters, 45 unique IDs, 46 local
links/anchors, no remote assets and task-added whitespace. All eleven Python
examples (including labelled architectural pseudocode) parsed with ast.parse;
four JSON objects and three JSONL records parsed successfully. All fourteen Lab A
blocks match Markdown steps 1–7 exactly. Extracted JavaScript passed node --check.

Browser QA verified the desktop opening, chapter navigation, phone layout at
390 x 844, compact/expanding mobile contents with navigation closing it again,
all fifteen lab-code disclosures expanding/collapsing, and the reward slider's
preference change. No page horizontal overflow or browser warnings/errors were
observed; the temporary viewport override was reset. The first preview attempt
could not reach a sandboxed loopback server; a temporary host loopback preview
then succeeded. Printing is supported by styles/events, not a verified PDF export.

Comparison with saved pre-edit copies confirmed all earlier fix-history bytes
are preserved after removing the new index row/entry and separator. IDs remain
unique, and the original Markdown walkthrough is unchanged below its added HTML
reading/ownership route. Task-added whitespace and scoped Git diff --check passed,
with the existing CRLF-normalization notices only. These checks establish
documentation structure, syntax and browser behavior, not model/library execution
or research performance.
No package installation, teacher request, model download, GPU training, agent-run
experiment or production deployment was performed for this documentation change.

<a id="fix-0108"></a>
## FIX-0108 — 2026-10-22 — Compare Flash-Next Coder with the earlier coding shortlist

Status: investigated; published evidence only, no implementation changed.
Related: chat provenance (`development-docs/CHAT_HISTORY.md`), [FIX-0041](#FIX-0041%20%E2%80%94%202026-10-19%20%E2%80%94%20Record%20remaining%20run-quality%20and%20generalization%20findings%20without%20calling%20them%20fixed).

### Problem

The user requested a coding-only Hugging Face comparison of Qwen3.8 Flash Next
Coder against models previously considered for PolyInference.

### What was wrong

The earlier comparison chat included full Flash-Next but had not assessed the
new compressed Coder build. General intelligence composites do not answer coding
quality, and base-model scores cannot be assigned to arbitrary GGUF files.
This is research evidence maintenance, not a runtime defect.

### How it was fixed

Recovered the shortlist from chat 01a15f3f-2d24-76c1-a62f-398fb2718c05,
"Compare models in inference report", and checked current primary model cards.
The likely requested artifact is [ISTA-DASLab Coder](https://huggingface.co/ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-Coder-GGUF).
Its October 17 update reports SWE-bench Verified 79.20 versus its BF16 baseline
82.80, and LiveCodeBench v6 87.43 for both, at xhigh. It removes half of routed
experts and stores retained weights at 3.5 bpw; effective 1.89 bpw is not a literal
precision for every weight. Total files are 58.4 GB; transformer 29.6 GB plus
28.8 GB disk-offloadable n-gram table. This does not fit wholly in 16 GB VRAM.

[Full Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next) versus
[27B](https://huggingface.co/Qwen/Qwen3.8-27B), in Qwen's comparison:
DeepSWE 58.7/42.2; SWE Pro 62.5/61.7; multilingual SWE 81.0/73.8;
NL2Repo 48.1/42.3; LCB v6 91.9/90.3. These full-model numbers do not establish
the pruned Coder's ranking against 27B. Pro uses a corrected benchmark and DeepSWE
uses best-of-harness reporting, so older results cannot form a controlled league.

[Qwen3.6-35B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B) reports Verified 73.4,
Terminal 2.0 51.5; [Coder-Next](https://huggingface.co/Qwen/Qwen3-Coder-Next)
reports 70.6/36.2. [Qwen3.5's table](https://huggingface.co/Qwen/Qwen3.5-122B-A10B)
reports Verified/Terminal 2/LCB v6: 122B 72.0/49.4/78.9;
35B 69.2/40.5/74.6; gpt-oss-120b 62.0/18.7/82.7.
Qwen3.6's later table re-evaluates 3.5-35B at 70.0 Verified; retain provenance.
[Next-Instruct](https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct)
reports LCB v6 56.6 and Aider 49.8.
[NVIDIA](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16)
reports Nemotron Super Verified 60.47 (OpenHands), compared with 66.40 for
Qwen3.5-122B and 41.9 for gpt-oss in that setup. Those differences illustrate
harness effects. [GLM-Air](https://huggingface.co/zai-org/GLM-4.5-Air) remains
lower-priority without a matched evaluation; its 59.8 aggregate is not SWE.

Inference: Coder deserves the quality-focused trial against 27B and 3.6; no
controlled exact-quant comparison establishes a universal winner or parity with
the previous chat's proprietary models. No TPS or 64K-input/32K-output result
was measured. Reviewed provider usage, onboarding, maintenance and documentation
module/index/navigation: current bindings/interfaces are unchanged and need no
edit. Only this existing history leaf changes; no new files or navigation paths.

### Design principle enforced or reconstructed

Compare coding task outcomes with evaluation/version/harness provenance.
Distinguish published measurements from deployment inference and unverified
hypotheses. Research recommendations do not change role bindings or OS policy.

### Verification

Read the earlier comparison chat and current Hugging Face primary cards.
No model download, inference, coding benchmark, runtime test, configuration,
retained-run change, commit or push occurred. Windows generation and --check were blocked by Git dubious ownership; no global
Git exception was added. Authorized native WSL generation then passed for 265
files and 120 leaves. Final native --check and prior-history preservation are
verified in the task handoff.

<a id="fix-0109"></a>
## FIX-0109 — 2026-10-22 — Estimate Coder memory, speed and batching on the reported laptop

Status: research and theoretical sizing only; no implementation changed.
Related: [FIX-0108](#FIX-0108%20%E2%80%94%202026-10-22%20%E2%80%94%20Compare%20Flash-Next%20Coder%20with%20the%20earlier%20coding%20shortlist), [FIX-0061](#FIX-0061%20%E2%80%94%202026-10-20%20%E2%80%94%20Research%20concurrent%20Claude%20requests%20for%20local%20inference%20simulation).

### Problem

The user requested fit, token speed, context and continuous-batching analysis
for Coder on RTX 3080 Laptop 16 GB plus 64 GB DDR4, with 32K input and 16K output.

### What was wrong

FIX-0108 established artifact size, not runtime placement or measured laptop
performance. Adding RAM and VRAM or multiplying single-stream TPS by slots would
misrepresent offloading and shared resources. CPU model, power limit, PCIe link,
RAM channels/speed and SSD remain unspecified. No local defect was established.

### How it was fixed

Checked the [artifact card](https://huggingface.co/ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-Coder-GGUF),
[Strata memory guide](https://github.com/Niko1221/Strata/blob/main/docs/MODELS.md),
[engine details](https://github.com/Niko1221/Strata/blob/main/docs/DETAILS.md),
[batching](https://github.com/Niko1221/Strata/blob/main/docs/BATCHING.md) and
[model configuration](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/main/config.json).
Coder has 29.6 GB transformer and 28.8 GB disk-backed lookup shards; Strata says
about 23 GB of experts live in RAM, dense weights and expert cache in VRAM.
64 GB RAM is sufficient in principle without repeatedly paging expert weights.
Estimate 30-45 GiB total system usage including OS/runtime and variable file cache,
not a reservation or measured working set. Allow about 80 GB free NVMe storage
for files, MTP and installation headroom. File cache is reclaimable, not extra
mandatory resident weights. Text-only, one resident engine; no per-worker copy.

32768+16384=49152 tokens per request; use 65536 configured per-sequence context
for templates and growth. Thinking consumes the output allowance. Native context
is 262144. Strata documents 13.7 KB/token INT8 KV and a 0.56 GiB session at 32K:
approximate state at actual 48K is 0.8 GiB/slot, around 1 GiB at configured 64K,
plus draft/graph/checkpoint/prefill state. GDN recurrence is not dense KV per token;
QSA sparse reads do not erase retained KV. Two/four/eight live 48K requests hold
96K/192K/384K total tokens, without violating the per-sequence native limit.
Memory-only extrapolation permits several slots; 8 is a single-GPU implementation
ceiling in the cited docs, not a guaranteed allocatable count on this laptop.

Planning inference with optimized Strata, resident RAM experts, warmed NVMe,
MTP and laptop plugged in: 20-40 generated tokens/s (use 25 as conservative
budget), 300-1000 prompt tokens/s (33-109 seconds for 32K); broad uncertainty,
roughly 10-50 output TPS plausible outside central assumptions. Full 16K generation
at 20-40 TPS is 6.8-13.7 minutes plus prompt processing. These are estimates,
not a measured 16K completion. Engine reference: RTX5070/Ryzen7600/DDR5,
Coder 54.9 TPS at32K, 53.2 at64K, 2177 prompt TPS at32K, only256 generated tokens.
A first-person [3080 Laptop report](https://www.reddit.com/r/LocalLLaMA/comments/1wwwmy1/running_qwen38_flash_next_176b_on_a_16gb_rtx_3080/)
uses 32GB RAM and a different full-model/runtime setup at about10 TPS; it is
not an exact Coder benchmark and illustrates power/offload uncertainty only.

Strata supports shared-weight slots, new-request admission, chunk-interleaved
prefill/decode and slot refill. Single16GB setups default to serial: private
session memory displaces GPU experts and unrelated requests share little expert
work. Batch MTP is opt-in; default slots lose solo speculative drafts. Recommend
one slot for throughput, test two for overlap, four experimental, eight only a
memory/implementation experiment. No laptop multi-stream TPS claim is established.
Illustrative arithmetic at25TPS aggregate with no batching gain and20% overhead:
two/four streams receive10/5TPS each (27.3/54.6 minutes for16K each); further cache
loss can be worse. This is a planning scenario, not a forecast or observed scaling.
Native Windows or Linux is the clearer first test; docs have mixed WSL KV-streaming
notes. No production deployment or change to default bindings is implied.

Reviewed provider/inference module, runtime boundary, maintenance and navigation.
No interfaces, current setup commands or policy changed, so no adjacent guide edits
or new navigation paths are needed. Only this required investigation entry changes.

### Design principle enforced or reconstructed

Provider owns GPU scheduling/batching; application owns worker readiness and
admission requests. Separate per-sequence context, aggregate cache, disk file size,
resident memory, per-stream speed and aggregate throughput. Preserve measurement
provenance and distinguish estimates from hardware validation.

### Verification

Arithmetic and primary-source review only. No download, install, GPU inspection,
model request, runtime test, configuration or saved-run change, commit or push.
Documentation generation/check and prior-history preservation checked in handoff.

<a id="fix-0110"></a>
## FIX-0110 — 2026-10-23 — Design one-click run resume across frontend, agent and OS

Status: design/investigation only; no implementation changed.
Related: [FIX-0100](#FIX-0100%20%E2%80%94%202026-10-21%20%E2%80%94%20Diagnose%20a%20Haiku%20timeout%20boundary%20after%20a%20retained%20foundation%20handoff), [FIX-0102](#FIX-0102%20%E2%80%94%202026-10-21%20%E2%80%94%20Resume%20a%20selected%20paused%20process%20with%20optional%20steering%20from%20the%20UI),
[FIX-0103](#FIX-0103%20%E2%80%94%202026-10-21%20%E2%80%94%20Verify%20the%20implemented%20scope%20of%20endpoint%20retries%20and%20UI%20recovery), [FIX-0105](#FIX-0105%20%E2%80%94%202026-10-21%20%E2%80%94%20Expose%20resume%20beside%20the%20selected%20paused%20run).
Proposal: run-level Resume redesign (`docs/temporary/incidents/2026-10-23-ui-resume-design.md#ui-run-resume-design`).

### Problem

The user wants optional instructions followed by a simple Resume click, without
having to select internal processes or resolve technical recovery state. They
explicitly requested a design first, split across frontend, agent and OS.

### What was wrong

The frontend currently opens a process chooser; TestUI.resume_options and the
generic request_resume reject unsettled effects before accepting user intent.
cli.apply_resume owns coding continuation choices outside the agent. Earlier
FIX-0102/0105 verified a guarded process-level signal and its discoverability,
not autonomous run-level recovery. This is a broader product requirement, not
evidence that uncertainty can be erased. HTTP remote-status/cancel support and
agent program compatibility are real implementation gaps, not established fixes.

### How it was fixed

No implementation changed. Added a clearly proposed design below UI-RESUME-01:
frontend optional text plus direct run request; agent-owned all-worker continuation
and disposition; OS-owned durable intent and evidence-based effect preparation;
restart/idempotency, provider capability and program migration requirements.
The design separates request acceptance from actual execution and specifies
plain failures rather than a mandatory reconciliation workflow. It does not claim
that every historical/provider interruption is currently recoverable.

Reviewed UI/inspection, agent workflow/services/workers, CLI, process/kernel and
inference module guides, UI/recovery usage, runtime boundary/revision ledger,
runbook, onboarding/setup routes and documentation maintenance/navigation.
These describe unchanged current behavior and need no edits in a design-only
task. The current-iteration proposal and this history record distinguish the
future contract from that behavior. No file/feature appeared or moved, so authored
JSON navigation ownership is unchanged. Pre-existing working-tree edits remain
separate work.

### Design principle enforced or reconstructed

User intent is to continue the objective. The frontend submits and displays it;
the agent chooses continuation and task/source policy; the OS establishes effect
certainty and enforces generic authority/resource guarantees. Accepting intent is
not evidence that an old operation ended. Internal recovery should not become a
routine user task. Preserve prior evidence, saved work and explicit compatibility
rather than silently restarting the objective or weakening execution checks.

### Verification

Source/document review only; no application/OS code, tests, configuration or saved
run was changed. No provider request, reconciliation or resume was executed.
Planned regression cases are listed in the proposal; none are claimed as run.
WSL python3 scripts/project_docs.py and --check both passed: 265 files and
120 feature/doc leaves, including links and README reachability. Byte comparisons
confirmed that removing only the added proposal/index row/entry reproduces the
pre-edit issue/history content exactly. Fix IDs and the new anchors are unique.

<a id="fix-0111"></a>
## FIX-0111 — 2026-10-23 — Make Resume run directly through frontend, agent and OS

Status: implemented; verification below.
Related: [FIX-0027](#FIX-0027%20%E2%80%94%202026-10-18%20%E2%80%94%20Recover%20a%20known%20failed%20model%20operation%20with%20a%20new%20linked%20intent), [FIX-0100](#FIX-0100%20%E2%80%94%202026-10-21%20%E2%80%94%20Diagnose%20a%20Haiku%20timeout%20boundary%20after%20a%20retained%20foundation%20handoff), [FIX-0102](#FIX-0102%20%E2%80%94%202026-10-21%20%E2%80%94%20Resume%20a%20selected%20paused%20process%20with%20optional%20steering%20from%20the%20UI),
[FIX-0103](#FIX-0103%20%E2%80%94%202026-10-21%20%E2%80%94%20Verify%20the%20implemented%20scope%20of%20endpoint%20retries%20and%20UI%20recovery), [FIX-0105](#FIX-0105%20%E2%80%94%202026-10-21%20%E2%80%94%20Expose%20resume%20beside%20the%20selected%20paused%20run), [FIX-0110](#FIX-0110%20%E2%80%94%202026-10-23%20%E2%80%94%20Design%20one-click%20run%20resume%20across%20frontend%2C%20agent%20and%20OS).
Feature: UI-RESUME-01 (`docs/temporary/incidents/2026-10-23-ui-resume-design.md#ui-process-resume`).

### Problem

The user wants optional instructions followed by one Resume click. The process
chooser and requirement to resolve internal recovery state made the UI control
an operator procedure instead of continuation. They approved implementation of
the three-layer design in FIX-0110.

### What was wrong

The frontend chose a paused process. UI and OS validation refused unsettled work
before accepting intent, and cli.apply_resume mixed coding continuation with
transport. Prior FIX-0102/0105 correctly protected execution certainty but tested
process-level submission/discovery, not automatic run-level preparation, durable
request replay or agent continuation across restart. New agent source also changes
graph_digest, requiring a precise compatibility decision for retained runs.

### How it was fixed

Frontend: ui.html/ui-monitor.js expose inline optional instructions and direct
Resume, Resuming progress, persistent drafts/client request identity, replay after
lost acknowledgement and stale-response protection. No mandatory process chooser
or reconciliation form remains. The advanced process drawer stays available.

HTTP/CLI: ui.py accepts run-level requests with optional legacy process_id and
idempotent request_id, reloads saved settings, retains background failures and
restores pending requests after restart, including journal/metadata and activation
crash gaps. CLI resume accepts --text and calls the same agent service;
apply_resume is now only a compatibility wrapper.

Agent: agent/resume.py and controller.py own all-worker continuation, interrupted
source/review, eligible checkpoint reattachment, linked model retry and accepted
output recovery. Plans, steering receipts and outcomes survive interrupted
activation. Ordinary errors leave durable failed progress and a paused run.
Only the exact documented predecessor graph is migrated, with all other program
pins equal; the old/new identity is separately recorded and original manifests,
effects, authority, configuration, budgets, deadlines and cancellation are retained.

OS: runtime/processes.py accepts scoped/unscoped intent independently of unresolved
effects. runtime/resume.py and kernel.py prepare execution under coordinator
ownership, using host receipts, artifact-backed completed raw responses and a
bounded adapter lookup. inference.py retrieves saved HTTP Responses IDs, verifies
identity and terminal status and applies normal completion validation. OS readiness
is separate from application progress; accounting, reservations and callbacks are
restartable. Unknown outcomes remain uncertain and block new dispatch. No native
remote-cancel or host-descendant termination guarantee is claimed, and old
synchronous requests without recovery handles can still fail automatically.

Updated UI/inspection, agent workflow, process/kernel/inference, CLI and SDK module
guides and settings compatibility; UI/CLI/recovery/retrying/results usage; runtime
boundary/revision ledger/runbook and settings reference; onboarding;
current tracker; test inventory and JSON/generated navigation. Reviewed setup,
launch/configuration, provider installation, architecture, agent-service/
worker/repository, archive/export/history and maintenance guides. Their setup,
settings schema, policy, evidence and storage contracts remain unchanged and need
no additional edits. Pre-existing working-tree changes are separate work.

### Design principle enforced or reconstructed

The frontend submits user intent; the agent owns continuation/task/source policy;
the OS owns generic effect certainty and execution authority. Accepting Resume is
not proof of termination. Internal recovery/disposition should be automatic where
evidence permits, with a clear failure where it does not. Preserve immutable
outcomes and saved work, avoid duplicate effects/instructions, and use explicit
compatible-state migration instead of bypassing program pins or resetting limits.

### Verification

WSL integrated suites passed 159 tests with one frontend-wrapper skip in 158.55s
across test_resume, test_ui, test_runtime_general, test_recovery, test_model_retries,
test_inference_simulation, test_saved_credentials, test_ui_frontend, test_endpoints
and test_http_integration. After the final acknowledgement/request-ID changes,
the affected Resume/UI/general-OS suites passed 47 tests in 104.48s. The additional
settlement-crash regression exposed float wire usage being treated conservatively
as unknown integer accounting; integral counts are now restored without rounding.
The final test_resume suite passed all 14 cases after that correction.

Windows Node passed all 29 frontend checks on the final script. The WSL wrapper
skip is because its Node version is below 18; it is not counted as a frontend pass.
Coverage includes direct empty/nonempty-text Resume over real loopback HTTP in
both isolated and actual-project worktree modes, unchanged private edits and saved
settings, duplicate IDs, delayed/lost acknowledgement, post-activation restart,
multi-worker source accounting, atomic steering, exact predecessor/unknown graph
pins, provider/receipt recovery, unsupported/unknown status, bounded waits,
coordinator ownership and recovery accounting after a settlement crash.

Scoped Ruff and Python compilation passed. Documentation generation and --check
passed for 268 files and 120 feature/doc leaves. Prior-history byte preservation,
unique fix IDs/anchors, navigation ownership and task-added whitespace were checked.
Scoped Git whitespace passed with the existing CRLF-normalization notices only.
No browser visual QA, full repository suite or live-provider readiness is claimed.
No live provider, user saved-run execution/reconciliation, commit or push occurred.

<a id="fix-0112"></a>
## FIX-0112 — 2026-10-23 — Count retries and assess the saved Haiku timeout pause

Status: investigated; no implementation changed.
Related: [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries), [FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances), [FIX-0100](#FIX-0100%20%E2%80%94%202026-10-21%20%E2%80%94%20Diagnose%20a%20Haiku%20timeout%20boundary%20after%20a%20retained%20foundation%20handoff),
[FIX-0103](#FIX-0103%20%E2%80%94%202026-10-21%20%E2%80%94%20Verify%20the%20implemented%20scope%20of%20endpoint%20retries%20and%20UI%20recovery), [FIX-0111](#FIX-0111%20%E2%80%94%202026-10-23%20%E2%80%94%20Make%20Resume%20run%20directly%20through%20frontend%2C%20agent%20and%20OS).
Evidence: run 7086c575ef94 retry audit (`docs/temporary/investigations/2026-10-21-run-7086c575ef94.md#retry-count-audit--2026-10-23`).

### Problem

The user asked how many retries preceded the supplied run's pause, whether enough
recovery had been attempted and whether retry logic was faulty. FIX-0100 diagnosed
the same export but did not explicitly separate all retry/correction counts.

### What was wrong

No retry-counter defect was established. The final submitted Haiku call became
uncertain after 180.005032 seconds and bypassed automatic retry by design. The
one-extra-attempt allowance was unused, not exhausted. Across the run there were
zero endpoint retries, output adaptations or explicit linked model recoveries;
six application format corrections (five plus one), and one replacement foundation
task. These are different mechanisms. FIX-0100's confirmed diagnostic conflation
still prevents proving the exact timeout/disconnect/cancellation cause. Current
Resume cannot recover this saved synchronous Anthropic request without a completed
response or supported provider handle. This is an existing recovery-policy/
capability limit, not evidence that all approaches failed.

### How it was fixed

No implementation, configuration, project source or saved run changed. Appended
counts and the assessment to the existing report. Reviewed retry/inference/kernel
and worker/workflow module guides, recovery/retrying usage, runtime boundary and
current issue findings: they describe these guards and outstanding diagnostic/grant
issues accurately, so need no interface/settings/tracker edits. No file or feature
appeared or moved; authored JSON navigation is unchanged. Pre-existing working-tree
changes are separate work.

### Design principle enforced or reconstructed

Count actual durable submissions separately from grammar correction and task
replacement. The OS owns execution certainty, transport evidence, bounded retries
and accounting; the agent owns response grammar, task scope and acceptance. An
intentional uncertainty stop does not establish retry exhaustion or objective
impossibility. Preserve pending effects and original budgets/deadlines in recovery.

### Verification

Fresh export assertions passed: matching whole-file SHA-256, 119 effect outcomes,
absence of retry identities/extensions, five-plus-one correction node outputs,
180.005032-second interval and all 326 artifact sizes/digests. Inspected current
dispatch/classification/retry/Resume source and the existing one-submission
disconnect regression; no runtime suite was rerun. Windows Python lacks pytest;
native WSL returned E_ACCESSDENIED. A supplemental offline async probe was stopped
without a result and supplies no evidence. No provider request, original-run
resume/reconciliation, implementation fix, commit or push occurred.

Ordinary Windows documentation generation and --check each failed on exactly four
pre-existing Windows-mapped Zone.Identifier paths, as in FIX-0100. An in-memory
compatibility wrapper excluding only those four metadata paths then passed both
generation and check: 268 files, 120 feature/doc leaves, links and README
reachability verified. Checker source and metadata files were not edited. Authored
JSON and generated HTML navigation match their pre-task hashes. All prior history
and report bytes are preserved after removing only this task's additions; unique
fix IDs, required sections and added-text whitespace passed. The five inspected
runtime/worker source files retain their pre-task hashes. Historical verification
above remains unchanged.

<a id="fix-0113"></a>
## FIX-0113 — 2026-10-23 — Explain recurring Claude pauses against official transport guidance

Status: investigated; no implementation changed.
Related: [FIX-0068](#FIX-0068%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20an%20interrupted%20native%20inventory%20repair%20and%20retained%20progress), [FIX-0100](#FIX-0100%20%E2%80%94%202026-10-21%20%E2%80%94%20Diagnose%20a%20Haiku%20timeout%20boundary%20after%20a%20retained%20foundation%20handoff), [FIX-0103](#FIX-0103%20%E2%80%94%202026-10-21%20%E2%80%94%20Verify%20the%20implemented%20scope%20of%20endpoint%20retries%20and%20UI%20recovery),
[FIX-0111](#FIX-0111%20%E2%80%94%202026-10-23%20%E2%80%94%20Make%20Resume%20run%20directly%20through%20frontend%2C%20agent%20and%20OS), [FIX-0112](#FIX-0112%20%E2%80%94%202026-10-23%20%E2%80%94%20Count%20retries%20and%20assess%20the%20saved%20Haiku%20timeout%20pause).
Evidence and sources: Anthropic follow-up (`docs/temporary/investigations/2026-10-21-run-7086c575ef94.md#anthropic-documentation-follow-up--2026-10-23`).

### Problem

The user requested official Claude documentation research to explain recurring
pauses after the retry-count audit. An intentional uncertainty stop alone does
not explain why the integration repeatedly reaches that state.

### What was wrong

Current Anthropic preparation uses stream=false with a 32,000-token output ceiling
in this run, while the UI Haiku factory selects 180 seconds. The ordinary kernel
also applies that endpoint setting to the whole generation. The HTTP stream context
only buffers response bytes; it does not enable provider SSE. This is a concrete
integration mismatch with Anthropic's long-request/idle-connection guidance.
The application uses custom httpx, so the official SDK's ten-minute default and
two transient/timeout retries are not inherited. Any submitted uncertainty still
halts dispatch before the retry service; raising its counter or enabling SSE alone
would leave other parts of the failure mechanism intact.

All 37 completed Haiku requests took at most 16.470116 seconds and emitted at most
4,582 output tokens; the final request ran 180.005032 seconds without a retained
result. The exact underlying slow generation/provider/network/cancellation cause
is still unproved. A large output allowance does not establish actual output size.
This explains a credible recurring mechanism, not every historical pause or the
separate native Codex incident in FIX-0068.

### How it was fixed

No implementation, configuration or retained run changed. Added the sourced
follow-up to the existing run report, documented current buffering/total-timeout
semantics in the owning inference module guide, and expanded open run14 findings
with the combined transport/deadline/diagnostic repair. Reviewed retry/kernel/
settings/workflow guides, provider/recovery/retrying usage, runtime boundary and
settings reference. They accurately describe unchanged grants, defaults and
uncertainty rules, so need no additional interface or setup edits. No file or
feature appeared or moved; authored navigation ownership is unchanged.

### Design principle enforced or reconstructed

The application chooses generation allowances and task/response sizes. The OS and
adapter provide accurate transport/progress/termination facts and distinct bounded
execution controls. Internal streaming need not expose partial actions to an
agent: require a complete validated response before execution. Each provider
submission remains a charged durable intent. SDK retry convenience does not prove
remote termination or authorize replay of uncertain tool-bearing work.

### Verification

Read current official Anthropic API error/long-request, Python SDK timeout/retry
and streaming/final-message documentation. Two source-derived probes executed the
live prepare method and UI Haiku factory with inert stubs, confirming stream=false,
max_tokens=32000 and timeout_seconds=180. A third executed live KernelRuntime.execute
without an event loop, confirming uncertainty bypasses retries and a returned
known failure reaches the filter. Fresh export measurements established all 37
completed request intervals/output counts. No live inference, outage reproduction,
full runtime suite, source/configuration edit, saved-run resume, commit or push.

Documentation generation and check passed for 268 files and 120 feature/doc
leaves, including new links/anchors and README reachability. Used the previously
verified in-memory Windows compatibility filter for exactly four pre-existing
mapped Zone.Identifier paths; checker source and metadata files were unchanged.
Authored JSON and generated HTML navigation retain their pre-task hashes. Prior
history/report bytes and existing module/tracker text outside the additions are
preserved; unique IDs, required sections and added-text whitespace passed. The
four inspected source/default files retain their pre-task hashes. Existing
working-tree changes and historical test results are not claimed as this work.

<a id="fix-0114"></a>
## FIX-0114 — 2026-10-23 — Propose portable endpoint resilience and faster failure testing

Status: design/proposal only; no implementation changed.
Related: [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries), [FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances), [FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent),
[FIX-0096](#FIX-0096%20%E2%80%94%202026-10-21%20%E2%80%94%20Add%20opt-in%20shared-TPS%20and%20fault%20simulation%20without%20changing%20normal%20launches), [FIX-0111](#FIX-0111%20%E2%80%94%202026-10-23%20%E2%80%94%20Make%20Resume%20run%20directly%20through%20frontend%2C%20agent%20and%20OS), [FIX-0113](#FIX-0113%20%E2%80%94%202026-10-23%20%E2%80%94%20Explain%20recurring%20Claude%20pauses%20against%20official%20transport%20guidance).
Proposal: portable endpoint lifecycle and testing (`docs/temporary/incidents/2026-10-23-portable-endpoint-design.md#portable-endpoint-testing`).

### Problem

The user requested an implementation suggestion for a better testing experience,
with the local lane supporting both small cloud models and actual local inference.
A Claude-only timeout patch or a uniform faster-response assumption would not meet
that requirement.

### What was wrong

The current raw adapter/kernel share one broad endpoint timeout, while submitted
uncertainty blocks all dispatch. Lane names do not encode actual speed, streaming,
retrieval, cancellation or possible effects. The existing optional simulator paces
buffered real responses; that is useful but does not by itself test missing-terminal
SSE and real transport-stall handling. These are established design limits, not a
new runtime reproduction or evidence that local hardware inherently needs a fixed
latency. Unknown compute must remain accounted for even if its output is abandoned.

### How it was fixed

No implementation, saved configuration, launch default or retained run changed.
Added the proposed staged design to current-iter-issues.md: common lifecycle/SSE
normalization, separate editable timing profiles, modest caller response targets,
generation-only recovery with late-output fencing and retained capacity/accounting,
strict effectful uncertainty, tester progress/probes and offline/fixture/live tests.
The proposed narrower query barrier explicitly refines R13 only if implemented;
current boundary/revision guarantees remain unchanged. A one-slot local server
without verified cancellation cannot silently gain spare retry capacity.

Reviewed inference/retry/kernel/settings/inspection and simulator module guides,
simulator/provider/recovery usage, navigation, boundary and revision references.
They remain accurate for unchanged current behavior and need no proposed APIs
presented as implemented. Future stages list their required settings, usage, module,
revision and navigation updates. No files or feature leaves appeared or moved.
Existing working-tree changes remain separate work.

### Design principle enforced or reconstructed

Treat local/cloud as bindings, and configure behavior using trusted adapter facts
and explicit resource preferences. The OS owns transport, deadlines, evidence,
capacity, immutable attempts and safe delivery; the application owns response size,
profile selection, tasks and acceptance; the server owns GPU scheduling. A pure
query's logically abandoned response is not proof that its remote compute ended.
Keep testing fast and deterministic without weakening real-world effect certainty.

### Verification

Reviewed current adapter/admission/kernel/settings/simulator paths and official
Anthropic streaming, llama.cpp server and vLLM serving documentation. Audited the
proposal against no-spare-slot, second-unknown-retry, partial/late output, heartbeat,
restart/replay and original-budget cases. Listed regression cases are requirements,
not tests executed. No runtime test suite, live endpoint, generation, benchmark,
implementation edit, saved-run resume, commit or push occurred.

Documentation generation and check passed for 268 files and 120 feature/doc
leaves, including links/anchors and README reachability. Used the existing
in-memory compatibility filter for exactly four Windows-mapped Zone.Identifier
metadata paths; checker source and metadata files were not changed. Authored JSON
and generated HTML navigation retain their pre-task hashes. Prior tracker/history
bytes are preserved after removing only this task's proposal/entry/index row.
Stable fix IDs, required sections and added-text whitespace passed. Six inspected
implementation/settings files and current boundary/revision guides retain their
pre-task hashes. The 32k-at-5-TPS example was checked arithmetically (106.67 minutes),
not benchmarked. No proposed interface or behavior is claimed as implemented.

<a id="fix-0115"></a>
## FIX-0115 — 2026-10-23 — Split endpoint resilience into agent policy and independent OS mechanisms

Status: design review/investigation only; no implementation changed.
Related: [FIX-0022](#FIX-0022%20%E2%80%94%202026-10-18%20%E2%80%94%20Allow%20processes%20to%20finish%20without%20code%2C%20Git%2C%20or%20coding%20reports), [FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch), [FIX-0045](#FIX-0045%20%E2%80%94%202026-10-20%20%E2%80%94%20Filter%20safe%20one-off%20model%20failures%20with%20durable%20OS%20retries),
[FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances), [FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent), [FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification),
[FIX-0085](#FIX-0085%20%E2%80%94%202026-10-21%20%E2%80%94%20Preserve%20caller%20grammar%20in%20generic%20output%20recovery), [FIX-0114](#FIX-0114%20%E2%80%94%202026-10-23%20%E2%80%94%20Propose%20portable%20endpoint%20resilience%20and%20faster%20failure%20testing).
Clarification: agent/OS separation review (`docs/temporary/incidents/2026-10-23-portable-endpoint-design.md#endpoint-agent-os-split`).

### Problem

The user asked to split the endpoint/testing proposal into agent and OS design,
check it against the project's definitions and ensure OS independence.

### What was wrong

The earlier proposal correctly placed transport, limits and durable recovery in
generic services, but left replacement permission and run-level continuation too
implicit. Generation-only execution does not decide whether the caller permits
an answer to be discarded. Similarly, generic resource blocking does not authorize
the OS to choose coding task continuation or application pause policy. These are
design wording/authorization gaps, not implemented regressions. A separate existing
portability dependency was observed: agent/worker.py imports WriteScopeError from
a concrete runtime module. No resulting runtime failure was established.

### How it was fixed

No code, configuration, runtime boundary or saved run changed. Added an explicit
review after the existing proposal, preserving its earlier text and history.
Agent design owns preferences, replacement consent, response semantics and work
continuation. OS design owns provider normalization, generic timer/retry schemas,
admission/accounting, immutable outcomes and delivery fencing. Replacement requires
both caller consent and OS-verified absence of possible effects, plus isolated
delivery/capacity/budget guarantees. It cannot turn uncertain writes into queries.
Preserved existing generic OS output adaptation and the deferred shared library.
Listed separate generic OS conformance and agent/fake-runtime acceptance tests,
and the SDK-owned exception cleanup for future implementation.

Reviewed the primary agent/OS designs, current responsibilities/revisions,
architecture, RuntimePorts, affected service/kernel/inference/retry/process/settings
and SDK guides, and simulator/maintenance references. Their current definitions
remain accurate, so no current interfaces, accepted guarantees or setup/usage need
editing. The new section is explicitly a proposed refinement, including R13;
no file/feature appeared or moved and authored navigation is unchanged.

### Design principle enforced or reconstructed

The agent supplies program meaning and permitted flexibility; an independent OS
provides generic mechanisms and non-waivable guarantees through replaceable ports.
Provider protocols stay inside adapters and GPU scheduling stays in the server.
Automatic runtime assistance can execute declared policy without knowing tasks,
Git, coding grammar or acceptance. Caller permission is necessary but cannot
establish remote termination or weaken grants/resource/effect guards.

### Verification

Cross-read agent/runtime boundary, OS modules/processes and current responsibilities
against the proposed ownership split. A fresh AST import scan of 24 runtime/
settings/ports Python files found no direct imports of polyinference.agent. Four
agent graph/service modules were inspected and the worker exception dependency
was confirmed at worker.py:22 and its catch site. This is static source evidence,
not a dynamic isolation proof or newly executed general-agent runtime suite.
No provider, inference, runtime tests, implementation fix, resume, commit or push.
Proposed conformance cases are requirements, not test results.

Documentation generation and check passed for 268 files and 120 feature/doc
leaves, with links/anchors and README reachability verified. Used the existing
in-memory compatibility filter for exactly four Windows-mapped Zone.Identifier
metadata paths; checker source and metadata files were unchanged. Authored JSON
and generated HTML navigation retain their pre-task hashes. Prior proposal/history
bytes are preserved outside this task's added clarification/entry/index row. Unique
fix IDs, required sections and added-text whitespace passed. Six inspected source/
SDK/settings files and all four primary design/boundary/revision documents retain
their pre-task hashes. This does not claim runtime isolation or implementation.

<a id="fix-0116"></a>
## FIX-0116 — 2026-10-23 — Establish shared human and agent onboarding with required project memory

Status: implemented as documentation only; no application/OS implementation changed.
Related: [FIX-0004](#FIX-0004%20%E2%80%94%202026-10-19%20%E2%80%94%20Require%20agents%20to%20read%20and%20maintain%20a%20durable%20fix%20history), [FIX-0072](#FIX-0072%20%E2%80%94%202026-10-20%20%E2%80%94%20Align%20current%20OS%20and%20agent%20documentation%20with%20justified%20revisions), [FIX-0080](#FIX-0080%20%E2%80%94%202026-10-20%20%E2%80%94%20Add%20concise%20module%20docs%20and%20a%20complete%20human%2Fagent%20navigation%20tree),
[FIX-0098](#FIX-0098%20%E2%80%94%202026-10-21%20%E2%80%94%20Confirm%20automatic%20project%20documentation%20instructions%20and%20their%20limits), [FIX-0099](#FIX-0099%20%E2%80%94%202026-10-21%20%E2%80%94%20Create%20a%20source-backed%20illustrated%20developer%20onboarding%20guide), [FIX-0104](#FIX-0104%20%E2%80%94%202026-10-21%20%E2%80%94%20Explain%20the%20local-cloud%20Agent%20OS%20premise%20and%20shorten%20developer%20onboarding).
Entry point: contributor onboarding (`docs/contributor-onboarding.md`);
retained knowledge: project memory checklist (`docs/project-memory.md`).

### Problem

The user wants other humans and agents to acquire the same project-rule, design,
preservation and automation awareness by following documentation from README.
They explicitly require an agent to add that information to its memory, project
rules or project-specific content.md, so it informs subsequent requests.

### What was wrong

Existing instructions and the illustrated guide expose maintenance and design
rules, but no shared cross-harness procedure specifies how to initialize retained
contributor knowledge, verify a persistent save and refresh after context loss.
FIX-0098 established Codex instruction delivery and its limits; it did not provide
this broader setup procedure. Reading a page alone cannot establish another
platform's access, persistent memory or automatic compliance. This is a contributor
onboarding gap owned by developer documentation, not an OS memory-service defect.

### How it was fixed

Added docs/contributor-onboarding.md with human setup, required reading through
the tree, agent memory initialization, an every-request/restart/handoff routine
and a reusable onboarding prompt. Added docs/project-memory.md with project
purpose, explicit agent/OS/provider ownership, source/effect/history preservation,
documentation/FIX obligations, real automation and its limits. Both pages and root
AGENTS.md explicitly require agents to add this knowledge to available memory,
project rules or project-specific content.md, verify/report its location and
refresh it. Unavailable persistence must be reported with session-context/reload
fallback; no platform memory capability or background automation is invented.

Linked the procedure directly from README, dev-readme and docs/README, and from
AGENTS. Added maintenance rules for keeping both guides and retained notes current.
Registered two primary-doc leaves in JSON navigation and regenerated HTML.
Reviewed setup/testing, architecture, documentation tooling, the illustrated guide,
agent/OS boundary and revision/design routes, current/future issue indexes:
their environment, behavior, interfaces and existing teaching remain accurate.
They need no further edits because this adds contributor setup, not runtime
features or settings; the field guide already leads through developer onboarding.
No unrelated existing/staged work is claimed, reset, staged, committed or pushed.

### Design principle enforced or reconstructed

Make shared project knowledge inspectable, versioned and reloadable across people
and harnesses. The agent owns canonical memory, workflow, Git and acceptance; the
OS supplies generic execution/resource/effect guarantees. Contributor onboarding
must not impose coding prerequisites on OS programs. Distinguish source guidance,
loaded session context, verified persistent memory and automated structural checks;
preserve history, original evidence, current design status and user work.

### Verification

Native WSL documentation generation and --check passed: 270 maintained files and
122 feature/doc leaves, with links/anchors, primary ownership, README reachability
and current generated HTML. All 20 existing documentation-tool regressions passed
in 0.21 seconds. Both new guides are at most 80 lines; explicit MUST memory/rules/
content.md wording, fallback, task-start source hashes and new-guide whitespace
checks passed. All 109 source/test/tool/example files retain task-start hashes.
Scoped native Git whitespace passed before this entry; final history-preservation,
route/requirement checks and documentation generation/check are recorded at handoff.

Windows sandbox writes were unavailable and ordinary WSL launch returned access
denied; authorized WSL access enabled native authoring/checks without changing
checker source, inventory exclusions or download metadata. No Windows metadata
workaround was needed. Earlier history is preserved with a new stable ID/index.
No runtime suite, browser visual QA, live provider, saved-run execution, platform
memory write, credential change, commit or push occurred. These checks establish
repository guidance/navigation, not another assistant's future compliance.


<a id="fix-0117"></a>
## FIX-0117 — 2026-10-23 — Implement bounded streaming lifecycle and native/caller retry policy

Status: implemented v1; offline checks only, no live provider/local inference validation.
Related: [FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances), [FIX-0085](#FIX-0085%20%E2%80%94%202026-10-21%20%E2%80%94%20Preserve%20caller%20grammar%20in%20generic%20output%20recovery), [FIX-0111](#FIX-0111%20%E2%80%94%202026-10-23%20%E2%80%94%20Make%20Resume%20run%20directly%20through%20frontend%2C%20agent%20and%20OS),
[FIX-0114](#FIX-0114%20%E2%80%94%202026-10-23%20%E2%80%94%20Propose%20portable%20endpoint%20resilience%20and%20faster%20failure%20testing), [FIX-0115](#FIX-0115%20%E2%80%94%202026-10-23%20%E2%80%94%20Split%20endpoint%20resilience%20into%20agent%20policy%20and%20independent%20OS%20mechanisms).
Details: implementation status (`docs/temporary/incidents/2026-10-29-implementation-milestones.md#endpoint-testing-v1`) and
current behavior/configuration (`docs/guides/endpoint-testing.md`).

### Problem

The exported run stopped after its raw Haiku call exhausted a fixed 180-second
invocation timer. It had no endpoint retry before the uncertainty barrier. The
user requested the proposed repair with more OS-native retry followed by optional
agent policy, supporting small cloud models and actual local serving alike.

### What was wrong

The HTTP adapter requested buffered output and collapsed timeouts/disconnects
into an undifferentiated unknown. Its kernel timer ignored output progress.
FIX-0047 correctly refused blind replay of unknown effects, but lacked explicit
raw-generation delivery consent and physical/logical separation. Output adaptation
also started another transport loop, resetting its allowance. FIX-0085 covered
feedback semantics rather than shared transport counters. These are OS transport,
accounting and retry-composition defects; coding grammar remains agent-owned.

### How it was fixed

Added optional InferenceLifecycle endpoint settings and negotiated InferencePolicy
caller declarations. runtime/inference_stream.py performs bounded incremental
UTF-8/SSE framing and Anthropic/chat/Responses terminal assembly; inference.py
uses first-output/idle/total watchdogs and retains transport cause/stage. Pings
and lifecycle events do not extend meaningful-output deadlines. Hidden reasoning
is not retained; partial JSON/text cannot become an action. Gemini explicitly uses
buffered mode. There is no silent streaming-to-buffered resend.

ModelRetries executes native allowance first, then declared caller retries, records
separate counters/source, and shares root deadline/counters across output adaptation.
Fresh coding configs choose two native retries; bare OS default remains one (now
configurable 0–3). Compaction helper deadlines inherit the parent's effective
logical cutoff. Each new submission retains normal grants, cancellation, budgets,
capacity, finishing reserves and original per-attempt evidence.

Kernel isolation requires explicit consent, built-in raw adapter/tool-free wire
facts and remaining allowance/time. One undelivered generation per lane can be
isolated; its effect stays uncertain and its physical reservations stay held.
A replacement requires spare capacity. Single-slot callers receive an uncertain
logical result without submitting a duplicate; another unknown remains a barrier.
Independent work is permitted without weakening unknown native/tool/effect guards.
Retained delivery_result fences late physical results across replay/restart.
Resume may retrieve isolated status/receipts without requiring their resolution
for unrelated readiness. Native/simulator adapters do not claim this new safety fact.
Optional absent settings preserve old canonical serialization; saved explicit
configurations do not silently acquire the new profile/consent.

Updated inference/retry/kernel/services/settings/SDK guides, complete settings,
boundary/revisions/runbook, investigation status, test inventory and navigation.
Reviewed provider setup, architecture, deployment/implementation, task/acceptance
and repository guides: their provider credentials, broad ownership, host setup and
coding source/acceptance rules remain valid and need no additional edits.

### Design principle enforced or reconstructed

The OS owns generic execution facts, bounded native assistance, accounting and
non-waivable authority/capacity guards. The agent declares additional retry consent,
output targets and semantic recovery. Lost delivery does not prove execution stopped;
logical replacement never fabricates physical capacity or delivers discarded output.
No Git, task graph, reply grammar or acceptance policy is added to generic runtime.

### Verification

Offline lifecycle, retry, resume, simulator and frontend-wrapper selection passed
120 tests with one Linux Node-wrapper skip before final additions; independent
Windows Node checks passed all 30 browser-logic cases. The expanded lifecycle and
probe selection passed 21 cases, and small/large UI output-target cases passed.
Final related Python selection: 270 passed in 174.62 seconds. After final safety
changes, lifecycle/context/retry/resume selection: 113 passed in 32.03 seconds.
All 30 Windows Node browser-logic cases passed; package/affected-test Ruff passed.
All five example configurations validated. The attached historical configuration
retains its exact canonical serialization, native allowance 1 and absent opt-ins.
Documentation generation and --check passed for 274 files / 123 feature/doc leaves.
Initial failures exposed feature negotiation wiring, changed fixture expectations
and nonboolean UI disabled state; these were corrected. No live Claude, local GPU,
production fault injection, browser visual QA or historical-run execution occurred.
The commit is labelled v1 untested as requested; fixture results are not readiness.

<a id="fix-0118"></a>
## FIX-0118 — 2026-10-23 — Add explicit endpoint profiles, generic warm-up and timing inspection

Status: implemented v1; bring-up tooling with offline fixture coverage.
Related: [FIX-0115](#FIX-0115%20%E2%80%94%202026-10-23%20%E2%80%94%20Split%20endpoint%20resilience%20into%20agent%20policy%20and%20independent%20OS%20mechanisms), [FIX-0117](#FIX-0117%20%E2%80%94%202026-10-23%20%E2%80%94%20Implement%20bounded%20streaming%20lifecycle%20and%20native%2Fcaller%20retry%20policy).

### Problem

Testing small cloud stand-ins and cold local inference required different timing
budgets and an explicit inexpensive warm-up, with enough diagnostics to distinguish
queueing, first output, active output, backoff and physical uncertainty.

### What was wrong

The local lane name described a routing slot, not endpoint latency/safety. The UI
had no explicit deployment timing choice or bounded generic probe. A separate probe
without serialization/preserved uncertainty could ignore surviving compute and
undercount capacity. This testing workflow belongs to the application, not the OS.

### How it was fixed

agent/system_settings.py owns explicit small-cloud/local-inference/buffered timing
overlays; providers, physical capacity and saved configurations stay explicit.
agent/endpoint_probe.py registers an ordinary artifact-only OS process and submits
one 64-token query, with no tools, Git, workspace, retries or coding services.
It saves its actual RuntimeConfig alongside the journal. UI clicks alone submit
probes; opening/polling/snapshot viewing never warms a model. Probe state serializes
with launches/resumes and remains blocking after uncertainty/server restart until
actual retained terminal reconciliation is observed. There is no cross-runtime
admission claim. UI OS inspection/export retains progress, deadline, transport
cause/stage, caller policy and isolated-computation facts. Fresh UI selects 4096
raw output tokens inside the unchanged hard cap and one additional caller retry.

Added the endpoint-testing guide and updated UI/config/settings/simulator/test
routes and file ownership. Adjacent project selection, credential loading and
accepted-output delivery guides need no change: probes do not select/edit projects,
change credential sources or deliver coding products. The TPS simulator still
paces completed real responses; it does not simulate actual streaming/GPU decoding.

### Design principle enforced or reconstructed

Profiles, warm-up and testing preferences are caller application policy. Generic
OS processes provide grants, admission, budgets, durable facts and termination
rules without requiring coding services. Test convenience cannot waive physical
uncertainty, turn lane names into safety guarantees or claim measured hardware.

### Verification

Generic probe fixtures establish one submitted query, 64-token bound, retained
usage and no repository/workspace/task creation. UI manager fixtures establish
explicit submission, serialization and restart retention. All 30 Node browser-logic
checks passed, including on-click-only probe submission and pending guards.
The final related Python selection passed 270 cases; the final focused safety
selection passed 113. Documentation generation/check passed (274 files, 123 leaves). No live warm-up was submitted.

<a id="fix-0119"></a>
## FIX-0119 — 2026-10-23 — Move workspace scope errors to the public agent/OS port

Status: implemented; backward-compatible exception identity.
Related: [FIX-0054](#FIX-0054%20%E2%80%94%202026-10-20%20%E2%80%94%20Defer%20the%20shared%20library%20and%20assign%20current%20fixes%20to%20OS%20or%20agent), [FIX-0115](#FIX-0115%20%E2%80%94%202026-10-23%20%E2%80%94%20Split%20endpoint%20resilience%20into%20agent%20policy%20and%20independent%20OS%20mechanisms).

### Problem

The worker imported WriteScopeError from concrete runtime.workspace_state, binding
an otherwise replaceable agent graph to one OS implementation for exception handling.

### What was wrong

The shared boundary omitted a structured failure type that the worker must inspect.
The class was owned by an internal workspace implementation rather than public
ports, contrary to the established agent/OS split. FIX-0054 removed broader policy
coupling but did not cover this remaining exception dependency.

### How it was fixed

Defined WriteScopeError in ports.py; worker.py imports it there. workspace_state.py
re-exports the identical class for existing runtime callers. Structured detail,
message, catch behavior and workspace enforcement remain intact. Updated public
SDK, worker and workspace primary guides. No extra shared strategy library or
OS coding dependency was introduced.

### Design principle enforced or reconstructed

Agents depend on public contracts/ports and own workflow responses to failures.
An OS implementation can be replaced without importing its storage/workspace
internals into the agent graph. Compatibility does not require duplicate classes.

### Verification

The lifecycle fixture confirms public and compatibility imports are identical.
Focused Ruff checks passed after import cleanup. The related 270-case selection included general-agent, capability-boundary,
context, retry, resume, provider and UI suites; all passed. Final focused safety
selection passed 113 cases. Documentation generation/check passed (274 files,
123 leaves), and Git whitespace checks passed.
This changes exception ownership, not scope grants or source mutation semantics.


<a id="fix-0127"></a>
## FIX-0127 — 2026-10-26 — Integrate reliability fixes into the simple OS branch

Status: implemented and verified offline; five unchanged baseline test failures remain.
Related: FIX-0083–0086, FIX-0088–0090, FIX-0115–0119 and the retained
reliability fix log (`design-docs/implementation/FIXES.md`).

### Problem

The runtime reliability branch and codex/simple-os-v1 diverged from main. The user
requested a local merge and push making simple-os-v1 contain both histories.

### What was wrong

The fix branch extended an older monolithic adapter; simple-os-v1 had split generic
kernel/settings/capabilities, in-place Git integration, source/authority safeguards,
streaming recovery and richer shared snapshots. Taking either conflicted side
wholesale would discard independent fixes. Stacking response validation over the
existing transport retries also multiplied the response-repair allowance.

### How it was fixed

Merge the reliability branch into codex/simple-os-v1, adapting generic response
validation, shared recovery accounts and progress observations into the split
KernelRuntime. Preserve the compatibility adapter, registered tool authority,
unknown-execution guards, streaming transport and in-place repository rules.
Retain both check-purpose policy and exact-tree semantic completion, shared-check
preparation, versioned modules, source offers, linked worker exceptions and bounded
stagnation. Keep response exhaustion from refilling through transport retries.
Shared schema-v2 snapshots also project the incoming attempt/recovery/progress
records. Update affected module/configuration/design guides and navigation.
Retained project knowledge is refreshed and read back in AGENTS.md.

Preserve the original query's physical identity and index later response repairs.
Unknown attempts retain admission holds across restart; an older root response
cannot settle a later unknown repair. Explicit reconciliation settles attested
physical attempts, while original-query recovery updates its indexed receipt.
Interruption during the replacement window preserves the settled prior receipt
and accepted replacement instead of copying the logical wait state over it.
Retain operator recovery across the new progress checkpoint, explicit cancellation,
paged reads and isolated tool homes/caches. Do not hide cache-named source paths
from scope checks; the incoming cache fixture now uses the actual tool environment.
The integration audit (`docs/temporary/investigations/2026-10-26-branch-integration-audit.md`) records the full
conflict matrix and verification limits.

### Design principle enforced or reconstructed

Integrate histories without erasing either branch's tested guarantees. Coding
policy stays in the agent; the OS enforces generic grants, resource lineage,
certainty and truthful observations. Retry layering cannot multiply authority or
reset original budgets, and private source is not accepted shared output.

### Verification

The initial complete merged-tree run produced **566 passed, 22 failed, 2 skipped**
(590 cases, 1694.32 seconds); its source/test inputs were unchanged during the run.
All 17 integration failures passed in the corrected-case rerun. The final affected
retry/recovery/progress/runtime/cache/source suite produced **78 passed, 1 skipped,
1 deselected** in 245.71 seconds. It includes all five cross-branch regressions and
the interruption/cache corrections found by the intermediate checks. Separate
critical restart/operator-recovery checks passed all six cases.

Across the complete run and subsequent focused reruns, using the latest result
for each of **592 distinct cases**, results are **585 passed, 5 failed, 2 skipped**.
This is not a single all-green full-suite run. All five remaining failures also
reproduced on untouched `26da7f7`: the short-deadline lifecycle fixture, fixed-time
pacing observation, expired-deadline resume diagnostic and two simulated-worker
output-limit fixtures. Their tests and production defaults remain unchanged; the
audit (`docs/temporary/investigations/2026-10-26-branch-integration-audit.md#verification-record`) lists them.

Ruff, Python source compilation, Node syntax and all **30 frontend tests** passed.
An offline wheel built with cached build tools; its new modules/UI asset, current
retry source and runtime adapter/kernel imports were verified. Documentation
generation/check passed for **297 files / 127 feature/doc leaves**, as did whitespace
checks. The two environment skips require Node/npm in the normal test PATH; the
bundled Node independently ran the frontend tests, but native npm was unavailable.

The command sandbox's async SQLite probe timed out; runtime tests used approved
host execution with disposable fixture state. No live inference or historical
application run was executed. Fresh integrated program/state pins are required;
historical runs remain on their pinned source. Setup/provider credentials, accepted
revisions U01–U04 and future-work proposals require no behavior edit: no new
provider/authentication flow or repair of those unrelated gaps is claimed. Earlier
fix entries and the separate execution-profile worktree remain unchanged.

<a id="fix-0128"></a>
## FIX-0128 — 2026-10-26 — Establish real local Strata setup and mixed-lane capacity evidence

Status: configuration/investigation complete; product test failed; no framework implementation changed.
Related: [FIX-0127](#FIX-0127%20%E2%80%94%202026-10-26%20%E2%80%94%20Integrate%20reliability%20fixes%20into%20the%20simple%20OS%20branch), [FIX-0117](#FIX-0117%20%E2%80%94%202026-10-23%20%E2%80%94%20Implement%20bounded%20streaming%20lifecycle%20and%20native%2Fcaller%20retry%20policy), [FIX-0118](#FIX-0118%20%E2%80%94%202026-10-23%20%E2%80%94%20Add%20explicit%20endpoint%20profiles%2C%20generic%20warm-up%20and%20timing%20inspection),
and the live investigation (`docs/temporary/investigations/2026-10-26-local-strata-live-test.md`).

### Problem

The user requested one autonomous real local-model Minecraft test after the merge,
with Strata, the installed Qwen IQ1_M, 64K context and batch 1, preserving uncommitted
source for review. Native planning stopped twice before provider submission despite
working authentication and local inference readiness.

### What was wrong

The run's shared input ceiling was initially sized for the local lane. Native
review required 54,085 then 103,227 conservative bytes, exceeding 49,152 then 98,304.
Current native model metadata permits a larger endpoint; this was setup capacity,
not an authentication failure. Local workers also stalled amid repeated reads,
invalid action JSON and conflicting create writes. The observed context omissions
and low-bit model are possible contributors, not isolated proven causes.

### How it was fixed

Configured the actual installed qwen3.8-flash-next-coder-iq1_m at 65,536 server
context with one request/batch group, verified Codex/local readiness, and restored
an exited foreground server through its supported owned-runtime interface.
Fresh attempt 3 uses native 500,000/shared 400,000, below the cached 95% effective
window with 16,384 output headroom. Local input remains 49,152 conservative bytes.
Previous states, source, limits and journals remain unchanged. Isolated repository
mode and conflict/hash-checked provisional export preserve the user's unborn
pi-dev branch without commits. Configuration guidance and this evidence record
are documentation changes; no transport, context or agent implementation fix is
claimed. The final run paused at 19:43:30 Toronto, exit 2, with no runnable tasks
after local locomotion/menu and their bounded recoveries stalled. Private failed
source remains separate. The user target holds only the checked partial export.

### Design principle enforced or reconstructed

Endpoint metadata, configured limits, prepared bytes and actual provider capacity
are distinct facts. New setup cannot rewrite old program pins or replenish linked
recovery allowances. The agent owns task allocation/acceptance and Git policy; the
OS owns generic effects, certainty and admission. A tested partial source milestone
or private runtime commit is not accepted gameplay or a user-branch commit.

### Verification

Real local and Codex probes passed; Strata reports the requested model, 65,536
context, serving/requested concurrency 1 and prompt-and-validate structured output.
No Haiku or simulation was used. Baseline 11 tests passed; the native storage
recovery and final independent exported-tree rerun passed 25. Final prerequisites
and six-file syntax checks passed. Actual browser control checks still show an
unplayable canvas and no menus; a final-private menu snapshot also failed its real
DOM module probe. No game acceptance is claimed. All 179 physical local generations
and 13 validation failures remain accounted, with zero uncertain effects. Linked
recoveries retained original accounts/deadlines and max depth 1. Supported CLI/UI
exports and cumulative/private review diffs preserve partial provenance. Physics
attempts retained no net source delta; menu recovery retained the unchanged private
shell. Owned services were stopped and source remains uncommitted. Documentation
generation/check passed
for 298 files / 128 feature/doc leaves; Git whitespace checks passed. Earlier full
framework-suite results are historical, not rerun for these documentation changes.

<a id="fix-0129"></a>
## FIX-0129 — 2026-10-27 — Correct documentation drift and assess retained workflow reliability

Status: documentation corrected and history investigated; no application/OS implementation changed.
Related: [FIX-0080](#FIX-0080%20%E2%80%94%202026-10-20%20%E2%80%94%20Add%20concise%20module%20docs%20and%20a%20complete%20human%2Fagent%20navigation%20tree), [FIX-0094](#FIX-0094%20%E2%80%94%202026-10-21%20%E2%80%94%20Recheck%20queue%20documentation%20and%20correct%20missed%20overview%2Fsettings%20references), [FIX-0098](#FIX-0098%20%E2%80%94%202026-10-21%20%E2%80%94%20Confirm%20automatic%20project%20documentation%20instructions%20and%20their%20limits),
[FIX-0117](#FIX-0117%20%E2%80%94%202026-10-23%20%E2%80%94%20Implement%20bounded%20streaming%20lifecycle%20and%20native%2Fcaller%20retry%20policy), [FIX-0127](#FIX-0127%20%E2%80%94%202026-10-26%20%E2%80%94%20Integrate%20reliability%20fixes%20into%20the%20simple%20OS%20branch), [FIX-0128](#FIX-0128%20%E2%80%94%202026-10-26%20%E2%80%94%20Establish%20real%20local%20Strata%20setup%20and%20mixed-lane%20capacity%20evidence).
Report: documentation and cross-run reliability audit (`docs/temporary/investigations/2026-10-27-documentation-and-reliability-audit.md`).

### Problem

The user requested a documentation compliance/correctness/concision audit and a
manager-level review of retained runs. The tree passed, but module navigation,
settings explanations and verification claims lagged behind the reliability merge.

### What was wrong

Link/ownership checks establish structure, not prose accuracy, responsibility
quality, length or all standalone HTML links. Merge appendices duplicated source
descriptions while module indexes and nested settings remained incomplete.
Guidance confused the 32000 hard output ceiling with the fresh 4096 raw target,
described native startup low effort while turns send medium, and retained stale
resume-overlay and whole-run-pause descriptions. This recurs after FIX-0094:
structural regression coverage still cannot detect semantic overview drift.
These are documentation ownership defects; suspected implementation changes are
separately reported rather than adopted as new design or silently implemented.

### How it was fixed

Updated module ownership/protocol/retry/inspection guides, settings reference,
setup/testing, current configuration/recovery/UI/tester routes and maintenance
limits. Split checks and agent reliability into focused guides with defaults,
bounds and linked invariants/tests. Repaired archived graph reference URLs while
preserving layout, behavior and historical provenance. Updated JSON navigation,
generated HTML and development/issue indexes. Refreshed retained AGENTS knowledge.

Added the linked report comparing earlier Haiku incidents and recent real-Qwen
tests: containment, diagnostics and explicit recovery improved, while task
convergence and browser/product delivery remain unproven. Different models,
baselines/configurations and attempts prevent a controlled overall speed trend.
The report preserves native effort, documentation-checker and legacy-smoke code
follow-ups, existing runtime gaps and baseline failures as unimplemented work.
Original saved runs, historical FIX bodies and pre-existing local work are retained.

### Design principle enforced or reconstructed

Documentation must explain effective behavior and its owning layer, not merely
link every source file. Preserve agent task/Git/memory/acceptance policy, generic
OS authority/accounting/certainty and provider execution boundaries. Distinguish
request targets from ceilings, attempted work from accepted contributions, current
checks from historical evidence, and bounded failure containment from successful
product delivery. Preserve older evidence and explicitly correct later summaries.

### Verification

Documentation generation and --check passed for 303 files / 133 feature/doc leaves;
all 20 existing documentation-tool tests passed. Offline schema/default and five
example-validation checks, archived-link/graph-data preservation, source/test
baseline hashes, earlier FIX-body preservation, focused-guide lengths and task
patch whitespace were checked. The report records reviewed adjacent guides and
remaining tooling/runtime limits. Existing local FIX-0128/configuration/navigation
edits are preserved, not claimed as newly implemented work. Two concurrently added
workflow-readiness reports were registered without claiming their probes/authorship.
No live provider, historical-run execution, game repair, full runtime suite,
commit or push occurred.

<a id="fix-0130"></a>
## FIX-0130 — 2026-10-27 — Explain long-run stopping rules and management qualification gates

Status: investigation/report complete; recommendations proposed; no implementation changed.
Related: [FIX-0127](#FIX-0127%20%E2%80%94%202026-10-26%20%E2%80%94%20Integrate%20reliability%20fixes%20into%20the%20simple%20OS%20branch), [FIX-0128](#FIX-0128%20%E2%80%94%202026-10-26%20%E2%80%94%20Establish%20real%20local%20Strata%20setup%20and%20mixed-lane%20capacity%20evidence), [FIX-0129](#FIX-0129%20%E2%80%94%202026-10-27%20%E2%80%94%20Correct%20documentation%20drift%20and%20assess%20retained%20workflow%20reliability).
Report: meeting brief (`docs/temporary/investigations/2026-10-27-workflow-readiness-brief.md`) and
engineering analysis (`docs/temporary/investigations/2026-10-27-workflow-readiness-analysis.md`).

### Problem

The user needs a senior meeting report because long-running workflows have not
finished. Literal stopping conditions, likely causes and agent/OS responsibilities
must be clear enough to choose engineering work and a meaningful qualification gate.

### What was wrong

Request success, grammar validity, novelty and product completion can be conflated.
Reviewed October 24–26 Minecraft runs did not reach accepted end-to-end delivery,
despite finite subtask successes. The latest final stop was worker stagnation and
exhausted semantic recovery, after two corrected native input-ceiling stops. Saved
history is not necessarily visible/useful next-call memory. More precise module
contracts did not consistently produce smaller tasks or effective recovery.

### How it was fixed

Produced a read-aloud brief and source-grounded analysis of context/memory,
cutoffs versus malformed JSON and clipped diagnostics, distinct retry/correction/
stall counters, dependency and role policy, resource lineage, unknown execution,
source authority, acceptance and declared U01–U04 OS gaps. Added proposed local
qualification, bounded worker state, evidence-based recovery and integrated gates.
These are recommendations, not implemented or validated repairs. No agent, runtime,
provider, fixture, configuration or game behavior changed; no model was dispatched.
The concurrent FIX-0129 documentation audit and all other edits were preserved,
not claimed as authored here. It also registered these new report paths in the tree.

### Design principle enforced or reconstructed

The agent includes host controller code and owns task semantics, grammar, canonical
memory, progress and recovery strategy. The generic OS owns execution facts,
derived context views, accounting and safe effects; providers own generation.
Failure containment is distinct from productive completion. Improve continuity and
recovery without refilling accounts or weakening source/uncertainty guarantees.

### Verification

Inspected current source at 5fe92f3, saved reports and operation records read-only.
Eleven automatic local schema follow-ups used unchanged payloads and no supplied
replacement; nine became schema-valid and two failed again. This supports format
resampling, not task repair. Original 179-generation/13-validation-failure counts
and empty physics/unchanged menu deltas remain intact. No live run or old state was
resumed. Documentation/navigation checks passed for 303 files / 133 feature/doc
leaves, and whitespace checks passed; exact results are in the review evidence. No full framework
suite or new model result is claimed. Project knowledge remains in AGENTS.md and
was read back. Existing execution guides, setup/authentication and onboarding rules
remain applicable; this report does not change their contracts or claim OS gaps fixed.

<a id="fix-0131"></a>
## FIX-0131 — 2026-10-27 — Verify preserved cloud-resolution fixes and distinguish review from repair

Status: history/source/data investigation; no implementation changed.
Related: [FIX-0127](#FIX-0127%20%E2%80%94%202026-10-26%20%E2%80%94%20Integrate%20reliability%20fixes%20into%20the%20simple%20OS%20branch), [FIX-0130](#FIX-0130%20%E2%80%94%202026-10-27%20%E2%80%94%20Explain%20long-run%20stopping%20rules%20and%20management%20qualification%20gates), FIX-0125/0126 in the
implementation log (`design-docs/implementation/FIXES.md`).

### Problem

The user recalled a cloud-resolution fix for stalls and asked whether it existed
or was overwritten, requesting an enhancement to the management report.

### What was wrong

Cloud senior review, configurable read-only diagnosis and cloud coding recovery
were easy to conflate. The prior report also needed to distinguish a quota's
ability to override roles from proof of an override in this actual run. The saved
final replacements were proposed as local workers by the cloud senior itself.

### How it was fixed

Verified that 309713c (checking agent), 073f523 (FIX-0125 exception review) and
cb2fae5 (FIX-0126 stagnation) are ancestors of 5fe92f3. Diagnosis source is identical
to the fix tip. The pre-merge stagnation graph already bypassed diagnosis and
parked for senior review; default diagnosis role was worker from its introduction.
Recorded all four final stalls reaching cloud senior review, configured cloud
checking agents with zero diagnosis records, and requested/allocated replacement
roles. The earlier storage recovery was proposed and issued as a cloud specialist.
The separate unmerged diagnostic execution profile is unrelated to automatic rescue.

Enhanced both management reports and clarified the worker guide. A new explicit
cloud-first repair policy is proposed, not implemented. No runtime code, model,
configuration, test fixture, historical record, other worktree or budget changed.

### Design principle enforced or reconstructed

Trace actual control flow and pre-allocation intent before attributing a failure
to a merge or allocator. Cloud review is a decision boundary; repair execution
requires an explicit scoped task. New agent recovery policy must preserve provider
constraints, source authority, original accounts/deadlines and known-effect guards.

### Verification

Read-only Git ancestry/blob/graph comparisons and saved SQLite/proposal/backend
inspection support the finding of no overwritten cloud-resolution mechanism.
Machine-local cloud-resolution-audit-2026-10-27.json retains the evidence. Report
links/navigation and whitespace checks cover documentation maintenance; no new
model call, old-run resume, live recovery test or full framework suite is claimed.
The report's proposed cloud-first execution policy remains unverified. Current
project knowledge is refreshed/read back in AGENTS.md; adjacent runtime/context,
provider and recovery contracts remain unchanged.

<a id="fix-0132"></a>
## FIX-0132 — 2026-10-27 — Make local stalls transfer to bounded cloud coding and narrow planner assignments

Status: implemented in the uncommitted working tree; fixture verification complete;
fresh live qualification remains pending. Related: [FIX-0127](#FIX-0127%20%E2%80%94%202026-10-26%20%E2%80%94%20Integrate%20reliability%20fixes%20into%20the%20simple%20OS%20branch),
[FIX-0130](#FIX-0130%20%E2%80%94%202026-10-27%20%E2%80%94%20Explain%20long-run%20stopping%20rules%20and%20management%20qualification%20gates), [FIX-0131](#FIX-0131%20%E2%80%94%202026-10-27%20%E2%80%94%20Verify%20preserved%20cloud-resolution%20fixes%20and%20distinguish%20review%20from%20repair), implementation FIX-0125/0126.

### Problem

The user observed coarse local assignments, repeated local failures without cloud
implementation takeover, excessive stalls and planner assumptions about unsupported
OS tools. The latest Minecraft attempt paused with no runnable tasks despite
43/256 and 87/256 calls used by the failing lineages. Cloud review alone did not
produce cloud coding. The top current-version issue links the combined
requirements and implementation record (`docs/temporary/proposals/2026-10-27-local-task-and-cloud-recovery.md`).

### What was wrong

The agent bounded semantic depth without a dedicated cloud implementation route.
Normal task-share rounding could demote a proposed specialist repair. A valid
empty/deferred plan could abandon recoverable local work, while broad task and
capability instructions encouraged unsuitable assignments. This is application
policy; generic OS settlement/accounting was not the missing coding decision.

### How it was fixed

Added agent-owned cloud eligibility/normalization before proposal validation,
`max_cloud_recoveries` (default one, range zero to three), lineage counters,
failure/changed-condition/source context and quota protection. Eligible clean local
retry/defer/stop/omitted decisions become actual cloud-specialist coding tasks even
after ordinary semantic depth is spent. Pending ordinary consumers are cloned and
rewired transitively; started contracts stay pinned. Conflicting deltas remain
preserved while automatic repair starts at the current base. Raw model proposals
remain separate from effective decisions/adjustments; final empty-queue blockers
state why cloud recovery is unavailable.

Planner instructions require one behavior/focused check per local task and expose
actual tool inventory: no browser/MCP/persistent service API or native-tool bypass.
Compact task contract/lineage review views avoid repeating dispatch/base/workspace
envelopes while retaining canonical records, specs, source pins and constraints.
Updated primary guides, configuration/design references, historical report pointers,
navigation and project knowledge; the issue is first in current issues and linked
at the top of the README. Preserved unrelated changes and all old live evidence.

### Design principle enforced or reconstructed

Cloud management, diagnosis and coding are distinct. Productive recovery is a
bounded application intent, not permission to weaken OS enforcement. Every linked
attempt inherits original calls/tokens/operations/grants/deadline. Unknown effects,
explicit cancellation, published work, unavailable cloud and depleted physical
resources remain blockers; cloud failure cannot bounce to local or reset counters.
A role rename on the same backend is not a changed condition. Already-linked
pending recovery supersession remains unsupported rather than resetting an account.
Validated local and cloud recovery roles survive allocation and are revalidated
before side effects. New policy uses
fresh program/config/state pins; no preserved run was migrated or resumed.

### Verification

Latest results across 228 selected cases: 227 passed and one unchanged baseline
100 ms provider-resume diagnostic failure. This combines group runs and targeted
reruns; it is not an all-green full-suite claim. The groups returned 57 passes;
49 passes/two UI poll timeouts; and 116 passes/one serial-policy timeout/one known
baseline failure. All three load-sensitive cases passed sequentially in 36.86
seconds without changing their deadlines. Two final role/validation checks and
six allocation/recovery checks passed; the duplicate ten-task case was interrupted
while the main planning group completed that case successfully. Exact coverage,
commands by source group and limits are in the linked implementation record.
Early checks exposed prompt/context overhead and a multi-task review overflow;
the prompt was compressed and task inputs projected without raising the default
context limit. Actual cloud dispatch, shared accounts/deadlines, source handoff,
bounded failure and transitive pending replanning are covered. Ruff, whitespace,
wheel contents and documentation generation/check passed (306 files / 134 leaves).
The initial offline build lacked setuptools; isolated temporary build dependencies
resolved packaging without modifying the active environment. No live model or
Minecraft qualification is claimed. Runtime boundary, endpoint/authentication,
setup and generic context/uncertainty contracts were reviewed; they need no policy
change because tools, grants, source authority and original accounts stay intact.
Project knowledge was saved/read back in AGENTS.md and docs/project-memory.md.

<a id="fix-0133"></a>
## FIX-0133 — 2026-10-27 — Plan remaining reliability fixes by ownership and map historical failure coverage

Status: investigation and proposed implementation report; no fixes implemented.
Related: [FIX-0127](#FIX-0127%20%E2%80%94%202026-10-26%20%E2%80%94%20Integrate%20reliability%20fixes%20into%20the%20simple%20OS%20branch), [FIX-0128](#FIX-0128%20%E2%80%94%202026-10-26%20%E2%80%94%20Establish%20real%20local%20Strata%20setup%20and%20mixed-lane%20capacity%20evidence), [FIX-0129](#FIX-0129%20%E2%80%94%202026-10-27%20%E2%80%94%20Correct%20documentation%20drift%20and%20assess%20retained%20workflow%20reliability),
[FIX-0130](#FIX-0130%20%E2%80%94%202026-10-27%20%E2%80%94%20Explain%20long-run%20stopping%20rules%20and%20management%20qualification%20gates), [FIX-0131](#FIX-0131%20%E2%80%94%202026-10-27%20%E2%80%94%20Verify%20preserved%20cloud-resolution%20fixes%20and%20distinguish%20review%20from%20repair), [FIX-0132](#FIX-0132%20%E2%80%94%202026-10-27%20%E2%80%94%20Make%20local%20stalls%20transfer%20to%20bounded%20cloud%20coding%20and%20narrow%20planner%20assignments).
Report: run reliability implementation plan (`docs/temporary/proposals/2026-10-27-run-reliability-plan.md`).

### Problem

The user requested a scheduled detailed plan for the latest run's executive
directions, explicit OS versus agent implementation ownership, and an assessment
against earlier failure records. The request explicitly excluded implementation.

### What was wrong

Older recommendations and current uncommitted cloud takeover can be conflated.
Cloud review did not imply cloud coding in the saved failing replacements, while
fixture-tested policy does not establish live convergence. Historical provider,
context, planning, source reuse, semantic and acceptance failures need different
owning-layer changes rather than one generalized retry or larger budget.

### How it was fixed

Added a report with direction-to-package traceability, detailed proposed designs,
current status/paths, tests/invariants/limits, staging and qualification gates.
Separated agent ledger/planning/cloud/repair/acceptance from generic OS context,
data-policy/allocation/limit/residency enforcement, provider setup and developer
tooling. Mapped twenty failure/gap families, explicitly identifying prospective
gaps and partial/out-of-scope coverage. Inspected historical reports and current
source, and queried latest attempt-02/03 SQLite records read-only. Reproduced
49+130 local physical attempts, 2+11 schema failures and 38+107 local-result
history omissions; confirmed zero diagnosis records and zero saved uncertain effects,
requested/issued local replacement roles, root account links and 43/87 calls used.
Added navigation, current-issue/investigation pointers and a retained AGENTS note.
All pre-existing implementation/documentation changes remain their original work.

### Design principle enforced or reconstructed

Productive recovery is application policy, including the host controller; the OS
must enforce generic authority, data constraints, accounting, admission and effect
certainty. Source retention, valid grammar, novel evidence and real product
completion are separate. Existing cloud takeover must be qualified rather than
reimplemented from an older report. A plan covering recurring mechanisms is not
proof that most historical failed products would complete. No implementation,
live model call, old-run resume, commit or push is authorized by this report.

### Verification

Documentation generation and `--check` both passed for 307 maintained files /
135 feature/doc leaves; `git diff --check` and the new report's whitespace review
passed. Preservation hashes match for all 133 snapshotted implementation, test,
example and script files, including pre-existing uncommitted work, and all twenty
selected historical database/journal files. AGENTS.md's retained project note was
read back. No framework suite or live workload was rerun; historical test/live
results remain attributed to their original reports. Adjacent execution, setup
and ownership guides require no behavioral edit for a planning report. The report
uses scoped source/history evidence, not an exhaustive revalidation of all prior
fixes or a statistical counterfactual completion estimate.

<a id="fix-0134"></a>
## FIX-0134 — 2026-10-27 — Enforce static process data/allocation policy and uniform limits

Status: implemented; final combined verification recorded in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: FIX-0072 U01–U03, [FIX-0127](#FIX-0127%20%E2%80%94%202026-10-26%20%E2%80%94%20Integrate%20reliability%20fixes%20into%20the%20simple%20OS%20branch), [FIX-0133](#FIX-0133%20%E2%80%94%202026-10-27%20%E2%80%94%20Plan%20remaining%20reliability%20fixes%20by%20ownership%20and%20map%20historical%20failure%20coverage).

### Problem
Registered mandatory data/distribution/limit declarations could differ from actual execution authority.
### What was wrong
Generic registration stored declarations without checking them; dispatch used global limits and role bindings.
### How it was fixed
Added runtime/process_policy.py registration/dispatch checks, optional run-wide data_policy, declared-location/classification/destination validation and static hard-rule rejection. Unequal process/runtime limits reject. Recovery preserves data policy as well as grants/limits. Coding defaults declare a real static harness contract. New runtime pin simple-os/3 requires fresh state.
### Design principle enforced or reconstructed
The OS honors or rejects generic mandatory constraints before effects; lane/URL names do not attest constrained placement. Application cloud staffing remains separate.
### Verification
Five new registration-denial regressions pass; intermediate generic fixtures exposed placeholder destination/role declarations and were corrected, retaining non-coding execution coverage. Combined/final results and limits remain in the stage record; no preserved run is migrated.

<a id="fix-0135"></a>
## FIX-0135 — 2026-10-27 — Retain paused residency until explicit safe hibernation

Status: implemented; final combined verification in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: U04 in FIX-0072, [FIX-0127](#FIX-0127%20%E2%80%94%202026-10-26%20%E2%80%94%20Integrate%20reliability%20fixes%20into%20the%20simple%20OS%20branch).

### Problem
A completed paused driver silently stopped counting against max_workers.
### What was wrong
Capacity counted unfinished Python tasks rather than durable logical residency.
### How it was fixed
Added durable process-residency admission generations, explicit hibernate after settlement/fencing, release on terminal finish and readmission on start. Clean process parking explicitly hibernates; unsettled effects/permits/reservations prevent release. The ProcessPorts boundary exposes the generic operation.
### Design principle enforced or reconstructed
Logical residency and provider physical holds are separate. A stopped driver or lost connection never proves remote termination or frees unknown capacity.
### Verification
New paused-resident/hibernation/replay regression passes. Generic deadline fixtures now retain uniform authority and explicitly hibernate before starting another worker. Restart/unknown-effect combined checks remain part of final verification.

<a id="fix-0136"></a>
## FIX-0136 — 2026-10-27 — Preserve bounded worker state and condition response repair on real errors

Status: implemented; final combined verification in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: [FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances), [FIX-0058](#FIX-0058%20%E2%80%94%202026-10-20%20%E2%80%94%20Complete%20OS%20I%2FO%20safety%20and%20compaction%20verification), [FIX-0130](#FIX-0130%20%E2%80%94%202026-10-27%20%E2%80%94%20Explain%20long-run%20stopping%20rules%20and%20management%20qualification%20gates).

### Problem
Optional history omission could remove current digests/errors; immediate schema retries reused input without the new error.
### What was wrong
Shared senior memory was not a bounded automatic worker fact ledger. The awaited response retry window had no production owner feedback builder.
### How it was fixed
Added agent/worker_memory.py with an 8192-byte source/generation-bound projection, trajectory/evidence references, recent digests/errors and next-step guidance. Worker inputs include root resource state/finishing reserves. A generic synchronous response-repair callback offers agent-owned error feedback through the existing guarded window; callback failures remain diagnostics. Agent/state pins advance to agent-7/2.6.
### Design principle enforced or reconstructed
The application owns canonical task semantics; the OS owns physical validation attempts, bounds and immutable pins. No recursive repair allowance or execution of partial output is introduced.
### Verification
New ledger invalidation/idempotence and real error-conditioned two-attempt tests pass. Existing agent/cloud focused cases pass in intermediate runs. Context/retry/native combined checks and live limitations are recorded separately in the stage record.

<a id="fix-0137"></a>
## FIX-0137 — 2026-10-27 — Retarget unstarted recovery consumers without new resource accounts

Status: implemented; final combined verification in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: [FIX-0088](#FIX-0088%20%E2%80%94%202026-10-21%20%E2%80%94%20Declare%20shared-check%20preparation%20owners%20before%20parallel%20dispatch), [FIX-0089](#FIX-0089%20%E2%80%94%202026-10-21%20%E2%80%94%20Make%20explicit%20retained-source%20handoff%20actionable%20during%20planning), [FIX-0132](#FIX-0132%20%E2%80%94%202026-10-27%20%E2%80%94%20Make%20local%20stalls%20transfer%20to%20bounded%20cloud%20coding%20and%20narrow%20planner%20assignments).

### Problem
Replacing a failed provider could not rewire an already-linked pending recovery consumer safely.
### What was wrong
Blind cloning would drop the consumer's predecessor and mint a fresh allowance; the earlier safe implementation rejected the shape.
### How it was fixed
Review exposes eligible pending recovery lineage. Replanning retargets its original exception to the new pending assignment, preserving contract/source/predecessor and original depth/counts. It rejects an admitted/started consumer or effects, and publication atomically updates retirement/replacement records. Paired behavior/focused_check and declared check required_paths also make task completion closure explicit.
### Design principle enforced or reconstructed
Changing pending dependency identity does not renew authority. Started contracts remain immutable; cloud coding stays an application decision subject to OS data policy.
### Verification
The previous unsafe-clone negative fixture remains applicable. Positive transitive retarget, restart and account-preservation coverage is tracked in the stage record; no live convergence claim follows from planner guidance.

<a id="fix-0138"></a>
## FIX-0138 — 2026-10-27 — Add reproducible workflow qualification and physical-attempt metrics

Status: implemented; narrow offline/live gates passed; exact framework results/limits in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: [FIX-0086](#FIX-0086%20%E2%80%94%202026-10-21%20%E2%80%94%20Separate%20setup%20prerequisites%20from%20final%20product%20acceptance), [FIX-0130](#FIX-0130%20%E2%80%94%202026-10-27%20%E2%80%94%20Explain%20long-run%20stopping%20rules%20and%20management%20qualification%20gates), [FIX-0133](#FIX-0133%20%E2%80%94%202026-10-27%20%E2%80%94%20Plan%20remaining%20reliability%20fixes%20by%20ownership%20and%20map%20historical%20failure%20coverage).

### Problem
Unit/build success and generation activity did not demonstrate integrated product completion.
### What was wrong
There was no repeatable short workflow/settled-resume gate with independent checks and identical source/profile pins.
### How it was fixed
Added scripts/qualify_workflow.py corpus/manifests/independent checks and scripts/browser_check.mjs real DOM entry/input/pause/save/reload. Agent qualification metrics feed live/saved monitor data without double-counting logical/physical usage. Four fresh disposable trials include one ordinary settled run-level resume. The fixture provider is explicitly distinct from live inference.
### Design principle enforced or reconstructed
Useful completion needs actual behavior on accepted source. A finite browser check owns its server/process cleanup; it does not invent browser/MCP capabilities for the model.
### Verification
Initial fixture execution exposed a missing disposable Git baseline and retained that failed evidence; the harness now initializes its own disposable baseline. Final offline/live/browser results must be read from the stage record, not inferred from the presence of the harness.

<a id="fix-0139"></a>
## FIX-0139 — 2026-10-27 — Validate maintained HTML/settings and correct smoke/baseline fixtures

Status: implemented; final results in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: [FIX-0080](#FIX-0080%20%E2%80%94%202026-10-20%20%E2%80%94%20Add%20concise%20module%20docs%20and%20a%20complete%20human%2Fagent%20navigation%20tree), [FIX-0129](#FIX-0129%20%E2%80%94%202026-10-27%20%E2%80%94%20Correct%20documentation%20drift%20and%20assess%20retained%20workflow%20reliability).

### Problem
Green Markdown/tree checks missed maintained HTML anchors; schema/default drift and legacy fixture assumptions obscured real verification status.
### What was wrong
Validation omitted most rendered documentation HTML; live smoke inherited in-place mode despite asserting unchanged source. Deadline/pacing fixtures raced preparation and simulator assertions expected an obsolete 32000 target.
### How it was fixed
Extended maintained documentation HTML/anchor validation with explicit UI/template/upstream boundaries. Added exact settings-schema/default generation/check. Smoke explicitly selects isolated mode. Fixtures synchronize submitted/provider events, bound lookup independently within a usable deadline and assert the configured 4096 target. Production deadlines and unknown-effect rules are unchanged.
### Design principle enforced or reconstructed
Tooling must test its actual contract and retain adverse evidence; structural/schema checks do not prove prose or product semantics.
### Verification
Documentation generation passes at the current inventory. New HTML/default regressions, original baseline cases and final documentation/package results are recorded in the stage record. No real smoke/model call is claimed merely from repairing its mode.

<a id="fix-0140"></a>
## FIX-0140 — 2026-10-27 — Remove conflicting native startup effort from the UI preset

Status: implemented; verification in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: [FIX-0129](#FIX-0129%20%E2%80%94%202026-10-27%20%E2%80%94%20Correct%20documentation%20drift%20and%20assess%20retained%20workflow%20reliability), [FIX-0133](#FIX-0133%20%E2%80%94%202026-10-27%20%E2%80%94%20Plan%20remaining%20reliability%20fixes%20by%20ownership%20and%20map%20historical%20failure%20coverage).

### Problem
UI launcher selected low reasoning effort while the actual native turn used Endpoint.reasoning_effort, default medium.
### What was wrong
Two configuration surfaces implied different effective settings.
### How it was fixed
Removed the UI launcher's low override; explicit endpoint effort remains the native turn authority. Existing user-supplied commands are retained; no best-effort/model-performance result is inferred.
### Design principle enforced or reconstructed
Report configured and actually sent provider settings faithfully. Correcting configuration ambiguity is separate from improving model competence.
### Verification
Source/fixture native turn checks and UI configuration regressions are part of the combined verification. No new reasoning-level benchmark is claimed.

<a id="fix-0141"></a>
## FIX-0141 — 2026-10-27 — Bound replacement host drivers by the original account deadline

Status: implemented; final combined verification in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: [FIX-0089](#FIX-0089%20%E2%80%94%202026-10-21%20%E2%80%94%20Make%20explicit%20retained-source%20handoff%20actionable%20during%20planning), [FIX-0127](#FIX-0127%20%E2%80%94%202026-10-26%20%E2%80%94%20Integrate%20reliability%20fixes%20into%20the%20simple%20OS%20branch), [FIX-0137](#FIX-0137%20%E2%80%94%202026-10-27%20%E2%80%94%20Retarget%20unstarted%20recovery%20consumers%20without%20new%20resource%20accounts).

### Problem
A linked replacement with a newer process start could keep its host driver running after its inherited root deadline, even though new effects were already prohibited.
### What was wrong
The generic driver timer used only the process start and wall limit. Existing account inheritance and dispatch coverage did not test a continuation waiting without submitting an effect.
### How it was fixed
Processes.start takes the earlier of its own cutoff and the durable process-account deadline. The regression uses a long child wall limit and a near-expired inherited deadline with a non-returning continuation.
### Design principle enforced or reconstructed
Recovery keeps the original account and deadline for host execution as well as effects. A new process identity cannot renew time authority.
### Verification
The new regression failed before the change and passed afterward; the selected deadline/restart/unknown-effect tests passed (3 tests). The full suite and final qualification results are recorded in the stage record. No preserved run was resumed or rewritten.

<a id="fix-0142"></a>
## FIX-0142 — 2026-10-27 — Preflight browser qualification in the actual check environment

Status: implemented; qualification results in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: [FIX-0086](#FIX-0086%20%E2%80%94%202026-10-21%20%E2%80%94%20Separate%20setup%20prerequisites%20from%20final%20product%20acceptance), [FIX-0138](#FIX-0138%20%E2%80%94%202026-10-27%20%E2%80%94%20Add%20reproducible%20workflow%20qualification%20and%20physical-attempt%20metrics).

### Problem
The first live qualification preflight launched Chromium, but its configured worker check could not locate Playwright.
### What was wrong
The verification harness inherited dependency variables that the generic OS correctly removes from command environments. That preflight tested a different environment from actual checks.
### How it was fixed
Browser dependency and Chromium paths are pinned explicitly in command argv. Preflight uses the same runtime tool_environment as configured checks. Cancellation retains a failed qualification result and does not continue new trials. No OS environment filtering or source grants were weakened.
### Design principle enforced or reconstructed
Qualification must exercise the actual execution contract. Infrastructure readiness cannot depend on hidden supervisor state or be inferred from an unrelated successful launch.
### Verification
Through actual OS configured checks, the valid fixture passed and bad-save/missing-export fixtures failed in real Chromium. The aborted live trial remains preserved; its owned service drained with zero pending requests. New live qualification uses fresh state and a separate service instance. Exact results and limits are in the stage record.

<a id="fix-0143"></a>
## FIX-0143 — 2026-10-27 — Trigger qualification interruption after settled patch operations

Status: implemented; live continuation verification in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: [FIX-0138](#FIX-0138%20%E2%80%94%202026-10-27%20%E2%80%94%20Add%20reproducible%20workflow%20qualification%20and%20physical-attempt%20metrics), [FIX-0142](#FIX-0142%20%E2%80%94%202026-10-27%20%E2%80%94%20Preflight%20browser%20qualification%20in%20the%20actual%20check%20environment).

### Problem
Four live small workflows completed and passed independent Chromium checks, but the intended fourth interruption did not happen.
### What was wrong
The qualification hook recognized only files.write; the actual worker correctly used files.patch. The gate stayed red because there was no verified resume.
### How it was fixed
The hook recognizes successful changed observations from files.write/patch/delete and source-changing shell commands. Reads and failed edits do not trigger interruption. A fresh fifth trial exercises the fault while the four successful ordinary trials remain preserved with identical runtime/model/resource pins.
### Design principle enforced or reconstructed
A successful product check cannot substitute for an unexecuted fault scenario. Test injection must follow actual settled effects and the gate must reject a missing continuation.
### Verification
The retained initial results show four passing product outcomes and a failed qualification gate. Mutation-selector regressions and the additional live settled-resume outcome are recorded in the stage record. No old trial source, accounts or acceptance checks are repaired by the supervisor.

<a id="fix-0144"></a>
## FIX-0144 — 2026-10-27 — Include direct native worker effects in physical job reporting

Status: implemented; final reporting verification in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: [FIX-0138](#FIX-0138%20%E2%80%94%202026-10-27%20%E2%80%94%20Add%20reproducible%20workflow%20qualification%20and%20physical-attempt%20metrics), [FIX-0143](#FIX-0143%20%E2%80%94%202026-10-27%20%E2%80%94%20Trigger%20qualification%20interruption%20after%20settled%20patch%20operations).

### Problem
The live resumed cloud task succeeded, but its task summary showed zero native jobs.
### What was wrong
The new summary selected inference-attempt rows only. Effectful native jobs deliberately bypass response retries and retain their physical result directly under effect/, so those jobs were omitted. Runtime execution, original accounts and provider records were intact.
### How it was fixed
Physical reporting selects retry-attempt rows when present, otherwise the direct model/native effect once, and still requires provider-submission evidence. Task lineage and live/saved summaries share that view. Qualification now also retains source archives/diffs, exact dependency versions and full stable profile/tool inventory for reproducibility.
### Design principle enforced or reconstructed
Count canonical physical work once, including jobs that cannot safely be response-replayed. Reporting repairs cannot create charges, change execution or rewrite historical journals.
### Verification
The regression proves direct native jobs are included and adding their retry rows cannot double-count them. Four selected metric regressions passed. The live cloud continuation has three confirmed direct worker jobs on its original account; corrected metrics are projected from retained journals separately from the original qualification results. Final suite/provenance checks are in the stage record.

<a id="fix-0145"></a>
## FIX-0145 — 2026-10-27 — Keep bounded worker-state eviction replay idempotent

Status: implemented; final combined verification in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: [FIX-0136](#FIX-0136%20%E2%80%94%202026-10-27%20%E2%80%94%20Preserve%20bounded%20worker%20state%20and%20condition%20response%20repair%20on%20real%20errors).

### Problem
Replaying the same bounded worker projection after byte-limit eviction published an unnecessary new revision.
### What was wrong
The projection reused already-trimmed facts but reset eviction counts to zero. Earlier replay coverage exercised only views that needed no byte eviction.
### How it was fixed
Eviction counts accumulate within the same source/generation view and reset with source invalidation. A regression uses sixteen valid deeply nested paths to force real byte eviction, then requires identical facts and revision on replay.
### Design principle enforced or reconstructed
Derived bounded facts must replay idempotently, including their metadata; packing cannot invent new progress or erase evidence of omitted facts.
### Verification
The regression failed with eviction counts 9→0 before the fix. Focused replay and final-suite results are in the stage record. The previous full run was stopped after 219 passes so the final full run can use the exact corrected source. Live qualification views had zero byte evictions; no grants, budgets or accepted source were changed.

<a id="fix-0146"></a>
## FIX-0146 — 2026-10-27 — Keep endpoint probing compatible with mandatory placement policy

Status: implemented; final affected-suite verification in the stage record (`development-docs/reliability-implementation-2026-10-27.md`).
Related: [FIX-0134](#FIX-0134%20%E2%80%94%202026-10-27%20%E2%80%94%20Enforce%20static%20process%20data%2Fallocation%20policy%20and%20uniform%20limits), [FIX-0139](#FIX-0139%20%E2%80%94%202026-10-27%20%E2%80%94%20Validate%20maintained%20HTML%2Fsettings%20and%20correct%20smoke%2Fbaseline%20fixtures).

### Problem
The explicit artifact-only endpoint probe was rejected when the endpoint had unspecified placement metadata.
### What was wrong
The application probe built a mandatory location rule from endpoint.physical_location, which guesses from a URL. That declaration conflicted with the newly enforced unknown-location policy.
### How it was fixed
The probe declares its actual static protocol class and local binding, leaving placement unrestricted at process level. The copied run-wide DataPolicy remains mandatory and rejects incompatible or unknown location before submission. One-call/no-tools/no-Git bounds remain. Retry fixtures now declare their one-call limit before runtime registration; UI pin and user-brief assertions follow the new version and equivalent compact instructions.
### Design principle enforced or reconstructed
Callers must declare authority they can establish. Lane/URL guesses cannot satisfy mandatory placement, and changing a fixture request cannot alter a registered resource envelope.
### Verification
The full 651-case run returned 646 passes and five integration/compatibility failures. After fixes, all 73 affected lifecycle/retry/brief/UI cases passed, including unspecified/local/cloud probe metadata and two fail-closed constrained cases. The final 655-case inventory is covered by passing results across the full run and affected rerun; see the stage record. This is not presented as a single all-green full run.

<a id="fix-0147"></a>
## FIX-0147 — 2026-10-27 — Prepare the scheduled real-local Minecraft test without early inference

Status: preparation/configuration only; the scheduled live outcome is pending.
Related: [FIX-0128](#FIX-0128%20%E2%80%94%202026-10-26%20%E2%80%94%20Establish%20real%20local%20Strata%20setup%20and%20mixed-lane%20capacity%20evidence), [FIX-0138](#FIX-0138%20%E2%80%94%202026-10-27%20%E2%80%94%20Add%20reproducible%20workflow%20qualification%20and%20physical-attempt%20metrics), [FIX-0146](#FIX-0146%20%E2%80%94%202026-10-27%20%E2%80%94%20Keep%20endpoint%20probing%20compatible%20with%20mandatory%20placement%20policy).

### Problem

The user requested autonomous setup and a fresh Minecraft live test at 22:30
America/Toronto, using the installed local IQ1_M model instead of Haiku and leaving
changes uncommitted for morning review. Preparation started before that time.

### What was wrong

No new framework defect is established. The existing target has unborn pi-dev and
untracked prior source; default in-place publication would conflict with the user's
uncommitted-delivery requirement. Sandbox GPU visibility also differs from the host.

### How it was fixed

No application/OS implementation changed. Created a one-occurrence in-thread app
heartbeat for 22:30 local and read back its saved schedule. Prepared the exact new
prompt, isolated fresh-state agent configuration, real Strata 65536/one-slot/group
configuration, technical check and execution handoff under the ignored local path
`../testing/minecraft-v1-live-2026-10-27-2230/`. Retained 320 framework and twelve
target-source hashes. Verified existing ChatGPT login and installed model component
presence without exposing credentials. Refreshed retained project rules in AGENTS.md.

### Design principle enforced or reconstructed

Future execution authorization permits preparation without claiming an early live
result. Agent Git/source/acceptance policy remains separate from generic OS authority,
accounting and provider GPU scheduling. Preserve prior source, immutable attempts,
original resources/deadlines and uncertain execution. Private isolated history must
not become a commit on the user's branch; exported partial work is not acceptance.

### Verification

Codex login status reports ChatGPT authentication; host GPU inspection finds the
16 GB RTX 3080 Laptop with no inference process. Strata inventory reports requested
IQ1_M components present. Existing Python environment imports current source and
`pip check` passes. Configuration/schema, launch-plan and documentation checks are
recorded in the local preparation receipt. No model readiness request, server,
live run, game change, framework suite, commit or push was performed in preparation.
Setup, provider, configuration/export, lifecycle, reliability and implementation
guides were reviewed; their existing interfaces remain applicable and need no edits.
No maintained file/feature appeared or moved, so authored navigation is unchanged.
Actual start, provider readiness, independent gameplay checks and final outcome
must be recorded after the time gate; earlier qualification results remain historical.

Execution handoff, 2026-10-27 22:38 Toronto: scheduled setup began after the 22:30
wake-up; frozen current-source CLI started at 22:33:26.984356 local. Actual Strata
metadata confirms IQ1_M, context 65536 and one requested/effective slot. Real local
and Codex readiness passed; specialist setup completed successfully and initial
planning is active. The target baseline remains unchanged/uncommitted. Host checks
passed 25 tests; actual baseline Chromium still has zero controls/terrain rectangles
and z=undefined. The finite baseline preview closed. The existing heartbeat now
quietly monitors this already launched run every fifteen minutes, with duplicate
launch forbidden; final export/behavior verification/cleanup and outcome are pending.
Evidence and continuation live in the run's REPORT.md. No framework implementation
or prior runtime state changed; this handoff does not claim product completion.

Continuation handoff, 2026-10-27 23:42 Toronto: the first driver paused at 23:28:06
on confirmed-stopped 4096-token output exhaustion, without uncertain effects or a
development report. Supported exports, a database backup, resource records and
private source were retained before one documented same-state CLI Resume at
23:39:26. The worker's original identity/start/deadline remain; calls 52→55 and
steps 90→95 verify no refill. Configuration/source pins and target hashes remain
unchanged. The live report records the output/thinking-budget limitation and
forbids identical exhausted recovery without a changed condition. This is testing
and bounded continuation, not a framework fix or accepted gameplay claim.


<a id="fix-0148"></a>
## FIX-0148 — 2026-10-28 — Record the scheduled live result and preserve checked partial delivery

Status: investigation/test completed; partial delivery, original product objective unmet.
Related: [FIX-0147](#FIX-0147%20%E2%80%94%202026-10-27%20%E2%80%94%20Prepare%20the%20scheduled%20real-local%20Minecraft%20test%20without%20early%20inference), [FIX-0128](#FIX-0128%20%E2%80%94%202026-10-26%20%E2%80%94%20Establish%20real%20local%20Strata%20setup%20and%20mixed-lane%20capacity%20evidence), [FIX-0132](#FIX-0132%20%E2%80%94%202026-10-27%20%E2%80%94%20Make%20local%20stalls%20transfer%20to%20bounded%20cloud%20coding%20and%20narrow%20planner%20assignments), [FIX-0138](#FIX-0138%20%E2%80%94%202026-10-27%20%E2%80%94%20Add%20reproducible%20workflow%20qualification%20and%20physical-attempt%20metrics), [FIX-0144](#FIX-0144%20%E2%80%94%202026-10-27%20%E2%80%94%20Include%20direct%20native%20worker%20effects%20in%20physical%20job%20reporting).
Evidence and exact review paths: scheduled live investigation (`docs/temporary/investigations/2026-10-28-minecraft-live-test.md`).

### Problem

The scheduled autonomous test needed a real local IQ1_M lane, actual Codex setup,
long-run evidence and uncommitted morning delivery. Earlier unit/qualification
success did not establish playable Minecraft or full original features through 2018.

### What was wrong

The original browser still used z against the x/y core. The fresh run improved
entry/control/save behavior, but local tasks repeatedly stalled and needed bounded
cloud coding. Its first pause was output exhaustion under the pinned 4096 raw target
and thinking budget; the final loading recovery stopped on provider model capacity.
No single model/quantization/context root cause is established. The application owns
product convergence and browser integration; provider capacity is an external failure.
The earlier small qualification gate covered narrower cases, not this full objective.

### How it was fixed

No framework implementation changed. Ran the exact prompt on a 320-file frozen copy
of the dirty current source with fresh state, real Strata/Qwen 65536/one-slot serving
and existing Codex login; no Haiku/simulation. Retained pre-resume exports, database
and private source before one supported same-state continuation, with original worker
identity/start/deadline and charged counters. Four automatic cloud coding recoveries
completed; loading recovery failed on capacity and remained private/unreviewed.

Supported final CLI/status/patch and full UI exports, exact reviewed/provisional
source, private failed trees/diffs, canonical metrics and independent Chromium
artifacts remain under the local run directory. After twelve original target hashes
and new-path conflict checks, applied exact reviewed tree c24e088 uncommitted on
unborn pi-dev. Six paths changed, including one new browser-entry test. No manual
game implementation, model/config rewrite, budget refill, user commit or push occurred.
Updated the investigation, issue/index/navigation pointers and retained AGENTS note.

### Design principle enforced or reconstructed

Task meaning, source reuse, acceptance and Git policy remain in the agent; generic
execution certainty, grants and accounting remain in the OS; actual serving/capacity
remain in providers. Keep execution, reviewed increments and full product acceptance
distinct. Preserve immutable source/config pins, original root resources and failed
private work. A useful partial delivery must not erase the failed live result.

### Verification

Final host Node checks passed all 44 tests. Real Chromium passed entry/movement,
explicit window-blur, pause/timing, seed validation/determinism and thirteen save/
storage assertions, including bytes surviving page reload. Repository API loading
was a separate diagnostic; browser load/list and restored play are absent. Gravity
and jumping are absent, and both text fields leak arrow input into movement. Native
OS focus switching remains inconclusive in headless Chromium. Most requested
Minecraft gameplay and UI remain unfinished; no final acceptance was attempted.

Canonical final metrics report 280 submitted raw generations, 46 native jobs,
26 response-validation failures and 214 raw context-omission receipts. Native jobs
may contain multiple turns. The final NativeJobStopped effect is confirmed stopped;
zero effects are uncertain. All five linked recoveries preserve predecessor/root,
limits, deadlines and equal/narrower grants. Frozen source/config hashes match.
Owned Strata stopped with exact owner/instance guards; previews/inhibitors ended.
Documentation generation/check and whitespace checks passed. Adjacent setup/provider,
configuration/export, reliability/qualification and boundary guides remain accurate;
no interface change required edits. The full framework suite was not rerun for
this investigation/documentation-only work. The one-time heartbeat was deleted.


<a id="fix-0149"></a>
## FIX-0149 — 2026-10-28 — Isolate Minecraft live failures against frozen source and canonical evidence

Status: investigation complete; repairs proposed, no framework/game implementation changed.
Related: [FIX-0148](#FIX-0148%20%E2%80%94%202026-10-28%20%E2%80%94%20Record%20the%20scheduled%20live%20result%20and%20preserve%20checked%20partial%20delivery), [FIX-0132](#FIX-0132%20%E2%80%94%202026-10-27%20%E2%80%94%20Make%20local%20stalls%20transfer%20to%20bounded%20cloud%20coding%20and%20narrow%20planner%20assignments), [FIX-0136](#FIX-0136%20%E2%80%94%202026-10-27%20%E2%80%94%20Preserve%20bounded%20worker%20state%20and%20condition%20response%20repair%20on%20real%20errors), [FIX-0137](#FIX-0137%20%E2%80%94%202026-10-27%20%E2%80%94%20Retarget%20unstarted%20recovery%20consumers%20without%20new%20resource%20accounts), [FIX-0144](#FIX-0144%20%E2%80%94%202026-10-27%20%E2%80%94%20Include%20direct%20native%20worker%20effects%20in%20physical%20job%20reporting).
Detailed findings and proposed repair order: failure isolation (`docs/temporary/investigations/2026-10-28-minecraft-failure-isolation.md`).

### Problem

The final capacity error explained the stop but not the preceding hours of weak
convergence, repeated recovery or the remaining broken gameplay. The user requested
isolation of everything that went wrong using the retained live report.

### What was wrong

Canonical evidence identifies twelve areas with distinct owners/confidence. The raw
4096 target caused thirteen cutoffs despite a 16384 hard allowance; 24 raw responses
failed grammar/schema validation. The chat adapter sends no schema constraint on
this path. Five later local tasks stagnated, including three read-only tasks with
66 generations and no edit attempt. Conservative context packing used a 49152-byte
bound on a real 65536-token server; 214 calls omitted optional history and actual
prompt usage never exceeded 13839 tokens. No state byte eviction is demonstrated.

A corrected search retained an obsolete path-specific tool error in worker memory.
The diagnosis packet omitted the failing entry/test and granted no reads; it could
not identify the harness's early clock restoration. Test.ok misuse and wrong blur
event targets also undermined early integration tests. Final Node tests missed text
field input leakage and did not supply real browser feedback to the workers.

Clean failed model operations take the controller pause path rather than generating
semantic exception packets for cloud takeover. The final native job's brokered
effects correctly blocked generic replay, requiring an application continuation
policy that was not automatic. Capacity, local quality, test coverage and recovery
policy are separate findings; no single quantization/packing root cause is proven.

### How it was fixed

No implementation fix was applied. Added a maintained failure-isolation report and
source/evidence-backed repair order, refreshed issue/index/navigation and retained
AGENTS knowledge. A read-only analyzer and metadata under the original run's new
`diagnosis-2026-10-28/` directory retain exact attempts, local trajectories, check/shell
outcomes and two offline reproductions. The original REPORT, frozen runner, database,
config, delivered/private source and budgets were preserved. No new inference,
Resume, provider setup, game edit, commit or automation was performed.

### Design principle enforced or reconstructed

Separate observed failures, causal mechanisms and hypotheses. The agent owns task
suitability, working memory, diagnosis, semantic continuation, browser-check purpose
and full product acceptance. The OS must keep generic input/output bounds, original
accounts/deadlines, source authority and native side effects safe. A retryable native
terminal message does not authorize blind replay of executed writes. Provider
capacity is external evidence, not proof of exhausted account quota or local OOM.

### Verification

Read-only reconstruction matches 280 raw generations/46 native jobs. The 37 rejected
raw attempts consumed 46.5 of 178.3 local provider minutes (26.1%, not wall-clock
waste). Action history contains 178 local reads, 84 exact repeats. Ten of eleven raw
cutoff chains eventually recovered; one caused the first pause. The pre-resume
snapshot confirms model_failure with zero semantic exception packets. The final
retry reason explicitly requires caller continuation after brokered effects.

Memory-only projection reproduces an obsolete error surviving a schema-correct
search. Offline request preparation confirms no provider schema/JSON constraint for
the chat path. Diagnostic source selection and exact failed check artifacts identify
the clock/test.ok errors; the camera-coordinate suggestion was only an unconfirmed
diagnostic hypothesis. Private loading had a 45-test intermediate pass and further
edits/focused checks, without final report/review; it remains separate from delivery.

Documentation generation/check and whitespace verification passed. Existing browser
and 44-test results were analyzed, not rerun as new evidence. No full framework
suite ran for this documentation/investigation-only task. Worker/retry/context,
reliability/qualification and ownership guides were reviewed; behavior/interfaces
were not changed, so no guide implementation update was needed. The new report
explicitly distinguishes proposed fixes from implemented behavior. Retained project
knowledge in AGENTS.md was read back; original source/run preservation was checked.


<a id="fix-0150"></a>
## FIX-0150 — 2026-10-28 — Verify no-edit task necessity and trace current context and worker-state behavior

Status: investigation complete; current defects reproduced, no fixes implemented by explicit user instruction.
Related: [FIX-0149](#FIX-0149%20%E2%80%94%202026-10-28%20%E2%80%94%20Isolate%20Minecraft%20live%20failures%20against%20frozen%20source%20and%20canonical%20evidence), [FIX-0136](#FIX-0136%20%E2%80%94%202026-10-27%20%E2%80%94%20Preserve%20bounded%20worker%20state%20and%20condition%20response%20repair%20on%20real%20errors), [FIX-0145](#FIX-0145%20%E2%80%94%202026-10-27%20%E2%80%94%20Keep%20bounded%20worker-state%20eviction%20replay%20idempotent).
Evidence and corrections: focused follow-up (`docs/temporary/investigations/2026-10-28-minecraft-failure-isolation.md#convergence-context-memory-followup`).

### Problem

The user asked whether the three local tasks that made no edits actually needed
changes, what OS code restricted context despite a 64K model, and whether the
reported memory error affected the current system. The user explicitly said not
to implement fixes.

### What was wrong

All three tasks needed missing browser integration, despite existing generate and
repository APIs. Their actual starting HTML/entry lacked seeded creation, Save copy
or saved-world refresh/load controls and handlers respectively. All physical replies
were read/list/search actions, including the malformed seed reply; all stopped
workspace source remained byte-identical to each task's pinned base.

The OS does not impose a fixed below-31K-token ceiling in this run. Kernel.measure
counts serialized UTF-8 request bytes. ContextService caps them at
min(400000,400000,65536-16384)=49152, with optional-group packing toward 48128 bytes.
The 29491-byte compaction target is inactive because auto_compaction=false. The
kernel sends a 4096 output target while context preparation reserves the 16384 hard
ceiling. This conservative byte policy explains low actual prompt-token use; it
does not show a smaller Strata window or actual tokenizer-based input counting.

Current worker_memory.project has the path-key mismatch previously identified:
a valid search without path does not retire an earlier invalid path-shaped search
error. Seven live save-task model inputs after the corrected search retained that
hint. Seed/load had no such error, so it cannot explain all three stalls. A second
current defect skips observation=None entries before clearing protocol errors;
valid candidate/assessment/needs_review replies can therefore leave old protocol
errors active. The second defect is reproduced offline, not established as this
run's cause. These are bounded working-state defects, not canonical-memory corruption.

### How it was fixed

No implementation, configuration or maintained test changed. Added a focused
follow-up to the existing failure analysis, issue/history pointers and retained
AGENTS context. Read-only scripts/RAM probes in the original run's new
`followup-context-memory-2026-10-28/` folder retain pinned source comparisons,
physical reply types, exact context replay and current projection cases.

Corrected two earlier analysis claims explicitly: FileRead accepts both limit and
max_bytes; that was not a contract mismatch. The earlier 178 reads/84 repeats came
from worker-state trajectory snapshots that trail final tools at parking. Full
canonical ordinary read effects total 182, with 88 repeats using model arguments
and digest, or 85 including host-injected generation. Original evidence remains
intact; only the earlier analysis's interpretation is corrected.

### Design principle enforced or reconstructed

Investigations must verify that assigned behavior is missing before treating no
edits as failure, and distinguish actual tokens from conservative byte bounds.
Agent working-state error lifecycle belongs to the application. Generic OS context
bounds and original evidence remain authoritative. A stale derived view is not
proof of canonical data loss. Respect the explicit analysis-only scope rather than
expanding memory architecture or silently implementing even small fixes.

### Verification

Compared every tracked source file in all three stopped workspaces with their
pinned Git trees and inspected all 66 physical replies. Current OS context code
matches the frozen source and RAM replay exactly reproduces the saved prepared
digest, omitted refs and byte receipt for worker-10/model-18. Six current projection
cases reproduce the two defects with a successful-action clearing control and
idempotent replay; FileRead accepts both byte-count argument names. Existing replay/
invalidation tests do not cover these resolution cases; no new maintained tests
were added or source fixed. Documentation generation/check and whitespace passed.
Original report/config/database/frozen source and delivered game hashes were checked.
Worker/context guides remain applicable; no behavior/interface changed. AGENTS
retained knowledge was read back. No provider/browser run, Resume, commit or push.

<a id="fix-0151"></a>
## FIX-0151 — 2026-10-28 — Existing browser keyboard isolation and real regression coverage

**Status:** implemented in the uncommitted reviewed game; no new gameplay.

### Problem

The partial Minecraft entry treated text-field arrows/A/D and Escape as gameplay
input. Focusing an editable control could leave prior movement held. FIX-0148–0150
identified this after Node tests and a narrower browser qualification had passed.

### What was wrong

The entry attached keydown to document without checking its target, and cleared
held input on window blur but not when focus moved into an editing control. Stub
coverage lacked these real focus/input transitions. The existing qualification
increment-button fixture did not exercise a game's keyboard behavior.

### How it was fixed

The target game's src/main.js ignores editable keydown targets and clears held
movement on focusin, preserving keyup releases. Two actual-entry Node regressions
cover these transitions. A retained finite tests/browser-real.mjs checks actual
Chromium controls, pause timing, save durability and failure preservation; it
owns/closes its server and browser. Qualification wording now names its narrower
increment fixture. Existing timing, blur and assertion repairs were rechecked.

### Design principle enforced or reconstructed

Application event routing belongs to the product. Test the existing behavior on
its actual entry; a passing stub or unrelated fixture cannot establish browser
playability. Do not add missing loading/physics/features under a bug-fix request.

### Verification

Two regressions failed before repair; 46 Node tests pass after it. Eight actual
Chromium checks pass with no page errors; the screenshot was inspected. Native OS
focus switching, loading/resumed play and full 2018 gameplay remain unverified or
missing. Runner root-path mistakes were harness errors corrected before those
checks. Source/evidence and documentation are retained in the
implementation record (`development-docs/model-fallback-browser-repair-2026-10-28.md`). No commits.

<a id="fix-0152"></a>
## FIX-0152 — 2026-10-28 — Agent-selected provider fallback with durable OS routing

**Status:** implemented for fresh simple-os/4 state; old runs remain frozen.

### Problem

The live run ended on native cloud model capacity after completed brokered tools.
Ordinary retry correctly refused a blind effectful replay, but no alternate-model
continuation existed. The user explicitly authorized this mechanism after the
analysis-only FIX-0149/0150 work and specified agent-selected Terra/high.

### What was wrong

OS retries covered unchanged transport/output attempts, without durable model
selection or a bounded alternate window. The native adapter did not expose trusted
terminal same-thread continuation for this case. An application task replacement
would conflate provider routing with semantic recovery and risk repeating effects.

### How it was fixed

Generic Endpoint.retry_model exposes alternate model/effort and fallback_calls;
seven is the OS default count, overridable by agent input. The OS has no model
default. AgentConfig.default_retry_model selects Terra/high for native cloud,
respecting explicit endpoint overrides/null and stable serialization. The latest
user sequence supersedes the earlier immediate probe: retry the failed logical
request once on alternate, use it for X subsequent invocations, then restore the
configured primary model/effort; a failed primary probe repeats that sequence.

runtime/model_fallback.py persists binding-wide selections/window and OS-issued
intents. It shares original admission, grants, accounts, reserves and logical
deadline without refilling ordinary retry allowances. Trusted provider diagnostics
include model capacity, HTTP rate/service rejection and native overload. Auth,
quota, input/policy errors and unknown effects do not switch. Ordinary retries
return immediately when an availability rejection needs alternate routing.

The app-server adapter retains terminal thread identity, resumes it on alternate
with persisted tools/results and disables opaque provider fallback. Old callback
IDs replay receipts; changed arguments reject. Current authorized workspace state
is recaptured without grant expansion. Convergence/context/worker-state defects
remain planned and unchanged. Read the policy (`docs/guides/model-fallback.md`).

### Design principle enforced or reconstructed

Agents select model preferences and semantic recovery. The generic OS enforces
bounded routing, execution certainty, durable replay and accounting. A native
continuation must preserve completed effects; lost delivery never proves stop.
Changed runtime behavior needs fresh state rather than rewriting original pins.

### Verification

Fixture HTTP/actual stdio tests cover same-request retry, default/overridden
windows, restoration, restart/replay, cross-process out-of-order primary results,
original call/deadline/cancellation bounds, policy/error exclusions, forged intent
rejection and native continuation with exactly-once notifications and file writes.
The broad pinned run passed 679 cases with two Node-tool skips; both skipped cases
passed with installed Node 24/npm. The final 27-case fallback run includes the last
physical response-repair payload refinement; no single fresh 682-case gate is claimed.
Finite browser checks are separate from inference fixtures. Generated settings,
docs/navigation, examples, Ruff and broader suite evidence are finalized in the
implementation record (`development-docs/model-fallback-browser-repair-2026-10-28.md`). No live
provider outage was induced, real model called, historical run resumed or source
committed. Setup/authentication remain existing configuration, without new login.

<a id="fix-0153"></a>
## FIX-0153 — 2026-10-28 — Focus local implementation and bound diagnostic source access

**Status:** implemented in the authorized scheduled batch; fresh agent-8/state 2.7.
Related: FIX-0127/0132/0149/0150; implementation record (`development-docs/four-repairs-implementation-2026-10-28.md`).

### Problem

Three investigated read-only tasks still needed consumer/UI edits. Existing APIs
did not establish assigned behavior; diagnosis omitted the failing entry/test.

### What was wrong

The coding agent supplied alphabetic previews and weak integration focus. Native
read-only diagnosis had no source tool. Search novelty credited request-shaped
observations instead of discovered source. These are application policy defects.

### How it was fixed

Agent prompts/services supply one behavior/check and relevant source. diagnostics
prioritizes failing paths/nearby lines and check/entry files. The application
registers coding.diagnostic_read over the calling diagnostic principal's frozen
artifact map, with validated paths/offsets/bytes and no write/shell grants. Raw
diagnosis retains bounded previews/read expansion. Search novelty uses unseen
path/line/text hits; renamed queries/order/empty retries add no evidence.

### Design principle enforced or reconstructed

The agent owns relevance, decomposition, stagnation and source-backed acceptance;
the OS supplies generic grants/effects. Existing APIs do not prove integration.
Already-complete assignments need evidence, without an arbitrary edit quota.

### Verification

Regressions cover noisy source, failing-line/check relevance, novel/repeated
searches and frozen-source reads denying foreign paths/writes. The native fixture
actually reads source. All 38 four-repair cases pass. A full run found four in-place
regressions: expanded guidance consumed review headroom and removed tiny source
views. Equivalent compact guidance restores all four in RAM with both current
source views intact; the fixture now requires those views. No bound or acceptance
rule is relaxed. The next broad run exposed two explicit every-invocation user_brief
prompt assertions; mandatory brief wording was restored without enlarging the
compact guidance. Final suite/pins/limits are in the linked record; no live
convergence or new Minecraft generation is claimed.

<a id="fix-0154"></a>
## FIX-0154 — 2026-10-28 — Separate context tokens, bytes and actual output reservation

**Status:** implemented for fresh simple-os/5; old configurations remain frozen.
Related: FIX-0128/0149/0150; context contract (`docs/guides/context-measurement.md`).

### Problem

The actual 49152-byte packing ceiling yielded far fewer prompt tokens on a 65536
server. A fixed 31K-token limit did not exist. Raw output reserve exceeded its cap.

### What was wrong

ContextService compared serialized bytes to token-named limits and subtracted the
hard output ceiling instead of the submitted raw cap. Optional groups had no
caller relevance priority. Configured capacity alone was not a tokenizer count.

### How it was fixed

Optional Endpoint.input_token_count_path counts the exact prepared raw body on
the same provider/client, with bounded response type/bytes/deadline and no redirects.
Absent/invalid counters retain labeled conservative bounds. max_model_request_bytes
is separate; null retains the legacy byte ceiling. Raw subtraction uses actual
enforced output; native hidden context/enforcement remain unsupported and labeled.
Admission reserves measured/bounded input tokens plus output. Portable design
Python/JSON schema mirrors retention_priority; its compatibility test caught the
initial missing design field. Receipts/inspector
show both units/provenance. Whole optional groups follow caller retention_priority,
oldest on ties; required groups stay protected. Agent services rank current
source/active failures. Cached preparations reject changed wire/token/provenance.

### Design principle enforced or reconstructed

The OS enforces generic measured bounds; the agent supplies semantic priorities.
Provider facts retain provenance; no token ratio or hidden context is invented.
Independent byte/token/output bounds preserve original accounts and canonical input.

### Verification

Fixture raw requests exceed the old byte ceiling while fitting measured 64K
capacity with smaller actual output reserve. Malformed/negative/boolean counters,
independent byte caps and whole-group priorities are covered. Final generic OS,
schema/docs checks are in the record (`development-docs/four-repairs-implementation-2026-10-28.md`).
Older Strata counting-route support and live utilization remain unqualified.

<a id="fix-0155"></a>
## FIX-0155 — 2026-10-28 — Hand clean unusable output to existing semantic recovery

**Status:** implemented as agent policy; provider fallback remains intact.
Related: FIX-0027/0030/0132/0149 and worker recovery (`design-docs/implementation/WORKER_RECOVERY.md`).

### Problem

Confirmed stopped unusable output after finite OS repair paused outside semantic
recovery, despite real private source and original resources remaining.

### What was wrong

The controller treated every ModelOperationFailure as generic pause and omitted
certainty facts needed for an application handoff. Existing exception/cloud/source
reuse already supplied the appropriate bounded mechanism.

### How it was fixed

The agent retains certainty and parks only eligible retryable IncompleteGeneration,
empty/unexpected ModelResponseError or explicitly invalid NativeJobStopped output.
The native adapter reports generic output facts; raw stop-reason and generic native
provider/RPC failures cannot become semantic repair. It preserves the actual
delta and immutable failure. Configured bounded read-only diagnosis precedes parking
and replacement, sharing the original account/deadline and retaining its outcome.
Clearing the active task error follows parking and
replays idempotently. The controller refreshes app/run after parking to avoid the
CAS conflict uncovered by its regression. Existing source/conflict/grant checks,
finite lineage/account/deadline policy remain. Provider errors, cancellation,
unknown effects, exhausted resources and published/post-integration work keep
existing pause/recovery. No partial JSON executes or TaskReport is fabricated.

### Design principle enforced or reconstructed

OS repair/routing stops at execution facts; the agent interprets semantic failure.
A linked new identity never means new allowance or erasure of failed evidence.

### Verification

The actual controller fixture writes partial source, exhausts repair and finishes
a linked cloud replacement with the same account/effective original deadline and
reused source. Direct parking/replay and unknown/provider/nonretryable controls
pass. The final affected 82-case run includes native provider/output classification,
wire compatibility and existing fallback/diagnosis. A mistaken generate stub made
two actual Codex requests, rejected as unsupported fixture model with no completion
or subordinate tools; it now overrides generate_job with a non-executable command.
Earlier failed expectations, those journals and the real CAS failure remain in the
record (`development-docs/four-repairs-implementation-2026-10-28.md`). Fixture takeover is not live
model convergence or product acceptance.

<a id="fix-0156"></a>
## FIX-0156 — 2026-10-28 — Retire resolved worker errors without replay resurrection

**Status:** implemented in bounded agent worker_state; no memory redesign.
Related: FIX-0136/0145/0150 and worker protocol (`docs/modules/agent-workers.md`).

### Problem

Corrected unscoped search retained its old path-shaped error. Valid non-action
replies with observation=None retained protocol hints in subsequent model input.

### What was wrong

Projection cleared errors only by exact path and skipped missing observations
before processing valid replies. An older history prefix could resurrect retired
errors across source generations. Canonical history was not corrupted.

### How it was fixed

worker_memory processes valid replies before observation filtering. Successful
unscoped search retires old search errors; unrelated file failures keep path
specificity. Late prefixes keep newer history/cursor and source invalidation;
divergent histories reject. Only unresolved errors gain failure retention priority.
Original trajectories, 8192-byte bound, byte-eviction replay and repair limits remain.

### Design principle enforced or reconstructed

The application owns derived hint lifecycle. Resolution must retire active errors
without erasing immutable evidence or unrelated failures. Replay cannot move
projection backward; changed source still invalidates CAS facts. OS storage stays generic.

### Verification

RAM replay of exact committed worker_memory fails five resolution/replay cases
and passes one generation control; no working file was reverted. Regressions cover
corrected search, three non-action kinds, repeated/older/new-generation histories,
divergence and active-error priority. All 38 four-repair cases pass. Final broad
checks/pins/limits are in the record (`development-docs/four-repairs-implementation-2026-10-28.md`).


Final shared verification for FIX-0153–0156: all **720 tests passed in 1970.19s**
on the unchanged 329-file full-suite-05 pin, with Node 24/npm and no skips. The
final six-case prompt gate jointly covers mandatory briefs and all four in-place
source regressions. Documentation/navigation, settings schema, Ruff and whitespace
checks pass. All 15 old evidence, 320 frozen source and 14 game hashes remain
unchanged; both HEADs and empty indexes are preserved. This batch is uncommitted.
The unrelated historical design memoryGraph validator mismatch and two unintended
unsupported-model fixture requests are disclosed in the linked implementation
record, with original failure journals/logs retained. No live convergence or new
Minecraft run is claimed; the one-time automation and owned fixture processes ended.


<a id="fix-0157"></a>
## FIX-0157 — 2026-10-28 — Audit simple-OS branch ancestry and unmerged profile work

**Status:** investigated only; no implementation or branch merge changed.
Related: FIX-0127 and the integration audit (`docs/temporary/investigations/2026-10-26-branch-integration-audit.md`).

### Problem

The user asked whether codex/simple-os-v1 strictly contains all other branch work.

### What was wrong

A larger/recent branch tip does not prove ancestry or inclusion of other worktrees'
uncommitted files. Patch-equivalent cherry-picks must also be distinguished from
unmerged commits. The existing integration audit excludes execution-profile work.

### How it was fixed

Fetched origin successfully and compared every local/remote ref. Simple-OS is
28 commits ahead of main and 17 ahead of the local reliability branch, with zero
missing commits from either. Against codex/agent-execution-profiles it is 14 ahead
and one behind: a07f007 adds standalone read-only diagnostic execution, CLI/UI
selection, tests and an execution-policy report. git cherry confirms no equivalent
patch in simple-OS. Its execution_profile/DiagnosticAgent implementation is absent
from the current source; bounded checking diagnosis is a distinct feature.

The profiles worktree also has five modified documentation files and two new
reports absent from simple-OS: current-iter-status-audit-2026-10-25.md and
worker-progress-exception-recovery-plan-2026-10-25.md. These are investigations/plans,
not additional uncommitted runtime code. Simple-OS is two commits ahead of its
fetched origin tip; the new four-repair batch remains uncommitted. No code, branch,
staging, historical run or other worktree edit was performed.

### Design principle enforced or reconstructed

Use ancestry plus patch/content evidence, not commit counts or similar feature
names, to claim integration. Preserve user work and separate branch commits from
working-tree changes. This investigation authorizes no merge or behavior change.

### Verification

Fresh fetch, rev-list/merge-base comparisons, git cherry, unique-commit inspection
and both worktree statuses establish these findings. Evidence is retained under
`../testing/branch-audit-2026-10-28/audit.json` relative to this checkout. Existing
module/setup/settings guides need no change because behavior/interfaces are
unchanged. Documentation generation/check and whitespace checks validate this
history update; no runtime tests or live workload were needed for an ancestry audit.


<a id="fix-0158"></a>
## FIX-0158 — 2026-10-28 — Start the scheduled local Minecraft continuation with measured context

Status: setup/readiness verified; fresh live run launched, final outcome pending.
Related: [FIX-0147](#FIX-0147%20%E2%80%94%202026-10-27%20%E2%80%94%20Prepare%20the%20scheduled%20real-local%20Minecraft%20test%20without%20early%20inference), [FIX-0148](#FIX-0148%20%E2%80%94%202026-10-28%20%E2%80%94%20Record%20the%20scheduled%20live%20result%20and%20preserve%20checked%20partial%20delivery), [FIX-0152](#FIX-0152%20%E2%80%94%202026-10-28%20%E2%80%94%20Agent-selected%20provider%20fallback%20with%20durable%20OS%20routing), [FIX-0153](#FIX-0153%20%E2%80%94%202026-10-28%20%E2%80%94%20Focus%20local%20implementation%20and%20bound%20diagnostic%20source%20access), [FIX-0154](#FIX-0154%20%E2%80%94%202026-10-28%20%E2%80%94%20Separate%20context%20tokens%2C%20bytes%20and%20actual%20output%20reservation).
Record: 19:30 continuation (`docs/temporary/investigations/2026-10-28-minecraft-live-test-1930.md`).

### Problem

The user requested a new autonomous real-local continuation test at 19:30 Toronto,
using Qwen IQ1_M/Strata, 64K and batch one, with uncommitted morning delivery.
The prior failed run and narrow passing tests do not establish current convergence.

### What was wrong

No new framework defect is established. The current target already has a committed
pi-dev baseline; historical unborn-branch descriptions are obsolete for this new run.
Default in-place publication would commit user-facing changes. Prior output cutoffs
and conservative byte-only context sizing also require explicit fresh-run settings.

### How it was fixed

No framework/game implementation changed. Read the fix history/current instructions,
refreshed retained knowledge, froze 329 current framework files and 14 target files,
and launched fresh isolated state after verified local/Codex readiness. Actual setup
began on the 19:30:21 trigger; CLI started at 19:36:31.048444 Toronto. The exact prompt
continues the selected incomplete minecraft-v1 path. Private runtime commits remain
isolated from the user's branches; no target/framework staging, commit or push.

Installed Strata reports the exact local model, 65536 context and one requested/effective
sequence. Its Anthropic-compatible local wire dialect supports exact-body counting;
configured that dialect with no API credential and verified /messages/count_tokens.
No Anthropic/Haiku service is used. Explicit raw target 8192 fits the unchanged 16384
hard ceiling; original documented resource/recovery limits and Terra/high/seven remain.
The technical gate runs existing finite Chromium regressions, with required closure
and explicit dependencies, inside the live feedback loop. Source, configs, readiness,
metadata, baseline, process identity and observation logs are retained in the local
run directory. A supervisor-helper constructor typo was corrected before its successful
counter check; this was not a provider or framework failure.

### Design principle enforced or reconstructed

The application owns task/Git/source/acceptance policy; the OS enforces generic
context/effect/resource boundaries and providers own actual serving/tokenization.
Wire protocol does not identify model provider or physical placement. Fresh setup
cannot change old pins, replenish accounts, erase failures or accept partial work.
A verified launch and narrow browser checks do not prove full product completion.

### Verification

Existing ChatGPT login, Python pip check and real local/Codex readiness pass. Local
metadata confirms model/context/concurrency; the no-generation counter reports 62
provider tokens. Configuration validation passes. Baseline 46 Node tests and eight
actual Chromium checks pass. Frozen source and original target hashes are verified
before launch. Final live outcome/export/browser checks, reviewed uncommitted delivery
and owned-service cleanup remain pending. Navigation/docs/whitespace checks are
recorded with the run handoff. No full framework suite is rerun for setup/doc changes.

Setup/provider, configuration/export, reliability/qualification, context and boundary
guides remain accurate and require no interface/default/schema edits. New run-record
ownership, current-work/investigation links and retained AGENTS knowledge are updated.
Earlier source, runs, FIX bodies and branches remain preserved. The explicit heartbeat
continues only the already launched run; final evidence must replace pending status.

<a id="fix-0159"></a>
## FIX-0159 — 2026-10-28 — Measure recent local TPS without changing live inference

Status: measurement/investigation only; no framework/game implementation changed.
Related: [FIX-0158](#FIX-0158%20%E2%80%94%202026-10-28%20%E2%80%94%20Start%20the%20scheduled%20local%20Minecraft%20continuation%20with%20measured%20context) and the active run record (`docs/temporary/investigations/2026-10-28-minecraft-live-test-1930.md`).

### Problem
The user requested average local-model TPS over recent minute windows, with special
care to preserve the active test.

### What was wrong
No runtime defect is established. Repeated last-request telemetry must be deduplicated;
an arithmetic mean of per-request rates also misweights unequal generation durations.
Provider output counts and the engine's generated-token counts can differ slightly.

### How it was fixed
Inspected installed Strata source, then made one GET to its read-only JSON
`/metrics?requests=all` endpoint. No generation, benchmark, configuration, reload or
process-control request was issued. The local run directory retains `read_tps.py`,
the raw metrics snapshot and summary under `telemetry/`. The helper accepts arbitrary
positive `--minutes` windows and uses engine-generated tokens / decode seconds for
completed requests ending in each window. It includes thinking and accepted draft
tokens, excludes rejected drafts and reports a separate rate including prompt time.
Running requests and tool/cloud/idle time are excluded from these rates.

### Design principle enforced or reconstructed
Measure provider-owned execution facts without changing the experiment. Keep decode
speed, prompt processing and elapsed workflow throughput distinct; retain raw evidence
and the window definition rather than manufacturing an exact live-window utilization.

### Verification
At 22:05:38 Toronto, all requested windows are covered by retained request history:
10/30/60-minute decode rates are 44.80/47.93/47.57 TPS across 6/17/38 requests;
including prompt processing they are 26.92/29.63/30.31 TPS. The same supervisor/CLI
remain alive and the application remains active. Configuration, all 329 frozen files
and 14 target files match their launch hashes. No stop, restart or inference request
was used for measurement. Documentation/navigation and whitespace checks accompany
this record; no framework suite was rerun for this measurement-only work. Existing
provider/context/configuration guides need no interface/default edits. Navigation
ownership is unchanged because no maintained framework file was added or moved.

<a id="fix-0160"></a>
## FIX-0160 — 2026-10-29 — Finalize the single local continuation and retain its failed acceptance evidence

Status: investigation/delivery only; no supervisor framework or game implementation fix.
Related: [FIX-0158](#FIX-0158%20%E2%80%94%202026-10-28%20%E2%80%94%20Start%20the%20scheduled%20local%20Minecraft%20continuation%20with%20measured%20context), [FIX-0159](#FIX-0159%20%E2%80%94%202026-10-28%20%E2%80%94%20Measure%20recent%20local%20TPS%20without%20changing%20live%20inference), result/delivery pointers (`docs/temporary/investigations/2026-10-28-minecraft-live-test-1930.md`).
This terminal receipt supersedes FIX-0158's historical pending-outcome statements.

### Problem
The authorized one-time test stopped without product acceptance. Its final recovery
and review failures must remain visible alongside the useful partial output.

### What was wrong
The final cloud recovery reached the original output ceiling and exhausted its
lineage allowance. The final independent gate also retained a test failure.
Detailed causes, reproduction and remaining feature gaps are in Downloads analysis;
this record does not redefine the requested scope or claim a framework repair.

### How it was fixed
Preserved stopped state, supported exports and private failed work; independently
tested the exact reviewed tree and integrated only that partial tree uncommitted.
The user requested final analysis and full supported JSON in Downloads, so the
project retains only status and delivery pointers. No identical resume, new run,
resource refill, user-facing commit, staging or push was performed.

### Design principle enforced or reconstructed
Keep agent-owned implementation/acceptance separate from supervisor observation.
Preserve original limits and failed evidence; narrow passing checks cannot certify
the full objective. Supported diagnostic export retains the application's journal
retention limits rather than reconstructing events already pruned by the runtime.

### Verification
The Downloads delivery retains actual browser checks/screenshots, the historical
gate failure and its diagnostic reproduction, source/configuration/hash receipts,
consistent database/private-history backups and owned-service cleanup evidence.
Setup/provider, export/recovery, reliability and maintenance guides were reviewed;
their interfaces/defaults are unchanged. Navigation and whitespace checks accompany
the final receipt. Read the linked result for the final delivery paths and status;
no new full framework suite or broad Minecraft acceptance is claimed.

<a id="fix-0161"></a>
## FIX-0161 — One source for OS constants/defaults and validated operational tuning

### Problem and root owner
Generic OS defaults and operational limits were embedded across settings,
storage, context, inference/native adapters, commands and workspaces. Helpers,
independent CLI/UI writers and inspector projections could retain independent
values. The kernel pin and diagnostics also contained different version literals.
The owner is generic OS configuration and its consumers; coding workflow/provider
presets remain application choices.

### Change
`src/polyinference/os_config.py` now owns existing generic defaults, operational
validation ceilings and typed `OSTuning`. `system.tuning` resolves newly exposed
journal/page/buffer/polling/pool/context/tool/workspace controls alongside existing
public settings. Primary/fallback clients and helper call paths receive resolved
values; independent record writers inherit `runtime/os-tuning`. Inspector retention
and activity agree with that policy, including offline paging without a second
client default. Resume text uses the canonical server bound. Resolved tuning enters
source-bound environment identity. Kernel pin/diagnostics share one version
constant. SQLite durability, authority, resource-accounting and completion guards
remain fixed. Prior default values were compared against the captured starting
source and match; no old run configuration/account/deadline was changed.

The audit read all runtime files and adjacent shared/entry-point consumers. The
per-file inventory (`docs/os-config-inventory.md`) classifies configurable values,
protocol/safety invariants and application-owned defaults. The
usage guide (`docs/guides/os-tuning.md`) explains precedence, validation, retained
state, resource implications and fresh-state requirements.

### Scope and principle
Expose operational choices once and trace nondefault values to their consumers.
Do not turn authority, physical certainty or coding acceptance into deployment
knobs. Only this constants/defaults issue was implemented. Native cumulative-output
classification, diagnostic evidence handoff, convergence, gameplay and historical
test defects were not repaired. The separately requested run audit/correction is
in `/home/marven/Downloads/polyinference-minecraft-test-2026-10-28/os-audit.md`;
final analysis/log remain in Downloads, not duplicated in this project.

### Verification
New behavioral fixtures cover invalid settings, grouping/default independence,
small/unbounded retention, independent writers/inspectors, changed-config rejection,
primary/fallback propagation, native telemetry, private environments, protected
source/dependency rules, combined command output limits, file paging/search,
shell default/ceiling and real loopback HTTP pool serialization. Existing OS,
context, native, resource/recovery, workspace, frontend and application fixtures
are included in the final verification receipt. Ruff, schema/default generation,
documentation navigation and whitespace checks accompany that receipt. These
fixtures do not constitute a new live-model or broad game qualification run.


<a id="fix-0162"></a>
## FIX-0162 — 2026-10-29 — Require explicit single-file local coding contracts

Status: implemented on codex/simple-os-v1; see the final verification record below.
Related: FIX-0161 and P0 implementation/verification (`development-docs/p0-repairs-2026-10-29.md`).

### Problem and root owner

All seven local assignments in the preserved continuation stalled; planner guidance allowed multiple production files and optional boundary fields. Small-behavior prose alone did not establish an enforceable assignment boundary.

### How it was fixed

The coding application now requires local_contract with one implementation_path, typed input/output shapes, provided functions/objects, ownership, effects and errors, plus behavior/focused_check/acceptance_criteria. Only scoped tests/docs accompany the implementation. Prompts require smaller tasks; senior effective-plan validation, controller allocation and task construction enforce the rule. Shared versioned interfaces and original write ceilings remain.

### Design principle

Coding task meaning and decomposition belong to the agent. A structural file boundary supplements prompt guidance; it does not prove semantic difficulty or local model convergence.

### Verification

The P0 record (`development-docs/p0-repairs-2026-10-29.md`) records focused and broad offline checks,
source preservation, docs/schema/frontend results and actual limits. Tests exercise
real disposable HTTP/stdio paths where needed; no live-model convergence or old-run
Resume is claimed. Remaining P1/P2 work is in the current-version list (`docs/temporary/incidents/2026-10-29-p0-scope-and-status.md#p0-repairs-2026-10-29`).


<a id="fix-0163"></a>
## FIX-0163 — 2026-10-29 — Make tuning immutable and propagate operational settings

Status: implemented on codex/simple-os-v1; see the final verification record below.
Related: FIX-0161 and P0 implementation/verification (`development-docs/p0-repairs-2026-10-29.md`).

### Problem and root owner

FIX-0161 centralized settings but frozen OSTuning still exposed mutable nested lists/dictionaries; system views shared them. A supplied HTTP transport bypassed environment proxy selection, and inspection SQLite readers retained default timeouts.

### How it was fixed

Nested tuning uses immutable tuples and a JSON-compatible immutable string mapping. HTTPX builds its default zero-retry transports with configured limits/environment trust, including proxies. Shared inspection connections, checkpoint export and terminal event readers use known or saved effective timeouts. Independent historical databases use the canonical timeout only for the metadata lookup needed to discover their policy.

### Design principle

Resolved configuration must remain stable and operational preferences must reach their consumers. Saved run policy takes precedence over inspection defaults; authority, WAL/FULL durability and physical certainty are unchanged.

### Verification

The P0 record (`development-docs/p0-repairs-2026-10-29.md`) records focused and broad offline checks,
source preservation, docs/schema/frontend results and actual limits. Tests exercise
real disposable HTTP/stdio paths where needed; no live-model convergence or old-run
Resume is claimed. Remaining P1/P2 work is in the current-version list (`docs/temporary/incidents/2026-10-29-p0-scope-and-status.md#p0-repairs-2026-10-29`).


<a id="fix-0164"></a>
## FIX-0164 — 2026-10-29 — Preserve required cloud coding placement

Status: implemented on codex/simple-os-v1; see the final verification record below.
Related: FIX-0161 and P0 implementation/verification (`development-docs/p0-repairs-2026-10-29.md`).

### Problem and root owner

Ordinary task-count allocation could demote a senior-proposed specialist task to the local lane even when safe decomposition was impossible.

### How it was fixed

Assignment.cloud_only_reason records the coupling reason. Allocation protects it; validation requires a specialist bound to cloud. Raw proposals remain separate from effective assignment roles. Existing automatic recovery protection, original grants, accounting/deadlines and finite campaign limits remain.

### Design principle

Agent suitability constraints outrank soft distribution targets. Extra local microtasks do not authorize relabeling required cloud implementation as local work or minting more resources.

### Verification

The P0 record (`development-docs/p0-repairs-2026-10-29.md`) records focused and broad offline checks,
source preservation, docs/schema/frontend results and actual limits. Tests exercise
real disposable HTTP/stdio paths where needed; no live-model convergence or old-run
Resume is claimed. Remaining P1/P2 work is in the current-version list (`docs/temporary/incidents/2026-10-29-p0-scope-and-status.md#p0-repairs-2026-10-29`).


<a id="fix-0165"></a>
## FIX-0165 — 2026-10-29 — Separate provider completion from local budget violations

Status: implemented on codex/simple-os-v1; see the final verification record below.
Related: FIX-0161 and P0 implementation/verification (`development-docs/p0-repairs-2026-10-29.md`).

### Problem and root owner

A provider-completed valid 547-byte candidate was classified IncompleteGeneration from 20189 cumulative native output tokens against 16384. Smaller visible-response recovery addressed the wrong failure scope.

### How it was fixed

Native terminal responses retain provider status, final-response completeness and native_thread_total usage scope. Cloud per-call caps are removed by FIX-0167. A completed local overage becomes non-retryable CompletedBudgetExceeded with full output, usage and violation facts preserved; it does not enter smaller-response adaptation. Actual cutoff remains IncompleteGeneration and cannot execute partial actions.

### Design principle

Provider completion, budget compliance, response validity, retained source and application acceptance are separate facts. Complete over-budget output is not permission to publish; unknown execution still requires reconciliation.

### Verification

The P0 record (`development-docs/p0-repairs-2026-10-29.md`) records focused and broad offline checks,
source preservation, docs/schema/frontend results and actual limits. Tests exercise
real disposable HTTP/stdio paths where needed; no live-model convergence or old-run
Resume is claimed. Remaining P1/P2 work is in the current-version list (`docs/temporary/incidents/2026-10-29-p0-scope-and-status.md#p0-repairs-2026-10-29`).


<a id="fix-0166"></a>
## FIX-0166 — 2026-10-29 — Carry exact-source passing and failing check evidence

Status: implemented on codex/simple-os-v1; see the final verification record below.
Related: FIX-0161 and P0 implementation/verification (`development-docs/p0-repairs-2026-10-29.md`).

### Problem and root owner

The preserved final diagnostic lacked an available passing check for its exact input tree. Failure-only evidence selection caused diagnosis/senior review to request already available verification again.

### How it was fixed

Agent check_evidence selects latest receipts of each verdict by process, repository, tree, environment and configured invocation. Diagnosis receives a separate passing/failing catalog and frozen authorized output refs; coding.diagnostic_evidence_read pages only those outputs. Parked private source retains its code identity; senior exception packets expose matching checks without adding them to objective-completion authority.

### Design principle

Route retained evidence to its owner without conflating the failure trigger with all verification. Matching technical checks do not replace reconciliation, assessment, publication or full-objective acceptance.

### Verification

The P0 record (`development-docs/p0-repairs-2026-10-29.md`) records focused and broad offline checks,
source preservation, docs/schema/frontend results and actual limits. Tests exercise
real disposable HTTP/stdio paths where needed; no live-model convergence or old-run
Resume is claimed. Remaining P1/P2 work is in the current-version list (`docs/temporary/incidents/2026-10-29-p0-scope-and-status.md#p0-repairs-2026-10-29`).


<a id="fix-0167"></a>
## FIX-0167 — 2026-10-29 — Unify local token settings and remove cloud per-call caps

Status: implemented on codex/simple-os-v1; see the final verification record below.
Related: FIX-0161 and P0 implementation/verification (`development-docs/p0-repairs-2026-10-29.md`).

### Problem and root owner

Local input/output settings were split among Limits, endpoint context/reservations and the smaller raw target. The same per-call output ceiling rejected completed native cloud jobs. Provider startup configuration could retain a different context size.

### How it was fixed

system.local_token_limits is the canonical input_tokens/output_tokens pair. Validation projects legacy fields and derives local context/admission; raw API requests and capacity/prompt views use the pair. Legacy target input migrates once and is absent from current schema/serialization. Cloud endpoints omit token caps; Codex cloud inference is uncapped even if bound to the local worker lane. Request bytes and campaign accounts remain independent. The application configure-local utility and optional local_strata_config synchronize Strata --max-context before restart, retain a backup and never control a running server. Restart round trips and incompatible pins require fresh state.

### Design principle

Provider-owned cloud generation limits must not be inferred from local worker configuration. One declared local pair drives all local projections; actual serving, tokenization and hidden native context remain provider-owned. Existing total campaign accounting/deadlines and authority are preserved.

### Verification

The P0 record (`development-docs/p0-repairs-2026-10-29.md`) records focused and broad offline checks,
source preservation, docs/schema/frontend results and actual limits. Tests exercise
real disposable HTTP/stdio paths where needed; no live-model convergence or old-run
Resume is claimed. Remaining P1/P2 work is in the current-version list (`docs/temporary/incidents/2026-10-29-p0-scope-and-status.md#p0-repairs-2026-10-29`).


<a id="fix-0168"></a>
## FIX-0168 — 2026-11-02 — Persist machine-local Qwen/Strata UI defaults

Status: implemented; verification recorded below.
Related history: [FIX-0128](#FIX-0128%20%E2%80%94%202026-10-26%20%E2%80%94%20Establish%20real%20local%20Strata%20setup%20and%20mixed-lane%20capacity%20evidence), [FIX-0092](#FIX-0092%20%E2%80%94%202026-10-21%20%E2%80%94%20Add%20an%20invocation-only%20remote%20Haiku%20simulation%20preset), [FIX-0167](#FIX-0167%20%E2%80%94%202026-10-29%20%E2%80%94%20Unify%20local%20token%20settings%20and%20remove%20cloud%20per-call%20caps).

### Problem

Plain polyinference ui continued to use remote Haiku after real local Qwen/Strata
had been configured for isolated live tests. The user requested machine defaults
of Qwen3.8 Flash-Next Coder IQ1_M, 64K context and batch size one.

### What was wrong

The application UI preset always selected Haiku; past explicit run configs did not
persist a machine preference. Protocol alone also identified simulation candidates:
a real local Strata endpoint speaks Anthropic's wire protocol, so a later explicit
simulation could preserve the local server while labeling it remote Haiku.

### How it was fixed

agent/system_settings.py loads optional XDG ui-defaults.json for the ordinary UI
preset, allowing only a complete local endpoint, local_token_limits, max_workers
and local_strata_config. Relative Strata paths resolve against the preferences.
Endpoint replacement drops the old credentials; AgentConfig validates final settings.
ui.py displays the actual model/context/slots/workers/sprints instead of its stale
Haiku/nine-sprint label.
Explicit --config bypasses the preset, project selection keeps normal grants, and
saved-run Resume retains original configuration. Explicit --sim-batch replaces
a declared local Anthropic endpoint with Haiku. The installed machine preferences
select loopback Qwen, 49152/16384 tokens and one worker/slot. The installed Strata
launch profile is backed up and configured for 65536 context, parallel=1 and
batch_groups=1, with a named polyinference-default runtime profile.

### Design principle enforced or reconstructed

Persist machine deployment choices in application preferences, keeping generic OS
defaults, explicit run pins, original resources and historical evidence intact.
Wire protocol does not attest physical placement. Provider scheduling and lifecycle
remain in Strata; the UI preference loader does not start or reload a server.

### Verification

The new UI regression checks effective context/admission, credential replacement,
project selection, explicit-config precedence, unchanged cloud endpoint, explicit
remote simulation and rejected unknown/invalid preferences. Shared test fixtures
isolate XDG preferences so the developer's model deployment cannot change tests. Effective machine
configuration and no-op Strata synchronization were inspected. The affected UI,
simulation and P0 suite passed 85 tests in 255.30 seconds (before the final footer
assertion and test-isolation edits). All three final focused UI cases then passed
in 65.02 seconds on the final source, including the updated footer assertion and
the isolated machine-preference fixture.
Initial sandbox runs could not bind sockets; the completed suite ran with loopback
access. Ruff, settings schema agreement, documentation generation/check and diff
whitespace checks passed. No full framework suite or coding task was launched.
Strata runtime readiness passed API identity, launch attestation and one-token
generation. Live /v1/models reported the requested loaded model and n_ctx=65536;
telemetry reported context=65536, slots_requested=1 and slots_effective=1. A plain
UI /api/runs smoke check displayed local Qwen, 65536 context and one slot/worker.
The first Strata start used an insufficient one-second readiness budget and was
cleanly stopped; the corrected 60-second start reached generation_ready. The
verified runtime is left running under profile polyinference-default. It is not
a boot service; start that profile again after shutdown. No old run was resumed.
Configuration/setup/launching and owning settings/UI guides were updated. Runtime
boundary, generic settings schema, provider/token-pair semantics and recovery guides
remain applicable: no generic schema, old-run or ownership contract changed.
Project knowledge was appended to AGENTS.md and read back; no automation was added.


<a id="fix-0169"></a>
## FIX-0169 — 2026-11-02 — Automatically start the configured Strata engine with the UI

Status: implemented; final verification recorded below.
Related history: [FIX-0168](#FIX-0168%20%E2%80%94%202026-11-02%20%E2%80%94%20Persist%20machine-local%20Qwen%2FStrata%20UI%20defaults), [FIX-0167](#FIX-0167%20%E2%80%94%202026-10-29%20%E2%80%94%20Unify%20local%20token%20settings%20and%20remove%20cloud%20per-call%20caps).
This supersedes FIX-0168's requirement to start the machine's engine separately.

### Problem

The saved Qwen defaults still required a separate Strata command after shutdown.
The user explicitly requested that polyinference ui launch the inference engine.

### What was wrong

UI bootstrap selected the local endpoint but did not manage provider readiness.
Launch-JSON synchronization intentionally remains a separate no-inference utility;
it could not establish an engine was running. Application deployment startup owns
this missing behavior, not the generic OS or provider's GPU scheduler.

### How it was fixed

AgentConfig adds optional local_strata_profile, accepted by machine UI preferences.
The machine opts into polyinference-default. Before TestUI construction (which can
restore pending saved resumes), ui.serve resolves the effective config/simulation
overlay and invokes application local-provider bootstrap. For a declared loopback
local endpoint it finds Strata on PATH or ~/.local/bin, inspects the named runtime,
starts a stopped profile with a bounded readiness wait, or awaits an in-progress
startup. Matching ready engines are reused. Live telemetry must match configured
model, loaded state, context and effective slots. Invalid/unready/mismatched
engines fail visibly; no existing engine is restarted or stopped. Remote
simulation and configs without this explicit profile never bootstrap Strata.
Launch synchronization retains its backup/no-reload contract. UI exit leaves the
background provider running for reuse; a later UI starts it again after shutdown.

### Design principle enforced or reconstructed

Application startup may prepare an explicitly selected provider without changing
generic OS defaults or stored run authority. Physical provider state must be
observed rather than inferred from lane/protocol labels. Preserve other runtime
owners, active work, original saved configurations and budgets; never repair a
mismatch by silently replacing a live engine or falling back to another model.

### Verification

Nine focused offline cases passed: machine preference/profile loading, stopped,
ready, starting, failed, mismatched and failed-start runtimes, skipped remote/no-opt-in
cases, and bootstrap ordering before UI restoration with normal/simulated launch.
The affected P0/Strata token-setting and simulation suite passed all 54 cases in
22.97 seconds; combined with the nine new/focused cases, 63 checks passed.
An actual idle runtime created in this chat was ownership-checked and stopped.
Invoking the installed plain polyinference ui --port 0 from a fresh directory
cold-started Strata and opened HTTP only after readiness; /api/runs showed local
Qwen IQ1_M, 65536 context and one slot/worker. A second invocation reused the exact
same instance. Interrupting each UI left that engine generation-ready. Evidence:
ignored .polyinference/machine-defaults/autostart-verification.json. No boot service
or separate engine-start command was used. The verified engine remains running.
Ruff, generated settings schema agreement, documentation generation/check and
whitespace checks passed. The full framework suite was not rerun.
No historical run was resumed or coding task launched. Launch/setup/token guides,
settings/UI ownership docs, generated settings schemas and project memory are
updated. Existing generic OS/provider transport contracts and unrelated issue
backlogs require no edits; deployment startup remains application-owned.
Retained AGENTS.md knowledge was appended and read back.

<a id="fix-0170"></a>
## FIX-0170 — 2026-11-02 — Investigate a native setup interruption at the cloud timeout

Status: investigated; no implementation changed.
Related: [FIX-0068](#FIX-0068%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20an%20interrupted%20native%20inventory%20repair%20and%20retained%20progress), [FIX-0168](#FIX-0168%20%E2%80%94%202026-11-02%20%E2%80%94%20Persist%20machine-local%20Qwen%2FStrata%20UI%20defaults), [FIX-0169](#FIX-0169%20%E2%80%94%202026-11-02%20%E2%80%94%20Automatically%20start%20the%20configured%20Strata%20engine%20with%20the%20UI).
Evidence and follow-up: run 20739a315d3f (`docs/temporary/incidents/2026-11-02-native-setup-interruption.md#run-20739a315d3f`).

### Problem

The ordinary UI paused during initial Minecraft v2 setup with “Codex interrupted;
remote termination is not established”, before senior planning or local inference.

### What was wrong

The cloud native setup job had a 180-second whole-call timeout and became uncertain
180.041963 seconds after activation. Its matching Codex rollout records an
interruption at that boundary. Timeout is strongly supported, though the durable
failure loses the original timeout/cancellation exception type. The adapter sends
interrupt and closes transport without draining terminal acknowledgement.
FIX-0068 already identified these mechanisms; it was investigation only, so no
implemented repair or regression coverage prevented recurrence. Recent local
Strata startup fixes did not change the cloud endpoint or native termination path.

### How it was fixed or established

No runtime fix, configuration change, saved-run mutation or game development was
performed. Recorded the exact timeline, cloud binding, 19 successful callback
receipts and twelve private scaffold files. No checks, candidate commit or accepted
contribution were recorded. Added the investigation to the issue/index routes.
Increasing future native-job time allowance is mitigation; typed failure provenance
and bounded terminal drain remain unimplemented follow-ups.

### Design principle

Application deployment owns suitable native-job timing preferences. The OS owns
precise timeout/cancellation facts, terminal evidence and uncertainty barriers.
Activity, local transport shutdown and partial source never authorize blind replay
or establish product acceptance. Preserve old pins, resources and private work.

### Verification

Inspected saved metadata/configuration/history, the matching Codex rollout and
current settings/kernel/adapter/recovery code. No live inference, Resume,
reconciliation, game commands or framework suite was run. Documentation checks
and evidence-hash preservation are recorded in the investigation handoff.
Reviewed kernel/inference/UI/recovery and boundary guides: their contracts remain
accurate and needed no behavior edits. Project knowledge was appended to AGENTS.md
and read back; no automation or runtime hook was installed.

<a id="fix-0171"></a>
## FIX-0171 — 2026-11-02 — Make cloud agent endpoint timeouts warning-only by default

Status: implemented; verification below.
Related: [FIX-0068](#FIX-0068%20%E2%80%94%202026-10-20%20%E2%80%94%20Analyze%20an%20interrupted%20native%20inventory%20repair%20and%20retained%20progress), [FIX-0170](#FIX-0170%20%E2%80%94%202026-11-02%20%E2%80%94%20Investigate%20a%20native%20setup%20interruption%20at%20the%20cloud%20timeout).

### Problem

A useful native setup job was interrupted at the UI's 180-second endpoint timeout.
The user requested a binary OS choice: interrupt when true, only log and continue
when false, with false as the default and the option exposed to the coding agent.

### What was wrong

The kernel always wrapped the whole native job in the endpoint timeout; direct
Codex also timed each stdio read, and proxy HTTP had its own transport timeout.
Changing only the outer wrapper would still interrupt a quiet provider. The OS
owns timing/transport policy; applications must not need a coding-specific bypass.

### How it was fixed

Canonical os_config.py DEFAULTS.RuntimeConfig now defines the strict boolean
cloud_agent_timeout_interrupt=false. RuntimeConfig exposes it directly and in
system; AgentConfig inherits it without an application override. Updated exported
settings schema, Codex/mixed examples and the settings/module/usage/design guides.
For physically cloud-hosted AgentJob calls, false observes the endpoint threshold
without cancelling the same task, logs one WARNING and stores a durable diagnostic
under runtime/warning/cloud-agent-timeout/<operation_id>. It retains admission,
reservations, callbacks, accounting and eventual terminal result. Adapter stdio
and proxy HTTP endpoint timeouts are disabled for this invocation. True retains
endpoint interruption. Raw ModelQuery and local-agent behavior remain unchanged.
Original process/root deadlines and explicit cancellation remain authoritative.
No retry, fallback or new allowance is issued by a warning. Fresh configuration
is required; the old paused run, saved resources and private game files are untouched.

### Design principle

Generic OS settings define endpoint timeout action independently from application
meaning or lane labels. Logging is observational; it cannot claim termination,
release physical ownership or replay effects. Disabling an endpoint timer does not
widen original grants, campaign deadlines or operator cancellation authority.
FIX-0068's missing terminal drain and conflated interruption cause remain separate
follow-ups; this change avoids the default timer trigger rather than proving an
interrupted job stopped.

### Verification

Focused coverage exercises real delayed stdio across both whole-job and silent-read
timeouts, continued callbacks exactly once, active admission/known state after the
warning, eventual completion and settled replay. Strict mode/local agents still
interrupt; original deadlines and cancellation of the owned dispatch remain active.
Schema tests verify false defaults, strict boolean validation, system and AgentConfig
exposure/round trips. Proxy tests inspect actual HTTP request timeout options.
All 139 affected cases passed in 72.47 seconds across capability boundary, OS
configuration, native events/worker, endpoints/proxy, model retries and output
limits. Ruff, generated settings-schema agreement, all five example configurations,
documentation generation/check and whitespace checks passed. The first sandboxed
async SQLite attempts stalled in event-loop wakeup; the completed suites ran with
normal local IPC. Early fixture assertions were corrected to use the kernel's
UncertainEffect and owned-dispatch cancellation contracts. All 66 hashed historical
run/history/rollout evidence files remain unchanged. This is focused offline
regression evidence, not a full-suite or live-model qualification.
No live model job or historical Resume was launched. Existing worktree edits are
preserved. UI/local-provider/fallback guides were reviewed: no provider startup,
model-routing or resume authority changed. Retained knowledge is in AGENTS.md.

<a id="fix-0172"></a>
## FIX-0172 — 2026-11-02 — Keep coding presets warning-only with a 1800-second cloud timeout

Status: implemented; verification below. Related: [FIX-0171](#FIX-0171%20%E2%80%94%202026-11-02%20%E2%80%94%20Make%20cloud%20agent%20endpoint%20timeouts%20warning-only%20by%20default).

### Problem and owning cause

After introducing warning-only cloud-agent timing, the coding UI still explicitly
selected 180 seconds. The user requested 1800 seconds and assurance that the coding
agent does not override the OS interruption default to true. This is an application
preset choice; the generic OS timeout/default and explicit caller overrides remain.

### Change and design principle

Changed ui_system_settings' native cloud endpoint timeout to 1800 and aligned
native Codex endpoints in Codex/mixed examples. Audited the coding defaults,
UI machine preferences, endpoint-profile and simulation overlays: none sets
cloud_agent_timeout_interrupt=true. The coding agent continues to inherit false
from canonical OS DEFAULTS; no duplicate application flag default was introduced.
A focused regression locks down the false value and 1800-second cloud threshold
through all profiles/simulation. Explicit user configurations can still choose
true. Old saved configurations and runs are not rewritten or resumed.
Application defaults must respect the OS option rather than silently reversing
it. Raw Haiku factory timing and generic Endpoint.timeout_seconds remain unchanged.

### Verification

Five focused configuration/preset/UI preference and startup-order checks passed
in 0.57 seconds. All five example configurations validated with warning-only
behavior; Codex/mixed cloud endpoints resolve to 1800 seconds. Ruff, generated
schema agreement, documentation generation/check and whitespace checks passed. No live inference or historical Resume was launched.
Settings/launch/OS tuning guides and examples were updated; kernel/inference,
recovery/boundary guides and schemas remain accurate because the OS contract and
schema default did not change. Retained project knowledge was appended to AGENTS.md.


<a id="fix-0173"></a>
## FIX-0173 — 2026-11-02 — Use a 112K input and 16K output coding preference within 128K

Status: implemented; verification recorded below.
Related: [FIX-0167](#FIX-0167%20%E2%80%94%202026-10-29%20%E2%80%94%20Unify%20local%20token%20settings%20and%20remove%20cloud%20per-call%20caps), [FIX-0168](#FIX-0168%20%E2%80%94%202026-11-02%20%E2%80%94%20Persist%20machine-local%20Qwen%2FStrata%20UI%20defaults), [FIX-0169](#FIX-0169%20%E2%80%94%202026-11-02%20%E2%80%94%20Automatically%20start%20the%20configured%20Strata%20engine%20with%20the%20UI).
Supersedes FIX-0168's 64K machine token preference for fresh UI launches.

### Problem

The user reports good Strata behavior at 128K and asks for a coding-agent input/
output allocation plus updated PolyInference settings.

### What was wrong

The machine UI preferences still selected 49152 input + 16384 output (65536),
while the installed Strata launch JSON already selected 131072 context. Application
deployment preferences own this mismatch; generic OS defaults are not hardware
recommendations and must remain independent.

### How it was fixed

Updated the machine's XDG PolyInference ui-defaults.json to 114688 input + 16384
output = 131072, retaining its complete local endpoint, counter, reasoning/timing
settings, one worker and one slot. Retained a before-128k-20261102 backup and
checked source bytes before atomic replacement. The installed Strata launch JSON
already has matching context and one slot/group, so needed no edit or restart.
112K input prioritizes code/tool/history; 16K output includes reasoning and allows
substantial structured edits. This is an application starting preference, not a
measured optimum or proof of full-context reliability. The existing single pair
continues to drive packing/admission/request limits without a competing preset.
Extended machine-preference regression coverage to this pair and its derived
context and output allowance. Explicit configurations and historical saved runs
retain their own settings; generic defaults remain 24000/4000.

### Design principle enforced or reconstructed

Keep machine deployment choices in the application preference layer. The OS
faithfully enforces the selected pair; the provider owns physical token/GPU
scheduling. Preserve current serving work and historical pins/resources.

### Verification

The affected UI/P0/simulation/output/context run passed all 150 cases in 331.67
seconds. Effective machine configuration independently resolves 114688/16384,
131072 local context/reservation and one worker/slot; installed Strata context and
one slot/group match without rewriting its launch file. Cloud timing remains
1800 seconds with warning-only interruption policy. Final focused checks passed
25 cases after the last instance-replacement guard and POSIX signal additions.
Ruff, settings-schema agreement, documentation generation/check (336 files,
148 leaves), 21 documentation regressions and Git whitespace checks pass.
No maximum-context benchmark, live generation or historical Resume is claimed.
Updated token, configuration, launch/setup, settings and project-knowledge guidance;
examples retain their provider-independent pairs and need no changes. Preferences
are backed up; existing serving processes were not restarted.


<a id="fix-0174"></a>
## FIX-0174 — 2026-11-02 — Clean up UI-owned Strata runtimes on exit and process death

Status: implemented; verification recorded below.
Related: [FIX-0169](#FIX-0169%20%E2%80%94%202026-11-02%20%E2%80%94%20Automatically%20start%20the%20configured%20Strata%20engine%20with%20the%20UI), [FIX-0173](#FIX-0173%20%E2%80%94%202026-11-02%20%E2%80%94%20Use%20a%20112K%20input%20and%2016K%20output%20coding%20preference%20within%20128K).
Supersedes FIX-0169's intentional leave-running policy for UI-started instances.

### Problem

Stopping PolyInference left the Strata instance it launched running in the
background. The user requests cleanup on terminal exit or other termination.

### What was wrong

Application bootstrap started a detached Strata runtime without binding its
lifetime or returning a cleanup handle. UI finally closed only HTTP, and startup
errors after provider launch were outside that cleanup scope. A Python finally
alone cannot handle SIGKILL. Reused providers must not be mistaken for owned ones.

### How it was fixed

agent/local_provider.py passes --die-with-pid for the UI process and a 10-second
drain budget to Strata runtime start. Installed Strata captures that PID's start
identity and its supervisor drains/stops its own server/engine tree when the UI
dies, including uncatchable termination. Successful starts return an
OwnedStrataRuntime handle with captured owner/instance IDs. Its idempotent stop
uses --if-owner-id/--if-instance-id, a bounded wait and visible cleanup errors;
there is no kill-by-port/name fallback. Ready/starting runtimes only reused by
this UI return no ownership. Failed starts with a captured owner, failed readiness
and startup interruptions close that captured instance without touching replacements.

ui.serve now covers provider preparation, saved-run manager creation, HTTP binding
and serving with cleanup. Main-thread SIGTERM/SIGHUP enter that same finally path;
Ctrl+C retains normal handling, and prior signal handlers are restored afterward.
Normal return and later startup errors close owned providers even if HTTP was
never opened. If a start command loses delivery before returning an owner ID,
process-death supervision remains the fallback; no uncertain profile-wide stop
is attempted. Closing a browser tab still does not stop the backend.

### Design principle enforced or reconstructed

The application owns deployment lifetime; Strata retains provider/process-tree
supervision. Bind lifetime at launch rather than relying only on in-process hooks.
Observation/reuse does not transfer ownership, and a captured runtime ID cannot
authorize stopping its replacement. Preserve generic OS semantics and old runs.

### Verification

All 150 affected UI/P0/simulation/output/context cases passed in 331.67 seconds.
After the final same-owner instance-replacement guard and subprocess signal tests,
25 focused cases passed in 4.73 seconds. Coverage includes 128K projection,
reused/failed/mismatched startup, guarded/idempotent cleanup, startup errors,
racing starts, owner/instance replacement, interrupt and visible cleanup failure.
Actual subprocess SIGINT/SIGTERM/SIGHUP exits each invoked provider cleanup.

An isolated CPU-only smoke check of the installed Strata Host supervisor verified
that SIGKILL of its watched parent stops/reaps its owned child; evidence is in
/tmp/pi-strata-watchdog-c4y0jsrl/result.json. The first fixture lacked required
profile_revision metadata; that harness error was corrected before the passing
check. This is provider watcher evidence, not a live GPU-engine shutdown test.
The new-start command regression separately verifies --die-with-pid carries the
actual UI PID. No live model request or existing instance stop/restart occurred.

Initial sandbox regressions could not bind loopback sockets; the passing 150-case
run used normal local IPC. Redundant sandbox runs were terminated. Ruff, schema
agreement, documentation generation/check, 21 documentation regressions and
whitespace checks pass. The full framework suite was not rerun. Updated launch/
setup, UI/settings modules, accepted revisions, settings reference, onboarding and
retained AGENTS.md knowledge (read back). Kernel/inference/recovery and runtime
boundary guides were reviewed: generic execution/uncertainty contracts remain
accurate and need no edits. Existing navigation owns all affected files; no new
source file or feature leaf. Earlier FIX history bytes were verified unchanged.

<a id="fix-0175"></a>
## FIX-0175 — 2026-11-04 — Expose planner allowances and default senior source retrieval to 16 ranges

Status: implemented; affected regressions and documentation verification passed.
Related: [FIX-0088](#FIX-0088%20%E2%80%94%202026-10-21%20%E2%80%94%20Declare%20shared-check%20preparation%20owners%20before%20parallel%20dispatch), [FIX-0136](#FIX-0136%20%E2%80%94%202026-10-27%20%E2%80%94%20Preserve%20bounded%20worker%20state%20and%20condition%20response%20repair%20on%20real%20errors) and
the saved-run investigation (`docs/temporary/incidents/2026-11-04-review-allowance.md#run-917e45c4b40a`).

### Problem

Run `917e45c4b40a` paused after setup when its senior requested eight source ranges against a configured
four-range invocation allowance. Zero reads were performed. The response schema permitted eight ranges,
but no message exposed the configured total or remaining allowance. A task correction failed the
focused-check membership validator, and its physical response repair again requested eight ranges.
The user requested a 16-range default and explicit model-visible limits, plus all cloud application prompts.

### What was wrong

The application enforced read and correction accounting without including that accounting in planner
inputs. Worker messages exposed current process resources and finishing reserve; senior messages did not.
The generic read-limit rejection omitted requested/remaining counts. FIX-0088 improved check/source
planning inputs, and FIX-0136 conditioned response repair on actual validation failures, but neither
covered invocation-specific source-read allowance visibility. Independent dependency preparation and
invalid focused-check generation remain separate findings, not repaired by this change.

### How it was fixed

AgentConfig defaults max_review_reads to 16, preserving explicit 0–16 values. AgentServices refreshes
review_limits on each new planner request: configured/used/remaining reads and corrections, the schema's
eight-range proposal maximum and 4000-byte range maximum. planning_limits supplies sprint, worker,
recovery, diagnosis, progress and response-retry settings. Planner and worker messages include process
resource_limits, current resources, finishing_reserve and response_budget. Native cloud token fields
remain null/provider-owned; no legacy per-call cloud cap is implied. Prompt instructions name these
fields, and oversized retrieval feedback states requested/remaining counts without consuming reads.

Updated reliability/configuration, settings, services/workers module guides, consolidated settings,
generated schema and the issue record. Existing navigation owns every changed source/doc; no new feature
leaf or source file was added. Refreshed retained project knowledge in AGENTS.md and read it back.
Exported all seven historical cloud application prompts, including the response repair, from the supplied
JSON and its referenced native rollouts to a separate session-artifact directory. Application instructions,
input text and available broker declarations are complete; the JSON also retains visible messages and
host tool exchanges. Updated offline fixture packets are separately labeled; no live model was called.

### Design principle enforced or reconstructed

The coding application owns review policy, prompt grammar and semantic planning. Supply current bounds
to the decision maker while preserving generic OS admission/accounting and provider token ownership.
Retries, retrieval and prompt export cannot reset accounts/deadlines, migrate historical runs or promote
model claims into product acceptance. Existing uncommitted changes and saved game source are preserved.

### Verification

The initial focused semantic-review run passed 18 cases in 71.60 seconds. The final affected run passed
91 cases in 387.20 seconds across semantic review, native workers, user briefs, validation feedback,
context safety and setup tools. It includes the added correction-accounting regression, raw/native
planner inputs, explicit lower settings, two eight-range batches, zero allowance, overrun rejection,
source identity, context bounds and semantic acceptance. A separate 21 documentation tests passed in
0.10 seconds. The actual exported configuration still validates with its explicit four-read limit;
removing only that field validates with the new 16-read default. These use offline providers; no saved
run was resumed and live planner convergence is unverified. Restricted test processes stalled before
completing their first asynchronous fixture and were stopped; passing tests used normal local IPC.
The ten-task setup regression exceeded the 60-second diagnostic traceback threshold but completed
successfully within the passing suite; the traceback was diagnostic output, not a failed case.

Reviewed setup/launch, runtime boundary and provider fallback interfaces: no deployment, dependency,
transport or OS policy changed, so they need no edit. Ruff, schema agreement, documentation generation/
check and whitespace checks passed. Existing guide-length advisories remain nonblocking. The complete
historical prompt export was checked against seven unique native sessions and source/file SHA-256
digests. Captured updated adapter packets are labeled offline fixtures; the archive passed its integrity
check. Historical export bytes remained unchanged. The full framework suite was not rerun.

<a id="fix-0176"></a>
## FIX-0176 — 2026-11-04 — Record the revised agent prompting proposal and first current implementation issue

Status: investigation and proposal documentation only; no implementation changed.
Issue: `docs/temporary/incidents/2026-11-04-prompting.md#prompt-01`.
Proposal: simpler agent prompts and milestone-driven sprint planning (`docs/temporary/proposals/2026-11-04-agent-prompting-proposal.md`).
Related: [FIX-0175](#FIX-0175%20%E2%80%94%202026-11-04%20%E2%80%94%20Expose%20planner%20allowances%20and%20default%20senior%20source%20retrieval%20to%2016%20ranges), [FIX-0088](#FIX-0088%20%E2%80%94%202026-10-21%20%E2%80%94%20Declare%20shared-check%20preparation%20owners%20before%20parallel%20dispatch) and [FIX-0136](#FIX-0136%20%E2%80%94%202026-10-27%20%E2%80%94%20Preserve%20bounded%20worker%20state%20and%20condition%20response%20repair%20on%20real%20errors).

### Problem

The user requested a revised prompting proposal emphasizing milestone/status/work
organization/task distribution/verification, one-purpose local work, existing OS
action contracts, context-aware repair, a prompt-family matrix and fewer redundant
checks. They then requested a document and first issue in the current tracker.

### What was wrong

The previous conversational proposal overemphasized validation and mandatory task
contracts. The saved run's semantic rejections exposed upstream prompt/contract
disagreement and a repair-context regression: `invalid-0/feedback` was optional and
the agent repair callback dropped it while retaining only required parts. The
rejected task proposal was not supplied inline. A subsequent repair requested eight
ranges again without restoring the historical four-read constraint. All 41 native
tool callbacks successfully delivered observations; this does not establish command
success, and there was no observed broker argument rejection requiring an OS fix.

### How it was fixed or established

Created the linked proposal and added PROMPT-01 as the first issue below the current
tracker title. The proposal confirms current documentation, explicitly organizes
file responsibilities/APIs, test work, prerequisites and integration before local
task distribution, and explains current versus proposed task/check policies. It
records the exact failed read/focused-check/repair sequence, a context-aware repair
example and a matrix covering all prompt families against seven improvements.
Core implementation is agent-level; candidate OS changes are identified and
deferred. Updated development/proposal navigation, JSON/generated tree and retained
AGENTS.md proposal knowledge. No agent/OS source, configuration, historical run,
budget, game file or implementation status was changed by this documentation work.

### Design principle enforced or reconstructed

The agent owns milestone organization, task meaning, prompt grammar, evidence
selection, semantic review and proportionate verification. The OS owns generic
actions, grants, effects, replay, certainty and accounting. Simplify avoidable agent
gates and let engineers exercise judgment; retain user boundaries and truthful
evidence. A documented proposal is not an implemented guarantee or a new live-run
authorization. Preserve original source, run pins, resources and existing edits.

### Verification

Reviewed the current agent/OS action documentation, local-task/check policy and
prompt-building/repair sources. Reproduced the reported read counts, correction
context parts, focused-check values, callback count, initial TypeScript failure
and three same-tree passing prerequisite receipts from the retained JSON/prompts.
Documentation generation/check passed for 337 files and 149 feature/doc leaves;
existing guide-length advisories remain nonblocking. Whitespace checks passed.
All 77 captured source hashes remained unchanged. Earlier FIX history bytes
(apart from the added index row) and the previous issue body were preserved, and
PROMPT-01 was confirmed as the first issue. No production test, inference, run
Resume or code repair was performed. Success-rate improvements remain proposed.

Adjacent services/workers/workflow, setup/check, capability, runtime-boundary and
onboarding/project-memory guides were reviewed: their current behavior and existing
ownership rules are unchanged, so they need no implementation-policy edits now.
The proposal identifies the guide updates required during implementation. The new
document has a primary navigation leaf; retained AGENTS.md knowledge was read back.

<a id="fix-0177"></a>
## FIX-0177 — 2026-11-04 — Audit the prompting proposal against prior fixes and correct unsafe workflow shortcuts

Status: analysis and corrected implementation plan only; no source implementation changed.
Audit: prompting proposal audit and corrected plan (`docs/temporary/proposals/2026-11-04-agent-prompting-audit.md`).
Issue: `docs/temporary/incidents/2026-11-04-prompting.md#prompt-01`.
Corrects: [FIX-0176](#FIX-0176%20%E2%80%94%202026-11-04%20%E2%80%94%20Record%20the%20revised%20agent%20prompting%20proposal%20and%20first%20current%20implementation%20issue), retaining the original proposal/history.
Related: [FIX-0023](#FIX-0023%20%E2%80%94%202026-10-18%20%E2%80%94%20Represent%20phase%20transitions%20as%20current%20host%20requests), [FIX-0025](#FIX-0025%20%E2%80%94%202026-10-18%20%E2%80%94%20Preserve%20effective%20authority%20and%20full%20requirements%20through%20task%20handoffs), [FIX-0086](#FIX-0086%20%E2%80%94%202026-10-21%20%E2%80%94%20Separate%20setup%20prerequisites%20from%20final%20product%20acceptance),
[FIX-0088](#FIX-0088%20%E2%80%94%202026-10-21%20%E2%80%94%20Declare%20shared-check%20preparation%20owners%20before%20parallel%20dispatch), [FIX-0089](#FIX-0089%20%E2%80%94%202026-10-21%20%E2%80%94%20Make%20explicit%20retained-source%20handoff%20actionable%20during%20planning), [FIX-0136](#FIX-0136%20%E2%80%94%202026-10-27%20%E2%80%94%20Preserve%20bounded%20worker%20state%20and%20condition%20response%20repair%20on%20real%20errors),
[FIX-0137](#FIX-0137%20%E2%80%94%202026-10-27%20%E2%80%94%20Retarget%20unstarted%20recovery%20consumers%20without%20new%20resource%20accounts), [FIX-0162](#FIX-0162%20%E2%80%94%202026-10-29%20%E2%80%94%20Require%20explicit%20single-file%20local%20coding%20contracts), [FIX-0164](#FIX-0164%20%E2%80%94%202026-10-29%20%E2%80%94%20Preserve%20required%20cloud%20coding%20placement),
[FIX-0166](#FIX-0166%20%E2%80%94%202026-10-29%20%E2%80%94%20Carry%20exact-source%20passing%20and%20failing%20check%20evidence).

### Problem

The user requested an audit of whether the new prompting proposal would undo prior
design/fixes and asked for clear findings and an improved plan. The earlier plan
mixed prompt cleanup, new task types and weaker completion mechanics, calling the
combined work a small agent refactor without tracing publication consequences.

### What was wrong

Relaxing canonical local/shared contracts could reopen failures addressed by
FIX-0162 and dependency/interface validation. Worker publication currently requires
reconciliation/assessment turns and matching required check evidence; source-only
completion or skipping those turns would be rejected or would require removing
guards protecting semantic post-merge/final-tree review. FIX-0166's evidence
selector supplies diagnosis/private review, not general acceptance or phase-skip
authority. Testing-only assignments cannot simply enter the code-commit/report
path with no implementation target. Partial read fulfillment and extra-field
tolerance also lacked precise boundaries. Generic record access was presented as
if it guaranteed a stable public failed-attempt lookup interface.

The prompt/repair causes in run 917e45c4b40a still hold: undisclosed read budget,
misleading focused-check semantics, lost active correction context and missing
failed answer. These justify narrower agent corrections without dropping required
contracts or proof. A genuine setup type error and environment handoff failures
remain distinct findings. Their occurrence does not prove every rejection is a
prompt problem or every repeated check is safe to remove.

### How it was fixed or established

Added the linked audit with source/history cross-references, a compatibility matrix,
explicit self-correction and a three-stage plan. Stage A fixes prompts/repair while
preserving current execution contracts; Stage B defines honest test-only results;
Stage C isolates evidence-backed optimizations. Marked the earlier proposal as
partly superseded, updated PROMPT-01 to implement the audited first stage, and
updated development/proposal/tree navigation and retained AGENTS.md knowledge.
Current implementation guides stay accurate; they were not edited to claim future
policy already exists. No agent/OS source, saved run, account, configuration or
private game implementation was changed by this work.

### Design principle enforced or reconstructed

Simplify presentation and redundant work while preserving or explicitly replacing
the semantics an earlier fix restored. Agent planning/grammar/evidence policy must
remain separate from generic OS authority, replay, certainty and accounting. AI
judgment operates within an honest task/result contract; accepting more outputs
does not by itself establish useful completion. Latest user direction can change
old policy, but requires a coherent implementation path rather than synthetic
phase records, false checks or implicit evidence promotion.

### Verification

Read the relevant current design/user-review, capability, check/workflow and
memory/boundary guides plus linked historical fixes and current source. Three
direct in-memory probes confirmed that current classes reject a local edit with
no local contract, an empty write target and empty required checks. These are
expected compatibility results, not new production test failures. Source inspection
confirmed mandatory phase-turn/evidence guards and existing public callback/record
interfaces. No model generation, saved-run execution, code fix or production
workflow test was performed. Documentation/preservation results are recorded after
completion below; future convergence and performance remain unmeasured.

Documentation generation/check passed for 338 files and 150 feature/doc leaves;
existing guide-length advisories remain nonblocking. Whitespace checks passed.
All 77 captured agent/OS source hashes were unchanged. Earlier FIX history (apart
from the new index row), the original proposal body below its correction notice,
and older issue bodies were preserved. The updated project note was read back.

Reviewed adjacent agent services/workers/workflow, check, capability, design,
onboarding/project-memory and runtime-boundary guides. Current rules are unchanged;
the audit identifies future edits rather than rewriting those guides now. The new
audit has a primary navigation leaf. Earlier proposal/history remains available
with an explicit correction notice, and the refreshed project note was read back.

<a id="fix-0178"></a>
## FIX-0178 — 2026-11-04 — Support test-only assignments without implementation or result files

Status: implemented; basic offline verification, live testing left to the user.
Issue: `docs/temporary/incidents/2026-11-04-prompting.md#prompt-01`.
Supersedes the testing deferral in [FIX-0177](#FIX-0177%20%E2%80%94%202026-11-04%20%E2%80%94%20Audit%20the%20prompting%20proposal%20against%20prior%20fixes%20and%20correct%20unsafe%20workflow%20shortcuts) following explicit user
implementation authorization; the broader prompting redesign remains open.
Related: [FIX-0162](#FIX-0162%20%E2%80%94%202026-10-29%20%E2%80%94%20Require%20explicit%20single-file%20local%20coding%20contracts), [FIX-0164](#FIX-0164%20%E2%80%94%202026-10-29%20%E2%80%94%20Preserve%20required%20cloud%20coding%20placement),
[FIX-0166](#FIX-0166%20%E2%80%94%202026-10-29%20%E2%80%94%20Carry%20exact-source%20passing%20and%20failing%20check%20evidence), [FIX-0136](#FIX-0136%20%E2%80%94%202026-10-27%20%E2%80%94%20Preserve%20bounded%20worker%20state%20and%20condition%20response%20repair%20on%20real%20errors), [FIX-0137](#FIX-0137%20%E2%80%94%202026-10-27%20%E2%80%94%20Retarget%20unstarted%20recovery%20consumers%20without%20new%20resource%20accounts).

### Problem

The user confirmed that a pure testing task should not need an implementation file
or a result path. The existing planner/worker prompts and assignment validator
required every local task to declare an implementation contract and nonempty write
scope. Removing those constraints alone would still send observations through a
coding publication that creates a commit, including for unchanged source.

### What was wrong

Agent task meaning conflated editing source with executing existing tests.
FIX-0162 correctly protected local editing boundaries but had no task-kind exception.
The audit identified the missing result/readiness handling, then deferred testing;
its phrase "result path" described a workflow, not a necessary output filename.
A fake source target, result file or code commit would add work without representing
what the testing agent actually did. This is agent planning/execution/report policy.

### How it was fixed

Added `Assignment.kind` (`edit` by default, or `test`). Tests run one bounded scenario
using existing configured checks and read dependencies, with empty/omitted
`write_paths` and no implementation/local contract or result-path field. Test
authoring and repairs remain edits; ordinary local edit contracts and protected
cloud placement remain enforced. Planner/worker prompts explain this distinction,
actual check-name arguments, available tools, expected versus observed results and
separate repair assignments. Process, task, raw prompt and native-job tool inventories
all omit source-edit tools for testing; existing output/scratch rules still apply.
Test process/workspace grants also omit code commit/publication capabilities, so a
hallucinated raw action cannot create a code contribution outside the advertised tools.

The same worker graph captures current integrated source, runs required checks and
assesses actual receipts. Test check failures become findings rather than automatic
coding-diagnosis calls. An agent-owned `TestReport` records tested revision, summary,
evidence and usage atomically with completed task/attempt records. It uses the result
record as the replay boundary, retains verification ownership and matching source,
and neither creates a code commit nor advances the shared head. Release retains
normal process/permit cleanup. Actual failing evidence overrides an optimistic model
verdict. Failed/uncertain tests close starts for senior review; only successful kept
results release dependents. Revert rejects observations without reverting Git.
Review packets/repository summaries distinguish testing from code contributions,
and private-source lookup skips non-candidate reports. Linked cloud retry preserves
task kind, original accounts and empty write authority without a source handoff.

Updated owning guides, design/boundary notes, proposal/issue status, onboarding,
project knowledge, navigation and retained AGENTS.md instructions. Earlier proposals,
fix entries and historical runs remain preserved. The larger prompt/repair redesign,
general inspection tasks and phase-skipping proposals are not implemented here.

### Design principle enforced or reconstructed

Task meaning and evidence handling belong to the agent, using existing generic
OS processes, tools, workspaces, permits, artifacts and atomic records. **No OS
implementation changed.** The one shared SDK data-contract adjustment allows
`TaskSpec.allowed_change_scope: []`, necessary to represent no source-write authority;
the agent still requires a target for edits. No OS task type, new capability,
supervisor or graph was added. Test observations remain distinct from code
contributions and independent current-tree final acceptance. Changed source/prompt
fingerprints require fresh state; historical pins/accounts/deltas remain unchanged.

### Verification

The focused offline run passed **46 tests**: new test-task cases, module
planning, cloud recovery and the two existing local-contract/cloud-placement
regressions. Cases cover omitted implementation/result paths, empty grants,
commit-free success in isolated and default task-branch in-place modes, failure
without task branches, observed failures overriding optimistic model output,
manager rejection without a Git revert, cleanup and publication replay. After final
grant tightening, **10 test-task and existing agent workflow cases passed**. Initial
fixture collection/serialization warnings were corrected; the final run had none.
Ruff passed for the agent sources, domain/shared contract and new tests; whitespace
checks passed. All model clients were local deterministic fixtures. No live model
calls, provider setup, historical-run replay or broad product qualification was
performed; the user will run live tests later.

Reviewed adjacent setup, check-purpose, runtime capability and configuration guides:
no setup/configuration, check ABI/purpose or OS execution changes needed edits.
Documentation generation and `--check` passed for 339 files and 150 feature/doc
leaves, including links and navigation; guide-length advisories are nonblocking.
The retained project-rule note in AGENTS.md was saved and read back.

<a id="fix-0179"></a>
## FIX-0179 — 2026-11-06 — Set the Haiku worker preset to 96K input/32K output and trace input-failure escalation

Status: application setting implemented; escalation investigation only, no recovery behavior changed.
Related: [FIX-0150](#FIX-0150%20%E2%80%94%202026-10-28%20%E2%80%94%20Verify%20no-edit%20task%20necessity%20and%20trace%20current%20context%20and%20worker-state%20behavior), [FIX-0154](#FIX-0154%20%E2%80%94%202026-10-28%20%E2%80%94%20Separate%20context%20tokens%2C%20bytes%20and%20actual%20output%20reservation), [FIX-0155](#FIX-0155%20%E2%80%94%202026-10-28%20%E2%80%94%20Hand%20clean%20unusable%20output%20to%20existing%20semantic%20recovery),
[FIX-0167](#FIX-0167%20%E2%80%94%202026-10-29%20%E2%80%94%20Unify%20local%20token%20settings%20and%20remove%20cloud%20per-call%20caps), [FIX-0168](#FIX-0168%20%E2%80%94%202026-11-02%20%E2%80%94%20Persist%20machine-local%20Qwen%2FStrata%20UI%20defaults).
Investigation: run dd20b7d98b80 (`docs/temporary/incidents/2026-11-06-haiku-input-overflow.md#run-dd20b7d98b80`).

### Problem

The supplied run paused before its first database implementation generation. Required
prepared input remained 29240 bytes after optional packing, against a saved 24000
input allowance using conservative byte-based token bounds. The user requested a
Haiku 96000-input/32000-output setting and analysis of absent Codex escalation,
explicitly excluding any other implementation repair.

### What was wrong

The ordinary application Haiku UI inherited generic 24000/4000 defaults; Haiku
examples used 96000/4096. Required prompts could already exceed the smaller setting.
The provider was never called for either overflow. InputOverflow is not transient
retryable output: ModelRetries._blocked rejects its nonretryable result, and agent
park_model_failure excludes that code. Thus no semantic exception reached the cloud
takeover policy despite max_cloud_recoveries=1. FIX-0154's optional provider counter
was not enabled; FIX-0155 deliberately covers selected unusable outputs, not input
construction failures. This is existing main behavior, unrelated to the status patch.

### How it was fixed or established

agent/system_settings.py now supplies one application Haiku pair, 96000/32000,
for the fresh UI preset and complete remote-Haiku endpoint replacement. Existing
remote Anthropic custom pairs remain authoritative. Updated mixed/Anthropic examples
and existing UI preference assertions. No generic OS default, retry/classification,
cloud policy, measurement, native Codex setting or provider lifecycle changed.
Updated owning settings/token/configuration/launch/tester references, current issue,
consolidated settings prose and retained project knowledge. Existing navigation owns
all edited paths; no new maintained file was added. Saved runs remain untouched.

### Design principle enforced or reconstructed

Application/provider presets own deployment allowances; the generic OS retains
provider-neutral defaults and enforces the resolved pair. Retry, semantic coding
handoff and provider availability fallback are distinct mechanisms. Preserve required
constraints, immutable failed evidence, original grants/accounts/deadlines and explicit
configuration. This investigation does not broaden escalation or authorize resuming
old pinned runs; changed agent source requires fresh program/configuration state.

### Verification

The earlier analysis verified all 216 exported artifact hashes and reproduced both
saved InputOverflow receipts exactly in memory, with matching agent/prompt pins and
six relevant files byte-identical to main. No inference or saved-state writes occurred.
The final focused run passed 74 cases in 29.55 seconds: the existing UI preference
regression plus complete sim-batch and inference-simulation suites. They cover the
requested pair, 128000 context/256000 two-slot reservation, real-local preference
precedence, explicit remote configs and provider payloads. All five examples validate;
Haiku examples send max_tokens=32000. Generic 24000/4000 defaults and the exported
historical configuration remain unchanged. An offline replay of the saved prompts
under a fresh 96000/32000 context fits both requests (26795 diagnostic and 37791
worker prepared bytes); this does not Resume or change the saved run. Direct calls
to the unchanged retry/parking filters confirm both overflows remain ineligible.
The first positive replay lacked put_once on its disposable record stub; adding that
stub method completed the probe without a production repair.

Ruff, settings-schema agreement and Git whitespace checks pass. Ordinary documentation
generation and --check both remain blocked by the pre-existing unregistered PR file
tests/test_cli_status.py, already found during the requested review. It is deliberately
not repaired in this settings-only task. Supplemental read-only validation excluding
exactly that file passes for 339 files/150 leaves with generated navigation unchanged;
existing guide-length advisories remain. All 329 other starting tracked-file hashes,
including retry/recovery/kernel/CLI sources and the existing PR test, remain unchanged.
Retained AGENTS knowledge was saved/read back. Adjacent context/recovery/runtime-boundary,
onboarding, simulator and provider guides retain their contracts and need no behavior
edits; the affected preset references and investigation are updated. No full suite,
provider request, service restart, saved-state write, Resume, commit or push occurred.
No live convergence or provider maximum-output qualification is claimed.

<a id="fix-0180"></a>
## FIX-0180 — 2026-11-08 — Design standalone scheduling and identify required shared OS mechanisms

Status: investigated and proposed; documentation only, no implementation changed.
Related: [FIX-0067](#FIX-0067%20%E2%80%94%202026-10-20%20%E2%80%94%20Trace%20coding-agent%20concurrency%20and%20OS%20admission%20ownership), [FIX-0087](#FIX-0087%20%E2%80%94%202026-10-21%20%E2%80%94%20Record%20future%20learned%20routing%20and%20quota-aware%20task%20scheduling), [FIX-0117](#FIX-0117%20%E2%80%94%202026-10-23%20%E2%80%94%20Implement%20bounded%20streaming%20lifecycle%20and%20native%2Fcaller%20retry%20policy),
[FIX-0134](#FIX-0134%20%E2%80%94%202026-10-27%20%E2%80%94%20Enforce%20static%20process%20data%2Fallocation%20policy%20and%20uniform%20limits), [FIX-0135](#FIX-0135%20%E2%80%94%202026-10-27%20%E2%80%94%20Retain%20paused%20residency%20until%20explicit%20safe%20hibernation), [FIX-0154](#FIX-0154%20%E2%80%94%202026-10-28%20%E2%80%94%20Separate%20context%20tokens%2C%20bytes%20and%20actual%20output%20reservation),
[FIX-0164](#FIX-0164%20%E2%80%94%202026-10-29%20%E2%80%94%20Preserve%20required%20cloud%20coding%20placement), [FIX-0167](#FIX-0167%20%E2%80%94%202026-10-29%20%E2%80%94%20Unify%20local%20token%20settings%20and%20remove%20cloud%20per-call%20caps), [FIX-0170](#FIX-0170%20%E2%80%94%202026-11-02%20%E2%80%94%20Investigate%20a%20native%20setup%20interruption%20at%20the%20cloud%20timeout),
[FIX-0174](#FIX-0174%20%E2%80%94%202026-11-02%20%E2%80%94%20Clean%20up%20UI-owned%20Strata%20runtimes%20on%20exit%20and%20process%20death).
Report: standalone scheduler design (`docs/temporary/proposals/2026-11-08-standalone-scheduler-design.md`).

### Problem

The user requested further research on scheduling several agentic objectives by
importance and time sensitivity, with account quota/rate limits and preemption,
and a two-part report separating required OS support from standalone policy.
Fidelity must be labeled a future feature. Earlier FIX-0087 retained the idea,
but did not define the public mechanisms or integrate current runtime constraints.

### What was wrong

No new runtime regression is claimed. Current admission is FIFO with alternating
ordinary/finishing lanes and is constructed independently per runtime. Static
local/cloud role bindings and single-active-run UI do not provide a globally shared
multi-objective scheduler. Priority metadata is not an implemented priority policy.
Settled hibernation does not establish live provider preemption. Native thread
usage does not reveal subscription allowance or complete consumption bounds.
The OS owns missing shared admission, observations and safe execution mechanisms;
scheduler policy belongs above it, while agents retain semantic readiness/acceptance.

### How it was fixed or established

Added the linked report against checkout ae58af5 on fix/status-missing-db,
including the existing uncommitted Haiku work. Part 1 specifies a shared resource
broker across separate run executors, typed public ports, fenced dispatch and
cross-journal settlement, endpoint/account identities, quota observations, explicit
pause/release capabilities, managed provider ownership and fresh-state integration.
Part 2 develops root-level fairness, importance/time/aging, compatible completion-
time placement, hard quota gates/soft pacing, conservative opaque-meter accounting,
protected progress, bounded backfill, preemption and a staged validation matrix.
All new interfaces, scheduler/simulator behavior and fidelity optimization remain
unimplemented. No runtime, agent, provider, test, configuration or saved run changed.

Linked the proposal from next-iteration, development/proposal indexes and a new
primary JSON navigation leaf. Refreshed project-memory pointers and retained
AGENTS knowledge, saving and reading back the project-rule note. Preserved the
current-version queue and earlier proposal/history rather than turning future
research into an accepted OS requirement.

### Design principle enforced or reconstructed

The agent owns tasks, Git, canonical memory, local contracts and acceptance; the
standalone scheduler owns service policy; the OS owns generic grants, admission,
accounting, durability and execution certainty; providers own actual token/GPU
scheduling. More UI drivers cannot multiply physical capacity or shared allowance.
Fidelity means distribution adherence here; deferring its optimization never relaxes
hard constraints. Snapshot percentages without coverage cannot support exact
reconciliation. A pause request, lease expiry or lost driver never proves remote
termination. Preserve original accounts/deadlines, failed evidence and source pins.

### Verification

Read the complete fix history in bounded chunks, onboarding/memory/navigation,
current primary designs/boundary/revisions and affected module/usage guides, then
traced actual admission, process policy/lifecycle, kernel, Codex, settings, progress,
exclusive, agent and UI paths. Consulted official OpenAI, Kubernetes, Ray and vLLM
documentation and the published ORCA abstract. USENIX direct page/PDF fetches
returned 403; no full-paper review or performance reproduction is claimed. No
account-specific quota lookup, model inference or installed preemption probe ran.

Existing offline checks passed **25 tests in 3.60 seconds**: all 21 documentation
regressions, two-request admission overlap, raw/native non-coding artifact-only
completion/deadline/hibernation, and unknown-execution retention without replay.
The fixtures replace providers and use disposable state. They verify existing
mechanisms, not the proposed scheduler, quota policy or checkpoint implementation.
No full framework suite, live qualification, historical Resume, commit or push ran.

Reviewed adjacent current process/kernel/inference/storage/SDK/settings/agent/UI
guides, setup/launch/context/budget/fallback references, architecture, current issues,
runtime boundary/revision ledger and contributor onboarding. Their current contracts
remain valid: this task changes no implemented interface, setting, ownership rule,
setup procedure or automation, so no behavior edits were needed there. Future
implementation documentation is identified by the report's affected areas. All
pre-existing implementation/configuration/test edits remain separate work.

Ordinary documentation generation and `--check` both exit 1 on the pre-existing
unregistered `tests/test_cli_status.py`, already disclosed by FIX-0179. The checker
and that test were not changed. Supplemental canonical generation/check excluding
exactly that one file pass for **340 files / 151 feature/doc leaves**, including
the new report, links, reachability and regenerated HTML. Existing guide-length
advisories remain. Six exact score/pacing arithmetic assertions pass; the initial
calculator used exact binary-float equality and was corrected to Decimal without
changing the report's values. Scoped Git whitespace and new-report whitespace pass.

All **335 starting files outside the eight task-edited documentation files** retain
their baseline hashes. The original FIX bodies/index text and AGENTS prefix are
preserved; the new report is the only added maintained file. HEAD and branch are
unchanged, and the index remains empty. Baseline/preservation receipts are retained
under `/tmp/pi-scheduler-research-20261108-4rrlat5w/`. Project knowledge was saved
and read back in AGENTS.md and docs/project-memory.md. No runtime hook or automation
was installed. Structural checks do not validate the proposed policy's performance.

<a id="fix-0181"></a>
## FIX-0181 — 2026-11-08 — Restore scheduler research and Haiku settings onto the simple OS branch

Status: restored at the user's request; no new implementation beyond the saved changes.
Related: [FIX-0179](#FIX-0179%20%E2%80%94%202026-11-06%20%E2%80%94%20Set%20the%20Haiku%20worker%20preset%20to%2096K%20input%2F32K%20output%20and%20trace%20input-failure%20escalation), [FIX-0180](#FIX-0180%20%E2%80%94%202026-11-08%20%E2%80%94%20Design%20standalone%20scheduling%20and%20identify%20required%20shared%20OS%20mechanisms).

### Problem

The user stashed the scheduler research and Haiku token-limit changes on the fix
branch, switched to codex/simple-os-v1 and requested restoration there.

### What was wrong

The destination checkout was clean and lacked the uncommitted batch. This was a
Git working-state transfer, not a new runtime or scheduler defect. The destination
HEAD da94312 and the stash's base ae58af5 have identical file trees, so no content
conflict or implementation adaptation was necessary.

### How it was fixed

Applied stash 922777f920f011a0cfea2d90639963185918bc09 with its saved index to
codex/simple-os-v1, restoring all 20 files, including the scheduler report and
96000-input/32000-output Haiku preferences, examples, tests and documentation.
Retained the stash and other stash entries. Added only this restoration receipt
and a retained AGENTS note after verifying the exact restored working/index state;
these new maintenance additions remain unstaged. No commit or push was made.

### Design principle enforced or reconstructed

Preserve saved content, staged state and the backup when moving work between
branches. Restore the requested delta without importing unrelated branch changes
or treating historical source pins and test results as new implementation. Agent,
OS and provider ownership and saved-run resources remain unchanged.

### Verification

All 20 restored working files matched their stash blobs byte-for-byte, and the
index matched the stash's saved index. All 324 other starting tracked files,
destination HEAD/branch and the retained stash identity were unchanged; no
conflicts were present. The focused machine-preference/Haiku regression passed
one test in 0.46 seconds, and settings-schema/default agreement passed.
Ordinary documentation generation and --check remain blocked by the same
pre-existing unregistered tests/test_cli_status.py recorded in FIX-0179/0180.
No full suite, live inference, provider restart, saved-run Resume or migration ran.
Current settings/token/launch guides and scheduler navigation were restored with
the batch and need no further behavior edits; onboarding/boundary rules are
unchanged. Retained project knowledge was saved/read back in AGENTS.md.
Supplemental documentation checking excluding exactly that pre-existing test
passes for 340 files/151 leaves. Both staged and unstaged whitespace checks pass;
the final verification preserves the stash's exact index and all restored content
outside the two explicitly added maintenance records.

<a id="fix-0182"></a>
## FIX-0182 — 2026-11-09 — Audit scheduler OS support against current execution and prior fixes

Status: source/fixture investigation and implementation preparation only; no runtime or scheduler implementation changed.
Related: [FIX-0180](#FIX-0180%20%E2%80%94%202026-11-08%20%E2%80%94%20Design%20standalone%20scheduling%20and%20identify%20required%20shared%20OS%20mechanisms), [FIX-0181](#FIX-0181%20%E2%80%94%202026-11-08%20%E2%80%94%20Restore%20scheduler%20research%20and%20Haiku%20settings%20onto%20the%20simple%20OS%20branch), [FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch),
[FIX-0047](#FIX-0047%20%E2%80%94%202026-10-20%20%E2%80%94%20Keep%20OS%20retries%20separate%20from%20application%20recovery%20allowances), [FIX-0117](#FIX-0117%20%E2%80%94%202026-10-23%20%E2%80%94%20Implement%20bounded%20streaming%20lifecycle%20and%20native%2Fcaller%20retry%20policy), [FIX-0127](#FIX-0127%20%E2%80%94%202026-10-26%20%E2%80%94%20Integrate%20reliability%20fixes%20into%20the%20simple%20OS%20branch),
[FIX-0134](#FIX-0134%20%E2%80%94%202026-10-27%20%E2%80%94%20Enforce%20static%20process%20data%2Fallocation%20policy%20and%20uniform%20limits), [FIX-0135](#FIX-0135%20%E2%80%94%202026-10-27%20%E2%80%94%20Retain%20paused%20residency%20until%20explicit%20safe%20hibernation), [FIX-0141](#FIX-0141%20%E2%80%94%202026-10-27%20%E2%80%94%20Bound%20replacement%20host%20drivers%20by%20the%20original%20account%20deadline),
[FIX-0152](#FIX-0152%20%E2%80%94%202026-10-28%20%E2%80%94%20Agent-selected%20provider%20fallback%20with%20durable%20OS%20routing), [FIX-0154](#FIX-0154%20%E2%80%94%202026-10-28%20%E2%80%94%20Separate%20context%20tokens%2C%20bytes%20and%20actual%20output%20reservation), [FIX-0164](#FIX-0164%20%E2%80%94%202026-10-29%20%E2%80%94%20Preserve%20required%20cloud%20coding%20placement),
[FIX-0167](#FIX-0167%20%E2%80%94%202026-10-29%20%E2%80%94%20Unify%20local%20token%20settings%20and%20remove%20cloud%20per-call%20caps), [FIX-0171](#FIX-0171%20%E2%80%94%202026-11-02%20%E2%80%94%20Make%20cloud%20agent%20endpoint%20timeouts%20warning-only%20by%20default), [FIX-0174](#FIX-0174%20%E2%80%94%202026-11-02%20%E2%80%94%20Clean%20up%20UI-owned%20Strata%20runtimes%20on%20exit%20and%20process%20death).
Report: scheduler OS impact audit (`docs/temporary/investigations/2026-11-09-scheduler-os-impact.md`).

### Problem

The user wants to implement OS support for the proposed standalone scheduler and
requested code/fix-history analysis of side effects and compatibility, explicitly
separating that work from the scheduler itself. The screenshot identifies the
existing two-part report; its implementation suggestions are reference material,
not an instruction to execute the proposal in this analysis task.

### What was wrong

The proposal has the correct ownership direction but is not yet a complete
implementation contract. Per-runtime admission cannot enforce a shared pool;
response repairs bypass a hook placed only at logical execute, and CLI readiness
probes call adapters directly. Binding generation is serialized without a dynamic
dispatch comparison. Recovery-account roots are not objective roots. Hibernation
releases settled residency but start still rejects the paused process. New managed
provider ownership also cannot retain one UI's shutdown lifetime.

These are current integration gaps for a proposed feature, not evidence that
static routing or hibernation regressed. A naive implementation could reopen the
unknown-hold, retry-multiplication, hard-placement, original-deadline, protected
finish and owned-provider problems addressed by the linked fixes. Native thread
usage is cumulative evidence, not an exact subscription meter or new per-call cap.

### How it was fixed or established

Added the linked source-backed audit at da94312 on codex/simple-os-v1, preserving
the restored staged batch and historical runs. It maps required OS mechanisms to
actual call paths, explains failure/side-effect scenarios and prior-fix protections,
and specifies an OS-only sequence: fixed-route shared broker and observations,
physical dispatch/settlement, typed deferral/cooperative yield, managed observations/
lifetime and separately negotiated routing. Mid-generation checkpointing remains
adapter-specific later work. No scoring, pacing policy, runtime/provider setting,
application behavior, production test, saved state or model execution changed.

Linked the audit from the original proposal, development/proposal/future-work
indexes and a new primary JSON navigation leaf. Refreshed project-memory.md and
AGENTS.md retained guidance and read back the save. Reviewed adjacent owning
kernel/inference/process/lineage/progress/storage/SDK/retry/context, CLI/UI/settings,
repository/inspection and launch/configuration/recovery/design/onboarding guides.
Their current implementation contracts remain unchanged and need no behavior edit;
the audit records the future implementation obligations instead.

### Design principle enforced or reconstructed

Keep scheduler service policy above generic OS admission, grants, observations,
durability and effect certainty. Agents retain readiness, task/source/Git/memory,
local/cloud suitability and acceptance; providers retain actual token/GPU scheduling.
Qualify scheduling roots separately from existing recovery accounts. Lost delivery,
lease expiry, a pause request or a stopped driver never establishes physical release.
Deferral is neither model failure nor permission to reset an account/deadline.
Preserve all original attempts, hard constraints, standalone behavior and user work;
changed authority/pins require fresh managed state rather than historical migration.

### Verification

The selected existing offline suites returned **89 passed, 2 failed, 1 deselected
in 25.81 seconds**. The unchanged P0 test still expects the UI pair to equal generic
OS defaults, conflicting with restored FIX-0179's deliberate Haiku preset. The
unchanged deadline test expects built-in TimeoutError on Python 3.10, where the
observed exception is asyncio.exceptions.TimeoutError; its future did finish within
the asserted cutoff. A separate direct probe caught the asyncio type and verified
the original inherited deadline in 0.0551 seconds. Neither failure was repaired.

Additional existing admission-lane, provider-ownership, timeout-setting and
documentation regressions passed **42 tests in 1.10 seconds**. Temporary current-
source probes established two one-slot runtimes admitting two concurrent holds
against identical endpoint settings, generation 999 succeeding against recorded
generation 1 through one mock response, paused-start rejection after hibernation,
and the default account identity for unlinked process IDs. This establishes missing
future mechanisms, not a live exploit or new scheduler qualification. Baseline,
probe source/results and focused JUnit evidence are retained under
`/tmp/pi-scheduler-os-audit-20261109-bq_i6wvi/`.

No full framework suite, external provider request, provider start/stop, historical
Resume/reconciliation, saved-state migration, commit or push occurred. Tests use
mock/local fixture providers and disposable state. Account-specific quota coverage,
real checkpoint release and broad product/scheduler performance remain unverified.

The two baseline failures reproduced in an isolated two-case rerun (0.38 seconds),
with retained JUnit output. Ordinary documentation generation and --check both exit
1 on the same pre-existing unregistered tests/test_cli_status.py recorded by
FIX-0179–0181. Supplemental generation/check excluding exactly that file in memory
pass for **341 files / 152 leaves**, including new-audit ownership, links, README
reachability and regenerated HTML. The checker/test are unchanged; existing length
advisories remain. All 21 documentation regressions pass within the 42-case run.

All **335 starting files outside the nine task-edited documentation files** retain
their baseline hashes. The eight original Markdown/JSON files retain all earlier
text through insertion-only additions, including the full original FIX history;
tree HTML is regenerated. HEAD/branch and the complete staged blob/mode inventory
are unchanged. Working/staged Git whitespace and new-report whitespace checks pass.
Project knowledge was saved/read back in AGENTS.md; baseline/preservation receipts
remain beside the probes. No automation or runtime hook was installed.

<a id="fix-0183"></a>
## FIX-0183 — 2026-11-09 — Limit scheduler authority to individual-process admission and preemption

Status: design/documentation correction only; no scheduler or runtime implementation changed.
Supersedes the broader scheduler-authority interpretation in [FIX-0180](#FIX-0180%20%E2%80%94%202026-11-08%20%E2%80%94%20Design%20standalone%20scheduling%20and%20identify%20required%20shared%20OS%20mechanisms)
and [FIX-0182](#FIX-0182%20%E2%80%94%202026-11-09%20%E2%80%94%20Audit%20scheduler%20OS%20support%20against%20current%20execution%20and%20prior%20fixes); their source findings and actual verification remain historical.
Related: [FIX-0087](#FIX-0087%20%E2%80%94%202026-10-21%20%E2%80%94%20Record%20future%20learned%20routing%20and%20quota-aware%20task%20scheduling), [FIX-0032](#FIX-0032%20%E2%80%94%202026-10-19%20%E2%80%94%20Move%20coding%20grammar%20and%20policy%20out%20of%20generic%20OS%20dispatch), [FIX-0067](#FIX-0067%20%E2%80%94%202026-10-20%20%E2%80%94%20Trace%20coding-agent%20concurrency%20and%20OS%20admission%20ownership),
[FIX-0134](#FIX-0134%20%E2%80%94%202026-10-27%20%E2%80%94%20Enforce%20static%20process%20data%2Fallocation%20policy%20and%20uniform%20limits), [FIX-0135](#FIX-0135%20%E2%80%94%202026-10-27%20%E2%80%94%20Retain%20paused%20residency%20until%20explicit%20safe%20hibernation), [FIX-0141](#FIX-0141%20%E2%80%94%202026-10-27%20%E2%80%94%20Bound%20replacement%20host%20drivers%20by%20the%20original%20account%20deadline),
[FIX-0167](#FIX-0167%20%E2%80%94%202026-10-29%20%E2%80%94%20Unify%20local%20token%20settings%20and%20remove%20cloud%20per-call%20caps), [FIX-0171](#FIX-0171%20%E2%80%94%202026-11-02%20%E2%80%94%20Make%20cloud%20agent%20endpoint%20timeouts%20warning-only%20by%20default), [FIX-0174](#FIX-0174%20%E2%80%94%202026-11-02%20%E2%80%94%20Clean%20up%20UI-owned%20Strata%20runtimes%20on%20exit%20and%20process%20death).
Design: corrected two-part scheduler report (`docs/temporary/proposals/2026-11-08-standalone-scheduler-design.md`).

### Problem

The user found Part 1 ambiguous about the current proposed scheduler's authority.
They explicitly clarified that it may only admit, defer or request preemption of
individual processes. The OS distributes resources. The user requested consistent
edits to the design and all other scheduler-related documentation, not implementation.

### What was wrong

The earlier report gave the standalone scheduler resource-claim, endpoint-placement
and per-model-operation dispatch responsibilities. Its Part 2 policy and the first
OS audit reinforced that broader interpretation, including placing resource estimates
and quota pacing outside the OS. Backlog/index/onboarding descriptions also implied
task creation or model choice. The root cause was a design-document boundary error:
process eligibility policy was conflated with OS resource distribution. Generic
mechanisms in the current code and the observed safeguards were not changed or
shown to have regressed. Earlier fixture checks validated existing runtime behavior
and document structure, not this now-clarified authority split.

### How it was fixed

Revised both parts of the main report with an explicit V1 rule and a three-command
process port: run, wait and preempt, each naming one existing authenticated process.
Separated read-only observations from OS/executor interfaces for preparing requests,
choosing authorized destinations, claiming resources, dispatching and settling.
Rewrote scheduler ranking, event handling, examples and validation around process
decisions. Retained placement/quota/pacing research under an explicitly optional
OS-owned section rather than leaving it as scheduler authority. Current fixed
routes suffice; dynamic allocation is separate OS work, not a scheduler prerequisite.

Corrected the OS audit and its implementation sequence, future backlog, development/
proposal indexes, design reading route, architecture, OS boundary/overview/revision
ledger, agent process/distribution explanation and onboarding HTML. Onboarding now
states the limited contribution scope and distinguishes the historical lecture's
broader vision. The original transcript and prior FIX entries remain preserved.
Updated contributor onboarding, project memory and retained AGENTS guidance, then
read back the save. Updated existing JSON navigation titles and regenerated HTML;
no maintained file or feature path was added or moved.

### Design principle enforced or reconstructed

The standalone V1 scheduler's entire mutating authority is individual-process
admission, waiting and preemption requests. The OS distributes resources and owns
authorized placement, capacity/quota enforcement, physical dispatch, safe suspension/
readmission, accounting and confirmed release. Reading resource facts does not confer
control. An admitted process can remain resource-waiting; a preemption request can
remain draining. Parent admission does not admit all children. The agent retains
task readiness, continuation semantics, Git/memory and acceptance, and providers
retain token/GPU scheduling. Original grants, accounts, deadlines, unknown holds
and protected progress remain authoritative. The rule remains a proposed scheduler
interface; no current FIFO/static behavior, state pin or historical run is changed.

### Verification

All **21 documentation regressions passed in 0.28 seconds**. Content checks confirm
only individual-process run/wait/preempt commands in the proposed scheduler port,
no resource-claim/endpoint/operation commands, resource-allocation research in the
OS section, and matching authority language in the audit/backlog/onboarding routes.
They validate document consistency, not an implemented capability boundary.

Ordinary documentation generation and --check both exit 1 on the pre-existing
unregistered tests/test_cli_status.py already recorded in FIX-0179–0182. Supplemental
generation/check excluding exactly that file in memory pass for **341 files / 152
leaves**, including links, ownership, README reachability and regenerated navigation.
The checker and status test are unchanged; existing guide-length advisories remain.
No file/feature paths were added or moved; only two existing navigation titles changed.

All **327 starting files outside the 18 edited documentation files** retain their
baseline hashes, including all source/tests/scripts/examples. HEAD/branch and the
complete staged blob/mode inventory are unchanged. Previous FIX history and the
starting AGENTS prefix are preserved exactly apart from the new FIX index row and
appended records. All 187 original transcript segments, onboarding scripts/styles
and SVG geometry are unchanged; only current explanatory text/labels were edited.
Working/staged whitespace checks pass. Baseline, original documents, documentation
JUnit and preservation/content receipts are retained under
`/tmp/pi-scheduler-authority-docs-20261109-c60brrs2/`. Retained knowledge was saved
and read back in AGENTS.md and refreshed in project-memory.md.

Reviewed adjacent kernel/inference/process/storage/SDK/settings/UI/repository/CLI
module guides, configuration/launch/recovery usage and current-iteration work.
They describe unchanged implemented interfaces and need no behavior/default edits.
Historical integration/source/research records and original lecture are preserved;
the corrected authority is linked through current design/onboarding routes.
Earlier FIX-0180/0182 runtime/provider fixture counts were not rerun or claimed for
this text correction. No implementation/schema, provider request, saved-state
write/Resume, service lifecycle, commit, push, automation or runtime hook was added.

<a id="fix-0184"></a>

## FIX-0184 — 2026-11-12 — Make the documentation an Obsidian reading tree

Status: implemented in documentation and developer tooling.
Related: FIX-0004, FIX-0080, FIX-0098, FIX-0116, FIX-0129 and FIX-0139.

### Problem

The project had several overlapping reading routes. Obsidian followed their
cross-links and breadcrumbs into cycles and second parents. The inventory check
also failed on the existing `tests/test_cli_status.py` regression module.

### What was wrong

The JSON tree organized files for the HTML index. Reachability through that
index could hide missing links between Markdown notes, and the checker did not
compare note edges with the authored hierarchy. CLI status tests lacked an
inventory owner. These gaps belong to developer documentation tooling.

### How it was fixed

Rooted the note tree at `README.md`. Every other first-party note gets one
relative Markdown link from its parent; cross-branch citations keep searchable
paths. Kept one primary guide per module and stable FIX IDs and anchors. The
version 2 `docs/file-tree.json` records each note, children and owned files.
`scripts/project_docs.py` validates the Markdown edges and regenerates the
offline file map. Registered CLI status tests under `tests/README.md`.
Refreshed the contributor procedure, maintenance rules and retained `AGENTS.md`.

### Design principle enforced or reconstructed

The note links and machine map describe the same hierarchy. The doc for a
module owns its source responsibilities, and supporting evidence can cite
other notes without giving them more parents. Checking structure is developer
tooling; it does not change the agent or OS or establish prose accuracy.

### Verification

Both documentation commands passed for 389 maintained files and 200 notes,
with 199 direct note edges and no unreachable maintained files. The focused
suite passed 62 tests across documentation navigation, CLI status and
context/settings reference checks. After adding the upstream boundary case,
all 26 documentation regressions passed. Exported settings schemas and Ruff passed.
Historical FIX IDs and anchor IDs were compared with the task-start copy; prior
entries retain their text apart from link migration and corresponding formatting.
The checker does not run the Obsidian client.

The full offline suite passed 813, failed five and skipped two. All five
failures reproduced from the task-start snapshot in a separate directory:
the historical wire-schema comparison in `test_contracts.py`, the Haiku
default assertions in `test_p0_repairs.py` and `test_ui.py`, Python 3.10's
timeout exception in `test_reliability_plan.py`, and the setup fixture's
missing assignment in `test_setup_tools.py`. These tests and their runtime
sources were preserved. The added upstream-link case passed separately.

<a id="fix-0185"></a>

## FIX-0185 — 2026-11-12 — Separate active tasks from historical notes and retire a one-off script

Status: implemented as documentation and maintenance cleanup.
Related: FIX-0004, FIX-0080, FIX-0129 and FIX-0183.

### Problem

The current-iteration tracker mixed active tasks with thousands of lines of
older research, proposals and incidents. Several how-to and contributor guides
repeated those details. An empty triage note, a copied protocol and a one-off
merge script still appeared in maintained reading routes.

### What was wrong

Documentation had no distinct place for temporary investigations and handoffs,
so active work, past scope and implementation evidence shared the same routes.
The historical merge tool was tied to specific exports, node IDs and positions;
it was not a reliable build of the preserved graph from the retained copies.

### How it was fixed

Grouped open tasks under `development-docs/tasks/` with owner and completion
checks; consolidated triage into the current work index. Moved dated evidence,
proposals, handoffs and the old tracker sections into `docs/temporary/` and
updated paths. Split the runtime boundary, scheduler proposal and mixed-purpose
usage guides by function. Preserved coherent long references and the FIX ledger.
Removed the empty triage note, byte-identical protocol copy and the historical
`merge-agent-graphs.py`; kept the original graph artifacts and offline verifier.

### Design principle enforced or reconstructed

Separate current behavior, open tasks and historical evidence. Keep decisions,
source pins and original outcomes; retire disposable code only after checking
callers, CI, test membership and reproducibility. The agent/OS/provider boundary
and proposed process-only scheduler authority are unchanged.

### Verification

The retired script had only its original graph-merge commit and documentation
references, with no callers in CI, package entry points or reusable tests. In a
disposable copy the retained inputs reproduced the architecture nodes and edges
but not the saved memory graph. The retained verifier passed 159 routes under
Node 20 and 22; WSL's default Node 12 did not support its node:fs import. The two
protocol copies matched byte for byte before deletion. The moved evidence JSON,
original graph files, runtime source, examples, reusable test sources and Git
index match their task-start copies. All 33 existing frontend cases passed
with Node 22. No provider calls or saved-run changes.

Reviewed adjacent installation, launch, settings, runtime, delivery and
recovery guides. Updated their navigation and split out procedures where
needed; their commands, defaults and runtime contracts required no change.
The staged and working whitespace checks passed. Retained project rules were
read back from `AGENTS.md`, with the current checklist in `docs/project-memory.md`.

<a id="fix-0186"></a>

## FIX-0186 — 2026-11-13 — Assess OS V1 compatibility with LangChain agents

Status: investigated. No implementation changed.
Related: [FIX-0022](#fix-0022), [FIX-0032](#fix-0032),
[FIX-0111](#fix-0111), [FIX-0117](#fix-0117), and [FIX-0183](#fix-0183).

### Problem and owning cause

The bundled LangGraph coding application and general-agent primitives establish
that the kernel can host trusted async graph continuations. A standard
LangChain tool loop expects a typed chat interface. The raw model path renders
text turns, rejects native tool-call completions and exposes terminal output
only. The public process driver also allows a single active top-level effect,
while the stock tool executor can dispatch several calls concurrently. Launch
and application-level Resume are wired to the bundled coding program.

### Findings

The generic process, artifact, checkpointer and capability interfaces support
a custom non-coding graph with a text action protocol today. Supporting native
LangChain tool turns with modest application edits would require a typed raw
chat contract and an endpoint adapter, plus application-side model/tool wrappers,
serial dispatch and a program runner. Generic restart needs an explicit
checkpoint-to-intent and activation mapping. These are scoped proposals, with
arbitrary Python package isolation a separate requirement. See
`docs/temporary/investigations/2026-11-13-langchain-v1-gap.md`.

### Design principle

LangChain owns the graph, messages and tool selection. PolyInference owns
grants, effect validation, admission, settlement and replay. Stable intent
identity and uncertain-effect holds must survive graph retry and restart.

### Verification

The WSL runtime, capability, inference lifecycle and OS suites passed 67 tests.
An offline custom `StateGraph` completed two mock HTTP model turns and a typed
capability call with the real adapter and SQLite checkpointer, then replayed all
three receipts without a duplicate effect. Separate probes confirmed rejection
of a buffered tool-only completion, loss of tool ID in chat SSE assembly, and
concurrent execution of two tool calls in the installed `ToolNode`. A static
graph breakpoint retained a pending checkpoint node while the OS driver marked
the process completed and rejected Resume. Dynamic interrupt probes failed
inside the pinned Python 3.10 framework stack before reaching that boundary. No full
`create_agent` run, live provider call or generic cross-restart crash probe was
performed. Reviewed adjacent setup, SDK, runtime, workflow, settings, CLI/UI,
design and active task docs. Their current instructions describe shipped
behavior and do not need new configuration or rollout steps for this analysis.
Both `python3 scripts/project_docs.py` and `python3 scripts/project_docs.py --check`
passed from WSL, verifying file ownership and the 202-note navigation tree.
All 26 `tests/test_project_docs.py` regressions passed.

<a id="fix-0187"></a>

## FIX-0187 — 2026-11-13 — Open the WSL checkout in Linux Obsidian

Status: developer launcher and setup guidance added. Related: [FIX-0184](#fix-0184).

### Problem

Windows Obsidian aborted with `EISDIR` while opening the repository as a vault
through `\\wsl.localhost`.

### What was wrong

The vault instructions missed the filesystem boundary. The Windows file
watcher could read directory metadata but could not subscribe to changes on
this WSL path. The notes reside in the Linux filesystem.

### How it was fixed

[scripts/open_obsidian.sh](../scripts/open_obsidian.sh) can install the official
amd64 Debian package and open the Linux vault picker. After the user registers
the repository folder, the launcher opens its README using the Linux path.
The README, maintenance instructions, module guide and file map describe it.

### Design principle

Keep the vault and its watcher on the same filesystem side. Use the original
checkout as the source of the notes.

### Verification

Confirmed WSLg display variables in Ubuntu. Checked Bash syntax and used a stub
Obsidian binary to verify the vault picker and encoded README path. The Linux
package installation and GUI were left to the person running the script.
The product setup and runtime guides describe separate processes and need no
edits for this documentation launcher.

<a id="fix-0188"></a>

## FIX-0188 — 2026-11-13 — Select native Wayland for Obsidian on WSLg

Status: launcher updated. Related: [FIX-0187](#fix-0187).

### Problem and cause

The Linux Obsidian window looked low resolution under WSLg. The launcher left
display selection to Electron. WSLg exposed a working Wayland socket, while
`XDG_SESSION_TYPE` was unset. Scaling an XWayland window is a possible cause.
The display backend of the blurry window could not be confirmed.

### Change and design principle

`scripts/open_obsidian.sh` selects native Wayland when it finds the display socket.
`--x11` explicitly selects X11 if needed. Display selection belongs to the local
launcher. The documentation still opens from the existing vault path. The
maintenance and module guides describe the option. Product setup and runtime
guides do not cover Obsidian display settings.

### Verification

Bash syntax passed. Stub launches verified both display flags, the vault picker,
the encoded README path and behavior with a missing Wayland socket. Both
documentation commands passed. Visual sharpness needs a GUI relaunch to verify.

<a id="fix-0189"></a>

## FIX-0189 — 2026-11-13 — Mark scheduler OS support against current code

Status: source audit and documentation correction. No implementation changed.
Related: [FIX-0134](#fix-0134), [FIX-0135](#fix-0135), [FIX-0141](#fix-0141),
[FIX-0171](#fix-0171), [FIX-0174](#fix-0174), [FIX-0182](#fix-0182) and
[FIX-0183](#fix-0183).

### Problem and owning cause

The scheduler OS proposal combined shipping runtime mechanisms, extensions and
allocation research. Its readers could not tell which work still required code.
The process module guide also said `start` readmits a hibernated process, but
`Processes.start` rejects the paused state. The gap was in documentation of the
current OS and proposed extension.

### Findings and correction

Audited `docs/temporary/proposals/2026-11-08-scheduler-os-support.md` against
the current call paths at `da94312`. Annotated all sections with 65 status rows
and source references. Local capacity, prepared dispatch, bounded retries, replay,
unknown-effect holds and settled hibernation have execution paths. Shared quotas
and admission, scheduler `run`/`wait`/`preempt`, scheduler suspension/readmission
and managed provider ownership remain proposed. The UI probe uses a local runtime
gate and the CLI readiness probe directly invokes the adapter. Native thread
usage is retained with its scope, and settlement still takes the reported total.
The proposed provider-window ledger and native usage-delta logic are missing.

Corrected the process guide and runtime boundary on hibernation and pointed the
proposal overview at the audit. Existing SDK, kernel, inference, settings,
launch, recovery and current task guides needed no change because this audit
adds no interface, default, operating step or accepted implementation task.
The earlier proposal, audit and historical receipts retain their source pins.

### Design principle

Mark support only at the scope enforced by the active code. Distinguish OS
resource handling from scheduler eligibility and provider execution. A field, a
local gate or a released resident slot alone does not establish a shared quota,
a scheduler control or a resumable provider checkpoint.

### Verification

Checked every status row for a source link and verified the 65 rows across the
proposal. Also verified 33 named code references and checked scoped whitespace.
The regular generator and `--check` could not run from Windows because
Git could not read the WSL working directory. An initial structural check passed
with an in-memory Windows path adapter for Git inventory and the existing
`Zone.Identifier` exclusions. The final pass encountered a non-UTF-8 character
in the concurrently edited `docs/temporary/proposals/2026-11-13-mcp-support-design.md`.
With a read-only decoding fallback for that file, the repository check passed
for 392 files, 202 notes and 201 note links. The checker and the MCP file were
left untouched.
No runtime tests, live provider calls or saved-run changes were part of this audit.

<a id="fix-0190"></a>

## FIX-0190 — 2026-11-13 — Design MCP admission, execution and recovery boundaries

Status: source investigation and design proposal. No implementation changed.
Related: [FIX-0032](#fix-0032), [FIX-0067](#fix-0067),
[FIX-0117](#fix-0117), [FIX-0135](#fix-0135), [FIX-0141](#fix-0141),
[FIX-0171](#fix-0171), [FIX-0183](#fix-0183) and [FIX-0189](#fix-0189).

### Problem

MCP support must let workers wait without occupying inference capacity and must
respect serial or concurrent endpoints. A simple async capability wrapper does
not establish those properties for every existing execution path.

### Owning root cause and findings

Direct CapabilityCall bypasses model admission, but AgentJob keeps its reservation
across broker callbacks and the native reader awaits callbacks inline. Capability
dispatch is marked before the handler starts, so an internal endpoint queue blurs
known-unsent work with possible execution. Runtime-local model gates and generic
Exclusive keys do not establish shared counted endpoint admission. Existing
Resume lacks generic MCP reconciliation, and model data policy is not sufficient
tool-egress enforcement. These are source findings; physical provider suspension
and concrete endpoint behavior were not tested.

### Concrete design work

Recorded twelve decision rationales, source/symbol evidence, staged effect and
resource lifetimes, seven worked scenarios, 38 review questions and future
acceptance criteria in
`docs/temporary/proposals/2026-11-13-mcp-support-design.md`. Recommend an OS-owned
capability broker and completed-turn support first; require certified suspension
or turn termination before claiming native inference release. Separate request,
remote execution, rate and conflict resources; retain unknown-effect holds.
Pin modern versus legacy MCP protocol adapters and optional task/input support.
Major product/deployment choices remain explicitly open for owner review.

### Design principle

An asynchronous wait, released local counter or returned task ID does not prove
that a physical resource is free. Keep application meaning with the agent,
authority/admission/settlement with the OS and actual model execution with the
provider. Preserve original grants, accounts, deadlines and immutable outcomes.

### Verification and limits

Inspected core execution, admission, capability, process, native callback,
storage, retry, recovery and application integration paths; consulted official
MCP protocol sources. Source/test reference paths exist. The first documentation
generation found a Windows encoding issue in the new note; UTF-8 correction made
the generator pass. Both required documentation commands then passed in WSL:
`python3 scripts/project_docs.py` and its `--check` mode verified 392 files,
202 notes and 201 tree links with README reachability.
No runtime tests or live MCP/provider calls were performed, and no source/test
implementation changes were made by this task. Temporary preservation receipts
were unavailable after interruption, so no final byte-identical baseline claim
is made. Concurrent changes were preserved.

Updated proposal navigation and the runtime/provider design-review task. Adjacent
module, runtime-boundary, setup, usage and configuration guides describe shipped
behavior and need no new MCP instructions yet. Project memory was retained and
read back in AGENTS.md; onboarding rules were unchanged.

<a id="fix-0191"></a>

## FIX-0191 — 2026-11-13 — Organize the Obsidian graph by module and reading route

Status: implemented and applied to the local vault. Related: [FIX-0184](#fix-0184).

### Problem and cause

The project graph used the vault defaults. Unresolved links and unrelated notes
crowded the view, module nodes shared one color, and there was no fixed map.
The root README reached the agent instructions indirectly.

### Change and design principle

Added a shared preset with nine exclusive color groups, a project note filter,
and shorter links with stronger repulsion. Put related inference guides under
the inference hub and linked AGENTS.md directly from README. Added a fixed
Canvas reading map and a guide with the legend, spare colors and search queries.
Documented graph upkeep in agent rules, onboarding, retained memory and the
maintenance guide. CI checks color coverage and reading map references.

Keep one Markdown parent per note. The graph shows the full tree and the
reading map shows selected routes in fixed groups. Use the shared preset as
the source and apply it to local settings with an original graph backup.

### Verification

Validated the shared files for 203 notes and nine groups. Applied the preset
after quitting Linux Obsidian and reopened the existing vault. Visually checked
the colored graph, reduced clutter, README route and Canvas group layout.
Both documentation commands passed for 396 maintained files and 202 note links.
All 26 focused navigation regressions and the whitespace check passed. Read
back the graph upkeep rule in AGENTS.md and verified the original settings backup.
Reviewed product setup and runtime guides. Their procedures and contracts do not
cover Obsidian presentation and required no edits.

<a id="fix-0192"></a>

## FIX-0192 — 2026-11-15 — Ship four small LangGraph agents through the OS V1 boundary

Status: implemented; offline workflow and journal checks passed. Related:
[FIX-0007](#fix-0007), [FIX-0022](#fix-0022), [FIX-0032](#fix-0032),
[FIX-0117](#fix-0117), and [FIX-0186](#fix-0186).

### Symptom and owning cause

The repository offered one complex coding application despite V1's generic
process/effect contract. A stock LangChain tool agent is not directly compatible:
V1 raw requests return text, and its process contract pins one role and one active
top-level effect. The compatibility investigation in FIX-0186 identified these
as adapter boundaries rather than a reason to put new agent policy into the OS.

### Concrete change

Added four standalone public-API LangGraph graphs: a bounded simple ReAct-like
agent, a cloud planner/local worker supervisor, a supplied-corpus research
lead/local extractor, and a cloud evaluator/local writing drafter. The fourth
follows the established evaluator–optimizer pattern because the request asked
for four agents but named three categories. The graphs depend on an `AgentIO`
context protocol and were built before the V1 adapter. The adapter supplies
raw `ModelQuery` text turns, a read-only typed corpus lookup, static cloud/local
process roles, durable request IDs and OS artifact results. A new `run-agent`
CLI command and OS-only example configuration make them runnable without coding
settings, Git, checks or source writes. The guide records exact adaptations and
difficulty at `docs/modules/general-agents.md`.

### Design principle

Keep agent patterns and response grammar in LangGraph applications. The OS
continues to own grants, admission, accounting, effect certainty and replay.
Simple serial workflows fit V1 without native tool calls, OS changes or framework
patches; external search, stock `create_agent` tool turns, arbitrary graph
interrupts and generic chat-session continuation remain separate capabilities.

### Verification and limits

`tests/test_general_agents.py`: 9 passed. Four tests exercised all graph routes
with scripted replies. Four exercised their actual V1 process, model and
capability effects, checked settled journal entries and replayed from fresh
graph state with no duplicate model requests. One rejected multi-level routing
without distinct declared local/cloud locations. The OS tests substituted an
in-memory LangGraph saver because even a minimal `aiosqlite` connection/close
stalled on this host; SQLite graph-checkpoint recovery remains unverified.
`ruff check` passed for changed Python files; CLI help and example RuntimeConfig
validation passed. `project_docs.py` generation and `--check` passed for 402 files
and 204 notes; `obsidian_graph.py --check` passed for 10 groups. No local model,
live cloud endpoint, browser/UI path, model-quality benchmark or generic
interrupted-graph Resume was run. The current UI and coding agent were not
changed. Their task/Git/acceptance interfaces, setup procedure and existing
OS contracts remain accurate; no adjacent code or settings-schema edit was
needed. Project memory was refreshed and read back in `AGENTS.md` from
`docs/project-memory.md` at HEAD `55c66c6`.

<a id="fix-0193"></a>

## FIX-0193 — 2026-11-16 — Locate UI design evidence and propose a chat workspace

Status: investigation and draft proposal. No implementation changed.
Related: [FIX-0037](#fix-0037), [FIX-0183](#fix-0183),
[FIX-0189](#fix-0189) and [FIX-0192](#fix-0192).

### Trigger and owning gap

The branch adds four OS V1 agents, but its supported entry point is the CLI.
The current browser client is a coding-run test UI. A chat product surface
needs an application-owned conversation model and a display of agent process
evidence. That application gap does not require the OS to own conversations.

### Findings and proposal

At `feature/simple-agents` HEAD `3d39890`, the project brief mentions one
conversation and working state. The UI guide, context drawer and Resume notes
describe the existing run interface, and the design atlas is an architecture
reader. The standalone scheduler has its own proposal. No chat UI specification
or mockup was found in the checkout or by targeted searches of available Git
commit subjects and tracked filenames. This does not rule out an external or
untracked design.

Recorded a draft in
`docs/temporary/proposals/2026-11-16-chat-workspace-design.md`. It proposes an
agent picker at Send, separate importance/time sensitivity presets, and a
collapsible activity view showing process state and local/cloud binding.

### Design principle

Select a workflow and pin it per invocation. Keep the transcript, processes and
model operations separately identified. Scheduler eligibility and preemption
intent are separate from OS resource waits and observed release. Priority does
not change placement, authority, accounts or deadlines.

### Verification and limits

Reviewed the UI, inspection, general-agent, CLI, runtime/settings and design
guides and current work. Setup, usage, module, scheduler and task instructions
need no changes for an unapproved product proposal. The new draft is indexed
under Proposals and the existing Records and research graph group; no graph
layout or key reading route changed. Refreshed the retained checklist in
`AGENTS.md` and verified its text matches `docs/project-memory.md`.
`python3 scripts/project_docs.py` and its `--check` mode passed in WSL
for 403 files, 205 notes and 204 note links; both retained the existing
general-agent guide length advisory. `python3 scripts/obsidian_graph.py --check`
passed for 10 groups, and `git diff --check` passed. These are documentation
checks only; no UI, runtime, provider or execution tests were performed.

<a id="fix-0194"></a>

## FIX-0194 — 2026-11-16 — Specify the workspace navigation and process monitor

Status: design proposal revised. No implementation changed.
Related: [FIX-0037](#fix-0037), [FIX-0183](#fix-0183),
[FIX-0189](#fix-0189) and [FIX-0193](#fix-0193).

### Trigger and owning gap

The initial chat draft used an Activity drawer as its primary monitoring
surface. The requested workspace needs persistent navigation to OS resources
and processes, with clear evidence for each lifecycle state. The UI owns
navigation and presentation. The OS reports execution and suspension evidence.

### Design change

Revised `docs/temporary/proposals/2026-11-16-chat-workspace-design.md` with a
Codex-style sidebar for Chat, OS Monitor, and Processes. Added wireframes for
all three views, a Task Manager-style process grid with filters and an inspector,
status labels and evidence requirements, and review scenarios. Chat retains
the agent selector and scheduling presets. Links from chat replies and OS
resource pools open the relevant processes.

### Design principle

Preemption intent, OS-confirmed suspension, resource release, and terminal
outcome each require their own evidence. Keep the same process identity across
readmission. Let the user inspect retained holds even when the process has
a terminal outcome. The scheduler's per-process authority stays as proposed.

### Verification and limits

Reviewed the labels against the process contract, inspection guide and
scheduler proposal. The existing proposal parent, map and graph group still
cover the note. The setup, usage, module, configuration, scheduler and task
guides describe current behavior or existing work and need no change for this
design. Verified the retained checklist in `AGENTS.md` matches
`docs/project-memory.md` at `3d39890`.

Both `python3 scripts/project_docs.py` and its `--check` mode passed for
403 files, 205 notes and 204 note links. The existing general-agent guide
length advisory remains. `python3 scripts/obsidian_graph.py --check` passed
for 10 groups. `git diff --check` passed. The wireframes are illustrative.
No browser, scheduler or provider execution was tested.

<a id="fix-0195"></a>

## FIX-0195 — 2026-11-16 — Put the workspace selector in the top header

Status: design proposal revised. No implementation changed.
Related: [FIX-0194](#fix-0194).

### Trigger and owning gap

The wireframe placed the three workspace views in the chat sidebar below New
chat. The user asked for a selector at the top and named its three options.
Placement and naming belong to the workspace shell.

### Design change

Updated `docs/temporary/proposals/2026-11-16-chat-workspace-design.md` to place
Chat, OS Monitoring, and Agent Monitoring in the top header of every wireframe.
The chat sidebar shows New chat and Recent chats. Agent Monitoring contains the
process table. Updated the navigation labels and the review scenario for
moving between a reply, its processes, and the related OS resource pool.

### Design principle

Use one workspace-level selector and preserve the chat draft when switching.
Links from replies and resource pools select Agent Monitoring with the matching
filter. Process state labels still follow OS and scheduler evidence.

### Verification and limits

Reviewed the proposal and its navigation. Setup, usage, and module guides
describe shipped behavior. The scheduler and task guides need no new contract
or work item for a change to the wireframes. The proposal keeps its existing
note parent and Obsidian group.

Verified all three wireframes show the selector and the chat frame aligns.
Read back the retained checklist in `AGENTS.md` against `docs/project-memory.md`
at `3d39890`. Documentation generation and `--check` passed for 403 files,
205 notes and 204 note links, with the existing general-agent guide length
advisory. The Obsidian check passed for 10 groups, and `git diff --check`
passed. No browser or runtime tests were run for the design edit.

<a id="fix-0196"></a>

## FIX-0196 — 2026-11-16 — Specify role-aware model selection in chat

Status: design proposal and configuration guidance updated. No implementation
changed. Related: [FIX-0192](#fix-0192), [FIX-0194](#fix-0194).

### Trigger and owning gap

The composer selected a workflow and a scheduling preference. It needed a
model choice that respects the workflow's role bindings. Each Simple model
step uses `general`, which can bind to either configured endpoint. Its
brokered lookup still requires a `local` role. The other three graphs require
distinct bindings declared local and cloud. These constraints belong to the
agent and launch configuration.

### Design change

Added a single Model menu for Simple and a Models menu with local and cloud
role fields for Supervisor, Research, and Writer in
`docs/temporary/proposals/2026-11-16-chat-workspace-design.md`. The proposal
covers eligibility, destination preview, fresh invocation pins, the reply
summary, and process evidence. Updated `docs/modules/general-agents.md` to
describe the shipped `role_bindings.general` configuration.

### Design principle

Choose a configured endpoint per model role before submission. Preserve each
workflow's placement constraints and OS data policy. Record the pinned
choices alongside observed model-attempt facts. The scheduler continues to
decide process eligibility.

### Verification and limits

Reviewed graph roles, adapter validation, RuntimeConfig, sample configuration,
and existing test coverage. The setup, UI usage, settings schema, runtime
boundary, scheduler and task guides need no change for this design. The
proposal and module guide retain their existing reading routes and graph
groups. Read back the retained checklist in `AGENTS.md` against
`docs/project-memory.md` at `3d39890`.

Documentation generation and `--check` passed for 403 files, 205 notes and
204 note links, with the existing general-agent guide length advisory. The
Obsidian check passed for 10 groups. Wireframe alignment and whitespace
checks passed. No browser, runtime, or live model tests were run.

<a id="fix-0197"></a>

## FIX-0197 — 2026-11-16 — Launch the general-agent workspace with OS-backed monitoring

Status: initial workspace implemented. Related: [FIX-0037](#fix-0037),
[FIX-0183](#fix-0183), [FIX-0192](#fix-0192), [FIX-0195](#fix-0195),
and [FIX-0196](#fix-0196).

### Trigger and owning gap

The four general agents were available through the CLI and had no chat launch
or workspace monitor. The new UI needs to choose role bindings before starting
fresh general-agent runs. The application owns chat and model selection. The
runtime supplies process, resource, and effect evidence.

### Change

Added `polyinference workspace CONFIG`, with a persistent top selector for
Chat, OS Monitoring, and Agent Monitoring. Chat supports the four agent
graphs, compatible role-specific model selection, supplied documents, and
explicit previous-exchange context. A Send pins an effective configuration,
records its identity, and runs the existing V1 adapter. Duplicate sends return
the original acknowledgement. The workspace retains completed and interrupted
chats and accepts one active invocation at a time.

The monitors read the OS journal for a selected invocation. The table has
sorting, binding and state filters, a process inspector, and links to the chat
and resource view. It reports actual model-attempt evidence where available.
Used UI/UX Pro Max 2.15.0 design-system, UX, and stack guidance for the
neutral palette, visible focus, state labels, and responsive table treatment.

### Design principle

Preserve original data policy and keep cloud/local model roles explicit.
Process observation does not confer scheduling control. A stale running
record or a paused continuation is insufficient evidence of preemption.
Unconfirmed execution and retained holds remain visible across restart and
block new work in that workspace. Shared admission, policy selection,
preemption acknowledgements, and detached snapshot import remain proposed.

### Verification and limits

Updated setup and usage entry points, CLI, architecture, settings,
workspace and inspection guides, design, task backlog, and file navigation.
The current runtime boundary and coding console recovery rules need no edit
for the opt-in general-agent surface. The note tree and Obsidian groups keep
their existing routes. The retained checklist in `AGENTS.md` was read back
from `docs/project-memory.md` for `3d39890`.

All 78 focused pytest cases passed across the workspace, general agents,
OS inspection, coding console, and its Node frontend wrapper. The workspace
cases used actual SQLite checkpoints and the OS journal with scripted inference.
Headless Chromium verified the selector, both role layouts, draft retention,
reply-to-process-and-back navigation, the OS view, and layout at 1,440 and
390 pixels. A direct CLI launch/shutdown and wheel asset inspection passed.
Ruff, JavaScript syntax, and `git diff --check` passed. Documentation
generation and `--check` passed for 408 files, 205 notes and 204 links, with
guide length advisories. The Obsidian graph check passed for 10 groups.
No real model provider, scheduler, or shared resource service was exercised.

<a id="fix-0198"></a>

## FIX-0198 — 2026-11-16 — Launch the workspace with a remote Haiku local stand-in

Status: implemented and launched. Related: [FIX-0092](#fix-0092),
[FIX-0192](#fix-0192), and [FIX-0197](#fix-0197).

### Trigger and owning gap

The coding console could run Haiku as a remote stand-in for local inference.
The workspace required actual local placement for a mixed graph's local role.
The user needed to launch the workspace without a local model engine. The
stand-in is a launch and agent binding choice.

### Change

Added `workspace CONFIG --sim-haiku`. The app overlays the existing Haiku
preset on the logical local binding and the adapter preserves the endpoint's
cloud location when checking the local role. The original data policy has to
authorize this destination. The workspace labels the stand-in separately
from the cloud role and stores the distinction in each new invocation.
Ordinary launches keep their existing placement rules. Updated the launch,
usage, CLI, settings, general agents, UI, and design guides. Setup, task
tracking, scheduler authority, and document navigation need no changes.

### Design principle

A simulated local role is still a cloud destination. Simulation cannot
broaden data policy, change saved bindings, or establish local hardware
capacity. Mixed phases use distinct logical bindings and still share real
provider constraints where configured against the same provider.

### Verification and limits

Opened both local services and verified their Haiku configuration without
sending a model request. The workspace exposed all four agent choices and
reported Cloud (local stand-in). Stopped the old coding UI at the user's
request and verified port 8765 closed while the workspace on 8766 served HTTP
200. The scripted tests cover simulated mixed routing and rejection under a
local-only data policy.

All 12 workspace and general-agent tests passed. Ruff and JavaScript syntax
checks passed. Documentation generation and `--check` passed for 408 files
and 205 notes, with existing guide length advisories. The Obsidian graph
and whitespace checks passed. The retained checklist in `AGENTS.md` matches
`docs/project-memory.md` at source pin `3d39890`.

<a id="fix-0199"></a>

## FIX-0199 — 2026-11-16 — Explain the workspace Cloud binding and native Codex gap

Status: configuration investigation and documentation clarification. No
implementation changed. Related: [FIX-0186](#fix-0186), [FIX-0192](#fix-0192),
and [FIX-0198](#fix-0198).

### Trigger and owning cause

The running workspace on port 8766 showed Haiku for both model choices. Its
launch config explicitly assigned Anthropic Haiku to the cloud binding, and
`--sim-haiku` supplied Haiku for the local role. The coding UI defaults to
`gpt-6.1-sol` through Codex app-server. The generic OS accepts role bindings
from each application's configuration.

### Findings and clarification

The workspace runner currently emits `ModelQuery`, which accepts raw chat,
Responses, Gemini and Anthropic endpoints. The runtime requires `AgentJob`
for native Codex. The active server exposes both Haiku choices with distinct
binding IDs and there was no OpenAI API key in the inspected launch
environment. Reusing subscription-backed Codex needs an adapter for tool-free
native jobs and retained results. Renaming the model or changing the endpoint
protocol alone would leave the workspace without a usable cloud role.

### Design principle

Display the provider and model from the effective application binding. Keep
raw requests and native job contracts explicit and preserve placement,
authority, and execution evidence across either route.

### Verification and limits

Confirmed the active catalog and sanitized launch config over loopback.
Reviewed the coding preset, workspace adapter, and OS protocol dispatch.
Updated usage, the general-agent guide, and the task backlog. Setup, settings
schema, runtime boundary, and navigation need no changes. No provider calls
or changes to the running server were made.

Documentation generation, `--check`, and the Obsidian and whitespace checks
passed for 408 files and 205 notes, with existing guide length advisories.
Verified the retained checklist in `AGENTS.md` against `docs/project-memory.md`
at `3d39890`.

<a id="fix-0200"></a>

## FIX-0200 — 2026-11-16 — Standardize application Cloud on the Codex subscription

Status: implemented. Supersedes the native workspace gap in
[FIX-0199](#fix-0199). Related: [FIX-0192](#fix-0192) and
[FIX-0198](#fix-0198).

### Trigger and owning cause

The workspace offered Haiku on both bindings because the general agents
previously submitted only raw model queries. The desired Cloud model for
all the agents is GPT‑6.1 Sol through the same existing Codex ChatGPT login
as the coding console. That is an application binding and authentication
requirement.

### Change

Normalized the shared Cloud preset and the general-agent example to
`gpt-6.1-sol` on native `codex app-server`. The general-agent adapter
registers a subscription-only, tool-free protocol and unwraps the typed
reply into the graph's existing text contract. Before each subscription job
starts a turn, the provider adapter verifies a ChatGPT account and confirms
the requested model and native OpenAI provider. API key environment values
are excluded for this path. The local Haiku overlay preserves the Cloud
binding and the configured default for Simple.

Restarted the idle workspace on 8766 with the new binding and the same
workspace state root. It offers GPT‑6.1 Sol to all four agents and keeps
Haiku as the local stand-in. The old console stayed stopped.

### Design principle

Keep the shared default above the OS. The runtime enforces the requested
authentication, data policy, budgets and effect evidence. Native turns use
an empty, read-only view without coding services. Protocols that do not opt
in keep their original digest. Existing runs retain their source,
configuration and results.

### Verification and limits

The installed Codex CLI reported ChatGPT authentication. The first live
smoke stopped before inference because the Linux sandbox helper was absent.
Extracted Ubuntu's bubblewrap package into the ignored workspace tools
directory and verified read-only sandbox launch. A fresh synthetic Simple
check then returned `SUBSCRIPTION_OK`. The journal recorded
`agent_job / gpt-6.1-sol / codex_app_server`. Checked the served workspace
catalog at 8766. No real Haiku request or full live mixed workflow was run.

Added the standard note under Codex login, updated the launch, setup,
settings, design and affected module guides, closed the native-binding
backlog row, and updated the Obsidian provider group and reading map.
Process lifecycle and scheduler guides need no edits because their
interfaces and behavior were unchanged.

54 scripted workspace, general-agent, native-event, capability and runtime
tests passed. Coverage includes all four Cloud routes and API-key rejection
before thread creation. One interruption fixture emitted an asyncio task
cleanup warning. Ruff and JavaScript syntax checks passed. Both documentation
commands passed for 409 files, 206 notes and 205 note links with guide length
advisories. The Obsidian graph and whitespace checks passed. Saved the
retained Cloud default in `AGENTS.md` and verified it matches
`docs/project-memory.md` at `3d39890`.

<a id="fix-0201"></a>

## FIX-0201 — 2026-11-16 — Show the entire workspace in OS Monitoring

Status: implemented. Related: [FIX-0014](#fix-0014),
[FIX-0037](#fix-0037), and [FIX-0197](#fix-0197).

### Trigger and owning cause

The workspace OS tab used the same invocation selector and observation as
Agent Monitoring. It went blank before the first Send and showed only one
retained run's resources once runs existed. The old console's OS panel put
capacity, processes, holds and effects together. Scope selection belongs to
the workspace's read-only projection.

### Change

OS Monitoring now reads `/api/workspace/os` without an invocation ID. It
shows current launch capacity even when idle, live reservations and waiters,
retained holds, process and effect counts, and reported token usage across
retained invocations. Missing journal or usage evidence is visible. Source
runs and processes remain available as drill-downs in Agent Monitoring.

### Design principle

Count current configured capacity once and distinguish live reservations
from retained ownership. Count provider reports with their provenance and
deduplicate cumulative native session totals. A workspace observation does
not establish provider-wide quotas, release, or shared admission authority.

### Verification and limits

Updated the UI, inspection, design and task guides. Launch, provider
configuration, and OS scheduling contracts need no changes. The view only
reads retained state.

All 18 workspace and OS inspection tests passed. Ruff and JavaScript syntax
checks passed. Chromium verified the idle and retained views without an
invocation selector. Restarted the idle workspace without replay. The
served aggregate showed two journals, three finished processes, one paused
process, zero outstanding holds, and 31,729 reported Cloud tokens. There
were no model calls in verification.

<a id="fix-0202"></a>

## FIX-0202 — 2026-11-16 — Explain the Research run's Haiku temperature rejection

Status: investigated. No implementation changed for the run failure.
Related: [FIX-0117](#fix-0117), [FIX-0198](#fix-0198), and [FIX-0200](#fix-0200).

### Trigger and owning cause

Research failed in its first simulated-local extraction after successful
Codex planning and document lookup. The general-agent runner supplied
`temperature: 0.0`. The Anthropic adapter sent it and the provider rejected
the field for the configured Haiku model with HTTP 400.

### Findings

Read both invocation metadata files, both retained journals, and the
digest-verified provider diagnostic and lookup artifacts. The two invocations
were sequential. The rejected effect stopped and released its slot. The
following Simple invocation used GPT‑6.1 Sol and completed. Evidence and limits
are in
`docs/temporary/investigations/2026-11-16-workspace-research-haiku-failure.md`.

### Design principle

Distinguish workflow success, provider rejection and OS resource settlement.
An empty document lookup is separate from an input validation rejection.
An independent Cloud success does not qualify the simulated-local request.

### Verification and limits

No provider traffic, replay, reconciliation, configuration change or fix
was made for the failure. Added an investigation and open task. The adapter,
provider setup, and recovery guides retain the same shipped behavior.

Ran the documentation generator, its `--check`, the Obsidian graph check
and the whitespace check. All passed for 410 files, 207 notes and 206 links
with guide length advisories. The report uses the existing investigation
parent and archive graph group. The main reading map is unaffected.
Verified that the retained checklist in `AGENTS.md` matches
`docs/project-memory.md` at `3d39890`.

<a id="fix-0203"></a>

## FIX-0203 — 2026-11-16 — Omit temperature from general-agent Anthropic requests

Status: implemented. Related: [FIX-0202](#fix-0202) and [FIX-0117](#fix-0117).

### Trigger and owning cause

Research's simulated-local extraction received HTTP 400 from Haiku 5.5.
The general-agent runner supplied a numeric temperature when Anthropic's
model required provider-default sampling. The runtime request contract
previously required a number.

### Change

The `ModelQuery` field accepts `null`, which the existing HTTP adapter
omits from the provider body. The general-agent adapter supplies `null`
for Anthropic. Explicit numeric values continue to use the existing
endpoint settings and validation. Updated the mirrored design schema,
SDK, inference and agent guides, and closed the open incident task.

Reviewed the [Haiku 5.5 migration guide](https://platform.claude.com/docs/en/models/haiku-5-5/migration-guide)
and [Anthropic Messages API reference](https://platform.claude.com/docs/en/api/messages/create).
The stand-in uses the configured API version, streaming, a top-level system
instruction, a final user message, and a 32,000-token output limit. The
body relies on default adaptive thinking and sends no legacy sampling fields.

### Design principle

Represent provider-default sampling explicitly at the request boundary.
Preserve existing numeric intents, endpoint capabilities and historical evidence.

### Verification and limits

117 offline workspace, agent, endpoint, retry and resume tests passed. The
Research regression inspected the actual HTTP request and completed the graph
after an Anthropic-style stream with thinking and text blocks. Ruff passed.
The changed `ModelQuery` definition matches the mirrored Python and frozen
JSON schemas. Existing wire examples validate. The full contract parity test
still finds the existing `TaskSpec` mismatch, confirmed against `3d39890`.
The standalone design validator still finds an existing historical HTML
digest mismatch after schema validation. The pinned design evidence was preserved.

Reloaded the idle workspace on port 8766 and verified the same two retained
runs, model catalog and responsive OS Monitoring. No live inference or replay
was used to verify the change. Launch, provider configuration, UI and recovery
guides needed no updates because the request fix adds no setup or operating steps.
Documentation generation, its `--check`, the Obsidian graph check and the
whitespace check passed for the same 410 files, 207 notes and 206 links. No note
or reading route changed. The checklist retained in `AGENTS.md` was read back
and compared with `docs/project-memory.md`.

<a id="fix-0204"></a>

## FIX-0204 — 2026-11-16 — Document the Haiku workspace preset and request settings

Status: documentation updated. No implementation or configuration changed.
Related: [FIX-0203](#fix-0203) and FIX-0179.

### Trigger and owning cause

The Codex + Haiku setup checklist described the coding console without covering
the general-agent workspace's use of the shared Haiku preset or the current
Messages request. The user confirmed keeping the 32,000-token output cap.

### Change

Documented the workspace launch, 96,000 input tokens, 32,000 output tokens
including thinking, and 128,000 tokens of total reservation per Haiku slot.
Recorded the workspace's streaming request settings in the setup checklist and
clarified which launch controls select the shared application preset. The launch,
provider and recovery instructions already cover their existing commands and
configuration. No note was added, moved or reclassified.

### Design principle

Describe the resolved application preset and its precedence separately from
provider capabilities and generic OS settings. Preserve saved run configuration.

### Verification and limits

55 offline workspace, provider and simulation tests passed, including the
actual serialized `max_tokens: 32000` regression. Both Haiku examples resolve
the documented pair. The running workspace reported the 128,000-token total
capacity for its local stand-in. No restart or inference call was needed.
Documentation generation and validation passed for 410 files and 207 notes.
The Obsidian graph, settings export and whitespace checks passed. Verified the
retained checklist in `AGENTS.md` against `docs/project-memory.md` at `3d39890`.

<a id="fix-0205"></a>

## FIX-0205 — 2026-11-16 — Launch the v2 workspace with two Haiku slots

### Trigger and owning cause

The workspace's simulated local binding inherited the coding preset's one
in-flight request. Starting v2 required composing the workspace CLI arguments.

### Change

The workspace sim overlay sets two Haiku slots. Each slot retains 96,000 input
and 32,000 output tokens. The launcher selects the project virtual environment,
example configuration and port 8766, with optional configuration and port
arguments. It execs the existing workspace entry point so one process serves
the UI and opens the OS kernel when an invocation starts. Updated the launch,
usage, CLI, settings and Haiku setup docs and added the script to the file map.

### Design principle

The workspace chooses the preset and the OS projects and enforces its resolved
capacity. The workspace admits one invocation at a time and its graphs retain
their current execution order. The provider owns actual model scheduling.

### Verification and limits

27 offline workspace, agent and OS inspection tests passed. Bash syntax and
Ruff passed. Reloaded the idle workspace via the launcher with its existing
configuration and verified the UI, two Haiku slots, 256,000 aggregate reserved
token capacity and two retained runs. No provider call was made. Credential
setup and recovery instructions still apply through the existing entry point.
Read back the retained project checklist in `AGENTS.md`.


<a id="fix-0206"></a>

## FIX-0206 — 2026-11-17 — Qualify general-agent concurrency and distinguish shared endpoint limits

Status: live testing and investigation; no production implementation changed.
Related: [FIX-0182](#fix-0182), [FIX-0189](#fix-0189),
[FIX-0192](#fix-0192), [FIX-0200](#fix-0200) and [FIX-0205](#fix-0205).

### Trigger and owning cause

The user requested sequential concurrency scenarios using the new Research and
Simple agents and observation of endpoint optimization. Workspace serialization,
adapter invocation-level identity pins and kernel-local admission prevent these
runs from proving a shared multi-agent endpoint pool.

### Concrete findings

All eight workloads in the qualifying GPT-6.1 Sol + Haiku profile completed:
Research/cloud Simple, Research/local-role Simple and two Research/two Simple.
Each invocation used a fresh kernel. Concurrent one-slot Cloud holds overlapped
across kernels. A separate single-kernel five-effect probe exercised bounded
endpoint slots and waiters with explicit resident capacity. There was no dynamic
model/endpoint optimization. Detailed timings, failures and limits are in
`docs/temporary/investigations/2026-11-17-general-agent-concurrency-tests.md`.

The first Research plans exceeded the 500-character question validator; bounded
test prompts subsequently passed. Initial Haiku calls received HTTP 401; calls
after the user's requested retry succeeded. An intermediate harness corpus-write
race failed one child before OS startup; corrected fresh stress testing passed.
These observations and workarounds are not implementation fixes. Only the Research
graph performed the requested router/REA research. No engineering agent performed
topic synthesis, and no model training or REA target execution occurred.

### Design principle

Report authority at the scope enforced: kernel-local counters do not establish a
shared endpoint pool, role names do not prove physical placement, and successful
overlap does not prove optimal cost/latency. Distinguish agent grammar failures,
authentication rejection, tester harness faults and OS resource settlement.

### Verification and limits

27 focused offline general-agent/workspace/monitor tests passed. Live SQLite and
provider evidence is retained separately from fixtures; final metrics use settled
journals. Successful qualifying effects left no unknown execution or outstanding
inference reservations. Failed known effects retained paused residency separately.
No physical local inference, browser flow, billing benchmark or full suite ran.
The complete historical fix ledger was not reviewed; relevant entries and current
owning guidance were reviewed. Saved and read back the current project checklist
in the task's project-specific `work/polyinference-content.md`.

Updated the primary agent guide, runtime/provider backlog, investigation parent
and file map. Setup, launch, configuration, runtime boundary and recovery behavior
are unchanged and need no edit. The existing archive graph group covers the new
note and no primary reading route changed. Documentation generation/check, graph
validation and source/index preservation results are in the delivered test report.

Documentation generation and --check passed for 412 files, 208 notes and 207
links; graph/reading-map validation passed for 10 groups. Working and staged
whitespace checks passed. Hash comparison verified 405 starting tracked files,
including 151 source/test/script/example files: only six intended documentation
files changed, none disappeared, and the Git index was unchanged. The new dated
investigation is the only added repository note. The current report and corrected
tester harness remain outside the repository.


<a id="fix-0207"></a>

## FIX-0207 — 2026-11-18 — Rerun the concurrent workflows on one kernel

Status: live testing and investigation. No production implementation changed.
Corrects the qualifying topology and follow-up of [FIX-0206](#fix-0206).

### Trigger and owning cause

The three scenarios must run sequentially through one kernel, with concurrent
workflows within each case. The initial tester harness used a kernel per
invocation, following the shipped runner's ownership and fixed identity pins.
Free endpoint choice under fidelity is unimplemented and outside the rerun.

### Findings and design principle

A test-only adapter coordinated the shipped graphs in one live kernel, scoping
invocation pins, process IDs, checkpoint threads and corpus access. All eight
workflows completed and all resources settled between cases. The OS enforced
one GPT slot and two Haiku slots with four resident slots configured. A
cross-kernel broker is outside the single-kernel deployment. The remaining
application integration is to submit independent invocations to one OS owner.
The observed workload requires no change to the kernel's endpoint admission.

### Verification and limits

One open, one PID and one journal held all 36 settled effects.
Verified unique operations, expected backends, corpus-scoped lookup, exact
Simple outputs, non-overlapping case timestamps and zero residual resources.
The documentation guide, task list and existing investigation record reflect
the rerun. Setup, launch/settings, runtime boundaries and navigation needed
no behavior edits because the explicit test configuration lives in the harness.
The browser/CLI hosting path, default two-resident-slot stress behavior and
physical local inference were not qualified. Reviewed relevant fix entries
and refreshed and read back the retained project checklist in the task's
`work/polyinference-content.md`. The complete archival ledger was not reread.


<a id="fix-0208"></a>

## FIX-0208 — 2026-11-18 — Host a concurrent general-agent batch on one kernel

Status: implemented. Related to [FIX-0207](#fix-0207) and [FIX-0192](#fix-0192).

### Trigger and owning cause

The first live harness followed the one-invocation runner and opened multiple
kernels. The shared-kernel harness had to supply independent workflow identities
and scope document access itself. This ownership belongs to the application
adapter.

### Change and design principle

Added `run-agents CONFIG MANIFEST` and a batch adapter with one kernel, static
model roles, invocation-scoped checkpoint/process/record IDs and separately
granted corpus capabilities. All invocations share the OS journal, budget and
endpoint admission. The batch validates its size and inputs before dispatch and
pins the manifest for replay. The existing single-run API keeps its record and
checkpoint naming. The browser workspace still processes one Send at a time.
A shared workspace runner requires a lifecycle and journal projection compatible
with existing browser history and interruption behavior.

### Verification and limits

The focused general-agent and workspace suite passed 19 tests. A separate
checkout of the batch-only commit passed 44 general-agent and provider tests.
The four-agent fixture exercised two Research and two Simple graphs on one real kernel, verified
corpus isolation and admission, replayed without inference, and rejected changed
inputs. A separate CLI smoke used scripted loopback HTTP on both bindings and
verified two effects in one journal. Ruff passed on changed Python files. The
installed providers and historical state were not used. Reviewed the applicable
fix entries and refreshed the retained checklist in the task's
`work/polyinference-content.md`; the full archival history was not reread.
Updated the entry-point and agent guides and backlog. Setup, UI, navigation,
kernel and provider behavior did not change, so their operating guides needed
no edits for the batch runner. When the workspace was committed separately,
43 focused workspace, frontend, monitoring, agent and native event tests
passed using Node 22 for the frontend check. A local wheel verified that all
three workspace browser assets are included.

<a id="fix-0209"></a>

## FIX-0209 — 2026-11-18 — Bound Research plan validation and correction

Status: implemented. Related to [FIX-0206](#fix-0206).

### Trigger and owning cause

All four initial Research invocations got settled Cloud plans whose questions
exceeded the graph's hidden 500-character validator. Lookup inputs shared the
same effective limit without a graph-level correction.

### Change and design principle

The Research prompt, list validator and lookup contract share the limit. One
settled invalid reply admits a new `plan-repair` step with the same Cloud role
and task. A second invalid reply raises a clear error. Provider failure and
uncertain execution keep their usual OS handling. The correction belongs to the
agent and uses a distinct effect identity.

### Verification and limits

The regression reproduced the overlong reply, completed after a valid correction,
and stopped after one repeated invalid reply. It passed in the focused suite
listed in FIX-0208. No live planner quality evaluation was used.

<a id="fix-0210"></a>

## FIX-0210 — 2026-11-18 — Return evidence around matching terms

Status: excerpt fix implemented; document ranking evaluated separately.
Related to [FIX-0206](#fix-0206).

### Trigger and owning cause

Corpus lookup ranked documents using their full contents but returned only the
first 2,000 characters. Evidence later in matching documents could disappear
from the agent's context.

### Change and design principle

Select a bounded overlapping window that covers the most distinct query terms
for each hit. Preserve source IDs, the three-hit cap and earliest ties. A fixture
verified a late matching passage is retained as a contiguous excerpt and stays
within the cap. It passed in the focused suite listed in FIX-0208.

### Ranking investigation and limits

Two retained queries named RouteLLM, HM-Router and EvoRouter. The current ranker
returned zero of the three in either query. An offline BM25 prototype scoring
source ID and content returned all three for each query. An explicit source
alias variant gave the same results on this sample. The sample is one corpus
and two near-duplicate queries. Evaluate named and paraphrased queries, long
documents, collisions and empty relevance under the same excerpt limit before
choosing a ranking policy. BEIR provides evidence for a lexical baseline across
diverse tasks. [BEIR](https://arxiv.org/abs/2104.08663)

<a id="fix-0211"></a>

## FIX-0211 — 2026-11-18 — Identify where agent graphs spend cloud turns

Status: investigation. Cloud turn selection and graph roles did not change.
Related to [FIX-0207](#fix-0207).

### Trigger and owning cause

The four-workflow run queued six Cloud reservations. Research spent one Cloud
turn on planning and one on reporting per workflow. Cloud Simple spent one on
choosing a lookup and one on answering. The 32.7-second longest GPT queue wait
occurred under the one-slot configuration, so routing experiments should control
for capacity and research quality.

### Proposed evaluation and design principle

Compare the current graphs with a one-turn Simple path that prefetches explicitly
selected sources through the existing lookup grant, and a local planner with a
Cloud synthesis step for Research. Keep the routing rule and fallback in the
agent and respect the configured model choices. Compare exact answer success,
evidence coverage, unsupported citations, requests per successful task,
latency including queueing, and fallback rate on matched prompts and corpora.
Cascades have research support, but the prior ledger prompts and lookup journals
do not establish equivalence for general tasks.
[FrugalGPT](https://arxiv.org/abs/2305.05176)

<a id="fix-0212"></a>

## FIX-0212 — 2026-11-18 — Define the questions for an OS syscall surface over MCP

Status: investigation and design review. No implementation changed.
Related: [FIX-0032](#fix-0032), [FIX-0117](#fix-0117),
[FIX-0135](#fix-0135), [FIX-0183](#fix-0183), [FIX-0189](#fix-0189),
[FIX-0190](#fix-0190) and [FIX-0208](#fix-0208).

### Trigger and owning cause

The requested MCP syscall surface brings existing OS services such as files and
shell to MCP callers. The previous proposal primarily addresses the OS as a
client of external tool servers. The OS integration design owns the choice of
direction, launch operations, identity mapping and reuse of existing grants.

### Findings and proposed scope

At `66a9bd33`, the source still places direct capability execution outside
inference admission and awaits native broker callbacks inside the admitted job.
Existing fenced parking and settled hibernation can release process residency
with confirmed settlement. The public start path rejects paused processes.
Scheduler-driven preemption, same-process readmission and provider suspension
remain design work. The CLI batch shares one kernel and provides no evidence
about MCP endpoint capacity.

Recorded eleven owner questions, seven proposed capability families and the
scheduler reading route in
`docs/temporary/proposals/2026-11-18-mcp-os-syscall-review.md`. The first batch
includes existing file and shell handlers through their existing authority.
The batch and the inbound-first launch order are recommendations for review.

### Design principle

Keep capability authorization and effect settlement in the OS. A deterministic
syscall can validate, wait and deliver with no model operation. The scheduler
can request eligibility changes for individual processes using OS observations.
Provider evidence establishes provider release. Preserve original grants,
accounts, deadlines and durable effects across waits, reconnects and recovery.

### Verification and limits

Reviewed the current kernel, process lifecycle, native callback, tool contract
and adjacent module guides. Read the relevant fix entries and scanned archival
history for related decisions. The full archival prose was not reread. Refreshed
the retained project checklist in `AGENTS.md` from `docs/project-memory.md`
and read it back. No runtime tests or live MCP/provider calls were made.
Ran `python3 scripts/project_docs.py` and its `--check` mode in WSL. Both
verified 413 files, 209 notes and 208 tree links. The Windows attempt could
not read the WSL working directory through Git. In WSL,
`python3 scripts/obsidian_graph.py --check` verified 209 notes and 10 groups,
and `git diff --check` passed.
The proposal tree, graph search, reading map and existing runtime backlog
now expose the new review. The current module, runtime boundary, scheduler
contract, setup, usage and configuration guides describe existing behavior and
need no edits for this open review.

<a id="fix-0213"></a>

## FIX-0213 — 2026-11-18 — Specify agent-initiated MCP and scheduler integration

Status: implementation design. No runtime implementation changed.
Corrects launch direction in [FIX-0212](#fix-0212). Builds on
[FIX-0190](#fix-0190), [FIX-0183](#fix-0183), [FIX-0189](#fix-0189)
and [FIX-0208](#fix-0208).

### Trigger and owning gap

An agent author needs to call external tools from a PolyInference process.
The earlier inbound-first recommendation and open questions left the first
release, caller interface and scheduler integration unspecified.

### Decision and design principle

Specified the scoped agent SDK, built-in projection, outbound MCP tools
profile, journaling, resource admission, egress, recovery and acceptance in
`design-docs/simplified-os/boundary/mcp.md`. Simple gains a selectable search
implementation at its lookup boundary. A travel application supplies domain
tools and interpretation. The OS executes granted calls and resolves effects.
Updated all three scheduler proposal parts to fence tool dispatch and
continuation delivery on eligibility while keeping physical settlement with
the kernel. The implementation can ship without a scheduler. Historical
proposal decisions are explicitly superseded where their scope differs.

### Verification and limits

Traced the Simple graph, V1 adapter, capability registry, kernel and process
contracts. Reviewed relevant fixes, the travel reference and the selected
wire specification. The complete archival prose was not reread. Reused the
retained checklist in AGENTS.md for the same checkout and review date.
WSL documentation generation and check passed for 414 files, 210 notes and
209 links. The graph check passed for 10 groups, all 26 project documentation
regressions passed and the diff whitespace check passed. These verify
documentation structure. Wire behavior, provider
execution, crash recovery and scheduling scenarios are implementation
acceptance criteria. The shipped module, setup, usage, settings and onboarding
guides describe current behavior and needed no changes.

<a id="fix-0214"></a>

## FIX-0214 — 2026-11-18 — Return the MCP design for four contract decisions

Status: design handoff review. No implementation changed. Revisits
[FIX-0213](#fix-0213) following [FIX-0190](#fix-0190).

### Trigger and owning cause

Engineering handoff required a decision on the working-tree build specification.
The proposal defines per-process authority and tool dispatch precisely, but
some guarantees span fresh journals, graph checkpoints, server sessions and
maintenance traffic. An implementation choice at each boundary affects
observable behavior or another invocation's authority.

### Findings and design principle

Returned the proposal to its designer. Specify externally unique write identity,
retained Simple observation provenance and classification, isolation of session
state, and durable admission/release for discovery and reconciliation. Preserve
the outbound-first release, existing built-in grants, dispatch-intent fence and
process-only scheduler boundary. Evidence and expected fixture outcomes are in
`docs/temporary/investigations/2026-11-18-mcp-handoff-review.md`.
The identity and data-label examples describe consequences of applying today's
primitives to the target. Cross-invocation exposure and stalled recovery are
conditional scenarios for the designer to resolve.

### Checks and limits

Traced Simple, process data policy, storage, kernel dispatch and Resume against
the active design, its predecessors and the pinned MCP transport. A local check
confirmed identical keys for the proposed name triple across two journal
scenarios and the default project label on freshly stored text. Saved the
retained checklist in `AGENTS.md` and verified it against project memory.
Documentation generation and check verified 415 files, 211 notes and 210 tree
links. The graph check verified 10 groups, all 26 tests in
`tests/test_project_docs.py` passed, and the whitespace check passed.
The build spec links the review and the runtime backlog records the handoff
gate. The module, setup, usage, configuration, onboarding and scheduler guides
describe existing behavior or retained decisions. Their contracts needed no
edit. No runtime implementation or live interoperability test was performed.

<a id="fix-0215"></a>

## FIX-0215 — 2026-11-18 — Resolve four MCP handoff contracts

Status: specification revision. No runtime implementation changed. Resolves
the findings of [FIX-0214](#fix-0214) in the design from [FIX-0213](#fix-0213).

### Trigger and owning cause

The proposed write key could collide across independent journals. Simple's
string observation lost its trusted provenance and label. Session lifetime
and discovery/probe ownership were specified at incompatible scopes.

### Change and design principle

The kernel persists a fresh journal namespace and provider write key. The
adapter carries scoped labelled artifacts through Simple's next decision.
Each invocation owns its sessions while the physical pool counts all owners.
Discovery and probes claim durable slots. At capacity one, only verified
evidence or an independently admissible status exchange can settle a lost
call. The implementation guide defines release fixtures for each case and
the HTTP expiry/stream behavior. FIX-0214 remains the historical assessment.

### Verification and limits

Traced the current graph, model adapter, artifact writer and data policy.
Reviewed the pinned transport and relevant ledger entries. Shipped module,
setup, usage, configuration and scheduler guides needed no edits because
their contracts are unchanged. No new note, graph route or memory rule
was introduced. The fixtures specify expected future runtime behavior.
WSL documentation generation and check verified 415 files, 211 notes and
210 links. Graph validation verified 10 groups, the 26 project documentation
tests passed, and Git's diff whitespace check passed. The retained checklist
in `AGENTS.md` matched `docs/project-memory.md` on readback. No runtime
fixture or live MCP call ran for this design revision.

<a id="fix-0216"></a>

## FIX-0216 — 2026-11-18 — Approve the revised MCP design for engineering

Status: independent design review. No implementation changed. Reassesses
[FIX-0214](#fix-0214) after [FIX-0215](#fix-0215).

The four earlier findings required the designer to define observable outcomes
across journal, checkpoint, session and capacity boundaries. The revised build
specification assigns each decision an owner and a fixture. Approve SWE handoff.
Keep the separate provider key across restarts, verify labels on checkpoint
replay, partition sessions while sharing physical capacity, and preserve
uncertain control holds until matching evidence permits release. The second
review in `docs/temporary/investigations/2026-11-18-mcp-handoff-review.md`
records an additional backend isolation qualification case.

Compared the revised specification and fixture table to the original handoff
criteria and the existing context, policy and storage contracts. The existing
unknown-external-effect regression and all 26 project documentation tests
passed. The proposed MCP fixtures remain engineering acceptance work. No live
transport or provider was exercised. The runtime backlog and build guide already
request implementation. Module, setup, usage, configuration and scheduler
guides needed no edits because the shipped interfaces and ownership are unchanged.

<a id="fix-0217"></a>

## FIX-0217 — 2026-11-18 — Identify upstream reuse for the MCP implementation

Status: reviewer recommendation following [FIX-0216](#fix-0216).
No implementation changed.

The build specification assigns wire I/O and interoperability fixtures to the
project. The user asked how to reduce that maintenance cost. Reviewed the
official Python SDK's tagged metadata, session and HTTP transport, the
conformance runner and the Everything reference server. The SDK can issue
schema refresh and reconnect traffic internally. Recommend qualifying a
pinned subset, with independent protocol checks and a two-transport smoke
test. Keep durable dispatch, authority and evidence with the kernel.
The proposed bounded evaluation and source links are in
`docs/temporary/investigations/2026-11-18-mcp-handoff-review.md`.

Compared published sources against the approved profile and dependency pins.
Package resolution, interoperability, time savings and crash behavior were
not measured. The build guide and backlog remain approved pending the
designer's adoption decision. Existing module, setup, usage, configuration,
navigation and scheduler guides already describe their respective contracts.
Documentation generation and check verified 415 files, 211 notes and 210
tree links. The graph check verified 10 groups and the whitespace check
passed. The retained checklist in `AGENTS.md` matched project memory.

<a id="fix-0218"></a>

## FIX-0218 — 2026-11-18 — Select verified upstream components for MCP

Status: design revision and dependency evaluation. No runtime implementation
changed. Resolves the recommendation in [FIX-0217](#fix-0217) and preserves
the engineering handoff in [FIX-0216](#fix-0216).

### Trigger and owning cause

The implementation guide assigned protocol records and first-party happy-path
peers to engineering despite independently maintained implementations. Some
upstream convenience clients also generate traffic outside OS dispatch.

### Decision and design principle

Select optional MCP Python SDK 1.30.0 public message models and the Everything
2.3.1 independent Echo fixture. Keep kernel-owned sends, bounds, grants,
accounting and uncertainty tests. Defer the conformance runner at the reviewed
commit given its limited incremental coverage, launch permissions and advisory
matches in its locked dependencies. The guide records pins, sources, stars,
upgrade checks and the runtime/test split.

### Verification and limits

Inspected the three pinned source trees, GitHub metadata and published
advisories. Queried OSV for the resolved packages and the conformance lock.
On WSL Python 3.10.12, resolved the 60 wheels, verified the SDK wheel against
PyPI, installed the set offline in a temporary environment, passed pip check
and exercised typed initialize/call/result models. On Node 24.22.1 the
published Everything server returned the expected Echo text over stdio and
loopback HTTP with a small review client. npm audit reported zero fixture
findings. These are upstream probes. PolyInference adapter interoperability,
runtime fault cases and the conformance scenario were not executed.
The build specification, recommendation disposition and runtime backlog
changed. Setup, module, configuration, scheduler, navigation and onboarding
contracts needed no changes for this design-only selection.
Documentation generation and check verified 415 files, 211 notes and 210
links. The graph check verified 10 groups, all 26 documentation regressions
passed and Git's whitespace check passed. The retained checklist matched
`docs/project-memory.md` on readback in `AGENTS.md`. The review used the
related ledger entries without rereading every archival entry in full.

<a id="fix-0219"></a>

## FIX-0219 — 2026-11-18 — Specify how to integrate and qualify the selected MCP dependencies

Status: design handoff clarification. No runtime implementation changed.
Extends [FIX-0218](#fix-0218).

### Trigger and owning cause

The package selections and review probes left engineering to choose where
to load the SDK, how to match typed replies, and how to prove that the
production broker exercises the independently implemented Echo server.

### Decision and design principle

The build specification now fixes the optional extra, import boundary,
method/type mapping, encode/decode order and transport ownership. It gives
the fixture manifest and schema, child launch arguments, receipt assertions,
lock locations, CI commands and base-install test. Keep third-party models
passive so the OS controls when a send can occur. Measure replay at the
transport write boundary as well as in the journal.

### Verification and limits

Executed the documented encoder against the pinned Python 3.10 SDK install,
decoded a matching synthetic reply, and checked every method table symbol.
Checked the installed fixture's launch modes, host/port handling and Echo
argument description. Actual adapter I/O and the proposed CI jobs depend
on runtime implementation. The earlier two-transport upstream smoke is
recorded in FIX-0218. Setup, usage, configuration, module, scheduler, backlog
and navigation guides still describe the same contracts. The retained
checklist matched the project rules in `AGENTS.md` on readback.
Documentation generation and check verified 415 files, 211 notes and 210
tree links. The graph check verified 10 groups, all 26 documentation tests
passed, and Git's tracked-diff whitespace check passed.

<a id="fix-0220"></a>

## FIX-0220 — 2026-11-18 — Implement process-bound MCP tools and durable outbound dispatch

Status: standalone implementation and local engineering verification.
Implements the design in [FIX-0213](#fix-0213), the recovery decisions in
[FIX-0215](#fix-0215), and the dependency integration in [FIX-0219](#fix-0219).
Independent and deployment verification remain open.

### Trigger and owning cause

Agents could use registered host capabilities but had no process-bound
MCP client or OS-owned admission and recovery path for external tools.
Simple's string lookup could not carry trusted provenance or classification
from a remote tool to the next model input.

### Implementation

Added the optional SDK and an in-process projection of local capabilities.
The broker validates schemas and egress, assigns invocation-owned sessions
to shared physical endpoint pools, and journals each possible tool or
control send. The tool and conflict holds release with the applicable
terminal evidence. Writes get a stable provider key from a persisted
journal namespace. Explicit Resume can use one pinned status exchange,
and a lost exchange remains held. Simple can select a search alias and carries
the labelled observation and paired call through the graph checkpoint.

### Design principle

The kernel owns grants, packet admission, receipts and physical settlement.
Waiting for a tool leaves inference capacity available. Process eligibility
gates new dispatch and delivery. The application owns tool choice, provider
proof interpretation and search semantics. The managed scheduler remains a
separate service with its own continuation qualification.

### Verification and limits

Used the pinned Python SDK and Everything fixture. Both Echo transports
passed against the production broker on WSL Python 3.10 and Node 24.22.1.
The scripted loopback model exercised installed CLI single and batch Simple
search and completed batch replay. Controlled tests cover independent write
identities, lost discovery and checkout replies, same-pool and independent
status, cancellation, classification and a model turn during a tool wait.
Deployment endpoints, real coordinator kill cases and full scheduler
readmission remain for the independent tester. The dated tester instructions
record the installed environment and additional qualification.

The WSL runtime and adjacent regression run passed 175 tests. The final
39-test MCP and lifecycle run checked the fixture write boundary against its
committed fingerprint and verified that unresolved discovery blocks finish.
The separate base install and 26 documentation regressions
passed. Python wheel hashes, the package environment, Ruff, settings export,
documentation generation/check, graph and whitespace checks passed.
The doc tree contains 433 files and 213 notes with 212 parent links. The
retained checklist in `AGENTS.md` matched `docs/project-memory.md`.
UI and provider guides keep their existing launch and inference contracts.
The settings reference, kernel and module guides, setup, CLI, design,
tracker, generated tree and Obsidian reading routes cover the MCP addition.

<a id="fix-0221"></a>

## FIX-0221 — 2026-11-18 — Specify the key-free built-in web search default

Status: implementation brief. No runtime implementation changed.
Builds on [FIX-0220](#fix-0220).

Search requires an operator-configured alias today. Anonymous Exa can supply
results, but its Draft 7 schema and required objective differ from Simple’s
query-only lookup and the broker’s existing validator. The brief in
`docs/temporary/proposals/2026-11-18-mcp-default-web-search.md` assigns those
wire adaptations to a pinned built-in profile. Keep the agent-facing search
contract stable. Keep egress, dispatch, certainty and evidence with the OS.

A public anonymous Exa probe confirmed text records with a title, URL and
highlights. The preceding three-query provider comparison motivated the
choice. The proposed adapter and launch behavior were not exercised.
The task tracker and documentation navigation expose the design. Setup,
CLI and module guides continue to describe the shipped implementation.
Documentation generation and check verified 434 files, 214 notes and 213
parent links. Graph validation, all 26 documentation tests and the tracked
diff whitespace check passed.

<a id="fix-0222"></a>

## FIX-0222 — 2026-11-19 — Specify installation, SDK behavior and acceptance for built-in search

Status: engineering guide. No runtime implementation changed.
Expands [FIX-0221](#fix-0221). Its brief left the public SDK result,
empty-corpus precedence and release quality threshold underspecified.
The broker currently registers and compares one schema, and the tool
client drops oversized structured results. These constraints determine
where the adapter maps arguments and how it bounds its public output.

The existing dated proposal now specifies standard installation, catalog
and grant resolution, wire and public identities, raw and normalized
evidence, error settlement, sample calls and release tests. Application
bootstrap selects search. The kernel enforces authority and effect
certainty. Direct SDK qualification establishes reuse beyond Simple.

Documentation generation and check passed for 434 files and 214 notes
with 213 parent links. Graph validation, the 26 documentation tests and
diff whitespace checks passed. The install, CLI and module guides describe
shipped behavior. The implementation, hosted adapter and proposed relevance
gate await engineering.

<a id="fix-0223"></a>

## FIX-0223 — 2026-11-19 — Verify coding file and shell compatibility after MCP integration

Status: investigation. No implementation changed. Examines [FIX-0220](#fix-0220)
against the typed capability and native broker contracts in
[FIX-0032](#fix-0032) and [FIX-0036](#fix-0036).

### Trigger and owning boundary

The process-bound MCP client can project local tools, so its introduction raised
the question of whether coding file and shell calls now use MCP. The application
selects its granted tools and the kernel owns dispatch and effect certainty.

### Findings and design principle

Compared `85e1f30` with its parent and traced the coding application, native
callback, registry and kernel. The coding agent still submits `CapabilityCall`
and native workers still use `polyinference_tool`. They reach the existing file,
shell and check handlers with the existing grants and execution settings. The
MCP projection is opt-in and reuses those handlers. Simple selects the outbound
search alias. The shared kernel can block new coding operations if it has an
uncertain MCP exchange. The MCP module guide now describes that distinction.

### Verification and limits

The WSL runtime, setup, native-worker, base-startup and MCP transport tests
reported 60 passes and one failure. The initial check discovery test raised
`KeyError: 'assignment'` during fixture process registration. The same test
failed with the same error in a temporary copy of `85e1f30`'s parent. Three
existing file replay, shell scope and native worker tests passed with an
enabled empty MCP catalog. The base-startup test passed in an environment
without the optional SDK. The effect of a shared-kernel MCP hold on new
coding calls was traced in source.
No live provider or full coding qualification ran. Read the related fix
entries and scanned archival headings. Read back the existing `85e1f30`
checklist in `AGENTS.md` against `docs/project-memory.md`.

Documentation generation and check verified 434 files, 214 notes and 213
parent links. The graph check verified 10 groups. All 26 documentation tests
and Git's whitespace check passed.

The adjacent coding, command and workspace guides already describe the same
interfaces and grants. Setup, CLI, settings and the runtime backlog needed no
edits because this review changed no launch options or acceptance work. No
note or navigation route changed, so the Obsidian preset and map needed no edit.

<a id="fix-0224"></a>

## FIX-0224 — 2026-11-19 — Clarify MCP pool capacity and process concurrency

Status: investigation. No implementation changed. Follows [FIX-0220](#fix-0220).

The default one-slot MCP pool raised a question about how many processes
can run. The kernel accounts separately for process residency, model
reservations and endpoint slots. The module guide now gives the capacity
range, session serialization, and the write conflict scope. The endpoint
limit counts outstanding exchanges across its sessions. Waiting for a
tool leaves model capacity available to other admitted processes.

All 19 MCP transport tests passed on WSL, including eight invocations
reaching a peak of three concurrent fixture calls and another process
finishing a model turn during a tool wait. These tests used local fixtures.
The setup, CLI, settings, design, task and navigation docs needed no edit
because the interfaces, limits, outstanding work and note tree are unchanged.
Graph and whitespace checks passed. Both documentation generation and
check reported two files from concurrent web-search work missing from the
inventory: `src/polyinference/builtin_web_search.py` and
`src/polyinference/exa-search-v1.json`.

Follow-up on pool count: kernel startup creates one record per distinct
pool name across server and optional status profiles. The empty catalog
has zero and the committed search fixture has one. The concurrent,
uncommitted built-in search profile selects `exa-public` with capacity one
when enabled. Checked the configuration and startup source. This follow-up
did not inspect a running kernel.

<a id="fix-0225"></a>

## FIX-0225 — 2026-11-19 — Inventory the process-visible MCP tools

Status: investigation. No implementation changed. Follows [FIX-0223](#fix-0223).

The question about available MCP features required distinguishing registered
kernel services, process-visible tools and configured remote aliases. Checked
kernel registration, SDK filtering, MCP operation controls and the example
search server. The primary guide now names the standard local capabilities.
Process and workspace grants determine what each caller sees. Setup, CLI,
settings and design already describe their respective interfaces, and the
inventory adds no new task or navigation route.

All 19 transport tests passed. The concurrent built-in Exa work added six
fixture cases. Five passed and one failed while registering a process with
restricted input under a project-classification ceiling. No live search ran.

<a id="fix-0226"></a>

## FIX-0226 — 2026-11-19 — Ship and qualify anonymous MCP web search

Status: implemented in the working tree based on `85e1f30`. Implements
[FIX-0222](#fix-0222) on the broker in [FIX-0220](#fix-0220).

### Symptom and root cause

Getting web results required an operator-supplied server, descriptor and
egress settings. The broker presented the wire schema to its caller.
Exa's hosted search requires an objective in addition to a query, and
its output consists of ranked text records.

### Change and design principle

The standard installation includes the MCP extra. Simple selects the
bundled profile for an explicitly public task with omitted documents.
An SDK host can register it and grant one process public egress.
The adapter pins the descriptor and transformation, supplies the
objective, preserves raw evidence and presents bounded titles, URLs and
snippets. The OS owns dispatch, receipts, replay and uncertain holds.
One application cannot grant web access to another entry in its batch.

### Verification and limits

Tested the installed wheel outside the checkout in a clean Python 3.10
environment with the MCP extra, credentials cleared and Node absent from
PATH. The three public release queries each returned five structured
results including a relevant primary source. A separate live Simple run
with the configured Codex model made one successful MCP call and cited
a URL from that receipt. The dated implementation guide records the
descriptor hash and individual results. This sample measures basic
usability and leaves provider availability and ranking quality variable.

The MCP, general-agent and interoperability suites cover real broker
dispatch against scripted peers, public versus wire schemas, output
and permission bounds, terminal failures, unknown sends, single and
mixed batch launch, and replay. A historical-state test checks a new
grant and a changed adapter pin fail before any network activity.
The minimal environment started without the MCP dependency. Settings
export, documentation generation and check, graph validation, 26 docs
tests, Ruff and whitespace checks passed. The UI and model-provider
guides retain their existing launch and inference contracts.

<a id="fix-0227"></a>

## FIX-0227 — 2026-11-19 — Verify MCP progress under multi-process contention

Status: investigation. No implementation changed. Extends
[FIX-0224](#fix-0224) and corrects the assumption that synchronous
three-minute tool calls can complete under v1's fixed 60-second cutoff.

Testing multiple supervised callers showed why endpoint capacity alone
does not determine progress. The broker keeps the head ticket during
discovery and selects the head before checking session availability.
Processes waiting for a tool retain residency. An unresolved reply
retains the affected slot and activates the kernel's reconciliation rule.
Preserve resource and effect ownership while allowing dispatchable
sessions to use the pool's available capacity.

Eight distinct callers reached peaks of one and three at the respective
pool capacities. A fourth caller finished on an independent pool while
three calls were outstanding. Other probes reproduced two idle-slot
cases, resident admission refusal and a real 60.1-second mock timeout.
All 19 transport tests passed. The dated report
`docs/temporary/investigations/2026-11-19-mcp-pool-contention.md`
records the conditions and limits. Production throughput and coordinator
crash behavior were outside this investigation. The MCP guide and task
tracker record the constraints and the progress defect. Setup, CLI,
settings and the runtime design already specify these interfaces and limits.
Documentation generation and check verified 439 files and 215 notes.
The graph check, 26 documentation tests and tracked whitespace check passed.

<a id="fix-0228"></a>

## FIX-0228 — 2026-11-19 — Bring receipt-backed search to Research and the workspace

Status: implemented and tested. Extends [FIX-0226](#fix-0226) using the
process and provenance boundaries in [FIX-0220](#fix-0220).

Research always queried the supplied corpus. The workspace always supplied
a document object and had no choice for public egress. The application now
selects the same built-in profile for explicitly public, document-free Simple
and Research invocations. The CLI and manifest accept a configured read
alias as well as the previous Simple spelling. The workspace offers a
standalone public-message choice, binds it to Send's identity, and rejects
attempts to combine it with attachments or a prior exchange.

Research derives queries from the completed plan or corrected plan. Each
extraction uses its own receipt and the cloud report resolves all pairs.
The output inherits their maximum classification. Keep selection, prompting
and citation policy in the application. Keep egress, receipts and resource
admission in the OS.

A live concurrent CLI batch used the configured Codex subscription, the
Haiku stand-in and hosted Exa. Both agents completed and cited the first URL
in their respective search receipts. The project-only model policy withheld
a restricted result from extraction. An authorized run retained the higher
label through the report and replay. Chromium verified a fixture-backed
Research Send. The workspace and CLI test suites cover multiple receipts,
plan repair, document precedence and request identity. The dated findings
note records the exact working tree and the single-topic live sample.

<a id="fix-0229"></a>

## FIX-0229 — 2026-11-19 — Include MCP pool holds in workspace admission and monitoring

Status: fixed during integration testing. Extends [FIX-0220](#fix-0220)
and the workspace monitoring in [FIX-0201](#fix-0201).

When a discovery reply was lost, the parent tool call had never been sent.
The workspace saw a settled tool failure, omitted the discovery owner's
durable pool hold, and allowed a fresh submission. Its hold list also
omitted the pool while the kernel awaited reconciliation.

The Send check now includes MCP pool holds. OS Monitoring reads those
owners from the same snapshot and displays the pool, stage and owning
process separately from inference reservations. A UI projection must
preserve the ownership decision already recorded by the kernel.

Observed the regression first as an empty blocked-run field, then in the
monitor as an empty hold list. The corrected HTTP test sees a blocked run,
rejects another Send, shows the discovery holder, and observes zero tool
sends. A Chromium run showed the retained Exa hold. These tests used a
controlled loss, with no provider recovery assertion.

<a id="fix-0230"></a>

## FIX-0230 — 2026-11-19 — Independently qualify agent progress under long MCP waits

Status: investigation. No broker or scheduler implementation changed for
these findings. Agent integration and the workspace fixes are recorded in
[FIX-0228](#fix-0228) and [FIX-0229](#fix-0229). Retests [FIX-0227](#fix-0227).

A shared endpoint limit, a session lock, a resident worker and an inference
reservation have separate owners. The queue checks session readiness after
selecting its head. Waiting processes retain residency. A sent call has no
termination proof solely because its synchronous reply deadline elapsed.

Eight supervised callers reached peaks of one and three. A four-agent CLI
batch finished the independent Research report during three slow reads.
Both idle-slot cases recurred, and two resident waiters exhausted a
two-worker configuration while reserving zero inference tokens. A peer
finished its three-minute read after the CLI had returned uncertainty.
A queued 35-second request also timed out after dispatch because the wait
used part of its deadline. A Research workflow completed three separate
42-second calls. Two explicit CLI status reads retrieved a pending and
then ready result for an externally started three-minute job. Killing a
coordinator after send and restarting the same manifest made no duplicate
slow submission. A settled tool error left a failed invocation's worker paused.

The oldest dispatchable session should receive a usable slot. Future
asynchronous tools need explicit job identity, resource ownership and
completion evidence. A matching terminal read failure can support a
separate agent decision on recovery or termination. Preserve unknown-send
holds across all of these changes.

The full evidence and limits are in
`docs/temporary/investigations/2026-11-19-agent-mcp-integration.md`.
Coverage includes controlled HTTP and stdio, single-kernel CLI concurrency,
browser interaction and one hosted public topic. Multi-host throughput,
physical GPU utilization and external-write crash windows remain open.

The combined targeted suite passed 140 cases, including 26 documentation
tests. One additional base-only startup test passed without the MCP SDK.
The combined process emitted an unconsumed native Codex interruption
exception. Five isolated timeout-policy cases passed without reproducing
that diagnostic. The two Chromium runs covered the successful Send and
retained discovery hold. Documentation generation/check covered 440 files,
216 notes and 215 tree links. The graph check covered 10 groups. Exported
settings, scoped Ruff, JavaScript syntax and whitespace checks passed.
Setup, CLI, workspace, MCP, agent, settings, test, task and navigation
guides reflect the launch and evidence changes. The coding, provider-login
and scheduler guides retain the same permissions, login and scheduling
contracts. The new report fits the existing investigations graph group
and reading route. The refreshed checklist was read back from `AGENTS.md`.

<a id="fix-0231"></a>

## FIX-0231 — 2026-11-19 — Specify runnable queue selection and reproduce inference admission faults

Status: investigation and implementation guide. No runtime implementation
changed. Extends [FIX-0227](#fix-0227) and [FIX-0230](#fix-0230) within
the authority boundary from [FIX-0183](#fix-0183).

MCP tested the FIFO head before session availability. A separate inference
probe found the same progress symptom with a different owner. With two slots
and ten tokens, a seven-token holder left room for a three-token request.
An older six-token request blocked it both inside the ordinary lane and
across the finishing/ordinary lanes. A synthetic error immediately before
publishing a held reservation left a waiting journal row, an empty queue
and phantom counters of one slot and three tokens. No provider was contacted
by either inference probe.

The dated guide `docs/temporary/proposals/2026-11-19-scheduler-queue-selection.md`
specifies separate broker and fixed-route admission changes, journal-first
accounting, bounded backfill, and the managed process-control and OS placement
contracts. Rank eligible work using the bottleneck it can use. Protect
original mutexes, strict fidelity and unresolved ownership. Eligibility,
OS allocation, actual service and provider execution remain distinct facts.

Reran the seven supervised broker scenarios, including both idle-slot
cases, eight callers at two capacities, resident refusal and a real 60.06 s
uncertain send. The existing MCP, agent, endpoint, fallback and retry suites
passed 115 tests. The proposed behavior, fairness defaults, managed
preemption and throughput improvements are acceptance targets. Their
implementation and performance remain unverified.

The scheduler design, OS module references, task tracker, note inventory,
graph group and reading map now expose the handoff. Install, CLI, settings
and provider guides still describe the shipped interfaces. Documentation
generation and check cover 441 files, 217 notes and 216 parent links.
All 26 documentation tests, the ten-group graph check and tracked whitespace
check passed. Read back the retained project checklist in `AGENTS.md`.

<a id="fix-0232"></a>

## FIX-0232 — 2026-11-19 — Verify a third-party ChatGPT web CLI from Windows

Status: investigation. No implementation changed. Related to
[FIX-0065](#fix-0065) and [FIX-0200](#fix-0200).

### Trigger and owning boundary

The user asked whether `paakjong/chatgpt-session-cli` could send a prompt to
their ChatGPT account and return the reply in the terminal. The upstream CLI
requires a signed-in Chromium session over CDP. The user signed in to a
separate Chrome profile for the test.

### Findings and design principle

Upstream revision `9423fbf` made one conversation POST from Windows using
the browser session. HTTP 200 and `posted_user_found: true` confirmed the
write. The CLI printed the assistant's forecast as widget markup in JSON.
Tie account and delivery claims to the actual authentication source and
read-back evidence. This result covers the ChatGPT web session path.

### Verification and limits

The live test covered a single new conversation using the account default
model. Of 60 upstream unit tests, 58 passed and two failed on Windows. The
failures concern `less` pager invocation and macOS Dia browser discovery.
The forecast itself was not independently verified. PolyInference's setup,
CLI, settings, provider, design and task guides needed no edits because the
test used a separate upstream checkout. The note tree and Obsidian routes
continue to use this existing history note.

Documentation generation and check passed for 441 files, 217 notes and
216 parent links. The ten-group graph and scoped whitespace checks passed.
The retained checklist for `85e1f30` was read back from `AGENTS.md` and
matched `docs/project-memory.md`.

<a id="fix-0233"></a>

## FIX-0233 — 2026-11-19 — Specify grant turns, drain placement and MCP deferral

Status: design review and proposal revision. No implementation changed. This refines [FIX-0231](#fix-0231).

### Trigger and ownership

Independent review of the scheduler handoff found that a two-slot wave could give both turns to one root, a flexible guard could idle the only pool a strict caller could use, and a generic timeout could remove a deferred MCP ticket. The fixed-route finishing lane also lacked evidence that a new model request could consume protected headroom.

### Design change and principle

The revised handoff in `docs/temporary/proposals/2026-11-19-scheduler-queue-selection.md` specifies per-grant root rotation, physical drain pins, evidence for in-grant settlement, and separate OS transitions for inference parking, MCP deferral and acknowledged suspension. Bound fairness against committed resource turns. Release a ticket, mutex, physical slot or resident only at the transition that owns it.

### Verification and limits

The guide adds four acceptance traces with expected winners, credits, pool ownership and sends. They are specifications for the implementing engineer. Documentation generation and check covered 441 files, 217 notes and 216 links. All 26 documentation tests and the ten-group graph check passed. The review used repository sources and prior integration evidence. No runtime or provider experiments were run for this revision. Existing scheduler, MCP and inference module, setup, API, settings, task and graph routes already describe the shipping boundaries or lead to this proposal. The retained project checklist was verified in `AGENTS.md`.

### Second independent review

The native kernel can exit its inference reservation before persisting the complete native reply. The context preparer can count remotely or execute charged compaction while preparing a single binding. A one-guard-per-root rule could also leave an unrelated second pool unable to drain for an overdue sibling. The guide now specifies native receipt, replay and release boundaries, route-local rendering and single-owner effectful preparation, one guard per physical pool, and one managed credit rule for sibling overtakes. Three further acceptance gates cover the native crash window, contested pools and preparation across a failed grant. These are proposed contracts. Existing context preparation, native execution and scheduler module guides describe the current implementation. Runtime recovery and placement still require executable evidence when implemented.

### Third review and release disposition

The third reviewer recommended sending the MCP and fixed-route inference stages to engineering, with a gated close/retirement trace for MCP. The managed scheduler was returned because independent physical pools can spend one shared allowance, immediate protected placement can strand a strict caller, and the native continuation sends different semantic frames from a fresh thread. The guide incorporates those corrections and expected traces. Managed scheduling remains pending independent approval at the three-review limit. No implementation or runtime test changed during these reviews.

<a id="fix-0234"></a>

## FIX-0234 — 2026-11-19 — Specify account-backed ChatGPT Search as a second MCP provider

Status: investigation and implementation plan. No implementation changed.
Builds on [FIX-0226](#fix-0226), [FIX-0228](#fix-0228), [FIX-0230](#fix-0230) and [FIX-0232](#fix-0232).

The request for a better-performing search option exposed two integration gaps. The current lookup adapter accepts only reads. ChatGPT creates an account-side turn, and Codex subscription authentication establishes no browser session for it. The earlier Windows experiment established a reply to one prompt. Better search quality and citation fidelity remain hypotheses.

The build plan in `docs/temporary/proposals/2026-11-19-chatgpt-web-search.md` specifies enrollment, provider routing, a dedicated pinned lookup program, structured evidence, durable write verification and a paired release comparison. Application bootstrap owns provider choice. The broker must retain grants, certainty and capacity across a possible remote Send. A completed turn can establish a write while providing insufficient evidence for a successful lookup.

Reviewed the working-tree Exa mapper, process selection, MCP dispatch, verifier binding, workspace launch, Codex login and upstream documentation. The plan defines offline, live and comparison gates for implementation. No account was accessed, provider call made or search benchmark run for this handoff.

Documentation generation and check covered 442 files, 218 notes and 217 parent links. The ten-group graph check, all 26 documentation tests and tracked whitespace check passed. Setup, usage, configuration, module and runtime boundary guides continue to describe shipped behavior. The new proposal fits the existing records group and reading route. The project checklist for the current checkout was saved and read back in `AGENTS.md`.

<a id="fix-0235"></a>

## FIX-0235 — 2026-11-19 — Integrate account-backed search into the queue implementation order

Status: design reconciliation. No implementation changed. Follows [FIX-0233](#fix-0233) and [FIX-0234](#fix-0234).

### Trigger and owning boundary

The scheduler and ChatGPT Search handoffs both change the broker. Kernel-local FIFO and pool limits cannot enforce a shared browser account's single-write constraint across processes on different kernels. The MCP tool frame and the browser click also have different evidence boundaries.

### Change and design principle

Stage D of `docs/temporary/proposals/2026-11-19-scheduler-queue-selection.md` orders the provider work alongside stage A. It specifies a per-account owner, conditional claims in the private ledger and kernel journal, a single enqueue-to-reply cutoff, proof-first settlement and concurrent process acceptance traces. The provider proposal remains authoritative for prompt, schema, enrollment and qualification. Bootstrap pins search selection. Inference scheduling cannot change it. The third scheduler review paragraph now sits under its owning FIX-0233 entry.

### Verification and limits

Reviewed the provider and scheduler handoffs against the broker, runtime boundary and current Simple/Research search contracts. The proposed browser, contention and 180-second traces remain implementation acceptance tests. No provider or runtime experiment was run. Existing setup, usage, configuration and module guides describe shipping behavior. The same proposal nodes retain their existing navigation, graph and reading-map routes.

Documentation generation and check covered 442 files, 218 notes and 217 parent links. All 26 documentation tests, the ten-group graph check and scoped whitespace checks passed. Verified the retained project checklist in `AGENTS.md`.

<a id="fix-0236"></a>

## FIX-0236 — 2026-11-19 — Admit the oldest runnable MCP ticket

Status: implemented. Follows [FIX-0227](#fix-0227) and [FIX-0233](#fix-0233).

In a multi-slot pool, discovery or a busy canonical session could keep
unrelated waiters idle. Selection now requires an attached dispatch driver
and skips a held discovery, a locked session and a retiring owner. Pool
and process revisions still guard the claim before a send. Wake selectors
on local readiness changes and retain the original cutoff and recovery
holds. The existing 19 transport tests passed. The dedicated tester owns
the full concurrent, retirement and crash matrix.

<a id="fix-0237"></a>

## FIX-0237 — 2026-11-19 — Fit inference waiters and settle native results durably

Status: implemented. Follows [FIX-0231](#fix-0231) and [FIX-0233](#fix-0233).

A larger lane head could strand available tokens. A reservation write
could also leave memory and journal disagreeing. Scan both lanes for
fitting work, protect the oldest qualifying ticket after three bypasses
and publish reservation transitions before changing counters. Store
matched native terminal evidence before finalizing, commit its result
and release together, and replay settlement after restart under the same
attempt and budget. Reconcile individual reservations inside a live
coordinator. Endpoint, fallback and workspace regressions passed, along
with targeted tests for the third bypass and recovery after a failed
native release. Managed scheduling remains pending independent approval.

<a id="fix-0238"></a>

## FIX-0238 — 2026-11-19 — Install the credential-free ChatGPT Search MCP path

Status: installed fixture path and launch integration. Follows
[FIX-0234](#fix-0234) and [FIX-0235](#fix-0235).

An account-backed lookup creates a remote conversation. A kernel pool
alone cannot serialize that account across journals. The packaged peer
uses a private SQLite owner, persists the browser send boundary and
returns only normalized citation evidence backed by a protected proof.
The broker authenticates the write outcome before releasing ownership.
The application pins the explicit provider and delegates to a dedicated
program. The result label is at least project. Automatic selection uses
Exa. The live qualification registry has no entries. Codex identity
pairing, full MCP acceptance and live comparison are open.

The installed stdio SDK fixture returned one cited result with a verified
known write. The focused MCP, Exa, general-agent, endpoint, fallback and
workspace regression suites passed. No live account was accessed.
Documentation generation and check covered 448 files, 218 notes and 217
parent links. Settings exports, graph and whitespace checks passed. The
retained project checklist was verified in `AGENTS.md`.

<a id="fix-0239"></a>

## FIX-0239 — 2026-11-20 — Qualify runnable queues and account-backed search under concurrent agents

Status: investigation. No implementation changed. Uses [FIX-0236](#fix-0236), [FIX-0237](#fix-0237) and [FIX-0238](#fix-0238).

Five simultaneous CLI invocations and three independent coordinator
processes exercised dispatch, account serialization and independent
progress. The Search peer and broker agreed on the exact Unicode prompt
and wire fingerprints. A 180-second fixture exercised the 60-second
cutoff, and an actual coordinator kill left the same Send recoverable
from late private proof. MCP tool waiters consumed residency and zero
inference reservations. Under a tighter test-only aggregate ceiling the
inference queue allowed three fitting bypasses, then served the older
request ahead of the fourth younger caller.

The observed native regression is separate from successful reply
recovery. The finalizer maps a terminal native response accompanied by
an unbrokered snapshot mutation to `UncertainEffect`. The existing test
expects a non-retryable failure with settled inference capacity. Keep
provider termination distinct from the workspace effect disposition.
The investigation records the expected behavior and recommends
resolving that contract before release.

The main regression suite had 192 passes and one native failure. The
locked Everything fixture passed over stdio and HTTP. The report in
`docs/temporary/investigations/2026-11-20-mcp-implementation-qualification.md`
records the CLI journals, simulation boundaries and outstanding work.
Live browser qualification and managed scheduling were unavailable.
The setup, usage, configuration, runtime and module guides retain their
current shipping descriptions. The new report uses the existing
investigations parent and graph group.

Paired clock samples in the third long run explained the wall-time
cutoff discrepancy. WSL wall time advanced 2.305 seconds relative to
monotonic time while the sent exchange was waiting. Preserve one elapsed
budget across queue and reply and enforce the original process/account
deadline separately. A workspace Send also passed with the synthetic
provider. Its monitor still titles the operation “Document lookup 1”.

<a id="fix-0240"></a>

## FIX-0240 — 2026-11-20 — Verify ChatGPT Search setup and the offline terminal path

Status: setup investigation. No implementation changed. Follows
[FIX-0232](#fix-0232), [FIX-0238](#fix-0238) and [FIX-0239](#fix-0239).

### Trigger and owning boundary

The user wanted to repeat the Windows CLI prompt through the installed
PolyInference MCP provider. The built-in owns a separate Playwright profile
and requires a qualified browser UI contract and verified enrollment. The empty
qualification registry stops live setup before browser startup.

### Findings and design principle

The existing WSL MCP environment returned `qualification_required` for both
`search status` and `search setup`. The standalone SDK example sent the exact
weather prompt to the packaged MCP peer using a private synthetic enrollment.
It printed one labelled synthetic citation. The ledger showed a single
terminal fixture receipt and released the account owner. Keep enrollment
authority and delivery claims tied to the actual provider and evidence.

### Verification and limits

The fixture configuration is local and explicit. The live account was not
accessed and no weather forecast was retrieved. The MCP guide now explains
the live setup result. The setup, usage, configuration, design and task
guides already describe the same settings and qualification gate. The note
tree, graph groups and reading routes did not change.

All 56 focused MCP, built-in search and documentation tests passed.
Documentation generation and check verified 449 files, 219 notes and
218 parent links. The ten-group graph and scoped whitespace checks passed.
The refreshed `85e1f30` project checklist was verified in `AGENTS.md`.

<a id="fix-0241"></a>

## FIX-0241 — 2026-11-20 — Prepare ChatGPT sign-in in ordinary Ubuntu Chrome

Status: implemented for manual Linux and WSLg profile preparation. Updates
the setup behavior observed in [FIX-0240](#fix-0240) and follows the provider
boundary in [FIX-0234](#fix-0234).

### Trigger and owning cause

The empty qualification registry also blocked opening a profile for manual
sign-in. The first interactive attempt encountered a synchronous Playwright
call on the CLI event loop. After that was corrected, Google rejected the
Playwright-launched browser during OAuth.

### Change and design principle

Explicit setup can open ordinary Google Chrome on Linux while qualification
is pending. It uses a private WSL profile and leaves authentication to the
user in the browser. Synchronous setup runs off the event loop. Preparing
a profile does not grant live enrollment or account-write authority. The
qualified browser transport and proof check still own automated Search.

### Verification and limits

Installed Google's Chrome package in the user's private WSL setup directory.
The user confirmed ChatGPT sign-in using Chrome 158 on Ubuntu 22.04 WSLg.
The profile remained on disk under a mode-0700 parent. Search status still
reported `qualification_required` and no live enrollment record was created.
No account output was read and no MCP prompt was sent. The MCP, CLI, install
and provider guides describe manual setup. Configuration, runtime, task and
navigation docs retain the same settings, grants, pending qualification and
note routes.

Normal Chrome shutdown returned `profile_prepared: true`. The focused
MCP, built-in search and documentation suites passed all 58 tests. Scoped
Ruff and whitespace checks passed. Documentation generation and check
verified 449 files, 219 notes and 218 parent links. The graph check verified
10 groups. Read back the `85e1f30` checklist from `AGENTS.md`.

<a id="fix-0242"></a>

## FIX-0242 — 2026-11-20 — Verify standalone ChatGPT CLI with the saved Ubuntu session

Status: investigation. No implementation changed. Builds on
[FIX-0232](#fix-0232) and [FIX-0241](#fix-0241).

The user requested a terminal-only repeat of the Waterloo weather prompt
using the saved Ubuntu sign-in and the standalone `chatgpt-session-cli`.
The previous Chrome process had exited and its lock remained. The launcher
checked the former owner and let Chrome reopen the profile. Revision
`9423fbf` attached to Chrome on loopback with auth-file injection disabled.
One headed run and one separately authorized headless run each returned
HTTP 200, `posted_user_found: true` and nonempty assistant text with a
three-day forecast. The headless run needed no browser window or interactive
sign-in. The temporary Chrome processes were closed after the respective runs.

Keep account and delivery claims tied to the browser session and verified
read-back. The checks establish two standalone CLI sends and replies. They
do not independently validate the forecast or cover PolyInference MCP.
Setup, configuration, operator, runtime and navigation guides describe
their existing contracts. This external CLI trial changes none of them.

Documentation generation and check passed for 449 files, 219 notes and
218 links. The ten-group graph and scoped whitespace checks passed.
The retained `85e1f30` checklist in `AGENTS.md` matched its source.

<a id="fix-0243"></a>

## FIX-0243 — 2026-11-20 — Trace the standalone CLI and live MCP Search boundaries

Status: investigation. No implementation changed. Compares
[FIX-0240](#fix-0240), [FIX-0241](#fix-0241) and [FIX-0242](#fix-0242).

The terminal test used the existing `chrome/` login through CDP and ChatGPT
web requests. Live MCP first tries to install an enrolled provider. The
private enrollment file is absent and the browser qualification registry is
empty. Its live driver would use `chromium/` and require verified UI Search,
turn proof and attributable citation evidence. Account access, brokered
delivery and source evidence each need their own verification.

Read back the prior fixture journal and ledger. The synthetic tool call
succeeded with one verified result and released its account slot. The
terminal output establishes a live send and reply through the standalone
CLI. No new live prompt or runtime test ran during this investigation.
`docs/temporary/investigations/2026-11-20-terminal-mcp-search-comparison.md`
preserves the step-by-step comparison and evidence limits. The installed
setup, usage, configuration, runtime, task and module behavior is unchanged.
The new note uses the existing investigations parent and graph group.

Documentation generation and check verified 450 files, 220 notes and
219 parent links. All 26 documentation tests, the ten-group graph check
and scoped whitespace checks passed. The retained `85e1f30` checklist
in `AGENTS.md` matched `docs/project-memory.md`.

<a id="fix-0244"></a>

## FIX-0244 — 2026-11-20 — Reuse the signed-in Linux Chrome profile for MCP Search

Status: browser transport updated. Follows [FIX-0241](#fix-0241) and
[FIX-0243](#fix-0243).

### Trigger and owning cause

Manual Linux sign-in prepared `chrome/` while the MCP browser driver opened
the bundled `chromium/` profile. The user's standalone terminal test had
already established that the prepared Chrome profile could reopen headlessly.

### Change and design principle

Qualified Linux setup reopens the ordinary Chrome profile headlessly and
records the profile choice after the account checks. The live Search worker
uses that choice. Older enrollments keep the bundled Chromium profile.
Keep browser preparation distinct from enrollment, and keep Send proof,
source validation, account ownership and settlement on the installed MCP path.
The standalone CLI web transport is outside this change.

### Verification and limits

Under Ubuntu WSL, Playwright opened the installed Linux Chrome twice with a
fresh private profile and sandbox enabled. The second launch read the first
launch's local storage from a loopback test site. The 59 focused MCP, search
and documentation tests and scoped Ruff checks passed. Live qualification is
still pending. No account was accessed and no weather prompt was sent.
The module, install and design guides document the browser choice. The task
tracker retains live qualification. The CLI syntax, configuration fields,
runtime contracts and note navigation require no edits for this change.

Operator status returned `qualification_required`. Documentation generation
and check verified 450 files, 220 notes and 219 parent links. The ten-group
graph and scoped whitespace checks passed. The `85e1f30` project checklist
was read back from `AGENTS.md`.

<a id="fix-0245"></a>

## FIX-0245 — 2026-11-20 — Require approval of the exact MCP ChatGPT Search prompt

Status: application approval hook and offline stand-in implemented. Builds on
[FIX-0238](#fix-0238) and [FIX-0244](#fix-0244).

### Trigger and owning cause

The operator asked for consent to the specific outgoing prompt before an
agent creates a ChatGPT conversation. Enrollment and egress authorize a
class of operations. They do not establish a user decision for this text.

### Change and design principle

The Search peer passes the validated complete message to `queryuser(prompt)`
before browser startup or Send intent. Literal `True` permits the operation
within its original deadline. Denial, an invalid return or an approval error
settles `never_sent` with `user_denied`. Replaying retained proof does not
request approval a second time. The fixture branch uses an always-true
stand-in. The live implementation denies until the separately owned UI
integration supplies a decision. Keep per-prompt consent in the application
peer and preserve the broker's grants, account holds and proof checks.

### Verification and limits

Tested affirmative and negative approval, a truthy non-boolean reply and
an approval exception against a temporary real ledger and a synthetic turn
driver. A fresh stdio broker run used the built-in fixture approval and
printed one synthetic Waterloo result. All 63 focused tests and scoped
Ruff checks passed. No live account was contacted. Browser qualification
and the live approval UI remain pending. The module guide, design and task
tracker explain the hook. Installation, CLI syntax, configuration and OS
contracts retain their current interfaces. The source inventory gains the
hook under the existing MCP guide and graph route.

Documentation generation and check verified 451 files, 220 notes and
219 parent links. The ten-group graph and scoped whitespace checks passed.
The `85e1f30` project checklist was read back from `AGENTS.md`.

<a id="fix-0246"></a>

## FIX-0246 — 2026-11-20 — Diagnose the live MCP browser interstitial before Send

Status: investigation. No implementation changed. Follows
[FIX-0242](#fix-0242), [FIX-0244](#fix-0244) and [FIX-0245](#fix-0245).

The operator requested one live development lookup with a temporary approval
stand-in.
Before Send, the Playwright-owned Chrome context reopened the saved Ubuntu
profile but the composer failed to appear. The headless landing returned
HTTP 403 with `Just a moment...`. A visible launch first returned HTTP 200
without the composer. A repeat with extra hydration time received the same
403 interstitial. The exact provider decision signals were unavailable.

The earlier terminal runner launched Chrome independently and attached the
CLI. Its successful web request flow did not depend on a rendered Search
composer. The MCP browser driver needs that UI and its verified Search
state before Send. Keep browser reachability, provider qualification and
user approval as independent checks. None of these preflights reached a
prompt submission or enrolled the browser.

The local operator command still returned `qualification_required`. No
ChatGPT prompt was sent and no approval stand-in was installed or pushed.
The MCP, configuration, usage, design and task guides already describe the
browser and enrollment requirements. The existing note navigation and
graph routes cover this investigation.

Documentation generation and check verified 451 files, 220 notes and
219 links. The graph and scoped whitespace checks passed. The retained
`85e1f30` checklist in `AGENTS.md` matched `docs/project-memory.md`.

<a id="fix-0247"></a>

## FIX-0247 — 2026-11-20 — Document the standalone ChatGPT CLI request and result flow

Status: explanation. No implementation changed. Expands
[FIX-0242](#fix-0242), [FIX-0243](#fix-0243) and [FIX-0246](#fix-0246).

The earlier reports preserved test outcomes and the MCP comparison. The
user requested the complete standalone flow. Reviewed the upstream entry
point and browser module at `9423fbf`. The dated note
`docs/temporary/investigations/2026-11-20-standalone-chatgpt-cli.md` explains
profile reuse, browser attachment, the authenticated request, stream and
read-back, exit semantics, command boundaries and the observed MCP difference.
Treat connection, message delivery, assistant text and citation evidence as
separate observations. The terminal output is illustrative and redacted.

No new provider request or runtime check was needed. The installed setup,
configuration, CLI, module, design and task guides continue to describe
PolyInference. The new explanation is reachable through Investigations and
its existing graph group, with an Obsidian search example.

Documentation generation and check verified 452 files, 221 notes and
220 parent links. All 26 documentation tests, the ten-group graph check
and scoped whitespace checks passed. The retained checklist for `85e1f30`
was read back from `AGENTS.md`.

<a id="fix-0248"></a>

## FIX-0248 — 2026-11-20 — Clarify the scope of the ChatGPT Search documentation

Status: documentation correction. No implementation changed. Updates the
wording associated with [FIX-0234](#fix-0234), [FIX-0246](#fix-0246) and
[FIX-0247](#fix-0247).

The operator reported that other agents were treating background prose as an
instruction. The proposal mixed project acceptance criteria with external
service commentary. Removed the commentary and adjusted adjacent references
to describe the actual browser, enrollment and test behavior. Document
`queryuser(prompt)` as a project interface and record browser outcomes as
observations.

The provider proposal, scheduler handoff, MCP guide, task entry and CLI note
use the revised wording. Runtime, setup and configuration interfaces retain
their documented contracts. The existing note tree and graph routes cover
the same files.

A targeted search of first-party files found no remaining matching text.
All 63 focused MCP, search and documentation tests passed. Documentation
generation and check verified 452 files, 221 notes and 220 parent links.
The ten-group graph and scoped whitespace checks passed. The retained
`85e1f30` project checklist in `AGENTS.md` matched its source.

<a id="fix-0249"></a>

## FIX-0249 — 2026-11-20 — Use the standalone CLI flow for ChatGPT Search MCP

Status: implemented. Replaces the provider behavior described by
[FIX-0238](#fix-0238), [FIX-0244](#fix-0244) and [FIX-0246](#fix-0246) with
the successful standalone flow recorded in [FIX-0242](#fix-0242) and
[FIX-0247](#fix-0247).

### Symptom, trigger and owning cause

The MCP provider launched its own persistent Playwright context, depended on
unreleased rendered-UI selectors, selected the visible Search control and
projected citation blocks. The standalone test instead succeeded by launching
Chrome on the saved profile, attaching through loopback CDP and using the
authenticated page's conversation request and read-back path. These were
different provider behaviors, so the MCP path continued to stop before Send.

### Concrete change and design principle

The ChatGPT peer now approves and sends the exact query without an added
prefix. Setup records the dedicated Chrome profile. Each live operation
launches that profile headlessly with a loopback debugging endpoint, attaches
Playwright over CDP, obtains session access, selects the account-default model,
posts one new conversation, consumes its event stream and separately reads the
conversation back. It matches the generated user-message ID and returns the
last nonempty assistant text with the same stage statuses. The qualification
registry, rendered Search selection and citation-only projection were removed.
The MCP broker still owns the original deadline, exact-prompt approval,
single-account slot, durable send intent and uncertain-send hold. Provider
mechanism belongs in the provider driver; generic execution certainty remains
with the OS.

### Checks and limits

The focused offline suite covers profile setup, exact prompt passage, sentinel
prepare/finalize and proof headers, the browser request/read-back program,
approval outcomes, terminal ledger proof, replay and existing Exa behavior.
After that suite passed, one authorized Waterloo weather run used the saved
Ubuntu profile. Session, models, sentinel prepare, sentinel finalize, POST and
conversation read-back each returned HTTP 200. The selected account default was
`gpt-6`; the stream contained 81 data records; the exact user-message ID was
found and assistant text was nonempty. The account owner settled and the Chrome
process exited. This establishes the migrated workflow for that profile and
time, not recurring availability or independent forecast accuracy.

The live path still requires the external `queryuser(prompt)` integration, a
signed-in saved profile and the unofficial web endpoints used by the standalone
CLI. The MCP, configuration, installation, general-agent and task guides were
updated. CLI syntax, workspace selection, settings fields, UI controls, OS
boundary, setup command and navigation did not change and needed no separate
edit.

The post-migration double-check passed 89 provider, general-agent, endpoint and
documentation tests plus scoped Ruff and whitespace checks. The retained live
receipt was re-read without provider traffic and again established all six HTTP
200 stages, proof and requirements tokens, exact message match, nonempty text,
81 stream records and zero owners. Documentation generation and check verified
452 files, 221 notes and 220 parent links. All 26 documentation tests and the
ten-group Obsidian graph/reading-map check passed.

The maintained MCP module, install, configuration and CLI guides now describe
the implementation. The former provider proposal is explicitly historical;
the scheduler handoff and three related investigations point to the current
module/source contract and distinguish superseded fixture/UI evidence. Their
existing parent links, graph group and reading-map route remain correct, so no
note move or new edge was needed. Settings fields, workspace controls, setup
command syntax, OS boundary and general-agent selection did not change; their
adjacent guides needed no further edit.

<a id="fix-0250"></a>

## FIX-0250 — 2026-11-20 — Specify native snapshot settlement and an elapsed MCP deadline

Status: proposal. No implementation changed. Follows [FIX-0237](#fix-0237)
and [FIX-0239](#fix-0239).

The native finalizer combines snapshot and managed-root changes and
converts terminal adapter evidence into unknown execution. The MCP queue
checks the UTC cutoff repeatedly, while the sent path converts it once to
an event-loop timer. The paired-clock trace explains why their recorded
expiry differed under a WSL wall-clock step.

Section E of `docs/temporary/proposals/2026-11-19-scheduler-queue-selection.md`
specifies two independent fixes. A verified terminal turn with a confined
disposable-snapshot violation settles as a non-retryable failure through
the existing native receipt and release transaction. MCP uses a shared
monotonic interval clipped by the original authority deadline, with
explicit recovery rules for clock continuity and legacy journals. A
deadline alone supplies no termination or write evidence.

Reviewed the kernel finalizer, reservation replay, broker admission,
Search worker and affected runtime contracts. Added acceptance cases and
updated the task tracker. The module, setup, usage, settings and runtime
guides still describe shipping behavior, and the existing proposal node
retains its parent, graph group and reading route. Documentation generation
and check covered 452 files, 221 notes and 220 links. All 26 documentation
tests, the graph check and scoped whitespace checks passed. Runtime tests
were specified for implementation. The retained checklist in `AGENTS.md`
matched `docs/project-memory.md`.

<a id="fix-0251"></a>

## FIX-0251 — 2026-11-20 — Add the ChatGPT Search MCP setup route

Status: documentation implemented. No provider implementation changed. Follows
[FIX-0249](#fix-0249).

### Symptom, trigger and owning cause

The maintained MCP module described enrollment among implementation, fixture,
dispatch and recovery details, but a clone user or an AI agent had no focused
route for setting up the signed-in browser session. The Codex cloud guide also
did not distinguish its ChatGPT subscription login from the separate Search
browser enrollment.

### Concrete change and design principle

Added `docs/guides/chatgpt-search-mcp-setup.md` beside the Codex cloud guide and
made the cloud guide its single parent link. The how-to records the exact setup
and status commands, dedicated profile path, required Chrome Exit action,
per-user credential boundary, explicit provider selection, disconnect and
reconciliation commands. FIX-0253 corrects this entry's original claim that a
default-deny prompt hook belonged in the migrated standalone workflow.

The file tree, inference color group, graph search examples and reading map now
include the guide. The MCP module and CLI guide already own provider internals
and complete command syntax, so they remain referenced as paths rather than
receiving duplicate parent links.

### Checks and limits

The Obsidian graph and reading-map check passed for 222 notes in ten groups, and
the tracked whitespace check passed. Documentation generation and parent-link
validation were attempted but stopped on the unrelated unowned
`src/polyinference/runtime/mcp_deadline.py`, which is absent from the existing
file inventory. The system Python environment did not have Pytest, so the
focused documentation unit suite did not run. No check signed in to ChatGPT,
authorized a prompt or made a live network request. The provider source,
settings schema, CLI parser and workspace controls were not changed.

<a id="fix-0252"></a>

## FIX-0252 — 2026-11-20 — Use the caller's deadline for MCP tool exchanges

Status: implemented. Revises the deadline proposal in [FIX-0250](#fix-0250)
and follows the clock-step evidence in [FIX-0239](#fix-0239).

### Symptom, trigger and owning cause

The broker's fixed tool and discovery cutoffs interrupted slow services even
when the original invocation had time left. The queue checked an absolute
timestamp repeatedly, while the reply wait converted it once to elapsed time.
A wall-clock step could change the observed cutoff for one path only.

### Concrete change and design principle

The broker records the caller's original cutoff and its monotonic projection
once. Queue eligibility, discovery, dispatch and reply all use the same
remainder, with the original absolute authority checked independently. The
Search worker uses the same saved cutoff during setup and Send.
An ordinary exchange receives the full time granted by its caller. Separate
recovery probes and host teardown use existing configurable tuning. Reopen
preserves queued legacy cutoffs and uses a matching boot domain for persisted
monotonic deadlines. A mismatched clock domain grants no new send. Deadline
expiry after a possible send retains the original holds for reconciliation.

### Checks and limits

The final focused MCP, Everything stdio/HTTP, Search, general-agent,
workspace and documentation suite passed all 94 tests. Injected clocks
exercised an 80-second discovery followed by an hour-long reply, expiry
during Search setup, forward and backward wall steps, and saved clock continuity.
These were offline fixtures with simulated elapsed time. Documentation
generation and check covered 453 files, 222 notes and 221 parent links.
Graph, settings export, scoped Ruff and whitespace checks passed.

The MCP module, boundary, configuration and OS tuning guides describe the
new timing policy. Setup, command syntax and settings fields retain their
existing interfaces. Their adjacent guides needed no changes. Registered
the helper under the existing MCP note, which preserves the graph and
reading-map routes. The retained checklist was verified in `AGENTS.md`.

<a id="fix-0253"></a>

## FIX-0253 — 2026-11-20 — Remove the MCP-only prompt approval hook

Status: implemented. Corrects [FIX-0249](#fix-0249) and
[FIX-0251](#fix-0251).

### Symptom, trigger and owning root cause

An enrolled ChatGPT Search provider could report `ready` but deny every live
request because the MCP peer called a default-false `queryuser(prompt)` hook.
The tested standalone CLI had no second approval step: invoking `chat` supplied
the prompt directly after session and model checks. Retaining an older MCP
safety proposal therefore prevented exact reproduction of the selected CLI
workflow.

### Concrete change and design principle

Removed the approval module, its peer call, the synthetic approval stand-in and
the `user_denied` result code. After explicit ChatGPT provider selection and the
existing grant, enrollment, account-owner and deadline checks, the peer now
opens the saved-profile browser turn with the exact supplied query. The focused
test asserts that browser open is the next action and that the verified
assistant response settles normally. Provider migration must not retain an
extra behavioral gate absent from the designated source workflow.

The setup guide, MCP module, task tracker, comparison records, historical
proposal, deadline acceptance text and file inventory were corrected. Codex
cloud setup, CLI syntax, settings fields, workspace controls, account isolation,
durable send intent and uncertain-send reconciliation did not change.

### Checks and limits

Python syntax compilation, documentation generation/check, graph validation,
stale-reference search and the whitespace check passed. Documentation covered
453 files, 222 notes and 221 parent links; the graph covered ten groups. The
focused Pytest and Ruff commands could not start because neither the WSL nor
Windows Python environment has those test dependencies installed. No live
ChatGPT request ran; current provider availability and account acceptance
remain outside this change.

<a id="fix-0254"></a>

## FIX-0254 — 2026-11-20 — Verify the MCP deadline fix and the open native snapshot regression

Status: investigation. No implementation changed. Follows
[FIX-0239](#fix-0239), [FIX-0250](#fix-0250) and [FIX-0252](#fix-0252).

The 20 November MCP qualification recorded inconsistent queue and reply expiry
after a WSL wall-clock step and a separate native inference regression. In
`46493b8`, the MCP broker uses the same persisted monotonic budget and original
authority cutoff for queue, discovery and reply. FIX-0252 covers that issue.

The OS native finalizer still combines changes to the disposable snapshot and
managed roots. A terminal `NativeJobStopped` accompanied by a snapshot write
becomes `UnknownExecution` and then `UncertainEffect`. The caller must
reconcile, and the inference reservation stays held. The existing test expects
a failed result after one submission and release of the reservation. Keep
verified provider termination distinct from workspace integrity. Section E1 of
`docs/temporary/proposals/2026-11-19-scheduler-queue-selection.md` remains a proposal.

In WSL, both targeted MCP deadline tests passed. The existing
`test_native_retries_only_before_any_brokered_effect[unbrokered]` reproduced
the `UncertainEffect` failure. These were offline tests. The MCP and inference
module guides, setup, usage, configuration, design and task documents already
describe the shipped timing and open regression. The note tree and Obsidian
routes are unchanged. Documentation generation and check covered 453 files,
222 notes and 221 parent links. The Obsidian graph and whitespace checks passed.
The retained checklist matched `docs/project-memory.md` when read back from
`AGENTS.md`.

<a id="fix-0255"></a>

## FIX-0255 — 2026-11-20 — Refine the native snapshot settlement proposal

Status: proposal. No implementation changed. Refines [FIX-0250](#fix-0250)
using the regression in [FIX-0254](#fix-0254).

The original no-workspace fixture uses scratch shared by turns of one process.
A successful terminal result also reproduces the issue because the kernel's
post-turn validation raises a `NativeJobStopped` that its own adapter handler
catches. In that handler, a scan error can reach the generic failure path.
The kernel owns the workspace and reservation decisions. It needs separate
evidence of provider termination, the location of a violation and whether
brokered effects have settled.

Section E1 of `docs/temporary/proposals/2026-11-19-scheduler-queue-selection.md`
now requires operation-owned scratch, a single post-turn scan outside the
adapter handler, fencing for shared or unverified inputs and a durable
non-retryable outcome for a proven local violation. Settle the result and
release the reservation together through the existing transaction. The
proposal calls out the separate contract decision for changes to managed roots.

In the offline WSL run, the existing native receipt replay and callback-time
uncertainty tests passed. Two terminal cases modifying only the native copy and
two modifying a managed root failed because they observed `uncertain` where
the existing test expects `failed`. The patch and its new acceptance cases
remain proposed. The kernel, inference, workspace, MCP, install, settings and
task guides still describe shipping behavior or already lead to E1. The
proposal keeps its parent, graph group and reading route. The retained
checklist in `AGENTS.md` matched `docs/project-memory.md`.
Documentation generation and check covered 453 files, 222 notes and 221
parent links. The Obsidian graph and whitespace checks passed.

<a id="fix-0256"></a>

## FIX-0256 — 2026-11-20 — Settle verified disposable native workspace violations

Status: implemented. Follows [FIX-0237](#fix-0237), [FIX-0239](#fix-0239),
[FIX-0254](#fix-0254) and [FIX-0255](#fix-0255).

### Trigger and owning cause

A native turn modified its own input directory and then returned or reported
that the turn stopped. The kernel merged disposable and managed-root changes
and converted both into unknown execution. The result could require
reconciliation and hold the inference slot indefinitely. A later no-workspace
turn also shared the original scratch directory.

### Change and design principle

The kernel gives no-workspace turns operation-owned scratch and verifies the
disposable view, managed roots and any invoked callbacks after collecting the
adapter outcome. A verified violation confined to the operation's directory
produces `NativeWorkspaceViolation`, a confirmed stopped and non-retryable
failure. The receipt preserves the diagnostic and available usage. It makes
the generated response unavailable for delivery or linked model recovery.
The existing native result transaction releases the inference reservation and
startup replays the receipt under the original operation. The kernel preserves
holds for managed or retained view changes, failed verification, unsettled
callbacks and missing termination evidence. Provider disposition and the
integrity of broker-owned state are independent facts.

### Checks and limits

The 124 focused WSL tests passed across native retries, fallback, workspace
integrity, adapter events, runtime and MCP transport. They covered the original
fixture, operation-owned scratch, terminal success and error, callback-time
uncertainty, failed scans, an unsettled external callback, changed current and
retired managed roots and a crash window after the receipt. Scoped Ruff passed.
The complete WSL suite reported 887 passed, 9 failed and 2 skipped. All nine
failures reproduced against an isolated archive of `46493b8`: the settings
reference, wire schema, two public-search launch cases, two Everything
transports, default token-limit parity, the replacement-driver deadline and
initial setup check discovery. The native fix was verified with fixtures.

The kernel, inference, retry and workspace guides, runtime boundary, test guide,
task tracker and historical evidence describe the change. Setup, launch, usage,
configuration, provider login and MCP tool guides retain their existing
instructions because the patch changes native settlement without changing
their interfaces. The note inventory and Obsidian routes remain current. The
retained checklist in `AGENTS.md` was read back against `docs/project-memory.md`.
Documentation generation and check covered 453 files, 222 notes and 221
parent links. The Obsidian graph and whitespace checks passed.

<a id="fix-0257"></a>

## FIX-0257 — 2026-11-22 — Verify when the workspace launcher opens the OS

Status: investigation only. No implementation or configuration changed.
Related: [FIX-0197](#fix-0197), [FIX-0205](#fix-0205).

### Trigger and owning path

A launch question asked whether the v2 UI and the OS require separate
commands. The workspace application serves the UI and owns the invocation
lifetime. The general-agent adapter opens the kernel for execution.

### Findings and design principle

From the checkout, `./scripts/launch-v2.sh` serves the workspace on
`http://localhost:8766` and opts into the Haiku stand-in. HTTP startup loads
workspace state. After an accepted Send, the workspace worker calls the V1
runner, which opens and closes an in-process kernel for that invocation.
The OS needs no separate daemon command. The bundled launcher uses remote
Haiku for the local role. A real local inference server for a custom
workspace configuration has its own lifecycle.

### Checks and limits

Traced the launcher, CLI dispatch, HTTP server, workspace worker and V1
runner. The launch, setup, UI, CLI, general-agent and configuration
guides describe the existing interfaces. No note or graph route changed.
The Obsidian preset and reading map check passed. Both project doc
commands reached Git, which could not resolve the WSL working directory
from this Windows session. No UI, kernel, or inference request was run.

<a id="fix-0258"></a>

## FIX-0258 — 2026-11-22 — Diagnose a Simple weather request sent without public search

Status: investigation. No implementation or configuration changed.
Related: [FIX-0228](#fix-0228), [FIX-0249](#fix-0249), [FIX-0251](#fix-0251).

### Trigger and owning cause

The v2 workspace displayed a generic failure for a Simple forecast request.
The saved invocation had public search off and an empty document corpus.
The application routed the request to its document-only lookup path.

### Findings and design principle

Read-only inspection of the settled journal and output artifacts found four
successful Haiku decision calls and three completed sources.lookup calls.
All three lookups returned empty hits. The fourth decision requested another
lookup instead of a final answer, so the graph rejected it at the three-lookup
limit. There were no MCP dispatch records. Selecting Haiku changes inference
binding only. External search requires the user to allow public search, and
ChatGPT Search requires an explicit workspace provider selection. The
workspace currently uses the same checkbox label for both search providers.
Documented that interaction in the ChatGPT Search MCP setup guide.

### Checks and limits

Matched the screenshot to the retained invocation and compared its decisions and
lookup artifacts with the current workspace and graph code. Live providers
were not called. The launch, UI, general-agent and MCP guides retain their
existing routes and interfaces. The Obsidian graph and reading-map check
passed. The project documentation generation and check commands were blocked
when Windows Git could not read the WSL working directory.

<a id="fix-0259"></a>

## FIX-0259 — 2026-11-22 — Default the v2 launcher to ChatGPT Search and diagnose MCP startup

Status: launcher updated and local dependency setup repaired. Follows
[FIX-0205](#fix-0205), [FIX-0228](#fix-0228) and [FIX-0258](#fix-0258).

### Trigger and owning cause

A second Simple forecast submission selected Exa and failed in the first
0.11 seconds. Its journal contains the kernel's initial capability records
and ends before the checkpoint database, model calls or MCP dispatch. The
launcher virtual environment lacked both MCP imports checked at that boundary
and lacked Playwright for the ChatGPT browser provider.

### Change and design principle

The v2 launcher applies the ChatGPT Search CLI selection when the configuration
omits the provider or sets it to null. An explicit provider in the existing
configuration retains precedence. The composer labels the opt-in as public
web search, and the reply continues to identify the effective provider.
Selecting a provider remains application launch policy, while public egress
still requires the per-message choice and the existing grants. The designated
environment now includes the pinned MCP and ChatGPT Search extras.

### Checks and limits

Confirmed that the WSL project environment lacked mcp, jsonschema and
Playwright before installing the declared extras. The package integrity check
passed and the browser enrollment reported ready with no occupied account slot.
Bash syntax, default provider, explicit Exa, and null provider argument checks
passed. An isolated real UI launch verified the checkbox label and agent
catalog without submitting a message. Focused workspace and search tests
reported 14 passed, three expected failures and one skipped live case.
No saved run was replayed and no live provider call was made.

Launch, usage, CLI, provider setup, MCP, UI and tester guides describe the
new default. The generic runtime boundary, data policy, settings schema and
recovery guides still apply because the change selects an existing provider
without changing its contract. The documentation generator and check passed
for 453 files, 222 notes and 221 links. The Obsidian graph and Git whitespace
checks passed. No note or reading route moved.

<a id="fix-0260"></a>

## FIX-0260 — 2026-11-22 — Trace the v2 workspace concurrency boundary

Status: investigation and proposed delivery. No implementation changed.
Related: [FIX-0197](#fix-0197), [FIX-0207](#fix-0207),
[FIX-0208](#fix-0208), [FIX-0229](#fix-0229), and [FIX-0230](#fix-0230).

### Trigger and owning cause

The operator asked why a second browser window cannot Send while another chat
is running. The first-stage workspace exposes a singleton active invocation to
both the composer and server gate. It also creates a separate kernel, event loop
and journal per accepted Send. The fixed CLI batch already drives independent
graphs through one kernel with invocation-scoped identities and grants.

### Findings and design principle

Interactive concurrency needs a workspace-owned coordinator that admits new
invocations over time, with durable Send identity, explicit shared budget and
deadline scope, resident-capacity backpressure and per-invocation monitoring.
Multiplying kernels would multiply the accounting domains. The application
owns chat lifecycle and inputs, while the OS owns physical allocation and
settlement. Preserve old journals and uncertainty barriers. Verified that a
normal MCP wait is distinct from a retained uncertain effect that can stop new
dispatch. The proposal is recorded in
`docs/temporary/proposals/2026-11-16-chat-workspace-design.md`.

### Checks and limits

Six existing offline cases passed in WSL. They cover the blocked second HTTP
Send, acknowledgement deduplication, restart and MCP hold monitoring, batch
isolation and replay, and an independent report completing with one MCP call
in flight and another queued. They use scripted inference and local tool fixtures.
Browser-window concurrency and live providers were outside the test scope.
The current UI, launch, configuration, OS boundary, and task guides still
describe the shipped behavior. The backlog retains shared workspace hosting.
The existing design note kept its parent, graph group, and reading route.
Documentation generation and check passed for 453 files, 222 notes and 221
links. Obsidian graph and Git whitespace checks passed.

<a id="fix-0261"></a>

## FIX-0261 — 2026-11-22 — Publish the UI v2 concurrent-chat modification proposal

Status: documentation only. No implementation changed. Follows
[FIX-0260](#fix-0260) and [FIX-0208](#fix-0208).

### Trigger and owning cause

The concurrent-chat report lived in the first-stage workspace design note.
The operator requested a standalone proposal for reviewing the modification.

### Change and design principle

The proposal at `docs/temporary/proposals/2026-11-22-ui-v2-concurrency-mod-proposal.md`
records one workspace-owned kernel, durable Send and queue handling,
per-invocation monitoring, and two-window acceptance scenarios. The workspace
owns conversation state and the OS retains resource and effect authority.
The first-stage design is its single parent. The JSON and HTML maps and
Obsidian search example include the proposal. The existing research group
covers the new note and the primary reading routes remain applicable.

### Checks and limits

Validated the file inventory, single-parent link, and generated HTML contents
while preparing the map update. The workspace task tracker points to the
proposal. Setup, launch, configuration and module guides still describe the
shipped behavior. Documentation generation and validation passed for 454 files,
223 notes and 222 links. Obsidian graph and whitespace checks passed. Runtime
results in the proposal come from FIX-0260.

<a id="fix-0262"></a>

## FIX-0262 — 2026-11-22 — Specify concurrent chat delivery and per-prompt UI progress

Status: implementation plan. No implementation changed. Follows
[FIX-0260](#fix-0260) and [FIX-0261](#fix-0261).

### Trigger and owning cause

The operator needs to send prompts in several chats from one tab and keep the
composer in view. Both application gates and the per-Send kernel lifetime
prevent shared execution. The browser has a single sending flag and one
unnamed draft slot. Its desktop and narrow-layout minimum heights can push
the composer below the viewport. The existing chat index only labels rows.

### Findings and design principle

The handoff in `docs/temporary/proposals/2026-11-22-ui-v2-concurrent-chat-implementation.md`
specifies durable queue and steer decisions, one workspace-owned host, legacy
recovery, per-prompt completion receipts, a bounded viewport and screenshot 3.
The operator clarified that workspace selection is an agent input, Scheduling
stays disabled and each prompt starts a new count of completed inference and
MCP requests, including attributable setup, discovery and status exchanges.
The application owns conversations and their display. The OS supplies the
evidence for physical completion, admission, accounting and reconciliation.

### Checks and limits

Compared the handoff against the working-tree workspace routes, adapter,
browser and test fixtures. Verified the embedded PNG against the source
attachment by SHA-256. The documentation generator and check passed for
456 files, 224 notes and 223 links. The Obsidian graph, reading map and Git
whitespace checks passed. Setup, launch, configuration, runtime and module
guides still describe shipped behavior. The existing research group covers
the plan. The twelve acceptance gates describe future implementation tests.
No UI, browser-concurrency or provider qualification was performed for this plan.

<a id="fix-0263"></a>

## FIX-0263 — 2026-11-23 — Hold the concurrent-chat engineering handoff for contract revisions

Status: design verification. No implementation changed. Follows
[FIX-0262](#fix-0262), [FIX-0135](#fix-0135) and [FIX-0230](#fix-0230).

### Trigger and owning cause

The operator requested independent verification of the v2 UI handoff. The
composer and sidebar have testable specifications. A host that shares one
kernel and admits work over time exposes capacity and recovery transitions
that the existing single-Send workspace and fixed CLI batch handled differently.

### Findings and design principle

The review in `docs/temporary/investigations/2026-11-23-ui-v2-concurrent-chat-review.md`
holds handoff for explicit failed-process release, retry identity across state
roots, same-chat submission preconditions, capacity for steer conversion and
a supported shared-journal reconciliation procedure. It also identifies an
existing message-ID inspection caller. The application owns chat ordering
and intent. The OS supplies evidence for resource release. The paused worker
is present in the retained Research journal. The retry, ordering, conversion
and recovery scenarios are predictions about the proposed design.

### Checks and limits

The workspace suite and two shared-kernel batch cases passed (11 tests).
Five OS residency and hold cases passed separately. Read-only inspection of
the earlier fixture confirmed a paused, resident Research process with zero
MCP pool holds. Reviewed the catalog, HTTP client and routes, agent adapter,
launcher, recovery CLI, process contracts, CSS and embedded reference.
The new browser, queue and live-provider outcomes require implementation.
Documentation generation and check passed for 457 files, 225 notes and 224
links. The graph, reading map and Git whitespace checks passed. The task and
proposal now carry the review verdict. Module, setup, usage, configuration
and runtime guides describe shipped behavior. The existing research group
and reading routes cover the new review.

<a id="fix-0264"></a>

## FIX-0264 — 2026-11-23 — Resolve the five concurrent-chat handoff findings

Status: revised engineering plan. No implementation changed. Follows
[FIX-0262](#fix-0262) and the independent review in [FIX-0263](#fix-0263).

### Trigger and owning cause

The original plan allowed an accepted Steer to outgrow the waiting queue,
left identical standalone Sends with different intended outcomes, and assumed
a retry would reach its original state root. The host also lacked procedures
to release a definitively failed resident and recover an uncertain Search
operation while preserving exclusive journal ownership. FIX-0263 verified a
paused resident in a retained fixture. The other races describe proposed v2
behavior.

### Change and design principle

The revised plan at
`docs/temporary/proposals/2026-11-22-ui-v2-concurrent-chat-implementation.md`
specifies OS-checked hibernation, root-bound receipt-only confirmation,
atomic observed-revision checks, a global conversion reservation and an
offline operator procedure against the pinned shared Search configuration.
Ordinary turns retain the acknowledged message ID for inspection. The store
preserves accepted intent and capacity for its possible disposition. OS
evidence controls release and recovery. Gates 13–18 cover each review item.
This resolves the design hold. Implementation and release qualification are
pending.

### Checks and limits

Reran the workspace HTTP suite, two fixed-batch cases and five OS residency
and hold cases in WSL. All 16 existing offline tests passed. Checked the
adapter, lifecycle, CLI config loading and Search operator paths. No v2
failure-injection, browser or live-provider run was performed. Documentation
generation and check passed for 457 files, 225 notes and 224 links. Obsidian
graph, reading map and whitespace checks passed. The task tracker and review
disposition are current. Setup, usage, configuration, module and runtime
guides still describe shipped behavior. The existing note ownership and
navigation cover the revision.

<a id="fix-0265"></a>

## FIX-0265 — 2026-11-23 — Run independent v2 chats on one durable workspace host

Status: implemented in the working tree with offline and browser fixture
qualification. Follows [FIX-0262](#fix-0262), [FIX-0263](#fix-0263) and
[FIX-0264](#fix-0264).

### Trigger and owning cause

The v2 workspace held a single active invocation and opened a kernel per
Send. The browser blocked unrelated chats and its minimum heights let the
composer move below the viewport. Shared execution also needed explicit
ordering, compatible replay, worker release and progress attribution.

### Change and design principle

The workspace commits inputs and receipts in a root-bound SQLite store and
hosts independently queued chats on one OS journal. Same-chat Sends compare
the observed admission revision. A native Steer reserves capacity for one
possible queued turn. The bundled agents queue Steer requests. Receipt-only
confirmation protects prompts and attachments across a loopback root swap.
The OS retains physical authority, budget and deadlines. The workspace
requests hibernation for eligible failed residents, preserves unresolved
holds and gives the operator the original config and operation ID for offline
Search reconciliation.

The compact composer keeps message and action controls within the viewport.
Each sidebar indicator uses the executing agent's color and counts confirmed
inference and outbound MCP requests for the displayed prompt. Control replies
retain request identities for setup, discovery and status. Legacy inspection
continues through the original run and message IDs.

### Checks and limits

The focused workspace, general-agent, MCP, Search and OS reliability suites
reported 120 passed, one live case skipped and three existing expected
failures. An earlier broader run also covered the coding-console UI and OS
inspection with 184 passes, one skip and three expected failures. Chromium
exercised one-tab overlap, a second browser window, receipt confirmation
across a root swap, and viewport fit with long drafts and attachments.
Workspace tests injected abrupt exit after durable acceptance and after the
agent result, and exercised offline Search reconciliation through the CLI.
The existing deadline test now recognizes Python 3.10's asyncio timeout type.

These checks use scripted inference and fixture MCP or Search providers.
Live provider concurrency, physical mobile keyboard behavior and the full
crash and timing matrix remain follow-up qualification. Ruff, the JavaScript
syntax check, documentation generation and validation, the Obsidian graph
and reading-map check, and Git whitespace validation passed. The map covers
460 files, 225 notes and 224 note links. The existing launch flags, settings
schema and install extras still apply. The reading-map routes and graph
groups cover the same notes.

<a id="fix-0266"></a>

## FIX-0266 — 2026-11-24 — Qualify concurrent users and retain the scheduler test handoff

Status: investigation paused at the user's request. No production
implementation changed. Follows [FIX-0265](#fix-0265) and the Haiku
parameter investigation in [FIX-0202](#fix-0202) and [FIX-0203](#fix-0203).

### Trigger and owning causes

Live browser and scripted concurrency were requested before scheduler work.
The workspace pump skips followers behind an unresolved chat head before
checking their original deadlines. Sixty-four expired unsent followers
still occupied the entire queue after restart. The coding application also
sent numeric temperature on real Haiku worker calls. Both received HTTP 400.

### Findings and design principle

Preserve physical ownership of an uncertain operation while expiring each
unsent input on its own cutoff. Verify endpoint compatibility at each
application entry point. Public Research selected ChatGPT MCP and retained
nonempty answers, even when its final wording questioned the evidence.
The user confirmed that routing should remain as shipped.

### Checks and limits

Live Codex UI, four general-agent variants, a four-user Haiku burst, three
concurrent public/private Research workflows, a three-request pacing probe
and isolated queue/restart fixtures ran. Nine Chromium fixture cases passed.
The focused suite passed 184 with ten skips and three expected failures
before the browser rerun. The interrupted broader run had 658 passes,
five failures, one skip and three expected failures. Three of 32 soak waves
completed. See `docs/temporary/investigations/2026-11-24-concurrent-workspace-qualification.md`
for evidence, reproduction commands, remaining gates and time allocation.
No integrated scheduler or physical local GPU was qualified.

<a id="fix-0267"></a>

## FIX-0267 — 2026-11-24 — Exercise concurrent recovery, search evidence and coding readiness

Status: investigation paused by request following [FIX-0266](#fix-0266). No production
implementation changed. The investigation and commands are in
`docs/temporary/investigations/2026-11-24-concurrent-workspace-qualification.md`.

### Trigger and ownership

The scheduler handoff needed evidence about how concurrent work recovers
at restart, uses a shared budget, queues behind a tool and expires.
The two expired-backlog assertions failed again. In the coding console,
both a worker request and the operator's endpoint test set numeric
temperature on the configured Haiku endpoint. The provider rejected both.
The CLI readiness request omitted temperature and received a ready reply.
This extends the general-agent cases in [FIX-0202](#fix-0202) and
[FIX-0203](#fix-0203) to the coding application and its readiness test.

### Findings and design principle

A known-unsent turn can be recovered once. A request observed by the peer
before a coordinator crash retains its uncertain physical hold. Each
unsent follower still needs its own deadline settled. Charge the original
shared account through restart. Verify the actual application request
and independent acceptance checks when qualifying an inference binding.
For all three live public Research cases, re-rendering the prepared
extractor and reporter requests reproduced their stored adapter digests
and included the exact ChatGPT evidence. Two reports still misstated
that evidence. No search configuration changed.

### Checks and limits

Three concurrent dispatch probes covered consumed capacity and replay.
A 120-chat loopback run crossed the first history page with 120 physical
calls for 160 input acknowledgements. Two live desks queued cloud follow-ups
while their local predecessors ran. Supported Node 24 passed both Everything
transports. The CLI three-minute shared MCP wait and the settled tool
failure control passed. A controlled ChatGPT POST 503 retained the
existing expected failure for premature release. Four abrupt crash cuts
passed. A fresh cloud-specialist coding control passed both independent
checks. The interrupted endurance reached 7/32 waves and the three-reader
run reached 29/50 with p95 reader times of 3.44–3.69 s. WSL restarted
before the broad run wrote its final XML. The recovery commands and
remaining decisions are at the top of the investigation.

<a id="fix-0268"></a>

## FIX-0268 — 2026-11-24 — Qualify workspace history, private documents and monitoring under load

Status: investigation following [FIX-0267](#fix-0267). No production
implementation changed.

### Trigger and owning cause

A monitoring operator loaded all 104 invocations while another client
submitted four more. Four older invocations disappeared from the picker.
The UI merges the moving latest page with a previously loaded older page.
Entries that move between the two boundaries drop out, and the older-page
button stays hidden after the cached final cursor. A browser reload and
fresh page traversal recovered all 108 entries from the original journal.

### Findings and design principle

Keep loaded history reachable across concurrent inserts. Verify UI
navigation and durable history independently. Retried model calls charged
the right chat and survived restart. A context-bound failure created no
process and allowed the independent follow-up to proceed. Two live
Research users sent identical prompts with identically named private
documents. Each answer cited only its own dispatch details. Both
invocations shared a journal and made zero external MCP calls.

### Checks and limits

Two Chromium runs reproduced the same gap. The oldest receipt remained
readable by HTTP. In matched 300-chat trials, the once-per-wave dashboard
p95 rose from 0.080 s with zero extra readers to 1.856 s with three.
Send acknowledgement p95 was 1.034 s and 1.025 s respectively. All 600
distinct chats completed. Both trials used a loopback inference peer.
Two host workers left a cloud chat queued behind a waiting local chat
despite a free cloud lane. A third worker let the cloud chat finish
before the held local chat was released. All three chats sent once in
both cases. This is a scheduler baseline. A separate hard crash during
simulated decoding preserved both local holds. One operation had a
durable terminal simulator reply with 95 tokens, the other had none.
Reopening kept both OS effects uncertain and produced no duplicate sends.

The uninterrupted endurance run completed all 32 six-user waves in
93 min 2 s. All 192 exact answers survived readback, 256 acknowledgements
matched 192 unique submissions, 192 physical calls exited and all history
pages were reachable. Local/cloud peak concurrency was 2/1. Every drain
had zero holds or unresolved operations. It used a loopback model peer;
the separate Haiku and Codex trials supply the live inference evidence.

The broad suite at the same checkout finished with 917 passed, four
failed, two skipped and three expected failures. Targeted live CLI search
and Linux npm checks subsequently covered both skips. Alongside the
settings, schema and token-preset failures, the minimal setup discovery
test failed on a missing assignment before reaching its check assertion.
Normal setup controls passed. The detailed log and retained evidence are in
`docs/temporary/investigations/2026-11-24-concurrent-workspace-qualification.md`.

<a id="fix-0269"></a>

## FIX-0269 — 2026-12-14 — Reopen and verify ChatGPT Search sign-in

### Problem and owning cause

Existing enrollments bypassed Chrome setup. Status reported ready when the
local enrollment existed, even when a live Chrome session could obtain no
access token. Earlier live success is recorded in [FIX-0249](#fix-0249).

### Change and design principle

Setup reopens the dedicated browser profile for sign-in. Setup and status
verify the saved session in headless Chrome using the same token check as
Search. The probe stops before model discovery and conversation submission.
The operator reports missing session access as `login_required` with
`no_access_token`. An occupied account reports `busy`, and a disconnected
enrollment stays revoked.

### Checks and limits

The focused Search, Chromium, CLI and documentation tests returned 53 passes,
one skip and one expected failure. The live check with an isolated copy of
the saved profile reported `login_required`. The MCP call received HTTP 200
from the session endpoint and stopped with `no_access_token` before submitting
a conversation. After sign-in through setup, the status check reported
`ready`. A live MCP connection check returned HTTP 200 on submission and
read-back, verified the expected reply, and released the account slot. The
connection check used a prompt that required no web browsing.

<a id="fix-0270"></a>

## FIX-0270 — 2026-12-14 — Use GPT-6.2 Instant for ChatGPT Search

### Request and change

The live connection check in [FIX-0269](#fix-0269) used the account default,
`gpt-6-2`. ChatGPT Search now requests `gpt-6-2-instant` in the conversation
model fields. The provider checks the account catalog before submitting a
conversation and reports `models_unavailable` if the requested model is absent.

### Checks and limits

The focused offline suite returned 55 passes, one skip and one expected
failure. A live MCP connection check verified the exact outbound model fields
and the assistant reply metadata. Both identified `gpt-6-2-instant`.
Submission and read-back returned HTTP 200, and the account slot was released.
The connection check used a prompt that required no web browsing.

<a id="fix-0271"></a>

## FIX-0271 — 2026-12-14 — Preserve Search keyring access and reopen sign-in

### Problem and owning cause

The browser could obtain a token in an interactive launch and then lose access
to the saved session in the workspace's stdio worker. A disposable Chrome
profile reproduced the failure with a keyring-encrypted test cookie. Restoring
the D-Bus session address alone let the worker read that cookie again.

### Change and design principle

The built-in Search peer receives the desktop session bus and X11
authorization from its specific launch profile. Setup and the peer use the
same desktop environment when starting Chrome. The headless browser closes
before a missing session opens the dedicated graphical sign-in page. The
failed tool call retains its terminal receipt and requires a new submission
after sign-in.

### Checks and limits

The focused offline suite returned 56 passes, one skip and one expected
failure. Tests cover desktop environment forwarding, login after headless
shutdown, and receipt replay without a second popup. The dedicated graphical
sign-in window was visible during the live check. After sign-in and Chrome
exit, the real stdio MCP worker submitted a connection-check prompt and
returned the verified reply. The workspace restarted with a fresh journal so
the previous MCP pins and evidence stayed intact.

<a id="fix-0272"></a>

## FIX-0272 — 2026-12-24 — Investigate MCP issues #23–#27

Status: investigation at `f89f403`. No implementation changed.

### Symptoms and owning causes

Interrupted workspace inference outlived the host grace, and the coding CLI
rejected the workspace recovery config. Search reserved an account through
setup exceptions and recorded send intent before session checks. The MCP
transport discarded the distinction between invalid matched read content and
a lost reply. Rejected HTTP cancellation retained its own control after the
read ended. Bound workspace output inherited the argument label, and copied
text used the original binding on its next send.

### Findings and design principle

Follow [FIX-0220](#fix-0220), [FIX-0238](#fix-0238) and
[FIX-0265](#fix-0265). Settle each owner only on evidence for that exchange.
Enforce source classification when retaining results and when sending derived
data. The December 14 investigation is the comparison baseline. Proposed
repairs and risks are in `docs/temporary/investigations/2026-12-24-mcp-engineering.md`
and `docs/temporary/investigations/2026-12-24-mcp-executive.md`.

### Checks and limits

Reproduced all five on disposable state. Used live Codex and Strata turns,
intercepted Chrome session requests, synthetic Search receipts, stdio and
loopback HTTP peers, and a synthetic file marker with an in-memory receiver.
Confirmed recovery of the interrupted local operation after provider shutdown.
Selected tests yielded 48 passes and two expected failures (HTTP cancellation
400 and the Search POST 503 control). No live Search submission or full-suite
run. The proposed production changes remain unverified.

<a id="fix-0273"></a>

## FIX-0273 — 2026-12-24 — Enforce project classification for workspace tools and MCP egress

Status: implemented for issue #27. Follows [FIX-0272](#fix-0272) and
[FIX-0223](#fix-0223).

### Symptom and owning cause

A public binding could give `files.read` a public result label. A later
MCP step classified copied text from the original binding without accounting
for workspace access or the process's prior observations.

### Implementation and design principle

The OS applies a project minimum to workspace results, including excerpts
and bound results reconstructed from durable host receipts. The effective
process label includes trusted inputs, workspace capability grants and
successful retained observations. Both SDK surfaces use the floor. The broker
rechecks the classification before discovery and submission, including for
previously retained unsent steps. On open, the OS rebuilds the floor from the
journal and presents legacy workspace references with corrected labels under
their original scope and grants. Stored receipts keep their original values.
The conservative process rule covers plain copied arguments. An isolated
public process retains access to public tools.

### Checks and limits

Offline fixtures cover read, list, search, command output, stricter labels,
artifact copies and explicit input grants, SDK status and replay, recovery of
a durable notification receipt, and an unsent step retained before a workspace
grant. The public-only peer received only the independent public call.

The offline run of `test_mcp_transport.py`, `test_builtin_web_search.py`,
`test_mcp_base_install.py`, `test_project_docs.py`, `test_capability_boundary.py`,
`test_runtime_general.py` and `test_workspace_outputs.py` yielded 114 passes
and one expected failure for issue #26. Ruff, documentation generation and
validation, Obsidian graph validation and the Git whitespace check passed.
Live endpoints and the full test suite were outside this run.

<a id="fix-0274"></a>

## FIX-0274 — 2026-12-24 — Ignore disabled command grants when classifying MCP requests

Status: implemented. Corrects the grant check introduced in [FIX-0273](#fix-0273).

### Symptom and owning cause

A public process lost public search when its only workspace grants were
disabled shell or check commands. Discovery excluded those commands while
the OS still counted their grants as project access.

### Implementation and design principle

Tool discovery and process-wide workspace classification now share the
execution-mode filter. The runtime still checks every workspace owned by
the process. Trusted inputs and successful observations independently set
the minimum label, including after grant revocation and restart.

### Checks and limits

Before the correction all three disabled-only cases failed. The updated
offline MCP, workspace, runtime and documentation suites passed 138 tests
with one expected failure for #26. Chromium passed nine browser tests with
three existing expected failures for attachment replacement, history paging
and cleanup attribution. A separate browser adapter verified disabled commands,
mixed file access and isolated search. The original #27 reproduction sent zero
markers. Replaying a previous denial kept its receipt and a new step succeeded.

The offline checks also reproduced two separate issues with legacy artifact
copies and nested restricted check output. See the #27 follow-up in
`docs/temporary/investigations/2026-12-24-mcp-engineering.md`. The tests used
disposable state and fixture peers. Live services and the full suite were
outside this run.

<a id="fix-0275"></a>

## FIX-0275 — 2026-12-24 — Drain workspace turns and reconcile stopped inference offline

Status: implemented for #23 from [FIX-0272](#fix-0272).

### Symptom and owning cause

The shared coordinator used a five-second transport cleanup timer for active
turns. Losing the result left the kernel unable to establish termination,
blocking dispatch after restart. The CLI expected coding project settings
even for a saved workspace runtime.

### Implementation and design principle

The first interrupt stops queue promotion and drains running turns under
their original cutoffs. A second requests cancellation. Preserve the OS
barrier whenever termination remains uncertain. Show that barrier across
chats and provide an offline command in Resource holds. Validate the saved
runtime, locks, owner and inference type before using explicit operator
evidence. Keep Search verification separate. Mark a confirmed stopped turn
failed without dispatching it again. The lifecycle log remains a proposal.

### Checks and limits

Both new workspace tests passed with scripted inference. They cover work
outlasting transport grace, queued work across restart, forced interruption,
live owner, configuration mismatch, evidence rejection, duplicate recovery
and a cross-provider follower. The operator must establish actual termination.
The paired verification log in
`docs/temporary/investigations/2026-12-24-mcp-engineering.md` records further
checks and limitations as they complete.

<a id="fix-0276"></a>

## FIX-0276 — 2026-12-24 — Release the Search account after verified setup failure

Status: implemented for #24 from [FIX-0272](#fix-0272). Preserves
the sign-in flow from [FIX-0271](#fix-0271).

### Symptom and owning cause

Unexpected setup errors left a prepared receipt without a verified outcome.
The Search peer also authorized submission before it checked the browser
session. A network or JSON error then looked like a lost conversation reply.
The shared account and the broker both remained occupied.

### Implementation and design principle

Keep preparation and submission separate. A browser function retains the
credentials and submission until the worker commits intent under the original
owner and deadline. A bounded setup failure can close only that exact prepared
entry. Explicit reconciliation can fence a delayed worker in the same state.
Neither can overwrite send intent. A POST failure, including HTTP 503, cannot
establish that no message was created. Require matching read-back after intent.
Keep the original program pins. Older journals need their matching build.

### Checks and limits

The original GitHub fixture now frees the account for both inputs. The focused
suite passed 35 cases with the signed-in test skipped. Intercepted Chromium
covered attachment, session, models, setup, POST and read-back. Tests exercised
rollback, deadline, disconnect, late submission, another journal and replay.
See `docs/temporary/investigations/2026-12-24-mcp-engineering.md` for results.
The wider proposal in `docs/temporary/proposals/2026-12-24-search-recovery.md`
is outside this implementation.

<a id="fix-0277"></a>

## FIX-0277 — 2026-12-24 — Settle malformed synchronous MCP read replies

Status: implemented for #25 from [FIX-0272](#fix-0272). Follows the
broker settlement rules in [FIX-0220](#fix-0220).

### Symptom and owning cause

A reply with the right ID and an invalid content block blocked unrelated
local tools. The transport matched the envelope but converted SDK validation
errors into the same exception as a lost reply. The broker retained capacity
and required reconciliation without a verifier.

### Implementation and design principle

The transport can report a matched synchronous result with rejected content
without forwarding the body. The broker checks the read grant and session
identity before recording a failed read with confirmed termination and no
effects. Reuse the normal atomic settlement, delivery and replay logic.
Invalid writes, partial streams and uncertain identities retain their holds.

### Checks and limits

The GitHub reproduction on `d61322e` denied a local write. On this patch
the image and widget both failed, released capacity and allowed that write.
The focused tests passed 26 cases with the existing #26 expected failure.
Both independent Everything transports passed. Tests cover rejection,
replay after restart, task handles, wrong IDs, conflicting HTTP sessions,
uncertain writes, cancellation and built-in Search. Prior unknown operations
remain unresolved. See the verification log in
`docs/temporary/investigations/2026-12-24-mcp-engineering.md`.

<a id="fix-0278"></a>

## FIX-0278 — 2026-12-25 — Schedule general programs at process checkpoints

Status: implemented

Related history includes [FIX-0189](#fix-0189), [FIX-0206](#fix-0206), [FIX-0208](#fix-0208), [FIX-0265](#fix-0265).

### Problem

A blocked graph occupied its workspace worker until the whole invocation ended.
New urgent chat and batch work had no common process admission policy.

### What was wrong

Host launch and process service were coupled. A queue of chat heads cannot
determine which process can safely yield a worker or share a provider.

### How it was fixed

Add the optional scheduler package for standard workspace turns and new
general-agent batches. The default policy orders eligible Top requests by entry
to Top and rotates asynchronous work by agent and thread with aging. Auto
observes occupied bursts and genuine blocking waits. The kernel checks
ownership and grant validity on every start. The manual process port provides
leases, revision checks and idempotent decisions.

### Design principle enforced or reconstructed

Programs own steps and results. Policy orders offers. Only the OS can start a
process or confirm a resource release. No part of this interface interrupts a
provider mid-generation.

### Verification

Ran the policy and port suites, including failed policy, lease expiry,
preemption and a conflicting decision replay. Repeated a controlled three-task
deadline comparison. Direct delivered two accepted answers on time and managed
delivered three. Continuous Top or permanent unavailability can delay
asynchronous work.

<a id="fix-0279"></a>

## FIX-0279 — 2026-12-25 — Preserve authority across graph, batch and live submission boundaries

Status: implemented

Related history includes [FIX-0208](#fix-0208), [FIX-0264](#fix-0264), [FIX-0278](#fix-0278).

### Problem

An operator needed to add work, correct a waiting message and read individual
results before the rest of a batch finished. Re-entering a completed branch
after a crash could spend the allowance again.

### What was wrong

The earlier batch launcher knew a fixed set of agent inputs. It had no durable
receipt for arrivals, revision pin for a join, or common owner for a custom
workflow.

### How it was fixed

Add bounded managed batches, SDK host programs, concurrent branches and joins,
individual result inspection and CLI control. Store launch identity, accepted
input revisions, step intents, checkpoint results, original time limits and
control receipts. Reopen only a matching program. A prerequisite failure blocks
the dependent.

### Design principle enforced or reconstructed

Keep application acceptance in the program. Reuse only artifacts matching both
the parent and the version. A new independent request and a retry have
different accounting obligations.

### Verification

Exercised the batch, workflow, graph and inbox tests, including invalid inputs
among valid ones, live additions, conflict, multiple client submissions, crash
and replay. Trusted pure calculations must be deterministic. Independent
batches do not coordinate their provider budgets.

<a id="fix-0280"></a>

## FIX-0280 — 2026-12-25 — Route across providers without multiplying capacity or quota

Status: implemented

Related history includes [FIX-0206](#fix-0206), [FIX-0273](#fix-0273), [FIX-0278](#fix-0278).

### Problem

Different model names could access one physical endpoint. A flexible job could
take the only route available to a pinned job. A subscription reset could also
make a paid call unnecessary.

### What was wrong

Model names, physical capacity, account usage, billing and allowed data
locations are independent. Counting names or comparing only the next reset
fails under overlapping limits.

### How it was fixed

Declare physical pools, account identities and windows, model brackets,
provider capabilities, effort and size choices in scheduler routing. Qualify
models before ranking them. Account for known resets, cooldown, contention,
protected scheduled demand, cost and target time. Keep attempts and
conservative holds durable, including retries and background work.

### Design principle enforced or reconstructed

Within a bracket models are peers. Deadlines take precedence over avoiding
authorized metered spending. Neither a deadline nor a reset grants new
authority or releases a live operation.

### Verification

Ran routing, validation and transport tests for overlapping windows, aliases,
cooldowns, account observation revisions, protected quota, stale evidence,
spend, caps and strict model pins. Local live calls used one physical server.
Multi-provider accounting used scripted peers and declared limits, without live
billing or subscription verification.

<a id="fix-0281"></a>

## FIX-0281 — 2026-12-25 — Measure each candidate with its actual provider input

Status: implemented

Related history includes [FIX-0273](#fix-0273), [FIX-0280](#fix-0280).

### Problem

Auto selected an endpoint whose context could not fit the pending operation
although another authorized route could serve it.

### What was wrong

Raw prompt length omitted protocol framing, tool material and response schemas,
which vary by binding.

### How it was fixed

Measure the prepared input for each eligible output choice, reject impossible
bindings and still check the final request in the OS. Keep the chosen role on
replay.

### Design principle enforced or reconstructed

Early qualification should avoid an impossible choice. Only the final
measurement and transport guard can authorize the actual send.

### Verification

Seven short-context regressions failed before the change. Eight prepared-size
cases passed afterward, covering five protocols, Unicode and MCP. These checks
do not certify provider-side token accounting.

<a id="fix-0282"></a>

## FIX-0282 — 2026-12-25 — Recheck retries and retain the last successful repair

Status: implemented

Related history includes [FIX-0275](#fix-0275), [FIX-0280](#fix-0280).

### Problem

A waiting retry could ignore changed priority, cancellation or a newly
protected reservation. A crash after the final authorized shorter retry could
also hide a valid result.

### What was wrong

Retry intent was checked before backoff. On restart the runtime checked
remaining allowances before looking for the exact committed retry in the
existing chain.

### How it was fixed

Recheck handoff and quota in scheduler routing. Extend the kernel retry path to
consult immutable prior attempt evidence before requiring another call credit.
Retain the original chain and reject mismatched receipts.

### Design principle enforced or reconstructed

Recovery of a verified existing result consumes no new send. An actual retry
always requires fresh authority and remaining budget.

### Verification

Reproduced changed-state failures during retry backoff and interrupted retry
settlement. Crash tests reopen the last call twice with no extra allowance. A
mismatched receipt remains rejected. No provider-side idempotency guarantee is
assumed.

<a id="fix-0283"></a>

## FIX-0283 — 2026-12-25 — Yield a resident worker safely during a supervised read

Status: implemented

Related history includes [FIX-0224](#fix-0224), [FIX-0252](#fix-0252), [FIX-0275](#fix-0275), [FIX-0277](#fix-0277), [FIX-0278](#fix-0278).

### Problem

A waiting read could monopolize the only worker. After a crash, interrupted
pause or cancellation could leave stale worker ownership even after the
operation settled.

### What was wrong

The worker and the resources still required by the physical operation had
different lifetimes. Releasing both on disconnect would admit conflicting
effects.

### How it was fixed

Use a kernel-owned parking and reacquisition boundary for eligible supervised
singleton reads. Keep tool, session and physical permits until settlement.
Verify driver and effect evidence before clearing inherited residency. Permit
independent work only where the authority and resources can be separated.

### Design principle enforced or reconstructed

Only verified termination or continued supervised ownership can justify
release. Uncertain writes and session-bound work retain their obligations.

### Verification

Ran the parking and recovery suites with a waiting read, independent model,
tool contention, ambiguous write reply, force stop, multiple child exits, late
collection and replay. Detached work, callbacks, writes and shared sessions
keep residency. Real remote termination still needs external evidence.

<a id="fix-0284"></a>

## FIX-0284 — 2026-12-25 — Separate calendar capacity, activation and final expiry

Status: implemented

Related history includes [FIX-0265](#fix-0265), [FIX-0275](#fix-0275), [FIX-0278](#fix-0278).

### Problem

An expired turn behind a predecessor still used a queue slot. Overdue work
could fill the immediate queue or create a 4,097th calendar slot. An answered
turn could fail if the send cutoff passed during downtime.

### What was wrong

Admission checked chat heads before the full expiry sweep. A series changed
queues at activation. New-send cutoffs were conflated with the lifetime of a
committed result.

### How it was fixed

Sweep due work independently of chat order. Keep the series in one calendar
slot through activation, pause and succession. Publish related expirations and
successors together. Distinguish start, soft finish, send cutoff and hard
expiry. Do not renew the allowance of an activated turn.

### Design principle enforced or reconstructed

Expiry is a property of the accepted objective. Stopping new sends still
permits timely delivery of an earlier handoff.

### Verification

Both queue expiry cases reproduced on the MCP base. Replayed 4,096 closed
occurrences through two opens with exactly 4,096 successors and zero sends.
Tested rollback before publication and a committed reply recovered after the
cutoff. A destination must enforce a hard limit on external action time.

<a id="fix-0285"></a>

## FIX-0285 — 2026-12-25 — Recover recurring turns with the original inputs

Status: implemented

Related history includes [FIX-0275](#fix-0275), [FIX-0284](#fix-0284).

### Problem

A restart between result commit and creating the next occurrence could drop
attachments or schedule several missed turns. A cancelled future repeat could
be reported as a missed deadline.

### What was wrong

The terminal chat projection omits the source corpus. Generating a successor
from that projection discarded required data. The next start also needed
recalculation before activation.

### How it was fixed

Rebuild from the committed full template, derive a deterministic successor ID,
coalesce missed occurrences and preserve original wall time in the selected
zone. Record version, skip count and completion separately from cancellation.
Provide the same recovery in the standalone workspace host.

### Design principle enforced or reconstructed

A durable source owns the next occurrence. Browser views are projections. A
startup should not turn days of downtime into repeated external calls.

### Verification

Exercised recurrent work across multiple process death points, correction,
pause, restart, month boundaries and repeated one-shot invocation. In a
browser-originated test with the web host stopped, two one-shot launches
produced one answer and one new occurrence.

<a id="fix-0286"></a>

## FIX-0286 — 2026-12-25 — Keep independent and older work visible under calendar load

Status: implemented

Related history includes [FIX-0266](#fix-0266), [FIX-0278](#fix-0278), [FIX-0284](#fix-0284).

### Problem

Several waiting jobs for a single account prevented a free provider from
receiving a request. A newer Top ticket could also jump a scheduled contender
that had no graph yet.

### What was wrong

The speculative graph limit approximated runnable capacity and did not include
time spent eligible before graph construction. Host calculations and model
graphs presented their initial requests at different times.

### How it was fixed

Probe blocked routes before building a graph, retain older Top contenders under
pool pressure and give a batch wave bounded time to present its first requests.
Persist first eligible wait, freeze it on pause and transfer it once. Index
future starts after validating configuration and registering protected demand.
Clear the entry on publication and rebuild from durable rows at startup.

### Design principle enforced or reconstructed

A speculative limit controls memory. It must not determine who receives a
grant. Exclude future and dependency waits from earned service credit.

### Verification

Ran admission and workflow regressions for unequal arrival times, pinned
accounts, blocked predecessors, pause, cancel, clock change and restart. With
4,096 unchanged future jobs, median admission in six timed synthetic sends fell
from about 115 ms to 50 ms. The result depends on journal and machine load.

<a id="fix-0287"></a>

## FIX-0287 — 2026-12-25 — Estimate contention and protect eligible scheduled quota

Status: implemented

Related history includes [FIX-0280](#fix-0280), [FIX-0286](#fix-0286).

### Problem

An early policy missed attainable finish targets behind long routine steps.
Forecasting the release of a whole objective also dropped protected quota
before its first eligible model action.

### What was wrong

A single service estimate ignored earlier demand on the bottleneck. An
objective can become eligible before a particular action. A waiting account
cannot promise capacity at its next nominal start.

### How it was fixed

Include competing demand, recent settled service samples, continuation and
bounded wait credit. Retain each qualifying future demand through the
applicable action window. Recheck at actual handoff. Suppress unreliable
estimates instead of showing the hard expiry as an expected start.

### Design principle enforced or reconstructed

Keep ordinary work productive and protect only explicitly important scheduled
quota. Projection influences preference, never authority.

### Verification

Replayed 500 paired synthetic cases per capacity and load condition. Attainable
target performance improved from 67.13% to 85.60% with one slot and 70.40% to
92.20% with two slots against the earlier managed policy. More routine work
remained at the target horizon. Overload still missed most targets. Also tested
clock reversal, delayed model steps, reset and reservation changes.

<a id="fix-0288"></a>

## FIX-0288 — 2026-12-25 — Preserve direct execution without bypassing managed ownership

Status: implemented

Related history includes [FIX-0208](#fix-0208), [FIX-0275](#fix-0275), [FIX-0278](#fix-0278).

### Problem

Debug reopen could accept a retained answer for a cancelled managed chat. A
direct owner probing a managed batch could append compatibility events before
rejecting it. A pending scheduled draft risked becoming an immediate send when
assets were absent.

### What was wrong

The wrong host could project managed state or reach legacy bootstrap before
identifying the journal owner. A scheduler-only guard disappears with its
package.

### How it was fixed

Keep the startup switch and asset selection at the application boundary.
Preserve legacy batch and direct SDK entry points. Validate managed ownership
under the storage writer lock and read existing grants without republishing.
Direct workspace code can confirm prior acceptance but cannot dispatch a
managed turn or reinterpret its unsent draft. Preserve the source pins and
deadlines on supported upgrades.

### Design principle enforced or reconstructed

Removing an optional policy must not make private state, old authority or
unknown effects available to a new execution path.

### Verification

Built an offline wheel, ran existing workspace and agent checks with the
package present and removed, switched off with scheduler imports forbidden and
reopened a baseline CLI batch and queued conversation. Rejected owner attempts
preserve original records. Use fresh direct state and a plain config for
separate execution.

<a id="fix-0289"></a>

## FIX-0289 — 2026-12-25 — Preserve the target across a Queue and start race

Status: implemented

Related history includes [FIX-0265](#fix-0265), [FIX-0278](#fix-0278).

### Problem

A manager received a stale-chat message when queuing an answer-dependent turn
immediately after Send. Enforcing the stricter check also rejected five older
v2 fixtures.

### What was wrong

The browser could display Queue during a transition from claimed to running
while serializing an active target from an earlier index. Old clients could
also supply zero as a placeholder for a Send-only field.

### How it was fixed

Pin the observed target and admission count in the managed Queue request.
Recheck the selected previous exchange and input revision. Accept an unchanged
target across its start. Limit the compatibility exception to the old request
shape. Keep correction distinct from continuation, steering and independent
submission.

### Design principle enforced or reconstructed

Readiness transitions must preserve the exact intended parent. A new admission
or a changed input needs a fresh user choice.

### Verification

Reproduced a transition in Chromium and replayed the two-file user request.
Tested admission change, stale revision, duplicate receipt, zero placeholder
and context selection. The separate workspace qualification suite passed all 19
cases after the compatibility change.

<a id="fix-0290"></a>

## FIX-0290 — 2026-12-25 — Promote the accepted chat during a pending Send

Status: implemented

Related history includes [FIX-0289](#fix-0289).

### Problem

Clicking Top before the first Send acknowledgement was disabled. A transient
in-memory promotion was also lost on reload after an acknowledgement failed.

### What was wrong

The new chat had no confirmed ID yet. A later callback scoped to the currently
selected chat could not reliably identify the request.

### How it was fixed

Show Top pending while sending. Keep the intent beside the pending envelope in
the originating tab. The workspace forwards its matching receipt, including
after switching chats, and the scheduler sends the control against that
accepted chat. The submission and fingerprint stay unchanged. The ordinary
explicit confirmation path resolves a lost receipt.

### Design principle enforced or reconstructed

A pending action and a confirmed priority are different. A rejected message
cannot change a later draft or an unrelated chat.

### Verification

Four intercepted Send cases failed before the fix. Confirmed acceptance,
another chat, lost receipt and rejection passed. Added a failing reload case,
then verified pending intent after reload and one provider call. A closed tab
without a confirmed receipt cannot guarantee delivery of an unsent control.

<a id="fix-0291"></a>

## FIX-0291 — 2026-12-25 — Use a registered role for evidence lookups before extraction

Status: implemented

Related history includes [FIX-0273](#fix-0273), [FIX-0277](#fix-0277), [FIX-0280](#fix-0280).

### Problem

Two realistic Research requests failed after a successful planning call with
Auto. Neither reached its first evidence lookup.

### What was wrong

The workspace constructed a local role alias from a selection placeholder or a
new node name. The tool-only lookup needs a registered OS principal before the
first extraction chooses its model.

### How it was fixed

Resolve the tool owner from the pinned approved roles in the scheduler
workspace adapter. Preserve concrete named nodes. Keep subsequent model
decisions separate from lookup ownership.

### Design principle enforced or reconstructed

Automatic routing cannot stand in for an authenticated role. Tool authority and
inference selection must both be checked.

### Verification

Auto and the additional named node failed while the ordinary local binding
passed. All three passed after correction. Added scheduled public MCP coverage.
The unchanged two-document Research request then completed in the browser with
three evidence lookups and five local model calls. The report still needed
formatting.

<a id="fix-0292"></a>

## FIX-0292 — 2026-12-25 — Show the actual input and distinguish task outcomes from attempts

Status: implemented

Related history includes [FIX-0268](#fix-0268), [FIX-0285](#fix-0285), [FIX-0289](#fix-0289).

### Problem

Users could not distinguish two reminders with the same time, a token total
appeared to shrink, and a successful model call looked like a finished
objective. A separate schedule kept the original file when another chat changed
the plan.

### What was wrong

Projections mixed reservations with observed consumption, conflated attempt
status with task acceptance and omitted saved filenames inside scheduling and
editing dialogs.

### How it was fixed

Expose separate quantities and attempt evidence, outstanding versus scheduled
counts, age, step wait, elapsed time since release, finish, target outcome and
safe controls. Paginate locally and keep chat titles opt-in. Show saved
filenames with the request and explain how to replace them. Keep names and file
contents out of scheduler monitoring records.

### Design principle enforced or reconstructed

Evidence of service is separate from a useful answer. Readers should be able to
check which input will run without receiving private prompt text on technical
surfaces.

### Verification

Validated 4,096 entries on a narrow Chromium viewport, title visibility,
filtering, reserved tokens during generation, corrections, pending input
versions and two attached files. Browser testers observed real model failures
despite successful requests. The monitoring endpoint still sends a full
technical snapshot.

<a id="fix-0293"></a>

## FIX-0293 — 2026-12-25 — Return a one-shot workspace blocked on external account evidence

Status: implemented

Related history includes [FIX-0280](#fix-0280), [FIX-0285](#fix-0285).

### Problem

The one-shot host waited until expiry when only an operator could supply fresh
account information. It retained the writer needed to reopen the workspace.

### What was wrong

The host equated every waiting driver and every deferred row with actionable
work, even without a timer or a running operation.

### How it was fixed

Drain independent work first. When only unknown account availability remains,
report the condition on standard error and yield ownership with durable queued
inputs. Keep waiting through an actual cooldown or known recovery timer. Leave
continuous server behavior unchanged.

### Design principle enforced or reconstructed

An operator intervention has a different wake condition from a timer. Exiting
the host is not permission to resend, replenish a quota or reset a deadline.

### Verification

Reproduced the stall with one and six waiting turns. Both returned after the
change, preserving a completed independent answer and restoring all blocked
work once after an observation. A timed cooldown case waited and then
dispatched once. The 61-test recovery and admission group passed.

<a id="fix-0294"></a>

## FIX-0294 — 2026-12-25 — Rank all presented Top tickets and rotate parallel submissions

Status: implemented

Related history includes [FIX-0278](#fix-0278), [FIX-0286](#fix-0286).

### Problem

In a mixed batch a slow driver could let a fresh Mid or Top arrival run ahead
of an older ready Top. Two branches of one workflow could occupy both workers
before another equally eligible objective of the same agent.

### What was wrong

The initial coalescing delay hid one group of tickets from a competing wave.
One dispatch pass rotated agents without distinguishing their objectives until
a later completion updated the counters.

### How it was fixed

Keep the short coalescing delay only while every ready driver is waiting for
preparation. Include all presented steps in the first contested decision.
Rotate the original submission sequences within each agent and asynchronous
tier, dropping exhausted groups. Keep Top in arrival order.

### Design principle enforced or reconstructed

Compare all eligible contenders for a worker at the same instant. Parallel
children can use spare seats without creating extra turns.

### Verification

Both Top inversions and the same-agent offer order failed before the change.
Fifteen focused preparation, ordering and policy cases passed after it. A later
two-worker test exercises same-agent and cross-agent forks. No guarantee
applies to unbounded synchronous demand.

<a id="fix-0295"></a>

## FIX-0295 — 2026-12-25 — Recover dormant credit and interrupted batch evidence

Status: implemented

Related history includes [FIX-0278](#fix-0278), [FIX-0279](#fix-0279), [FIX-0292](#fix-0292).

### Problem

An offline pause gave five seconds of eligible work another 125 seconds of
credit. Cancelling after a coordinator died in provider handoff could show an
unsent objective next to a retained physical claim.

### What was wrong

The inbox applied a pause before live tickets were restored. A process with no
recorded service completion inherited the default submission flag even if the
OS had already journalled an attempt.

### How it was fixed

Commit the clock change for dormant, unserved ticket IDs with the control
receipt. Use the original ready time and an exact objective delimiter. Preserve
an unknown send state on recovery and project confirmed usage or in-flight
evidence when reading a stale snapshot.

### Design principle enforced or reconstructed

Waiting credit belongs to the eligible ticket. A cancellation or a missing
result alone proves nothing about physical execution.

### Verification

Targeted tests covered a mixed workflow, an adjacent ID, live and offline
resume and hard exit during issuance followed by cancellation or verified
recovery. The scripted worker executed once and the unresolved hold survived
cancellation.

<a id="fix-0296"></a>

## FIX-0296 — 2026-12-25 — Check projected quota and OS limits before choosing a route

Status: implemented

Related history includes [FIX-0280](#fix-0280), [FIX-0281](#fix-0281), [FIX-0287](#fix-0287).

### Problem

A paid-only task could wait behind a future objective with a zero spending
allowance. A reset could look sufficient even though protected work or an
earlier pinned request needed the same remaining allowance. An otherwise viable
request could choose a binding above its OS limit.

### What was wrong

The preview used qualification alone for future demand and checked reserve
pressure only at the current time. It did not project ordinary run and process
ceilings. Workflow forecasts used declaration order before dependencies.

### How it was fixed

Forecast the first model in dependency order. Exclude permanently ineligible
routes, including per-attempt limits. At projected recovery consider
overlapping windows, scheduled starts at the reset and earlier constrained
demand. Rebuild affected projections on an account update. Check provisional
and recorded use, the control reserve and per-binding context limits before
selection. Retain all OS checks.

### Design principle enforced or reconstructed

Make decisions from the constraints at the expected handoff. Neither a future
reset nor an estimate releases an active claim.

### Verification

Both routing files passed 78 checks. A reverse-declared workflow with a leading
calculation protected the first required model. Tests used fixture observations
and scripted transports. Concurrent future demand remains a projection and
provider invoices were not tested.

<a id="fix-0297"></a>

## FIX-0297 — 2026-12-25 — Honor the debug switch before a managed SDK launch

Status: implemented

Related history includes [FIX-0288](#fix-0288).

### Problem

An explicit SDK user could still open a managed batch with the application
scheduler switched off.

### What was wrong

The launcher enforced the switch at CLI and workspace startup. The public batch
context manager created its own runtime without that check.

### How it was fixed

Check scheduler availability before a managed batch can create state. A
disabled caller can still use the original direct APIs with an ordinary
configuration.

### Design principle enforced or reconstructed

Select the mode before acquiring ownership. Preserve permissions and saved work
when switching modes.

### Verification

The previously failing direct SDK guard and two wrong-runner tests passed. A
managed-only profile must still be opened in managed mode.

<a id="fix-0298"></a>

## FIX-0298 — 2026-12-25 — Yield one-shot writers when only external evidence can help

Status: implemented

Related history includes [FIX-0275](#fix-0275), [FIX-0283](#fix-0283), [FIX-0293](#fix-0293).

### Problem

A second due chat could leave the one-shot workspace waiting for an uncertain
operation. A scoped lost search could keep its last resident worker. A fixed
CLI batch could occupy the sole writer while it needed an offline account
update.

### What was wrong

The one-shot check recognized only a missing account observation. Scoped
conflicts, retained resident workers and global dispatch holds also require
reconciliation. The fixed CLI runner shared the live SDK wait.

### How it was fixed

Drain active and independently runnable work, including known timers, before
yielding the writer. Share the ticket classification across one-shot hosts.
Preserve queued blockers, submission evidence, clocks and dependencies. Let a
trusted SDK host choose an early return. Keep ordinary live owners open for
interventions.

### Design principle enforced or reconstructed

A host that needs offline evidence must let the operator supply it. Waiting for
evidence never proves an operation stopped.

### Verification

Reproduced both workspace stalls and a fixed CLI watchdog. Fifteen checks
passed across scoped and global holds, deadlines, known cooldowns, hard
coordinator exit, scripted search loss and account refresh. The independent
answer was reused exactly once after reopen.

<a id="fix-0299"></a>

## FIX-0299 — 2026-12-25 — Commit waiting-time clocks with the pause receipt

Status: implemented

Related history includes [FIX-0286](#fix-0286), [FIX-0295](#fix-0295).

### Problem

Five eligible seconds could become 130 when the owner stopped between saving a
live pause and signalling its dispatcher. Steps scheduled to become ready
during suspension also gained credit.

### What was wrong

The live driver updated a separate clock after committing the control. A paused
graph with prior service could reopen without a driver or first-step admission
clock.

### How it was fixed

Stage live and dormant unserved process clocks at the control boundary. The
fixed batch writes them with the control receipt. The workspace keeps later
step clocks inside the accepted turn and clears them for each successor.
Restore the matching ticket and display frozen credit even while paused.

### Design principle enforced or reconstructed

Persist the facts needed to honor a control in the transaction that
acknowledges it. A lost wake cannot change eligibility.

### Verification

Suppressed the dispatcher notification after durable pause for a mixed workflow
and a document-backed workspace. Both failed before the change. Twenty-five
focused checks passed afterward. The clock test covers the missed signal
deterministically, separately from the hard-exit crash tests.

<a id="fix-0300"></a>

## FIX-0300 — 2026-12-25 — Keep requested finish times visible through admission

Status: implemented

Related history includes [FIX-0285](#fix-0285), [FIX-0292](#fix-0292).

### Problem

Applying a finish target showed only the start or a generic Timed label. After
sending, a user could see the next wake time without seeing the requested
finish. An old workspace footer claimed shared quotas were unavailable even on
the managed monitor.

### What was wrong

The schedule dialog passed the complete request. The compact draft summary only
read release_at, the pending message omitted target_at and the host caveat
assumed direct execution.

### How it was fixed

Show the desired finish alone or together with the start and repeat count
before submission. Retain it on the open reply. Keep direct wording in direct
mode and distinguish configured quotas from possible outside consumption when
managed.

### Design principle enforced or reconstructed

Keep the requested target distinct from a wake event, a projected finish and a
hard expiry. Show it only where the user supplied it.

### Verification

A failing mobile browser assertion reproduced the omission. Both browser suites
ran with 54 passed and two known expected failures. In an isolated workspace
with a local model, a target without a start and a scheduled request both
retained the desired time across Send. Subscription and metered roles were
simulated.

<a id="fix-0301"></a>

## FIX-0301 — 2026-12-25 — Protect a scheduled call through its first route claim

Status: implemented

Related history includes [FIX-0296](#fix-0296), [FIX-0299](#fix-0299), [FIX-0300](#fix-0300).

### Problem

In a live three-account trial a Mid waiter took the protected subscription call
at the exact second a scheduled High turn became due. The reminder still met
its target but had to wait three minutes. A scheduled Top could lose the same
race.

### What was wrong

The forecast ended at the calendar release. A quota timer can wake an existing
ticket before the host activates the new graph. Aging can also put a routine
ticket first after both have been presented.

### How it was fixed

Bridge the first host polls for up to one second, then use the actual waiting
model ticket and its qualifications. Project demand only through the next 250
ms review. Replace the forecast with the provisional ledger claim on selection,
restoring it if OS residency must be deferred. Controls still invalidate demand
and the original cutoff never changes.

### Design principle enforced or reconstructed

Protect declared quota through the handoff to a real claim without promising a
device, extending authority or leaving a dependency in possession of quota
indefinitely.

### Verification

Three focused red checks passed for High, Top, pause, revocation and phase
timing. A deterministic workspace test woke the old waiter first and observed
the scheduled answer then the older answer after reset. Both accounts in the
field trial pointed to a single local model.

<a id="fix-0302"></a>

## FIX-0302 — 2026-12-25 — Separate quota review times from projected service

Status: implemented

Related history includes [FIX-0287](#fix-0287), [FIX-0292](#fix-0292), [FIX-0296](#fix-0296), [FIX-0300](#fix-0300), [FIX-0301](#fix-0301).

### Problem

Three competing requests all showed the same estimated start on a one-call
rolling window. One route showed a calendar reset several days away next to a
rolling limit which would regain its first call in minutes.

### What was wrong

The monitor copied the next event into the estimated start and recomputed fixed
renewal from the display clock. It had no immutable evidence for partial
rolling usage expiry.

### How it was fixed

Record decision-time facts about each rolling, fixed or calendar window
including protection and the earliest credible expiring debit. Suppress
uncertain rolling predictions. Show the next account check separately. Project
the first 16 quota waits in service order with earlier hypothetical charges and
single-lane occupancy, without granting an attempt or hiding likely misses.

### Design principle enforced or reconstructed

A time to recheck is distinct from a forecast. Reserve accounting and all
projections must leave provider evidence unchanged.

### Verification

A red three-way rolling case now predicts successive windows and marks a target
at risk. The offline mobile browser fixture distinguishes 0 of 1 available per
three minutes from 397 of 400 monthly calls. Seven focused checks passed
including stale, unsettled and partial usage. Future arrivals and multiple
steps can still move these estimates.

<a id="fix-0303"></a>

## FIX-0303 — 2026-12-25 — Test shared run limits before and after usage settlement

Status: implemented

Related history includes [FIX-0296](#fix-0296), [FIX-0301](#fix-0301).

### Problem

A workload qualification that expected two failed OS effects timed out waiting
for the second rejection while the first provider was deliberately blocked.

### What was wrong

Managed placement now waits outside the OS for an active reservation to settle
when the remaining run allowance might fit the next request. The original
direct test did not allow the first reply until the second request had failed.

### How it was fixed

Kept the original direct assertions and added a managed case checking the
pending reason, absence of a premature process, actual settlement and both
durable rejection reasons. No additional production behavior changed in this
test repair.

### Design principle enforced or reconstructed

Preserve the direct regression while testing admission at the layer that owns
it. A denied turn is not proof of an attempted effect.

### Verification

The managed check failed in the separate workload suite and in isolation. Both
modes now pass, including after restart. The full workload qualification had 20
passes with three existing test-report format warnings.

<a id="fix-0304"></a>

## FIX-0304 — 2026-12-25 — Reuse expiry arithmetic when projecting several waiting requests

Status: implemented

Related history includes [FIX-0302](#fix-0302).

### Problem

Projecting a busy rolling account ran for 32 ms with 1,000 past attempts and
roughly 240 ms with 10,000 in an isolated CPU trial.

### What was wrong

Each projected start rebuilt a historical usage list, including the same
inclusive provider observation, for every earlier contender and renewal.

### How it was fixed

Compute confirmed debit expiries and cumulative units once per account window
within a planning pass. Merge the small number of projected charges on demand.
Do not carry a projected balance over to a claim or provider send.

### Design principle enforced or reconstructed

Estimates can reuse immutable accounting evidence. Only the live OS can admit
an attempt.

### Verification

Across 6,552 deterministic rolling, fixed and calendar cases the projected wake
matched a full recount. With 256 waiting and 31 trials the 1,000 and 10,000
medians fell to 3.24 and 11.97 ms. Timing excludes provider and persistence
costs.

<a id="fix-0305"></a>

## FIX-0305 — 2026-12-25 — Distinguish cloud billing and time labels in the workspace

Status: implemented

Related history includes [FIX-0300](#fix-0300), [FIX-0302](#fix-0302).

### Problem

Two cloud choices had the same name even when one incurred usage charges. A
paused request lost its scheduled time, completed summaries appeared to finish
on submission, and one call's estimate resembled a whole workflow estimate.

### What was wrong

The legacy picker supplied only model and location. Summary text reused a
single timestamp and generic estimate labels without explaining which milestone
they measured.

### How it was fixed

Publish billing class in the scheduler catalog. Annotate named providers in the
picker and surface metered potential on Auto. Show scheduled start while
paused, label completed times and specify the step or call being estimated.

### Design principle enforced or reconstructed

Display information relevant to a spending decision before sending. Use the
stored event time and distinguish per-call evidence from objective success.

### Verification

Reproduced duplicate labels in a live three-route workspace and a browser
regression. The picker and existing workspace suite passed 55 checks with two
expected failures. A fresh tab after server restart showed the distinct
options, actual finish times and per-call labels. A separate queued revision
test captured the exact prior answer and file after a quota wait and restart.

<a id="fix-0306"></a>

## FIX-0306 — 2026-12-25 — Resume manual policies after losing a lease or activation receipt

Status: implemented

Related history includes [FIX-0278](#fix-0278), [FIX-0279](#fix-0279), [FIX-0299](#fix-0299).

### Problem

A grant could lose its lease after admission but before the OS guard. The owner
treated the untouched objective as failed. Waiting for a decision could hold
the queue indefinitely. A timed manual wait was lost across reopen and an
explicit policy with a false truth value could be silently replaced.

### What was wrong

The admission callback raised a generic runtime error. Liveness checks and the
policy default did not distinguish lost authority from a program failure or a
missing argument. Wait deadlines lived only in memory.

### How it was fixed

Treat expired leases and failed publication as unavailable. Recheck liveness at
the final start guard. Requeue revoked, unsent work while active grants drain.
Store the per-process not-before value atomically with its receipt and policy
state. Supply a default policy only for None.

### Design principle enforced or reconstructed

Loss of policy ownership must never grant a new effect or manufacture an
application result. Restore operator intent with the original deadlines and
pins.

### Verification

Five initial failures reproduced on isolated host programs. The final port,
policy and inbox run passed 46 cases including active siblings, a delayed guard
check, a lost acknowledgement and a false-valued custom policy.

<a id="fix-0307"></a>

## FIX-0307 — 2026-12-25 — Present older Top contenders when provider access returns

Status: implemented

Related history includes [FIX-0286](#fix-0286), [FIX-0294](#fix-0294), [FIX-0301](#fix-0301).

### Problem

A previously deferred scheduled Top could lose the first grant at account
recovery to a later promotion. Six older requests all ran behind the seventh in
a single-worker trial.

### What was wrong

The workspace only prepared a blocked representative for pool or concurrency
waits. An account observation or rolling reset could wake existing tickets
before the calendar had presented the older contenders.

### How it was fixed

Stage the oldest Top heads per blocked pool and account up to actual worker and
slot limits. Replenish on their first start even while earlier drivers collect
results. A staged request can become claimed sooner, but the OS still controls
quota and the physical send.

### Design principle enforced or reconstructed

Releasing a resource should admit the oldest eligible synchronous work,
including after a restart.

### Verification

Both account-observation and rolling-window regressions initially inverted the
order. A two-worker probe exposed a second inversion during replenishment. The
final isolated policy, admission and resilience subset passed 44 cases. Two MCP
cases were excluded in that subset.

<a id="fix-0308"></a>

## FIX-0308 — 2026-12-25 — Replace scheduled quota forecasts with actual and projected claims

Status: implemented

Related history includes [FIX-0287](#fix-0287), [FIX-0296](#fix-0296), [FIX-0301](#fix-0301), [FIX-0302](#fix-0302).

### Problem

A waiting High request could appear twice in the forecast. A provisional claim
could leave its earlier forecast on an unused account. Both cases could cause
premature metered dispatch. Conversely, two pinned peers waiting for successive
resets could appear to fit in one.

### What was wrong

Projected charges, protected forecast entries and plan invalidation tracked
different stages of one process. The cost decision and monitor simulated
preceding waiters differently and compared single bindings instead of their
shared account.

### How it was fixed

Exclude an already projected process before applying protection caps. Drop a
claimed process from this pass’s forecast. Reuse the same fit calculation for
predictions and costs, grouping demand constrained to the same account. Cache
equivalent placements and continue from their most recent valid start.

### Design principle enforced or reconstructed

A forecast is advisory. Count a request once, preserve distinct siblings, and
consider all accounts and windows before choosing a paid route.

### Verification

Seven initial red cases plus additional overlapping and deep-queue checks
passed. A 256-ticket isolated trial with one call per minute correctly
identified 128 flexible requests needing overflow with a 20-minute target.
Distinct combinations beyond 16 placements remain approximate.

<a id="fix-0309"></a>

## FIX-0309 — 2026-12-25 — Index confirmed usage independently of unresolved operations

Status: implemented

Related history includes [FIX-0280](#fix-0280), [FIX-0282](#fix-0282), [FIX-0304](#fix-0304).

### Problem

Even after reusing projected expirations, every decision scanned 1,000
previously confirmed attempts after two more calls. A 10,000-entry projected
pass took roughly 12 ms.

### What was wrong

Usage, samples, failures and all quota windows were rebuilt from the entire
handoff ledger at each decision, claim and transport check.

### How it was fixed

Rebuild derived indexes from retained receipts. Insert confirmed charges by
start time and maintain token prefix sums. Fold health by finish time, track
recent durations by binding and overlay every live claim and outstanding
operation separately. Late outcomes repair the relevant indexes. The durable
journal is unchanged.

### Design principle enforced or reconstructed

Accounting cannot become stale to meet latency goals. Only confirmed receipts
can leave the live set. Always recheck physical limits before handoff.

### Verification

An isolated field-read regression failed at 1,012 objects and now passes below
100. Compared 55,800 values with the prior full arithmetic, including
out-of-order receipts, budgets and mixed quota windows. Corrected a
fixed-window estimate label discrepancy before the final comparison. First warm
10,000-entry projected median was 2.38 ms. Initial reconstruction still costs
time. The routing and transport subset passed 99 cases.

<a id="fix-0310"></a>

## FIX-0310 — 2026-12-25 — Project contention after reset for distinct prompts and multiple slots

Status: implemented

Related history includes [FIX-0308](#fix-0308), [FIX-0309](#fix-0309).

### Problem

A subscription renewal could appear to cover more than its quota when prompt
lengths or soft targets varied. A two-slot service also appeared able to start
five calls at once.

### What was wrong

Forecast reuse compared complete wishes rather than the actual resource demand.
A reset did not account for all simultaneous users of a multi-slot device or
account.

### How it was fixed

Share a prior fit only for the same placement, timing, protected eligibility
and charge shape. Include each active projection until every relevant window
and slot has cleared. Count occupied intervals per account and pool and recheck
quota at each new opening. Share only invariant exclusion evidence and
materialize a durable attempt only at a real grant.

### Design principle enforced or reconstructed

A quota renewal affects a particular allowance. It cannot add physical
capacity. A projection is not a grant.

### Verification

The three prompt variants and both contention cases failed before the fixes. At
one, two and four calls per reset, distinct prompt sizes now share the same
request limits. Two slots start five projected calls at 10, 10, 14, 14 and 18
seconds. A 256-request mixed case dropped from 144 to about 16 ms of CPU per
pass on this host. Deep heterogeneous queues remain estimates.

<a id="fix-0311"></a>

## FIX-0311 — 2026-12-25 — Recover indexes at startup and check changed keys between queue polls

Status: implemented

Related history includes [FIX-0309](#fix-0309), [FIX-0278](#fix-0278).

### Problem

A newly reopened coordinator could spend almost half a second rebuilding a
usage index in its first placement. The queue poll itself reread 10,000
completed operations even for a blocked request.

### What was wrong

Deferred initialization and full-journal scans moved recovery work onto each
scheduling path. Batch and workspace state have different ownership markers.

### How it was fixed

During startup rebuild the confirmed usage index and check every unresolved
handoff. On the built-in coordinator connection track new or updated effect,
call and control row names in temporary storage. Read their current states.
Fall back to full checks on a hold, external write or unavailable index. The
existing kernel guard always reads authoritative evidence. Workspace owners
require a current process activation while the dispatcher is installed, without
converting the shared state to a batch.

### Design principle enforced or reconstructed

Recovery hints must roll back with the changes they describe. They cannot grant
authority or free uncertain resources. Keep removable policy out of the
persistent schema.

### Verification

The synthetic warm poll over 10,000 completed effects fell from about 34 ms to
0.11 ms median. The first poll after bulk additions can still take tens of
milliseconds. Restoring 10,000 attempts took about 534 ms at startup. Checks
cover rollbacks in either direction, a second connection, rebuilding, the OS
guard and managed workspace admission. The focused groups passed 89 and 80
tests respectively with overlap.

<a id="fix-0312"></a>

## FIX-0312 — 2026-12-25 — Wait for a credible prepaid release before buying overflow service

Status: implemented

Related history includes [FIX-0308](#fix-0308), [FIX-0310](#fix-0310).

### Problem

An ordinary request used a paid alternative while a live driver was about to
release a free slot. Several requests with a common alternative could all plan
to use the same future unit.

### What was wrong

The first planner excluded every currently busy route from cost projections. It
treated paid overflow as an additional free alternative when counting earlier
competitors.

### How it was fixed

Include estimated end times only for active claims with live owners. Ignore
overruns as release evidence. Charge each handoff once. Re-evaluate all windows
and shared slots for a later start. Account for earlier requests that can meet
their own target only by waiting on this unmetered account or using a paid
provider. Leave timely overflow available when a target or cutoff does not fit.

### Design principle enforced or reconstructed

A forecast can justify waiting. It cannot release a physical claim. Use
spending authority only subject to the original restrictions and time windows.

### Verification

Seven failures reproduced. All twelve focused projections and 120 routing tests
passed. Two independent scripted HTTP peers received two free calls and one
urgent paid call in the expected order. All four loopback transport tests
passed. This measured simulated cost and scripted service time. No external
account was charged.

<a id="fix-0313"></a>

## FIX-0313 — 2026-12-25 — Plan prepaid starts across shared accounts, hosts and workers

Status: implemented

Related history includes [FIX-0310](#fix-0310), [FIX-0312](#fix-0312).

### Problem

Two accounts could each promise a request the same device. Two devices could
promise service with only one worker. A late paid route could win even if the
prepaid answer would finish earlier.

### What was wrong

Projection booked waits per account without a joint timeline for co-resident
work. A free route lacking a credible release could dilute another request’s
demand. Immediate paid service could win solely because another candidate
missed its target.

### How it was fixed

Place earlier waiters on a common timeline in service order. Track occupied
pools, accounts and workers, the exclusive probe for a stale account and
original restrictions. Prefer an affordable timely route, then compare credible
completion times when all options are late. Expose the account check and the
estimated start separately.

### Design principle enforced or reconstructed

Only a feasible alternative relieves contention. Simulate grants against the
same resource limits that must hold at actual admission.

### Verification

Six shared-capacity failures preceded 19 focused passes. Four late-route
failures preceded five passes. Three worker or cooldown regressions preceded
six passes. The larger related group passed 154 tests. A separate seeded probe
covered 7,200 occupancy cases and 3,024 hold and deadline combinations. These
use synthetic service times.

<a id="fix-0314"></a>

## FIX-0314 — 2026-12-25 — Recover polling after temporary schema loss and fail closed on interrupted activation

Status: implemented

Related history includes [FIX-0311](#fix-0311).

### Problem

An interrupted opening could leave a workspace without its activation guard. A
dropped connection-local trigger could hide a new hold, and a surviving trigger
could reference a missing table.

### What was wrong

The polling shortcut checked for dirty keys without first confirming that the
hint-producing schema still existed. An early workspace open error could
interrupt guard installation.

### How it was fixed

Compare the temporary schema revision at each check and abandon the hints on a
mismatch. Remove surviving temporary objects before returning to full checks.
Install the workspace start guard even if opening the kernel fails before the
dispatcher can attach.

### Design principle enforced or reconstructed

An optimization is disposable. Actual authority remains in the journal and the
OS must verify the current activation.

### Verification

Three temporary-schema and two startup failures were reproduced. Twenty focused
tests passed. An independent probe used 2,000 changes and 400 savepoint
outcomes. Five process exits during direct-to-managed handover left two
uncertain calls without resubmission and recovered three answers using two
calls each. Polling cannot cover arbitrary external schema edits between
checks.

<a id="fix-0315"></a>

## FIX-0315 — 2026-12-25 — Retain short service gaps and earlier renewals in deep queues

Status: implemented

Related history includes [FIX-0310](#fix-0310), [FIX-0313](#fix-0313).

### Problem

A 256-item queue with different prompt sizes took about 727 ms of CPU time to
project. Delaying a long call past a reservation did not prove that a shorter
successor could not fit before it.

### What was wrong

Earlier reuse keyed on call duration. A naive bound on the next start missed
gaps and a second bound could skip the expiry of a scheduled debit ahead of an
ordinary quota renewal.

### How it was fixed

Reuse only the interval already ruled out for later calls, leaving a gap before
an intervening start available to shorter calls. Check the end of temporary
protection as well as the next account renewal.

### Design principle enforced or reconstructed

Reusing a projected decision requires a lower bound that is valid for the next
request. Test against a full calculation as well as individual examples.

### Verification

A 100-item regression hit 5,150 checks. Seven targeted checks passed after the
change. The mixed 256-item fixture then took a median 18.627 ms with 128
expected overflow choices. A seeded differential case exposed an expected
second 78 wake incorrectly delayed to 118. After fixing that case, the
10,000-queue comparison matched 199,049 decisions and 87,367 projected slots,
including reversed lookups. These are local CPU measurements.

<a id="fix-0316"></a>

## FIX-0316 — 2026-12-25 — Keep projected renewals and route pressure independent of lookup order

Status: implemented

Related history includes [FIX-0313](#fix-0313), [FIX-0315](#fix-0315).

### Problem

Some future debits appeared to expire before the account could serve the job. A
flexible waiter competing with a pinned neighbor could be predicted on a
different route when inspected out of order.

### What was wrong

Projections charged at scheduled release even during a longer cooldown or
competing window. The first pass did not use all the same candidate rankings as
final selection. A distant reservation on a different account also defeated
reuse for unrelated placements.

### How it was fixed

Shift forecast debits to the first credible grant across the account’s windows
and drop a projection past its cutoff. Reuse immutable candidate ranks in
forward service order. Locate intervening starts with a binary search when
bounding a later placement.

### Design principle enforced or reconstructed

Inspecting a queue must leave the forecast independent of which row is viewed
first. An impossible grant cannot consume an advisory unit.

### Verification

Two failures in a 423-test run expanded to five with cooldown and multi-window
cases. All eight focused tests passed. Three route-pressure failures preceded
eleven passes and 138 routing passes. The extra-account 100-item case
originally needed 5,150 checks. Six focused checks passed, and the 128-item
projection fell from roughly 193–229 ms to 16–17 ms locally. A further 12,000
synthetic queues matched full recomputation and reversed lookups on 241,285
decisions and 106,078 slots.

<a id="fix-0317"></a>

## FIX-0317 — 2026-12-25 — Separate pending Top requests and explain follow-up delays

Status: implemented

Related history includes [FIX-0289](#fix-0289), [FIX-0290](#fix-0290), [FIX-0292](#fix-0292), [FIX-0305](#fix-0305).

### Problem

A second promotion could be ignored while an earlier control was still in
transit. In a live queue, a dependent turn appeared to be missing minutes of
waiting. Testers also expected files from a previous exchange to remain
attached.

### What was wrong

One pending flag serialized unrelated actions. Step wait starts when a step
becomes ready, so it excludes the earlier answer. The composer did not explain
what carrying context included.

### How it was fixed

Allow independent control requests. Send each Top intent and use the latest
action for feedback. Preserve confirmation of the original Send. Show the
pending reply interval separately and distinguish the last route decision from
current delay. Explain that files need reattaching. Name the independent action
Separate chat.

### Design principle enforced or reconstructed

Report user-visible waiting intervals with their actual boundaries. Keep
promotion tied to an accepted chat even when acknowledgments overlap.

### Verification

Four delayed JavaScript controls and two Chromium cases reproduced a lost
second promotion. The repeated command and handover checks passed, along with
eight browser checks, five context checks and four dependency cases. In three
real user scenarios all three Top questions were answered correctly in 8–29
seconds. Two of the three file revisions needed correction for answer quality.

<a id="fix-0318"></a>

## FIX-0318 — 2026-12-25 — Isolate accepted workspace data and inherit prior restrictions

Status: implemented

Related history includes [FIX-0285](#fix-0285), [FIX-0292](#fix-0292), [FIX-0317](#fix-0317).

### Problem

A caller reusing its document or workspace mapping could silently change
scheduled work. Mutating a returned chat object could change a model selection.
A follow-up on a restricted custom reply could be routed to a project-only
provider. A workspace could still be present on a public-search request.

### What was wrong

Mutable nested data crossed the acceptance and response boundaries. The route
label accounted for the new request without the restrictions of the prior
input, artifact or workspace.

### How it was fixed

Detach documents, workspace pins, returned managed views and accepted results.
Verify a previous reply against the host scope, retained artifact and bytes
before delivery. Combine the relevant classifications for preview, readiness
and routing. Reject public search with a workspace and clear the draft option
on selection.

### Design principle enforced or reconstructed

Deferred execution must consume the accepted data and preserve its
restrictions. A view must not give its reader mutable access to the queue.

### Verification

Reproduced two chats reading the same changed text, two workspace pins reading
the newer revision, modified returned model data, and a restricted answer
passed to a simulated project-only destination. A 29-test group and a 19-test
group passed with overlap. Checks include malformed, missing and foreign
artifacts, same filenames across restart and separate public and private
scripted transports. Three additional workspace classification checks and one
Chromium public-search case passed. All probes used synthetic data.

<a id="fix-0319"></a>

## FIX-0319 — 2026-12-25 — Publish batch progress together and detach live receipts

Status: implemented

Related history includes [FIX-0295](#fix-0295), [FIX-0299](#fix-0299), [FIX-0318](#fix-0318).

### Problem

A reader could see only part of a progress update. Position-only changes added
dozens of synchronous commits under load. Editing a returned dependency list
could also change the accepted work.

### What was wrong

Each observation wrote a separate transaction and live SDK responses shared
nested objects with the in-memory owner.

### How it was fixed

Publish changed process observations in one synchronous transaction per poll,
preserving individual events and updating the live view only after commit. Deep
copy nested receipt fields. Claims, controls and completion retain distinct
commits.

### Design principle enforced or reconstructed

An observer receives a coherent view without the ability to change accepted
work. Keep persistence settings and safety-critical commit boundaries intact.

### Verification

Three regressions failed before the change and passed afterward, including
failure during the second write with an independent reader. The wider group
passed 57 checks. With four scripted routes, observed throughput changed from
2.63 to 2.95 completions per second in successive short trials. No two-second
Top target was met at this stage. The timing includes variable local disk
latency.

<a id="fix-0320"></a>

## FIX-0320 — 2026-12-25 — Let a Top graph present its next step or publish its result

Status: implemented

Related history includes [FIX-0294](#fix-0294), [FIX-0307](#fix-0307), [FIX-0319](#fix-0319).

### Problem

A lower-priority step could consume an available worker as an already claimed
Top turn was preparing its first model request. Synchronous setup for other
calls could delay publication after a Top reply.

### What was wrong

Policy sees only presented tickets. Callback work between an application claim
and its first ticket and between a completed model call and its durable result
did not have an opportunity to run. A timer started while all workers were
occupied could expire before the first contested grant.

### How it was fixed

On the default policy, offer a Top callback up to 50 ms beginning when an
ordinary grant could take a worker. End the wait on the next ticket, removal,
cancellation, pause or timeout. Keep other ready Top work eligible. Do not hold
a worker or provider reservation. Preserve the original send cutoff.

### Design principle enforced or reconstructed

Make a safe return to the caller part of responsiveness. Bound the delay even
if an adapter never yields its next step.

### Verification

Two graph-boundary regressions and a second loaded timing case reproduced. All
eight focused checks passed. Six contended trials gave all 24 Top requests the
next slot and published seven within two seconds. Eight isolated trials gave
all 32 Top requests the next slot, with 19 on time and all 96 routine targets
met. Median decision time was 0.95 ms in the isolated trials. Scripted
transports and local journals cannot guarantee provider or end-to-end latency.

<a id="fix-0321"></a>

## FIX-0321 — 2026-12-25 — Rotate peers when a completed step releases parallel branches

Status: implemented

Related history includes [FIX-0294](#fix-0294).

### Problem

A workflow arriving alongside another thread shared two workers fairly until a
preceding seed step released a fork. Both first grants then went to branches
from one submission.

### What was wrong

Every new branch appeared to be the sequential continuation of the seed. All
siblings received the same completion bonus before rotation grouped the
candidates.

### How it was fixed

Count ready branches by agent and original sequence. Apply the sequential bonus
only to a single continuation. Reuse each score when ordering and rotating the
resulting tiers. Keep Top in its own FCFS order.

### Design principle enforced or reconstructed

A fork must not multiply a sequential credit. Give independent agents and each
agent’s threads the opportunity to progress.

### Verification

Three regressions failed before the fix. Twenty-six focused cases passed,
including pause and handover. A six-branch seeded fork received one of the
first two grants alongside an eligible peer for both the same and a different
agent. A 7,200-grant simulation with 360 Top offers gave each of 21 recurring
threads at least 18 turns. Sustained Top saturation remains an exception.

<a id="fix-0322"></a>

## FIX-0322 — 2026-12-25 — Choose a permitted OS process role for pure calculations

Status: implemented

Related history includes [FIX-0291](#fix-0291), [FIX-0321](#fix-0321).

### Problem

A cloud-only placement policy allowed a model call but rejected its pure join
when the first configured role was local. A later correction of an alias-only
program also failed.

### What was wrong

Process registration unconditionally chose the first role. The original config
used for new submissions did not include aliases installed at kernel startup.

### How it was fixed

Select the first valid configured or generated role allowed by the OS
destination and location policy. Reject new unregistrable host steps at
validation. Preserve existing process specifications. Local calculation does
not require provider quota or a new inference call.

### Design principle enforced or reconstructed

The OS still verifies placement at registration. A calculation should neither
spend inference budget nor depend on the accidental order of incompatible role
names.

### Verification

Five of six new cases initially failed. The focused workflow tests passed,
followed by 23 tests covering the cloud-only policy in both orders, invalid
role names, zero allowance, a generated route alias, correction, live addition
and reopen. All providers were scripted.

<a id="fix-0323"></a>

## FIX-0323 — 2026-12-25 — Propagate known prerequisite classifications before batch dispatch

Status: implemented

Related history includes [FIX-0318](#fix-0318), [FIX-0322](#fix-0322).

### Problem

Preview proposed a project-only model for a child of a restricted prerequisite.
A narrower forecast could also protect the wrong account. Applying a stricter
check on reopen could strand unrelated work.

### What was wrong

Dependency artifacts were correctly reclassified at execution but the planner
saw only the child declaration. Previously accepted receipts could predate this
extra validation.

### How it was fixed

Propagate minimum classifications in dependency order, including through pure
computations. Apply them to route qualification, live additions, corrections
and scheduled forecasts. Rebuild added rows in acceptance order. After
validating the exact launch pin, keep previously accepted identities when
updated dependency preflight would reject a route. Require current
authorization at every new dispatch.

### Design principle enforced or reconstructed

Use the strongest known restrictions early and recheck actual artifacts late.
Retaining an accepted identity cannot confer a route grant.

### Verification

Preview initially accepted an incompatible pinned child and its join. The
corrected test covers repeated rows, a forward reference, a live addition, a
correction and a reopen. An earlier-policy fixture then reproduced an entire
batch refusing to reopen. Three targeted cases passed after compatibility
handling. Across two reopens the incompatible model made zero calls and the
independent row received exactly one reply.

<a id="fix-0324"></a>

## FIX-0324 — 2026-12-25 — Limit setup latency in large batches without hiding eligible work

Status: implemented

Related history includes [FIX-0316](#fix-0316), [FIX-0320](#fix-0320), [FIX-0321](#fix-0321).

### Problem

Starting all graph drivers at once blocked an interactive admission callback
for 6.28 seconds at 128 rows. A simple fixed cap let an unready step or an
occupied provider obscure an older eligible Top. An agent joining four parallel
workflows received grant 14 of 21.

### What was wrong

Driver construction ran before process selection. A count of active drivers
could not express step release times, agent service, a compute-first workflow,
or the number of older requests that could fill the next workers. Time spent
waiting for setup was lost.

### How it was fixed

Compare the first eligible roots with already presented steps, projecting the
active agents' turns. Limit each wave and allow additional candidates for the
next winners and independent paths. Keep unclaimed work editable. Publish
deferred eligibility with progress and commit pause clocks with control
receipts. An alternate policy sees all presented steps.

### Design principle enforced or reconstructed

Optimize startup without making driver construction the final arbiter of grant
order or resource ownership. The OS and router still check each real ticket.

### Verification

Reproduced eager setup, late service, reversed promotions, step-window
ordering, hidden step targets and multi-worker inversion. The focused batch and
recovery run passed 26 checks. The 128-row scripted live callback took 183 ms
beyond its planned wake after the change. Two pauses around a future release
earned exactly five seconds and a rolled-back poll launched nothing. Times
depend on local storage. No provider was benchmarked here.

<a id="fix-0325"></a>

## FIX-0325 — 2026-12-25 — Honor earlier Top starts across promotion and recovery

Status: implemented

Related history includes [FIX-0320](#fix-0320), [FIX-0324](#fix-0324).

### Problem

An available account could serve a later promotion while the earlier Top had no
driver. After a process exit, an already paid model's blocked route could also
delay a workflow whose next operation was a local calculation.

### What was wrong

Initial phase hints were reused after a claim. A batch poll could run after
dispatch, and setup on disk could outlast the group timer. The callback window
only recognized competition from lower tiers.

### How it was fixed

Reopen claimed rows from their journaled state. Signal ready Top submissions
and promotions immediately. Give an earlier Top start a bounded callback
against younger Top requests at the point of competition. A returning result
still yields to any ready Top. Preserve cutoffs, idle workers for independent
ready work after the window, and immediate cancellation.

### Design principle enforced or reconstructed

A saved commitment and its arrival order survive ownership changes. A committed
reply remains sufficient to continue even if the original destination becomes
unavailable.

### Verification

A real child exited without cleanup after saving the first reply. Disk-backed
recovery first served the later request. With the fix two reopens served both
tasks in order and observed one loopback call in total. Simultaneous promotions
and account refresh first reversed service. All 24 checks across six repeated
runs passed, including immediate and held release. A stalled driver can still
miss its bounded preparation opportunity.

<a id="fix-0326"></a>

## FIX-0326 — 2026-12-25 — Clarify scheduled starts and running steps without a forecast

Status: implemented

Related history includes [FIX-0302](#fix-0302), [FIX-0305](#fix-0305), [FIX-0317](#fix-0317).

### Problem

A broadcast producer needed a reply by airtime. The reminder could start at
airtime and still meet a later target. Monitoring repeated the scheduled label
and a film festival operator lost the displayed estimate during a long model
call.

### What was wrong

The time fields alone did not explain the preparation interval. The heading
reused a status and date label. The view treated a suppressed prediction like
an empty field even during active work.

### How it was fixed

Explain the earliest possible start and the need for lead time in the schedule
dialog. Show the scheduled heading once. Show a running indicator in place of
an unknown finish time while active and remove it on completion.

### Design principle enforced or reconstructed

A start is permission to begin. A desired finish is a soft target. Show when an
estimate is no longer available without inventing a time or suggesting a retry.

### Verification

Reproduced the duplicate word and missing guidance in Chromium. Checked a
refreshed live workspace with three scheduled tasks and verified the dialog. A
controlled clock change reproduced the missing overrun label. Chromium then
passed the timing transition through completion with one actual handoff.

<a id="fix-0327"></a>

## FIX-0327 — 2026-12-25 — Commit one preparation pass before starting batch drivers

Status: implemented

Related history includes [FIX-0319](#fix-0319), [FIX-0324](#fix-0324), [FIX-0325](#fix-0325).

### Problem

Failure on the second claim left a driver for the first row. A failed
observation poll left the dispatcher available while its SDK context remained
open.

### What was wrong

Each driver could start as soon as its individual claim committed. An exception
stopped the batch loop without withdrawing its existing queue of grants.

### How it was fixed

Group claims with the poll observations, keep per-row journal events and
publish the new rows in memory after commit. A failed owner closes admission
and withdraws future grants before returning the exception. Already running
drivers can still collect their replies.

### Design principle enforced or reconstructed

An interrupted launch pass must not orphan active drivers. Only a committed
claim may start work. Closing the host, releasing physical resources and
accepting an answer are distinct transitions.

### Verification

Two failing fault injections passed after the change. Interrupting the second
claim preserved three unclaimed rows with no driver. A later progress failure
drained one running calculation, queued its peer and ran that peer once after
reopen. The batch, inbox, workflow and port suites passed 113 checks together.

<a id="fix-0328"></a>

## FIX-0328 — 2026-12-25 — Preserve published answers and expose batch cleanup failures

Status: implemented

Related history includes [FIX-0295](#fix-0295), [FIX-0319](#fix-0319), [FIX-0327](#fix-0327).

### Problem

An interrupted final write could overwrite a completed result with a failure.
Batch wait could also report success with an invocation cleanup still running.

### What was wrong

The application exception handler also caught errors publishing a successful
result. The last registered objective left the loop before its cleanup
finished.

### How it was fixed

Handle publication separately. Report the first driver or journal fault through
the batch owner, keep existing receipts and wait for cleanup of the last
drivers. Serve committed answers as soon as their own writes finish.

### Design principle enforced or reconstructed

A failed acknowledgement does not revoke a confirmed result. Replay needs
durable evidence and must never manufacture replacement credit.

### Verification

Interrupted both sides of a terminal write with a one-call budget. Each
recovered the result through two reopens and sent one model request in total. A
forced cleanup error reached wait while the saved answer was already readable.
A reopen returned the same answer without running the program again.

<a id="fix-0329"></a>

## FIX-0329 — 2026-12-25 — Fence waiting grants and unsent calls when a coordinator stops

Status: implemented

Related history includes [FIX-0278](#fix-0278), [FIX-0282](#fix-0282), [FIX-0314](#fix-0314), [FIX-0327](#fix-0327).

### Problem

An account update could start a waiting chat after a fatal workspace journal
error. Model retries and a tool call following discovery could still cross the
provider boundary after controller failure.

### What was wrong

The workspace admission loop had stopped. Prepared tickets, the broker and
retry machinery could progress on their own wakeups.

### How it was fixed

Propagate the host error to its dispatcher. Consult controller availability
before a model handoff and before a fresh capability call. Keep the existing
delivery, session cleanup and hold checks for a call already made.

### Design principle enforced or reconstructed

A failed controller cannot authorize a new transfer. A transfer made under a
previous grant still needs settlement.

### Verification

A scripted account refresh reproduced fresh calls after errors during admission
and result publication. After the repair each chat sent once across reopen. A
temporary failure, a truncated response and an interrupted tool discovery no
longer produced a new handoff. Success controls kept their original model and
tool replies. These are simulated transports.

<a id="fix-0330"></a>

## FIX-0330 — 2026-12-25 — Honor a second interrupt during standalone workspace drain

Status: implemented

Related history includes [FIX-0275](#fix-0275), [FIX-0293](#fix-0293), [FIX-0298](#fix-0298).

### Problem

Repeated Ctrl+C did not interrupt a long-running headless call. The server and
standalone runner behaved differently at shutdown.

### What was wrong

Both signals only set the same stop event, even after the service loop had
already moved to its blocking close.

### How it was fixed

The runner remembers a second interrupt, stops queue promotion before
cancelling and requests force_stop only once. Restore the previous signal
handlers and tolerate a coordinator that already closed during the request.

### Design principle enforced or reconstructed

An operator may stop the driver. The kernel still owns any unconfirmed physical
operation. Multiple interrupts must not interrupt the recording of a hold.

### Verification

An isolated runner with two actual interrupts originally required an
independent watchdog. The retest initiated one force request and preserved a
single interrupted operation for reconciliation. Scripted runner tests exercise
both modes, graceful and forced exit, repeated signals and early or late
delivery. No service was installed.

<a id="fix-0331"></a>

## FIX-0331 — 2026-12-25 — Allow independent calculations and models past a blocked tool pool

Status: implemented

Related history includes [FIX-0283](#fix-0283), [FIX-0286](#fix-0286), [FIX-0324](#fix-0324).

### Problem

A parked reader and tickets behind its occupied pool could conceal a runnable
model or calculation on a free worker. The independent call could expire before
it was offered to the scheduler.

### What was wrong

The calendar counted all outstanding graphs against its setup limit. Batch
preparation treated a waiting tool as another local calculation.

### How it was fixed

Recognize the parked reader and tool waiters when admitting a bounded number of
independent workspace turns. Keep the search wave bounded. In a batch, track
the specific pool separately from a host step or model route. Preserve the OS
checks for residency and a returning reader.

### Design principle enforced or reconstructed

A broker permit and a worker are separate resources. An independent ready step
can use a free worker only until an eligible checkpoint releases it.

### Verification

A held scripted peer reproduced the missed start in the calendar. The separate
batch test failed for a host calculation and passed for an independent model.
Both now run before the first tool release. Four lookups complete and the
workers return. An interrupted read with retained ownership and an independent
worker is covered separately. The admission, parking, runner and calendar files
passed 72 checks.

<a id="fix-0332"></a>

## FIX-0332 — 2026-12-25 — Account for real slot openings and overlapping forecast reservations

Status: implemented

Related history includes [FIX-0308](#fix-0308), [FIX-0313](#fix-0313), [FIX-0316](#fix-0316).

### Problem

An impossible scheduled token charge could displace an affordable smaller
request onto metered service. A prepared ticket could protect two accounts
after placement. A forecast could age out a rolling debit before the worker or
account was free.

### What was wrong

The accounting view lacked a lower bound on credible start for a subset of
protected tasks. Projections considered earlier debit ownership only on the
current account. Lowering concurrency while calls were in flight could require
more than one release.

### How it was fixed

For token windows, use settled evidence to rule out a larger debit that cannot
start in its window. Retain a feasible alias. In projections, account for the
earliest credible worker, account and device openings. Retire only the prepared
step on alternative accounts when its projected grant occurs. Recheck quota at
that point and at physical handoff.

### Design principle enforced or reconstructed

Projections can guide a decision to wait or pay. A forecast cannot spend quota,
release an in-flight slot or override a protected sibling.

### Verification

All 147 routing and validation checks passed, including 12 cases with weekly or
monthly limits, partial use, rolling charges and reduced concurrency. Scripted
model handoffs stayed on the eligible prepaid alias. Across 15,000 mixed
synthetic queues, the indexed implementation matched full placement recount and
reversed lookups for 300,665 decisions and 41,511 projected calls. No live
subscription or metered service was used.

<a id="fix-0333"></a>

## FIX-0333 — 2026-12-25 — Limit competing setup during Top reply publication by remaining slack

Status: implemented

Related history includes [FIX-0320](#fix-0320), [FIX-0326](#fix-0326).

### Problem

An ordinary step could begin costly synchronous setup while a just-returned Top
reply was still being saved. Extending the delay for every step could in turn
cause a short competing objective to miss its own target.

### What was wrong

The 50 ms bound covered both initial preparation and journaling a reply, even
when several Top calls returned together. Time to deliver a reply could include
the next request’s synchronous setup.

### How it was fixed

Keep 50 ms for startup. Allow a returning Top reply up to 160 ms against
ordinary requests with room for their estimated service. Measure both bounds
from the original contention, keep the shorter one when the current step is
tight and never delay a ready Top for a returning reply. Preserve send guards
and release on graph progress.

### Design principle enforced or reconstructed

Protect delivery of the result as well as dispatch. Keep the opportunity to
publish bounded, especially if an adapter stalls or another step has a time
target.

### Verification

Two regression cases failed before repair and 15 focused cases passed
afterward. In eight four-provider scripted trials before and after, 16 then 24
of 32 Top receipts met a two-second soft target. All 96 routine receipts met
their targets both times. With a deliberately stalled publisher and a 120 ms
competing target, all six peers finished on time and all six missed with an
unconditional extension. These are local timing observations, not deadline
guarantees.

<a id="fix-0334"></a>

## FIX-0334 — 2026-12-25 — Keep the selected priority and series cancellation scope visible in chat

Status: implemented

Related history includes [FIX-0326](#fix-0326).

### Problem

An automatic turn could appear as Mid in chat and then change to Low while the
user's selection still said Auto. A series withdrawn before the first
occurrence kept a transcript showing occurrence 1 of 2 without saying what
happened to the second.

### What was wrong

The chat badge displayed only the level computed by the policy. The series
transcript showed an occurrence count and omitted the saved decision to stop
future occurrences.

### How it was fixed

Show both Auto and its effective level in one badge. For an early cancelled
occurrence, show whether the action affected the current occurrence alone or
cancelled the series. Use the stored disposition in chat and monitoring so the
answer survives a refresh.

### Design principle enforced or reconstructed

Use explicit selection and action scope when the displayed outcome could have
more than one meaning. Retain the original count.

### Verification

Three independent desk reviewers noticed both ambiguities. Two Chromium checks
failed on the old labels. They and a third case distinguishing a single
withdrawal from the whole series passed after repair. Browser reload confirmed
Auto → Low and Series cancelled on existing turns. Two early withdrawals
retained zero calls past their first planned start.

<a id="fix-0335"></a>

## FIX-0335 — 2026-12-25 — Support recurring shift intervals and preview later starts

Status: implemented

Related history includes [FIX-0284](#fix-0284), [FIX-0326](#fix-0326), [FIX-0334](#fix-0334).

### Problem

A release coordinator could schedule a daily reminder but could not cover
consecutive eight-hour shifts without submitting separate series. A preview
with one hour of wall time could look like an expiry before the second shift.

### What was wrong

Calendar rules advanced dates in a named time zone and offered no fixed elapsed
duration. The preview displayed one expiry and omitted subsequent starts.

### How it was fixed

Add a bounded custom interval in hours or minutes, stored as 1 to 1,440 whole
minutes, to workspace schedules. Use elapsed UTC time between planned starts
and integer division for catch-up. Keep wall-time calendar rules for Daily and
longer repeats. Preview the current occurrence and following and final starts
using the same logic as activation. Preserve count, files and relative limits.

### Design principle enforced or reconstructed

An interval and a local calendar rule have different clock semantics. State
both clearly. Preview, recovery and steady-state delivery must agree.

### Verification

Eight new clock-change cases failed before implementation. The 56 calendar
checks passed and a wider run passed 167 checks. Four additional preview cases
reproduced the missing starts and passed after repair. Live browser checks
confirmed an eight-hour plan, pause and cancellation on reload, plus correct
catch-up and an unchanged next start for a shorter plan. No overnight delivery
was assumed.

<a id="fix-0336"></a>

## FIX-0336 — 2026-12-25 — Order equal-time account observations and new usage by receipt revision

Status: implemented

Related history includes [FIX-0280](#fix-0280), [FIX-0282](#fix-0282), [FIX-0309](#fix-0309), [FIX-0332](#fix-0332).

### Problem

At the last available unit, the scheduler offered one more subscription request
after a successful call used the final request and token allowance. The
snapshot, handoff and reply shared a coarse timestamp. The wrong allowance
survived restart.

### What was wrong

The quota history treated every success that finished by the provider
observation time as included in its usage total. A later call admitted under
that very observation can also finish at the same time.

### How it was fixed

Consult the observation revision saved with each debit to distinguish same-time
usage. Include the active revision in the cached external usage and projected
balances for all eligible routes. Keep unconfirmed handoffs reserved. Continue
to use provider-reported token counts when identifying overlaps.

### Design principle enforced or reconstructed

An observation can describe earlier charges. It cannot pay for calls that used
that observation to gain access.

### Verification

Two failing cases with startup and refreshed observations passed across reopen.
The routing set passed 152 tests including missing prices and unknown token
reports. A disposable recalculation matched 43,200 scripted balance and
availability comparisons. Provider-side reporting accuracy and actual bills
were not tested.

<a id="fix-0337"></a>

## FIX-0337 — 2026-12-25 — Recover the pending managed Search lookup after verified settlement

Status: implemented

Related history includes [FIX-0220](#fix-0220), [FIX-0275](#fix-0275), [FIX-0278](#fix-0278), [FIX-0282](#fix-0282).

### Problem

After a lost Search reply was verified offline, the original chat failed
instead of delivering that result and allowing the next permitted model step.

### What was wrong

The host saved the provisional tool failure as a terminal error. On startup the
ordinary recovery path treated it as final even when the managed graph had an
unconsumed intent and a verified result ready for that exact operation.

### How it was fixed

Before ordinary restoration, recognize only the unconsumed lookup from the
current graph head. Check the invocation, process, original request, tool
alias, sending window, successful call and effect, reconciled observation and
delivery disposition before clearing the provisional error. Leave normal
release, pins, deadlines and artifact checks in place.

### Design principle enforced or reconstructed

Verified evidence belongs to its original action. A successful sibling or
changed authority cannot unblock a different step.

### Verification

Two failures reproduced before repair. All six new tests passed across
unresolved, verified, mismatched, expired and unrelated lookups. Thirty-two
existing graph and offline reconciliation tests also passed. The scripted
successful recovery retained one lookup, two model requests and five recorded
calls including setup. No online search or real credentials were used.

<a id="fix-0338"></a>

## FIX-0338 — 2026-12-25 — Carry elapsed limits to every process and distinguish collection from a new send

Status: implemented

Related history includes [FIX-0275](#fix-0275), [FIX-0278](#fix-0278), [FIX-0282](#fix-0282), [FIX-0284](#fix-0284), [FIX-0285](#fix-0285), [FIX-0329](#fix-0329).

### Problem

A workflow sent a second request after the original sending allowance had
elapsed if wall time moved backward. A tighter step expiry could also deliver a
late reply to a join. Activated chat turns could regain time after pause or
restart.

### What was wrong

A prior handoff bypassed the unsent-only batch expiry check. The dispatcher,
workflow and new tool scopes relied on wall timestamps for subsequent steps.
The workspace recorded only UTC deadlines even for an activated objective.

### How it was fixed

Pass saved elapsed and absolute limits from the batch and activated workspace
through the dispatcher. Apply earlier step bounds using the original clock
offset. Check selection, process start, retries, broker discovery and delivery.
Keep the handoff and collection limits distinct. Expire unstarted active turns
under either bound, including after idle waits. A future recurrence receives
its own clock on activation. Keep historical absolute cutoffs and uncertain
operations intact.

### Design principle enforced or reconstructed

Clock rollback, suspension or restart cannot create new authority. The service
can still settle an issued operation under its original terms. If a recorded
monotonic clock cannot be verified, an activated job cannot spend more of its
allowance.

### Verification

Reproduced paused-turn failures in four workspace settings and workflow
failures in live and recovered sending and step windows. Eight workspace cases
passed, including a simulated reboot before a future start. Eighteen new host
tests and seven existing cases passed in focused runs. Hard exits at eight
phases of a recurring 8-hour job followed by a simulated day offline preserved
exactly one due run. Elapsed time and boot identity were simulated in
disposable hosts without changing the system clock.

<a id="fix-0339"></a>

## FIX-0339 — 2026-12-25 — Revalidate calendar controls and identify the real successor at recovery

Status: implemented

Related history includes [FIX-0284](#fix-0284), [FIX-0285](#fix-0285), [FIX-0335](#fix-0335).

### Problem

A delayed Cancel for a paused first shift could cancel the third shift after
overdue starts were coalesced. An unrelated submission using the deterministic
identity of the next shift could silently stop the series.

### What was wrong

The calendar preserved the original acceptance identity, controls and revision
even when the represented occurrence changed. The successor check treated any
occupied receipt as the missing shift.

### How it was fixed

Increment the control revision when a published planned turn changes occurrence
during activation. Preserve its pause, input and selected priority. Check the
actual series and occurrence of an existing receipt, and derive a stable
alternate ID if a different submission owns the original one.

### Design principle enforced or reconstructed

Control intent applies to the occurrence the user saw. Identity alone cannot
establish that an expected successor was actually recorded.

### Verification

Both regressions failed first. Four checks passed after repair. An older
cancellation was rejected, a fresh cancellation left the fourth shift
scheduled, and the deliberate occupied ID preserved both chats through two
reopens.

<a id="fix-0340"></a>

## FIX-0340 — 2026-12-25 — Preserve the last reserved unit when a due calendar poll is delayed

Status: implemented

Related history includes [FIX-0287](#fix-0287), [FIX-0332](#fix-0332), [FIX-0335](#fix-0335).

### Problem

A waiting Mid task could take the only remaining unit before a newly due High
or Top task presented its first step. A delay beyond one second between
scheduled release and the first poll was enough. A cache could also retain
protection beyond the intended grace time.

### What was wrong

The preparation timer started at the scheduled instant even when the
coordinator had not run. The next quota review could land after the end of that
timer.

### How it was fixed

Anchor the single bounded timer to the first due review outside Preview. Limit
the next cached review to the actual end of that second and the sending limit.
A real ticket replaces the estimate and the provisional claim retires it. Keep
existing release times and physical limits.

### Design principle enforced or reconstructed

Start a bounded preparation period when work can actually be observed. Reads
and repeated checks cannot consume or extend it.

### Verification

Six new failures reproduced. Eight focused cases passed including an early
older-waiter callback, delays of 10 and 210 seconds, a non-mutating preview,
exact release of unused protection, pause and a physical claim. The account
windows were simulated.

<a id="fix-0341"></a>

## FIX-0341 — 2026-12-25 — Retain eligible wait after offline expiry and hide unavailable edits

Status: implemented

Related history includes [FIX-0285](#fix-0285), [FIX-0318](#fix-0318), [FIX-0334](#fix-0334), [FIX-0338](#fix-0338).

### Problem

A paused task that expired while offline lost all earned wait in monitoring. A
dependent could display a previous-reply wait longer than the entire request
window. The UI could offer an edit after a follow-up had already pinned the
source.

### What was wrong

The view read admission clocks only for open turns, used the discovery time as
the end of a wait and sampled the live pause again after the receipt commit.
Edit checks did not consult the saved references until submission.

### How it was fixed

Use the saved first-step clock for live and restored pauses, keep earned credit
on terminal turns, and cap unsent wait at the earlier of the sending and hard
limits. Keep age through discovery. Cache immutable included identities per
arrival and check the original input before offering Edit. The actual edit
still rechecks both pins.

### Design principle enforced or reconstructed

Show the actions the operator can perform. Distinguish total age from time
spent waiting inside an open window and preserve the same clock across
ownership changes.

### Verification

Reproduced the unavailable action, lost credit and a 10 ms drift after
restoring the credit. The corrected regression passed with identical
eligibility through two one-shot reopens, a 30 second previous-reply wait after
more than 180 seconds elapsed and no sends. The initial wider run also passed
29 other checks.

<a id="fix-0342"></a>

## FIX-0342 — 2026-12-25 — Present a due Top start before the next resource grant

Status: implemented

Related history includes [FIX-0320](#fix-0320), [FIX-0325](#fix-0325), [FIX-0340](#fix-0340).

### Problem

During a four-provider batch an asynchronous request took a newly free slot
after a scheduled Top request was due. A later Top submission could also pass
the scheduled request in either host.

### What was wrong

A worker or account could wake a process queue between the scheduled start and
the next host poll. The preparation callback covered a claimed driver but
missed this interval before claim.

### How it was fixed

Arm one alarm for the earliest upcoming host release. On an earlier resource
callback, compare the oldest due Top order to the proposed grant. Wake the host
and give it a bounded opportunity to activate the new request. Retain the
original independent authorization checks and avoid delaying an earlier Top
ticket.

### Design principle enforced or reconstructed

Rank eligible synchronous work at the next safe checkpoint. A notification does
not convey authority and slow preparation cannot hold capacity forever.

### Verification

The two host tests failed for both Mid and a later Top contender before this
change. All four passed after the change. A separate alarm test checked
ordering, cancellation and the upper bound with a controlled clock. These are
local scripted providers and real temporary journals.

<a id="fix-0343"></a>

## FIX-0343 — 2026-12-25 — Reattach a provably unsent graph action after an interrupted workspace run

Status: implemented

Related history includes [FIX-0319](#fix-0319), [FIX-0337](#fix-0337), [FIX-0338](#fix-0338).

### Problem

The workspace could request reconciliation after a crash during model or local
lookup preparation. A Search call interrupted in the broker queue also had no
regular path to completion.

### What was wrong

Shared host recovery correctly retained any pending effect, but the managed
graph owner had no narrower test for its own unsent action. A queued Search can
be an external write, so checking only the declared effect class also rejected
safe recovery.

### How it was fixed

Check the unconsumed action, graph head, original process and request, retry
root and owner. For broker work require the exact queued, unsent ticket,
original binding and send window. Preserve the external write key. Reopen only
under the original limits, retaining every unresolved handoff.

### Design principle enforced or reconstructed

A prepared action can be offered under the same authority once. Anything that
might have crossed the handoff remains subject to verified reconciliation.

### Verification

Five hard-exit probes failed before repair and passed after it, including a
retry and a second model attempt. Rechecked the queued Search case after a
narrower guard initially rejected the external write. The scripted broker saw a
single query and the verified receipt supplied the original observation. No
external service was contacted.

<a id="fix-0344"></a>

## FIX-0344 — 2026-12-25 — Commit managed inference charges with their submission marker

Status: implemented

Related history includes [FIX-0328](#fix-0328), [FIX-0338](#fix-0338), [FIX-0343](#fix-0343).

### Problem

A crash between an OS call charge and the submission marker left a prepared
request that could consume its sole call twice. With a one-call limit it failed
without reaching the provider.

### What was wrong

The OS updated the call count, token budget and estimated price separately
before recording submission. Only the kernel knows exactly when each of those
transitions occurs. The queue cannot safely reverse a partial charge after
restart.

### How it was fixed

Commit the four synchronous writes under one OS transaction for managed
inference. Preserve each existing event and the separate direct path. Only
after commit can a physical handoff begin. Retain any ambiguous charge that was
already recorded under an earlier version.

### Design principle enforced or reconstructed

The accounting boundary must survive a crash at any write. Never grant extra
attempts to compensate for incomplete evidence.

### Verification

All three interrupted writes failed under a one-call limit before repair. In 65
passing recovery checks the replay used the expected two distinct process
calls, 14 reported tokens and 14 simulated micro-USD across the file task.
Crashing after the submission marker retained the hold. No real billing was
used.

<a id="fix-0345"></a>

## FIX-0345 — 2026-12-25 — Recover a dead coordinator’s worker without consuming its pending action

Status: implemented

Related history includes [FIX-0331](#fix-0331), [FIX-0343](#fix-0343), [FIX-0344](#fix-0344).

### Problem

A paused, cancelled or expired preparation could retain the last resident
worker indefinitely after a crash. An unrelated request then had a ticket but
could never obtain a worker.

### What was wrong

The OS required all effects to have settled before returning any inherited
worker. Its distinct pending operation and worker state allowed a narrower
check when exactly one original intent was provably unsent.

### How it was fixed

Allow the scheduler to present the original prepared request to the OS orphan
check. Validate the owner, state, permits, controls, reservations and competing
effects under the writer lease. Return only the worker. Keep the intent,
accounting and original limits intact. Reapply chat controls and expiry before
re-admission.

### Design principle enforced or reconstructed

A worker may be free even while a durable intent exists. Never use this as
evidence of termination after possible submission.

### Verification

Each of four restart cases initially left the worker resident. All four now
release it for a second chat and only explicit resume runs the paused action.
All 31 focused preparation and ownership checks passed after restoring queued
Search handling. Tests use real process exits and a local scripted peer.

<a id="fix-0346"></a>

## FIX-0346 — 2026-12-25 — Settle a retained text response before restarting its graph

Status: implemented

Related history includes [FIX-0337](#fix-0337), [FIX-0343](#fix-0343), [FIX-0344](#fix-0344), [FIX-0345](#fix-0345).

### Problem

The host requested reconciliation after a complete raw reply was already in
local storage. Reopening the same request without a verified receipt must still
retain its original provider hold.

### What was wrong

The kernel retained the local artifact before validating output size and
committing its effect. Managed startup never used the existing
completed-response settlement path. The previous debit lacked an exact output
allowance for reconstructing that check.

### How it was fixed

Retain the intent digest and actual output limit on each managed inference
debit. At host startup verify the exact text query, original owner, pinned
route, allocation, reservation and response artifact. Enforce the original
output limits and pass verified results to the kernel for settlement. Finish
any interrupted OS accounting and process status updates. Skip already settled
bodies on later launches.

### Design principle enforced or reconstructed

A saved reply may complete its own operation once. The application cannot use
recovery to enlarge an allowance, issue a retry, or infer completion of a
different request.

### Verification

Seven cases initially stayed blocked. All twelve focused tests passed after
repair. They include a second hard exit, a provider retry, elapsed expiry,
collection after the send cutoff, oversized text and token counts, absent and
mismatched receipts, and a new question using the sole worker. No remote status
probe was made. Native jobs, isolated responses and separate response repairs
remain outside this path.

<a id="fix-0347"></a>

## FIX-0347 — 2026-12-25 — Validate inherited broker tickets before either host reattaches

Status: implemented

Related history includes [FIX-0343](#fix-0343), [FIX-0345](#fix-0345).

### Problem

A changed queued Search ticket could reach the original driver after a restart.
The workspace checked the alias, but four other changed fields escaped. A
separate batch driver could bypass workspace restoration.

### What was wrong

The first check verified that a write key existed. A batch could reuse a
resident driver without establishing whether the broker still held the exact
owner and idempotency identity.

### How it was fixed

At managed startup verify each inherited queued ticket against its prepared
operation, owner generation, intent, tool, account, pool, principal, profile,
deadlines and v1 write key. Leave disputed tickets untouched and hold new
dispatch until a clean reopen. Keep normal cancellation and expiry with the
broker.

### Design principle enforced or reconstructed

A paused or interrupted operation can retain its original authority only. The
scheduler can compare an identity. It cannot replace it.

### Verification

Four of five ticket read faults initially led to dispatch with an offline
Search fixture. After the workspace fix a separate SDK case still sent the
lookup. Thirteen focused checks passed across the two hosts after the common
guard, including a restored receipt, a valid call, pause, cancel and both
cutoffs. No real search or provider was contacted.

<a id="fix-0348"></a>

## FIX-0348 — 2026-12-25 — Finish a waiting process after verified reply publication

Status: implemented

Related history includes [FIX-0345](#fix-0345), [FIX-0346](#fix-0346).

### Problem

When the host died just after a successful effect was published, the waiting
operation survived repeated restarts. An expired reply could retain the only
worker, preventing independent work from starting.

### What was wrong

Recovery handled the retained artifact before publication and a second crash
during recovery. Ordinary successful publication occurred after accounting but
before clearing the process wait.

### How it was fixed

Inspect successful managed text results that still have a waiting process.
Verify the original matching operation, backend, scope, owner, confirmed
termination, response bytes, settled charge and single pending wait. Ask the OS
to clear only that wait. Existing orphan handling can now release residency.

### Design principle enforced or reconstructed

A durable result and release of the worker are separate facts. An interrupted
status update must leave the original grant, delivery and consumption
unchanged.

### Verification

Four regressions failed on stale state before the fix. Seventeen focused cases
passed afterward, including repeated opens, a named hosted binding, an initial
call, retry, expired variants with independent work on a single worker and
mismatched evidence. All provider responses and rates were simulated.

<a id="fix-0349"></a>

## FIX-0349 — 2026-12-25 — Offer a due Top dependency, branch or follow-up at release

Status: implemented

Related history includes [FIX-0342](#fix-0342).

### Problem

A later Top or asynchronous step could take the only worker as a Top
prerequisite completed. Time gates on individual roots could be missed by the
host alarm. A chat follow-up could lose its place between model completion and
answer publication.

### What was wrong

The process queue can react to completion before the host has materialized a
newly eligible successor. A returning result normally yields to other Top work.
That publication rule also hid newly ready synchronous continuations.

### How it was fixed

Include step-only release times in the batch alarm. Give the earliest eligible
deferred Top one bounded chance on refill. A committed predecessor can now
present a newly ready workflow branch under the original Top order. A
previously armed timer cannot be extended. For chat, track only the next
eligible Top turn behind each active head and allow up to 50 ms at result
handoff. Further parent work, a different next turn or expiration of the timer
ends that opportunity.

### Design principle enforced or reconstructed

An eligible Top request should have a chance to compete at a safe checkpoint.
The host can bridge scheduling a callback. It cannot confer permission, keep a
worker idle indefinitely or elevate an ordinary prerequisite.

### Verification

In a single-worker batch, six of seven initial reproductions failed before the
repair. All 53 focused checks passed after it, including 13 new cases. Three
timer tests failed before the shared change and eight callback checks passed
afterward. Both chat orders failed first and all nine chat and release checks
passed after repair. Pauses, demotions, cancellations, another missing
prerequisite, earlier Top and future starts were covered. The tests use
synthetic compute and scripted inference.

<a id="fix-0350"></a>

## FIX-0350 — 2026-12-25 — Clear only the proven wait for a published local read or failed query

Status: implemented

Related history includes [FIX-0346](#fix-0346), [FIX-0348](#fix-0348).

### Problem

A completed file workflow retained a pending document lookup on both hosts. An
expired read or failed query could leave the only worker unavailable after
restart.

### What was wrong

Successful model publication had been covered separately. The same status
boundary follows a local lookup, a provider failure or a reply that exceeded
its granted output. A response and correct usage can mask a stale process wait.

### How it was fixed

Validate the original managed operation and the published terminal result,
including a single matching wait, scope, confirmed stop, owner and readable
artifact. A local lookup must match the exact saved invocation request and have
no broker lifecycle. A failed text query must match its settled allowance and
attempted or actual endpoint. Clear only the matching wait using OS status
handling. No result or accounting data is rewritten.

### Design principle enforced or reconstructed

Release worker capacity only on affirmative terminal evidence. Ending an
obsolete wait cannot convert a failure to success or establish the effects of a
remote write.

### Verification

The updated process-death sweep detected stale waits on the workspace and batch
at the local read boundary. Three expiry cases failed before repair. Twenty-two
focused cases passed afterward, including reopens, the original charges,
one-worker independent work and deliberate mismatches in ten read and failure
receipts. The probes used local fixtures.

<a id="fix-0351"></a>

## FIX-0351 — 2026-12-25 — Keep the Top turn in order when a document lookup finishes

Status: implemented

Related history includes [FIX-0320](#fix-0320), [FIX-0333](#fix-0333), [FIX-0349](#fix-0349).

### Problem

A theatre desk correction received the next call after its input arrived but a
waiting checklist took the only worker before the final answer. A later Top
could also win during the local read.

### What was wrong

Returning a model result protected graph publication. A successful local
document read had no corresponding handoff to its consuming model step.

### How it was fixed

Recognize completion of a successful sources.lookup read for this exact Top
objective. Use the existing bounded continuation window and preserve its
original Top order. Keep the ordinary checks on the next grant.

### Design principle enforced or reconstructed

Protect ordering across host publication without transferring a worker or
provider authorization to another step.

### Verification

Both single-worker cases in
test_local_document_lookup_keeps_top_order_to_its_next_question failed before
this change. A waiting Low and a Top arriving during the read both followed the
consuming step afterward. The focused set of 19 checks passed.

<a id="fix-0352"></a>

## FIX-0352 — 2026-12-25 — Expose scheduled reply dependencies and account for time after a reply

Status: implemented

Related history includes [FIX-0318](#fix-0318), [FIX-0326](#fix-0326), [FIX-0335](#fix-0335), [FIX-0349](#fix-0349).

### Problem

The chat offered Send for a turn that would wait for a future answer. Its
default runtime allowance could expire before that answer was due. A print
recount waited 42 seconds for input, then took another 106 seconds despite
almost no step wait.

### What was wrong

The composer treated every scheduled chat head as independent. Monitoring
stopped at prior reply wait and readiness, without showing the remaining
elapsed time or the intervals to recorded model results.

### How it was fixed

Offer Queue for a linked future input and initially show its start without
inheriting repetitions or limits. Respect an explicitly changed or cleared
start. Pin the input and admission revision. Show time after a required answer
on completed follow-ups and separate settled attempt times from the oldest
unsettled handoff in monitoring.

### Design principle enforced or reconstructed

A visible dependency, its readiness clock and the real work after readiness are
separate facts. Do not infer compute time from queue delay.

### Verification

Four new assertions failed before the change. Fifteen focused tests passed
after it, including draft toggles, explicit limits, override, a queued revision
across a quota reset and restart, live handoffs, previous answer selection and
stale edits. The packaged browser showed 105 seconds to the two model receipts
in the earlier print case.

<a id="fix-0353"></a>

## FIX-0353 — 2026-12-25 — Preserve Top order when a linked chat moves from publication to admission

Status: implemented

Related history includes [FIX-0349](#fix-0349), [FIX-0351](#fix-0351), [FIX-0320](#fix-0320).

### Problem

An already queued Top correction could wait for an unrelated Low turn even when
the preceding reply had just completed and the driver was quick to prepare.

### What was wrong

The first admission pass did not record the next chat turn against a newly
claimed head. A later pass could also start the driver’s bounded allowance
before its prerequisite was published.

### How it was fixed

Record the next eligible Top turn on the initial claim as well as later polls.
Retire the publication timer when registering the driver and start its own
bounded first-step allowance. Neither waiting phase grants permission to send
or renews on repeated polling.

### Design principle enforced or reconstructed

Keep FCFS ordering among eligible Top requests. Give a newly eligible driver
time to present a ticket without reserving an idle device indefinitely.

### Verification

A browser run with a competing checklist exposed the delay. Two controlled
lengths of model service with normal and delayed publication and a deliberately
late launch gave four expected orders out of eight before the change. The
revised implementation gave all 24 expected orders across repetitions. The slow
launch yielded. Mid and later Top contenders have focused regressions in
test_workspace_resilience.py.

<a id="fix-0354"></a>

## FIX-0354 — 2026-12-25 — Bind follow-ups to the selected occurrence across missed starts

Status: implemented

Related history includes [FIX-0318](#fix-0318), [FIX-0339](#fix-0339), [FIX-0352](#fix-0352).

### Problem

A scheduled correction could include the third report after a restart even
though the user had chosen the first. Preview and a draft submitted just as a
series advanced could also select the wrong input.

### What was wrong

One receipt can coalesce several starts without changing its ID or text. An
expiry pass could append a successor during admission after the chat count was
checked.

### How it was fixed

Capture the selected occurrence with the ID and input revision. Validate the
number on preview and after activation during acceptance. Reject a newly
changed chat. Preserve the accepted pin through recovery and repeats. An older
unnumbered request requires evidence that its input is unambiguous, including
on restart.

### Design principle enforced or reconstructed

The exact exchange chosen by the user is part of the accepted input. A schedule
may catch up without substituting a different answer.

### Verification

The link matrix in test_reply_links.py checks an interrupted series, delayed
preview and queue, explicit reselection, legacy records with and without
sufficient evidence, malformed numbers and replay. The focused browser checks
distinguish two occurrences on the same receipt.

<a id="fix-0355"></a>

## FIX-0355 — 2026-12-25 — Release protected allowance when a required answer becomes impossible

Status: implemented

Related history includes [FIX-0301](#fix-0301), [FIX-0308](#fix-0308), [FIX-0354](#fix-0354).

### Problem

A future High follow-up could block an unrelated request for the rest of its
sending window after the original exchange had failed. The same problem could
pass through a second scheduled turn.

### What was wrong

The calendar retained quota forecasts for sleeping dependents until their
release. Each repeat depended on the same missing answer.

### How it was fixed

After failure, cancellation or a skipped input, walk unstarted links in
acceptance order. Retire the impossible chain with its unused repetitions,
update calendar rows together, and wake dispatch. Leave started effects and
potentially satisfiable links alone.

### Design principle enforced or reconstructed

Reserve scarce allowance only for work that still has a path to execution.
Preserve the ownership of calls that may already have begun.

### Verification

An isolated one-request allowance covers cancellation, expiry, pause and
successful completion of a two-hop prerequisite with and without reopening. The
unrelated job runs once in the first two cases. Pause and success retain
protection.

<a id="fix-0356"></a>

## FIX-0356 — 2026-12-25 — Preserve managed reply restrictions when the direct host is selected

Status: implemented

Related history includes [FIX-0318](#fix-0318), [FIX-0343](#fix-0343).

### Problem

A debugging host could include the answer from a completed managed turn without
inheriting its destination limits.

### What was wrong

Direct operation has no scheduler to verify the managed artifact and its
classification. The open-turn guard did not cover completed turns. Nested chat
data could also be shared with an in-process consumer.

### How it was fixed

Reject new direct links to managed replies. Check previously queued direct
links again before constructing a prompt. Return detached chat data in either
mode. Independent direct work and reading the retained conversation remain
available.

### Design principle enforced or reconstructed

Disabling an optional module must preserve previously accepted restrictions.
The direct host owns this check even when the scheduler package is absent.

### Verification

Synthetic restricted input and a direct project-only route reproduced the issue
without external traffic. The combined 25 input-isolation and compatibility
checks passed after the change.

<a id="fix-0357"></a>

## FIX-0357 — 2026-12-25 — Compare credible paid openings with immediate completion and price

Status: implemented

Related history includes [FIX-0312](#fix-0312), [FIX-0313](#fix-0313), [FIX-0332](#fix-0332).

### Problem

Auto could miss a soft target on a slow ready device while an authorized paid
option was about to open. It could also choose a more expensive timed route
with no benefit to its target.

### What was wrong

Selection compared immediate routes with prepaid recovery but omitted some
metered recoveries. The wait estimate could then refer to a different binding
from the intended route.

### How it was fixed

Check the projected opening after account and pool occupancy, overlapping
limits, cutoffs and known usage. Prefer timely unmetered service. For a stated
target consider a timely cheaper paid opening. If all routes are late, minimize
lateness and avoid extra spend on ties. Describe a deliberate wait using the
selected binding.

### Design principle enforced or reconstructed

Meet feasible targets within hard authority and budget. A later opening can
finish sooner. Forecasts do not authorize a send.

### Verification

A seeded isolated replay with a ready alternative found 120 avoidable misses
and 244 additional delays in 20,748 old decisions. Three seeds gave 62,280
revised decisions with no timing or price mismatch. Twelve managed scenarios
with scripted transports covered two local models, a subscription, a metered
route, busy slots, budget, pins and overlapping calendar and rolling limits.

<a id="fix-0358"></a>

## FIX-0358 — 2026-12-25 — Preserve a peer’s only timely route during provider comparison

Status: implemented

Related history includes [FIX-0310](#fix-0310), [FIX-0312](#fix-0312), [FIX-0332](#fix-0332), [FIX-0357](#fix-0357).

### Problem

An unconstrained request could use a pool needed by another request even though
the peer’s alternatives could not meet its target. A future cheaper opening
could introduce the same conflict.

### What was wrong

Counting every eligible binding as a timely alternative hid pressure on the one
resource that could actually finish on time.

### How it was fixed

Use credible timely options when estimating contention. Keep ordinary pressure
if none can meet the target. Include sole delayed paid openings when deciding
whether a flexible job should wait to save money.

### Design principle enforced or reconstructed

Throughput and deadline decisions must account for the other work competing for
the same physical capacity.

### Verification

The routing group passed 168 tests including immediate contenders, delayed paid
openings, ties when late and protected subscription recoveries. The
single-request replay is separate from these contention checks.

<a id="fix-0359"></a>

## FIX-0359 — 2026-12-25 — Fence uncertain workspace commands before the next grant

Status: implemented

Related history includes [FIX-0303](#fix-0303), [FIX-0339](#fix-0339), [FIX-0355](#fix-0355).

### Problem

An interrupted Send, Top, Pause or Cancel could leave the dispatcher running
from an obsolete view. A final reply could overwrite an already committed
cancellation. A calendar transition could be part of the interrupted Send.

### What was wrong

The regular admission loop handled database errors. A caller posting a command
to the same writer received its exception through a separate path and released
the loop without fencing it.

### How it was fixed

Catch storage errors from mutating workspace commands while holding the writer.
Stop new grants and avoid stale turn updates, including claim resets during
shutdown. Let the kernel record replies already in flight. Reopen to rebuild
the workspace from the committed state.

### Design principle enforced or reconstructed

Failure to receive an acknowledgement is ambiguous. Preserve committed controls
and settled results until the owner can establish the actual transaction
outcome.

### Verification

Before the fix eight injected exceptions left scheduling active. Tests in
test_workspace_resilience.py now cover both sides of each commit during an
outstanding model call and exactly one call per job after reopening. Calendar
tests cover two more interruptions during admission. The three related files
passed 98 checks, including process-death tests.

<a id="fix-0360"></a>

## FIX-0360 — 2026-12-25 — Count a paid alternative only when it protects an achievable opening

Status: implemented

Related history includes [FIX-0312](#fix-0312), [FIX-0357](#fix-0357), [FIX-0358](#fix-0358).

### Problem

When a subscription slot reopened at two seconds, two jobs due at four could
both bank on the same seat. A flexible request could also choose a more
expensive paid service that still left the other job late.

### What was wrong

Immediate contention cannot establish the effect of a proposed wait. A count of
deferred peers ignored their sending cutoffs, the number of workers and whether
the same account could finish both calls in time.

### How it was fixed

Compare the other jobs’ feasible finishes with the proposed wait and with the
immediate authorized metered call. Account for earlier placements in order and
use the existing sixteen-step horizon to inspect later demand. Preserve the
immediate route when it keeps another job within target. Skip the extra expense
when it would not help. This refines the delayed route rule from FIX-0358.

### Design principle enforced or reconstructed

Only a credible improvement to a permitted deadline warrants paying more. A
forecast is provisional and cannot issue a grant.

### Verification

Four of ten new combinations initially failed. The final matrix checks one or
two workers, one or two slots, viable and impossible peers, caller ceilings,
cutoff and both subscription and metered recoveries. All passed. An additional
2,500 queues gave identical outcomes in ordinary and reversed query order and
matched full placement recounts.

<a id="fix-0361"></a>

## FIX-0361 — 2026-12-25 — Distinguish the next provider poll from estimated service

Status: implemented

Related history includes [FIX-0332](#fix-0332), [FIX-0357](#fix-0357), [FIX-0360](#fix-0360).

### Problem

The displayed finish could describe a slow paid route that opened first even
though the actual next decision would select a later opening. A paid choice
made to preserve another deadline could display only that the route was
available.

### What was wrong

The estimate treated the selected timer as a binding when all routes were
unavailable. The placement estimate had a different price tie-break. The reason
omitted the forecast conflict.

### How it was fixed

With no ready route, keep the earliest known check, but rank credible projected
starts by lateness, billing and price when a target is set. Share this ordering
between the predicted queue and monitoring. Identify a paid decision that
preserves another target.

### Design principle enforced or reconstructed

Expose the basis and uncertainty of a forecast and keep the distinction between
rechecking availability and actually starting work.

### Verification

Four focused failures first demonstrated the wrong times or explanation.
Revised tests compare the forecast against the choice on waking and the
placement used by the next request. The 182 routing, evidence and transport
checks passed, as did 62,280 seeded single-offer comparisons.

<a id="fix-0362"></a>

## FIX-0362 — 2026-12-25 — Keep the selected reply visible after queueing a follow-up

Status: implemented

Related history includes [FIX-0352](#fix-0352), [FIX-0354](#fix-0354).

### Problem

After a market handover was paused, the queued correction showed only its
future start. The user could no longer tell from Chat which of three shifts the
correction required.

### What was wrong

The composer captured the exact reply. The accepted message renderer only
identified a linked request during execution. Monitoring measured a wait
without showing the source ID.

### How it was fixed

Label pending links in Chat. For recurring replies show the accepted occurrence
number. In the expanded monitor show the linked receipt prefix beside that
number. Do not expose prompts, file contents or answer text in the overview.

### Design principle enforced or reconstructed

Preserve the user’s selected context from draft to receipt. A start time alone
does not communicate a dependency.

### Verification

Independent browser observation and a Chromium regression reproduced the
missing label. Five focused browser cases passed, including single and
recurring replies, a paused prerequisite and a stale selection after downtime.

<a id="fix-0363"></a>

## FIX-0363 — 2026-12-25 — Distinguish a completed document lookup from a matching one

Status: implemented

Related history includes [FIX-0351](#fix-0351), [FIX-0352](#fix-0352), [FIX-0362](#fix-0362).

### Problem

An urgent theatre correction said its attachment was unavailable even though
Agent Monitoring showed successful document lookups. No scheduler detail
explained whether those reads returned any passages.

### What was wrong

Local reads can finish normally with an empty list of matches. Success
establishes delivery only. The default document search examines the body and a
later Simple observation can replace an earlier one. These shared agent
behaviors are outside scheduler policy.

### How it was fixed

For terminal Simple and Research file turns, inspect the committed local lookup
for each step. Check the operation, invocation, capability, scope and result
digest. Report only the ordered counts in the expanded monitor, with unknown
distinct from zero. Cache only the numbers for this host. Leave the original
program, documents, graph and retrieval algorithm unchanged.

### Design principle enforced or reconstructed

Monitoring should explain a useful failure without exposing protected queries
or excerpts. A matched passage need not be relevant.

### Verification

In 21 scripted two-turn trials using direct, managed and reopened managed
hosts, all 45 reads received their original attachments. Twenty-one reads
returned zero passages. Messages and tool results matched across all three
modes. Four focused checks passed, including multiple empty lookups, a missing
artifact, caller mutation, both queued and complete inputs, and the browser
display.

<a id="fix-0364"></a>

## FIX-0364 — 2026-12-25 — Offer a completed replacement after a skipped follow-up

Status: implemented

Related history includes [FIX-0352](#fix-0352), [FIX-0354](#fix-0354), [FIX-0362](#fix-0362).

### Problem

After a paused market handover missed two shifts, its follow-up stopped
correctly at shift 1. Chat suggested choosing a completed reply, but the answer
for shift 3 had no selection control.

### What was wrong

The failed follow-up was the last turn. The normal context checkbox cannot use
a failure. The extra picker previously required a future or withdrawn successor
from that same series.

### How it was fixed

Use the same eligibility check for discovery, preview and acceptance. A failed
unstarted link to a skipped shift can point users to the completed replacement
on that exact receipt in this chat. The new turn still requires the current
occurrence and unchanged revision. Keep the failed receipt intact. Block
sending a draft that still points to a failed or cancelled exchange.

### Design principle enforced or reconstructed

Every proposed recovery action must be possible through the workspace. Linking
to a new answer requires an explicit fresh choice.

### Verification

A live browser exposed the missing action. Three focused tests passed with the
recovered answer, a narrow Chromium viewport, current and legacy receipts, two
reopens and stale requests. No skipped content was sent.

<a id="fix-0365"></a>

## FIX-0365 — 2026-12-25 — Wait for a fresh scheduler snapshot when reopening a monitor

Status: implemented

Related history includes [FIX-0362](#fix-0362), [FIX-0363](#fix-0363), [FIX-0364](#fix-0364).

### Problem

On returning to OS Monitoring, the paused festival task still showed Resume for
a short time although Chat had already started it. The last market receipt was
also missing until the next response.

### What was wrong

Hidden views keep their previous rows and do not poll. Rendering them on
activation exposed controls from the previous visit before the new snapshot
arrived.

### How it was fixed

Hide each scheduler panel while away. Show a refresh note on return until a
current response replaces the observation. Preserve the filter and open rows,
and retain revision checks on every action.

### Design principle enforced or reconstructed

Do not present controls from a previous visit as current during a slow refresh.

### Verification

Reproduced in the running app. Two focused Chromium checks delayed scheduler
responses after changing a paused task from Chat. Both OS and Agent Monitoring
suppressed the old action and resumed with the right action. The OS filter was
retained.

<a id="fix-0366"></a>

## FIX-0366 — 2026-12-25 — Keep disconnected drafts editable without queueing a stale link

Status: implemented

Related history includes [FIX-0354](#fix-0354), [FIX-0362](#fix-0362), [FIX-0364](#fix-0364), [FIX-0365](#fix-0365).

### Problem

During the festival handover outage, the composer displayed Connection
interrupted but allowed the user to queue a linked draft against a stale
occurrence. The submit path could lock the draft for confirmation while the
host was unreachable.

### What was wrong

A failed refresh updates the workspace connection indicator without rendering
the composer. The selected occurrence cannot be revalidated while disconnected.

### How it was fixed

Watch the existing stale marker from the scheduler adapter. Keep unsent linked
messages editable, disable sending and preview while the selection cannot be
checked and explain the reason. Clear conflicting status text. A fresh
unchanged selection becomes available again. A changed one requires explicit
review. Preserve the confirmation action for earlier sends.

### Design principle enforced or reconstructed

A saved selection is evidence of intent. Recheck that the referenced answer is
still available before sending.

### Verification

Two offline Chromium regressions passed. Both allowed editing and blocked
keyboard submission with no new receipt. One reconnected to the same selection
and one crossed multiple releases while disconnected. Only the changed
selection required user action.

<a id="fix-0367"></a>

## FIX-0367 — 2026-12-25 — Withdraw a cancelled tool handoff before transport

Status: implemented

Related history includes [FIX-0329](#fix-0329), [FIX-0347](#fix-0347).

### Problem

Cancelling a managed request while the broker was still discovering tools could
let the selected tool run anyway.

### What was wrong

The last broker admission check included the coordinator state and send window.
It did not see a cancellation of the individual process during discovery or
while a claim awaited transport.

### How it was fixed

Supply the active ticket lookup from the owning dispatcher. Check that ticket
at the existing capability guards. Preserve the distinction between a pause at
the next safe checkpoint and cancellation of an unsent call. Let an issued
operation settle or retain its physical hold.

### Design principle enforced or reconstructed

The final decision to issue a capability belongs at the handoff, with the
current process identity. A cancellation cannot establish remote termination.

### Verification

The six scripted cases in tests/scheduler/test_scheduler_recovery.py reproduced
two late sends before repair. Discovery, the last handoff, a successful reply,
a lost reply, pause and cancellation of a different objective then passed. No
external write or live service was used.

<a id="fix-0368"></a>

## FIX-0368 — 2026-12-25 — Choose an approved lookup role when the default is excluded

Status: implemented

Related history includes [FIX-0291](#fix-0291), [FIX-0322](#fix-0322), [FIX-0323](#fix-0323).

### Problem

A valid model choice could pay for a plan and then fail at the first document
or broker lookup. A named model could also pass batch preview and fail during a
live addition.

### What was wrong

Lookup registration reused the default local principal even when its
destination was excluded. Live additions could lack the aliases installed
during initial setup.

### How it was fixed

Keep the permitted original principal. Otherwise use an authorized alias from
the qualified Simple decision or Research extraction choices. A Simple chat
draws from its approved general selection. For a live named pin, check against
the same prepared role catalog the runtime installs. Preserve the explicit
model, location, simulation and data-policy checks.

### Design principle enforced or reconstructed

A read needs its own valid OS identity. Selecting this identity grants no model
call and cannot relax the accepted route or egress policy.

### Verification

Seven initial failures were reproduced in
tests/scheduler/test_isolated_inputs.py. Thirteen focused cases passed using
scripted document and public search peers, including four denials before
inference, permitted legacy roles, live addition, correction and reopen.

<a id="fix-0369"></a>

## FIX-0369 — 2026-12-25 — Fence ambiguous live batch writes before another grant

Status: implemented

Related history includes [FIX-0328](#fix-0328), [FIX-0329](#fix-0329), [FIX-0359](#fix-0359).

### Problem

If a live cancellation was recorded but its acknowledgement failed, the old
coordinator could still grant the job. An active driver could also overwrite a
committed change with an older row.

### What was wrong

Commands could publish outside either driver failure handler. A later save
combined the newest version number with stale in-memory data. A socket write
exception could also escape its callback.

### How it was fixed

Fence grants at the publication boundary and reject further saves to the
affected objective. Allow already issued work for other objectives to settle.
Use the same boundary for a live request, its immutable receipt and queue
update. Return an unverified outcome over the private channel on a storage
exception. Inspect or replay the original ID after reopening.

### Design principle enforced or reconstructed

An unknown acknowledgement is a reason to consult durable state. It never
licenses executing the old input or publishing a stale disposition.

### Verification

Fourteen cases in tests/scheduler/test_batch.py reproduced failures before
repair. Pause, resume, cancellation, priority, input revision and live addition
passed before and after commit. Both sides of a socket cancellation during a
model handoff preserved the prior acknowledgement state and used one model call
total across two reopens.

<a id="fix-0370"></a>

## FIX-0370 — 2026-12-25 — Preserve the original step across running and answer write faults

Status: implemented

Related history includes [FIX-0295](#fix-0295), [FIX-0328](#fix-0328), [FIX-0359](#fix-0359), [FIX-0369](#fix-0369).

### Problem

A driver could send after the host failed to record its start. A completed
answer or workflow branch could also be classified as failed while its
checkpoint or output already existed.

### What was wrong

The running callback followed creation of the asynchronous driver. Storage
errors from graph or branch publication were treated as application failures. A
lost local calculation receipt could leave the process paused despite an answer
on disk.

### How it was fixed

Reserve OS residency and publish running before starting a driver. Check
process authority again at start. On storage failure stop grants and protect
the original graph, affected batch row and workspace turns from stale cleanup.
Close the affected graph's tool sessions. Protect workflow receipts after OS
completion. A pure calculation can retry the same immutable receipt once while
its answer is still available. A retained calculation result permits the OS to
finish the original paused process. Timeouts, transport failures and
application validation errors keep their ordinary behavior.

### Design principle enforced or reconstructed

A durable result can survive a failed delivery. Keep the original authority and
accounting, and never recover by inventing a fresh provider request.

### Verification

The batch and workspace tests interrupt both sides of the running and final
graph writes and reopen twice. No model call preceded a failed start. A
completed answer used one model call total. Four interrupted model and join
receipts also recovered with one call and one calculation. Single and double
lost acknowledgements retained the calculation. Timeout, connection and
validation controls allowed independent workspace work. These cases use local
fixtures.

<a id="fix-0371"></a>

## FIX-0371 — 2026-12-25 — Release a failed outer journal transaction before settlement

Status: implemented

Related history includes [FIX-0279](#fix-0279), [FIX-0319](#fix-0319), [FIX-0327](#fix-0327), [FIX-0369](#fix-0369).

### Problem

When SQLite refused an outer commit, a later independent receipt could appear
saved on the writer but be invisible to readers and disappear on close.

### What was wrong

The rollback handler ended before COMMIT. SQLite can keep a rejected
transaction open. A subsequent scheduler write then ran as a nested savepoint
inside that transaction.

### How it was fixed

Include COMMIT in the existing transaction guard and roll back only if SQLite
still reports an open transaction. The storage owner alone knows which boundary
is outermost. Keep nested savepoint behavior intact.

### Design principle enforced or reconstructed

A successfully returned independent settlement must have a durable transaction
of its own. One rejected commit cannot absorb another driver's evidence.

### Verification

A disposable SQLite connection in tests/scheduler/test_port.py refused COMMIT
with an authorizer. Before repair the observer saw no second receipt. After
repair only the second transaction was visible and the writer had no open
transaction. The nested rollback control also passed.

<a id="fix-0372"></a>

## FIX-0372 — 2026-12-25 — Count each parallel step’s wait up to its own grant

Status: implemented

Related history includes [FIX-0299](#fix-0299), [FIX-0319](#fix-0319), [FIX-0349](#fix-0349).

### Problem

The live workflow monitor could show no wait when one branch was running and a
sibling was already waiting. Reopening could double-count a completed step.

### What was wrong

The snapshot picked one representative ticket and applied a different ticket's
admission time. The completed thread totals already sum every step.

### How it was fixed

Sum each live branch's wait to its own admission or the observation time.
Exclude recorded service already present in the thread total. Preserve
accumulated eligible credit separately from elapsed wait while paused.

### Design principle enforced or reconstructed

A live aggregate and its final journal record must count the same intervals.
Overlapping step waits can exceed the elapsed age of a single objective.

### Verification

Four targeted cases in tests/scheduler/test_port.py and
tests/scheduler/test_batch.py failed before correction. The synthetic clock
then showed 11 seconds across three eligible branches. Three restart variants
preserved 16 seconds and excluded an independent objective. Re-presenting an
already counted step left the saved wait unchanged.

<a id="fix-0373"></a>

## FIX-0373 — 2026-12-25 — Explain retained managed work before a direct send

Status: implemented

Related history includes [FIX-0288](#fix-0288), [FIX-0356](#fix-0356), [FIX-0366](#fix-0366).

### Problem

A chat opened while debugging with the scheduler off showed Waiting for
capacity. It offered Send for a message the direct host could never accept.

### What was wrong

The ordinary composer counted queued turns without checking whether a managed
operation required the scheduler or whether the draft selected a managed reply.
The server already rejected both cases.

### How it was fixed

The base composer checks the loaded history against the observed tail. It
withholds new Send and Queue actions and explains when to reopen with
scheduling. Users can still edit drafts, confirm receipts and start independent
work. Clearing a completed managed reply selection permits an independent
message. This check must run when scheduler assets are absent.

### Design principle enforced or reconstructed

Explain admission at the point of action. A disabled adapter cannot supply its
own fallback. Keep authoritative checks at the host.

### Verification

Reproduced in a local packaged workspace and in Chromium with the scheduler
assets unavailable. Two focused cases passed after correction. In a same-state
retest, an independent chat answered while a managed reminder stayed queued
past release. A normal restart delivered the original reminder once in time,
with zero retries. Used one local model and a plain configuration. No
managed-only account settings were converted.

<a id="fix-0374"></a>

## FIX-0374 — 2026-12-25 — Wait for a busy Search account before the first managed handoff

Status: implemented

Related history includes [FIX-0276](#fix-0276), [FIX-0337](#fix-0337), [FIX-0367](#fix-0367), [FIX-0370](#fix-0370).

### Problem

An unrelated writer on the Search account database could leave a managed chat
running indefinitely. The unsent Search ticket was still queued and the
workspace refused independent work.

### What was wrong

The managed graph classified every propagated SQLite write failure as possible
damage to its own journal. The separate account ledger can briefly report
SQLITE_BUSY during availability or claim, before authorizing even one external
send.

### How it was fixed

Wrap the built-in Search ownership checks at managed dispatch only. Treat that
specific contention as unavailable capacity and yield before the next check.
Keep the original ticket and sending cutoff. A cancelled or expired waiter that
never claimed the account needs no ledger release. Actual claims, receipts and
later settlement keep the broker’s checks.

### Design principle enforced or reconstructed

Establish which resource is busy and whether a call could already have been
handed off. Keep ambiguous writes fenced. A pre-send capacity check must never
clear an account another worker owns.

### Verification

Reproduced with a synthetic locked Search account and two failing workspace
regressions. Verified one reply on the original operation after unlocking,
cancellation with zero sends while locked, a subsequent independent turn, and
the existing browser cases with and without a competing writer. Exclusive read
contention defers. A different storage error and settlement failures still
propagate. No live Search service was contacted.

<a id="fix-0375"></a>

## FIX-0375 — 2026-12-24 — Trace ChatGPT Search failures to Chrome's socket path

Imported from the parallel MCP checkout’s FIX-0NaN. Checks below describe
that checkout at the time of the entry.

Status: investigation. No implementation changed.

### Symptom and owning cause

Two Simple lookups returned `browser_unavailable` after successful MCP
discovery. The local test launcher set `TMPDIR` to the checkout's absolute
build directory. The stdio transport added a private worker directory and
Chrome added its own directory and `SingletonSocket`. Both Chrome processes
aborted at `process_singleton_posix.cc:315` with “Socket path too long”.

### Findings and design principle

Allow room for the full Unix socket name when choosing the temporary root.
A short root such as `/tmp` preserves private worker directories. The
preparation failure released the account as designed in [FIX-0276](#fix-0276).
Neither attempt reached the session check described in [FIX-0269](#fix-0269).

### Checks and limits

Matched the workspace and MCP journals to the Search receipts and system
crash reports at 18:46:08 and 18:48:52 Toronto time. Both receipts recorded
no effects. A disposable Unix socket bind failed at 119 bytes under the build
directory and succeeded at 79 bytes under `/tmp`. No live request, login
check, workspace restart or browser retry was performed.

<a id="fix-0376"></a>

## FIX-0376 — 2026-12-24 — Shorten the live Search launcher's temporary path

Imported from the parallel MCP checkout’s FIX-0NaN. Checks below describe
that checkout at the time of the entry.

Status: implemented in the local, Git-ignored launcher only.

### Symptom and cause

The launcher's checkout-relative temporary root caused both Chrome startup
failures in [FIX-0375](#fix-0375). An existing workspace keeps its original
environment until it exits.

### Change and design principle

`build/live-search-simple/launch.sh` exports `TMPDIR=/tmp` before Python
starts so the worker can create private directories within Chrome's socket
path limit. The duplicate-launch message explains how to restart. Keep the
existing workspace, enrollment and provider configuration intact.

### Checks and limits

Bash syntax and embedded Python compilation passed. A mocked launch from
outside the checkout verified the temporary root, ChatGPT selection, port
34415, cleanup and duplicate-launch handling. The running workspace was
left undisturbed. No live search or sign-in check was run.

<a id="fix-0377"></a>

## FIX-0377 — 2026-12-24 — Release a definitively rejected HTTP MCP cancellation

Imported from the parallel MCP checkout’s FIX-0NaN. Checks below describe
that checkout at the time of the entry.

Status: implemented for #26 from [FIX-0272](#fix-0272). Preserves the
independent tool settlement in [FIX-0277](#fix-0277).

### Symptom and owning cause

An HTTP 400 or refused connection on a cancellation blocked unrelated calls
through restart. The generic auxiliary send reduced all failures to uncertain
delivery. The original read could finish but its separate control stayed held.

### Implementation and design principle

Classify only the HTTP cancellation exchange. A complete bounded 400 without a
session conflict, an empty 202 or a direct connection establishment failure
settles that control with a distinct reason. Use the broker's existing atomic
release. Keep the tool's own termination, effect evidence and delivery fence
independent. Leave timeouts, incomplete responses and ambiguous sends held.

### Checks and limits

The issue script blocked on `28b3f41` and passed on this patch. All 15
focused cases passed. Explicit Resume worked after rejection and refusal.
An old unresolved journal still requires evidence. A simulated lost write
retained its conflict permit. The MCP and workspace suite passed 139 cases
with three expected failures and a skipped signed-in Search check. Browser
tests passed 27 with four existing expected failures.

Chromium used the real workspace, an SDK cancellation and a loopback MCP
peer. Live Sol and Strata follow-ups exercised the 400 path. Additional
scripted runs covered one slot, TCP refusal, concurrent cancellation, 202,
503 and a lost response. No production MCP service was tested. See
`docs/temporary/investigations/2026-12-24-mcp-engineering.md`.

<a id="fix-0378"></a>

## FIX-0378 — 2026-12-24 — Trace three Simple follow-up failures in the V2 workspace

Imported from the parallel MCP checkout’s FIX-0NaN. Checks below describe
that checkout at the time of the entry.

Status: investigation following [FIX-0265](#fix-0265). No implementation changed.

### Trigger and owning cause

Three text-only follow-ups failed after four successful decisions and three
successful document lookups. Simple offers the lookup even for an empty
corpus and keeps offering it on the final local decision. Only a nonempty
final answer can succeed then. The host replaces non-timeout exceptions
with a generic referral to process monitoring. The final decision payload
was unavailable, so lookup exhaustion is likely and the exact exception
remains unconfirmed.

### Findings and design principle

Separate task outcome from effect success. Offer only useful capabilities,
allow clarification when facts are missing and retain a safe failure reason.
The composer resets prior-exchange selection after acknowledgement and offers
only the latest eligible turn. Drafts and selection use page-local maps.

### Checks and limits

Compared the browser study at 20:01:48, 20:31:13 and 20:34:20 Toronto time
against the workspace host, composer and Simple graph. Two failures had
previous context enabled. No replay, fault injection or live provider rerun.
External study evidence is in `../testing/usage-2026-12-24/LOG.md`.

<a id="fix-0379"></a>

## FIX-0379 — 2026-12-25 — Make V2 request outcomes and chat state visible

Imported from the parallel MCP checkout’s FIX-0NaN. Checks below describe
that checkout at the time of the entry.

Status: implemented in the browser workspace.
Related history: [FIX-0265](#fix-0265), [FIX-0268](#fix-0268),
[FIX-0378](#fix-0378).

### Problem

Chat referred failed requests to a list of successful operations. Users
lost options after sending, drafts after reload and model choices after
switching agents. An immediate follow-up could offer Send during worker
startup. Attaching a folder, comparing tables and inspecting narrow
process rows were difficult or unavailable.

### What was wrong

The browser mostly displayed process state and omitted the corresponding
request evidence. The host can also supply only a generic failure reason.
The composer coupled settings to disposable drafts and used the currently
running ID alone to detect a busy chat. A queued or claimed first turn can
precede that ID. The document input handled selected text files only.

### How it was fixed

The V2 HTML, CSS and JS now link the outcome to the submitted turn and
show expandable context, timing, operation errors and resource records.
The options menu remembers per-chat choices. Separate tab storage keeps
drafts scoped to their workspace and preserves the original receipt check.
Queue targets accepted work during startup. Editing a failed prompt keeps
the user's current settings. File and folder drops, image previews, reply
formatting, copy actions and narrow layouts use existing workspace routes.

### Design principle enforced or reconstructed

Distinguish the user's outcome from successful operations. Preserve the
selected context and surface its effective scope at send time. A browser
can show missing evidence and offer a safe edit without inventing a cause,
changing the execution record or silently resubmitting work.

### Verification

`tests/test_ui_workspace_browser.py` and `tests/test_ui_workspace.py` passed
54 checks with two existing expected failures for Search cleanup ownership
and synthetic account contention. Four focused Chromium cases passed again
after preserving paused choices across receipt recovery and extending paste,
reload and retry coverage. An independent screenshot walkthrough found
and rechecked the model reset, queue transition and mobile wrapping.
See `../testing/usage-2026-12-24/LOG.md`. Inference was scripted. The
original exceptions remain unknown. Images use text documents with an
encoded thumbnail. No native vision, scheduler or backend change.

<a id="fix-0380"></a>

## FIX-0380 — 2026-12-25 — Merge V2 chat and monitoring while preserving managed model brackets

Status: implemented

Related history includes [FIX-0280](#fix-0280), [FIX-0366](#fix-0366), [FIX-0373](#fix-0373), [FIX-0374](#fix-0374), [FIX-0377](#fix-0377), [FIX-0379](#fix-0379).

### Problem

The parallel MCP revision 35edd0f and the managed host changed the same
composer, monitor, test and documentation boundaries. Its catalog can override
a model inside a binding. That would allow a managed choice without the route’s
configured bracket, limits or authorization. The merged form initially
displayed two adjacent Auto controls without visible labels.

### What was wrong

The direct host could remember a context preference for a later turn. A managed
continuation must keep the selected identity, revision and occurrence. V2 also
needs the original draft while an acknowledgement is missing, and a separate
state for the next request.

### How it was fixed

Integrate the HTTP cancellation change and V2 outcome details, attachments,
reply rendering, settings and tab-scoped recovery. Label Model and Priority
separately. Save the original timing, permission, files and predecessor for an
unsent managed draft. Retain the pending receipt independently. Clear timing,
search consent and context after acceptance. Preserve the scheduler’s
configured pins, Auto router and model brackets. Omit discovery, catalog
overrides and per-process primary substitution. Renumber the five imported
historical entries above to avoid conflicting IDs.

### Design principle enforced or reconstructed

A browser preference is never a route grant. Restoring a draft must preserve
its constraints without resubmitting work. A confirmed response and a new
request have separate lifetimes.

### Verification

The first integrated Chromium pass had 82 passes and the existing cleanup
ownership expected failure. Both new reload cases passed. The label and
viewport checks passed 15 cases. All 66 transport tests passed with local
fixtures. An isolated packaged workspace showed both controls and recovered a
High draft after reload. Its independent Top request completed on the local
model. No live provider discovery or paid service was used.
