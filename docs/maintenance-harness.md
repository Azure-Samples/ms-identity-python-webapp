# Flask sample maintenance

Inventory on upstream `main` (`c56f393860fbbc84ba22159fbb9cf4b678c2ae34`):
one Flask entry point, two Jinja templates, four environment templates, a single
requirements manifest, no lockfile, agent, or existing hosted workflow. The tox
`py3` environment runs pytest before its interactive Flask command; keep that
developer path. CI runs pytest directly so it never waits on the server.
Design reference: [runbook, publisher and Azure pipeline at 6d7240e](https://github.com/Azure-Samples/active-directory-aspnetcore-webapp-openidconnect-v2/tree/6d7240ee0aebf52c260a26e65c6d212d643468f1).

| Sample / scenario | Direct identity dependency / feed | Runtime / OS | Command | Expected result | Resource / coverage |
|---|---|---|---|---|---|
| Flask install | `ms_identity_python[flask]`, Azure-Samples GitHub archive | CPython 3.8 through 3.14 / Ubuntu 22.04 | `pip install -r requirements.txt`, `pip check`, `python -m compileall -q app.py app_config.py` | dependencies resolve and sources compile | build, public network only |
| Entra challenge, callback, session, API, logout | same | same matrix | `python -m pytest test_app.py` | anonymous visits challenge; callback establishes a session; delegated bearer sent to configured endpoint; logout challenges again | functional, mocked MSAL and HTTP; no account |
| Dependency planner | same | same matrix | `python -m unittest maintenance.test_updater` | select, skip current/overlap, reject invalid evidence or runtime change | offline fixtures |
| Entra browser and Graph | same | CPython 3.12 / Ubuntu 22.04, Chromium | protected pipeline: `python -m pytest maintenance/live_graph.py::test_delegated_me` | real callback, `/call_api` renders Graph `/me` with the test account's object ID, logout | live only with approved isolated tenant |
| External ID, External ID custom domain, B2C sign-in/out and API | same | shared Flask entry point | separate tenant-specific browser runs not configured | user-flow/domain and API-specific results | deferred: separate tenants, policies, custom domain and API consent; Graph workforce lab does not certify these |

Flask, requests and python-dotenv are direct non-identity dependencies. The helper
uses MSAL transitively; do not introduce a direct MSAL pin or switch to a similarly
named PyPI project. The maintainer's default-branch README advertises a numbered
Flask install line, not a GitHub Release. Resolve that line and verify its stable
three-part source version and package metadata. Pin the verified commit archive,
not a mutable branch tip. Unavailable evidence or a changed Python requirement
blocks the run. A runtime migration requires a separate reviewed proposal with
source evidence, README support policy and coordinated test/matrix changes.

## Publishing

Dispatch **Maintain Flask identity dependency** on reviewed `main` only.
Protect `main`, disallow force pushes, and configure `maintenance-publication`
as a **main-only environment with required reviewers**. Store the App key as
an environment secret (never a repository-wide secret). The installation owner
must verify selected-repository access for `id4s-sample-maintenance-automation`
in GitHub App settings: this repo only, contents and PR write, metadata read.
Configure `MAINTENANCE_APP_CLIENT_ID` and `MAINTENANCE_APP_PRIVATE_KEY` by name
via approved storage; no PAT. Rotate keys through the owner. Never include a key
or token in evidence. Requesting the scoped token and checking the returned slug
gate publication; a dispatch or a variable name alone does not prove installation.

Read-only planning checks every open PR against `main` for manifest overlap.
Each candidate build reconstructs the one-line delta on a fresh machine and
verifies its full-file digest. After approval a separate trusted publisher
rechecks the base, evidence, and overlap and regenerates the verified edit. It
does not download build artifacts, install the candidate, or run its code.
The App token pushes/opens only in the current repo. Ordinary PR events run
credential-free CI. There is no auto-merge, repair, approval or CI-dispatch loop.

## Owner checklist: protected live validation

1. Assign an identity lab owner, pipeline owner and GitHub installation owner.
   Record approvals and resource IDs in their protected inventory. Do not copy
   credentials to GitHub Actions, developer machines or other tenants.
2. In an **existing isolated workforce tenant**, look up the lab registration by
   recorded object ID, not display name. Reuse it only if owner, audience,
   permissions, expiry and trust boundary match. Otherwise the owner creates
   one single-tenant **Web** registration, with exactly
   `http://localhost:5000/redirect`. No public client, implicit grants,
   custom API, app role or application permissions. Use only delegated Graph
   `User.Read` and an ordinary test-only member who can consent under existing
   policy. Pre-consent as that user. Do not grant admin consent or weaken MFA,
   Conditional Access or consent policy. An unsupported interactive challenge
   is a blocker, not a reason to exempt the account.
3. Use an existing approved vault and least-privilege federated read connection;
   bind only `lab-client-id`, `lab-client-secret`, `lab-tenant-id`, `lab-username`,
   `lab-password`, and `lab-user-object-id` into the `maintenance-live-vault`
   linked variable group. Check secret expiry without reading values into
   logs. Reuse valid credentials; rotate before expiry, validate replacement,
   then revoke the old one. Do not run legacy provisioning/cleanup scripts
   unattended: they can create credentials and rewrite sample configuration.
4. Create an Azure Pipeline from [the manual pipeline](../maintenance/live-pipeline.yml)
   via a read-only GitHub source connection. Disable PR/CI triggers, fork builds,
   queue-time variable overrides and debug/trace logging. Restrict queue/edit
   permissions. Use disposable hosted agents. Scope group, environment and
   service connections to **this pipeline only**, with external branch control
   requiring protected `refs/heads/main`, failing unknown protection. Require
   an independent approver on `maintenance-live` who checks the exact candidate
   and dependency source SHA before any dependency runs near credentials.
5. Configure `maintenance-commit-status` as an Azure DevOps generic REST
   connection to an owner-managed status service rooted at this repository.
   It must accept `POST statuses/{sha}` and forward only `maintenance/live-graph`
   to GitHub using a separate repo-scoped **statuses:write** identity, never
   the maintenance App key. Authenticate using the protected service connection.
   No existing service or capacity? Record BLOCKED; do not provision billable
   infrastructure. Select the corresponding fork endpoint for a fork lab.
6. Queue from the reviewed main commit that parents the updater PR, with its PR
   number and full head SHA. The pipeline verifies a same-repo App-authored head,
   posts pending, accepts only the one manifest edit, then reports status on the
   same SHA even when the live stage fails. It refuses to run arbitrary PR YAML.
   No screenshots, traces, HTTP dumps, browser profiles or raw Graph output.
   Publish test case outcome and phase only. Before requiring checks on main,
   verify a successful run **and a deliberately rejected live approval** on a
   disposable fork candidate: check both `gh pr checks` and
   `gh api repos/OWNER/REPO/commits/SHA/status`. Pending, skipped, missing or
   stale results are not passes. If status delivery fails/cancellation interrupts
   reporting, leave the check unsatisfied and have the pipeline owner reconcile.

## Fork acceptance order

Open the **draft upstream implementation PR first**. Record its head and local
test results. Never merge upstream to run a test. Obtain independent review of
that SHA before the fork owner lands it on protected fork `main`. Record the
fork baseline, commit relationship and any test-only manifest changes.

The only allowed test fork is `hossnrabbit/ms-identity-python-webapp`, with
`FORK_VALIDATION=enabled`, its own protected environment, a separately registered
`id4s-sample-maintenance-fork-test` App installed **only** on the fork, and
fork-owned lab/status connections. Keys for the same App can mint tokens for
other installations; a second key of the upstream App is **not isolation**.
Never copy an upstream key to a fork. Keep the upstream repo guard unchanged.

On reviewed fork main, set the verified current helper once and dispatch: expect
`current`, no PR. Then use an approved older supported release on fork main and
dispatch again: expect an App-authored PR **into fork main**. Redispatch with
the PR open: expect `overlap`. Record expected/actual, run/PR URLs, authorship,
base/head SHAs, all matrix and protected live results in the upstream draft.
When credentials, approvals or connections are missing, run the offline suite
and mark those legs BLOCKED/NOT RUN. Close only disposable test PRs and remove
only test-owned branches, credentials, consent, app or user by recorded IDs.
Do not delete shared registrations, environments or the draft's head branch.
