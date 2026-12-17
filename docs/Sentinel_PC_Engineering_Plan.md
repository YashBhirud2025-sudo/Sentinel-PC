# Sentinel PC --- Product & Engineering Plan

**Document type:** Product requirements, technical architecture,
implementation workflow and security plan\
**Target platform:** Windows 10/11 (64-bit)\
**Product category:** Local-first desktop system monitor and performance
diagnostic assistant\
**Working name:** Sentinel PC\
**Tagline:** Understand. Monitor. Diagnose.\
**Status:** Planning baseline --- no implementation assumptions should
be treated as completed work.

------------------------------------------------------------------------

## 1. Executive summary

Sentinel PC is a Windows desktop application intended to help users
understand what is happening on their computer when it becomes slow,
noisy, hot or unexpectedly busy.

Windows already exposes extensive system information. The product
opportunity is not to duplicate every advanced operating-system utility.
It is to collect a focused set of measurements, present them clearly,
retain useful local history, identify likely contributors to performance
problems, and explain safe next steps.

The first release is a **read-only monitoring and diagnostics
application**. It must not automatically kill processes, disable
services, change startup settings, modify power plans, alter security
settings or apply system "optimizations".

### Product principles

1.  **Read-only by default:** observe and explain before offering any
    action.
2.  **Local-first:** monitoring data stays on the user's device unless
    the user explicitly exports it.
3.  **Least privilege:** do not require administrator rights for
    ordinary monitoring.
4.  **Evidence before diagnosis:** distinguish measured facts from
    estimates and hypotheses.
5.  **Low overhead:** the monitor must not become a significant source
    of the performance problem.
6.  **Safe failure:** unavailable sensors or permissions must be shown
    as unavailable, never fabricated.
7.  **Transparent recommendations:** explain why a recommendation
    appears and how confident the system is.
8.  **User control:** make monitoring, retention, export and any future
    privileged operation explicit.

------------------------------------------------------------------------

## 2. Problem statement

Users can see CPU, memory, disk, GPU and network numbers in existing
tools, but interpreting them can be difficult. A high reading does not
automatically mean that a process is harmful or that the PC needs
optimization.

Examples of questions Sentinel PC should help answer:

-   Which processes are using the most CPU or memory right now?
-   Has high usage persisted, or was it only a short spike?
-   Is memory pressure increasing over time?
-   Which applications are associated with heavy disk activity?
-   Is overall network traffic high?
-   Is a supported GPU reporting high utilization or temperature?
-   What evidence supports a performance warning?
-   What safe checks can the user perform next?

### Non-goals for the first release

-   Antivirus, malware detection or endpoint protection.
-   Automatic "PC cleaning" or registry cleaning.
-   Automatic process termination.
-   Automatic service or startup-item disabling.
-   Overclocking, undervolting, fan control or power-plan changes.
-   Remote monitoring or cloud account functionality.
-   Collecting keystrokes, window contents, browser history or private
    application data.
-   Claiming that a high-resource process is malware solely because its
    usage is high.

------------------------------------------------------------------------

## 3. Users and primary use cases

### Primary users

-   Windows laptop and desktop users who want understandable performance
    information.
-   Students and developers who run multiple applications.
-   Technical learners who want to inspect resource usage without
    navigating several advanced tools.

### Core use cases

  -----------------------------------------------------------------------
  ID                      User need               Expected application
                                                  behaviour
  ----------------------- ----------------------- -----------------------
  UC-01                   See overall system load Show live CPU, RAM,
                                                  disk and network
                                                  summaries

  UC-02                   Find resource-heavy     Sort and filter
                          applications            processes by measured
                                                  resource usage

  UC-03                   Understand a slowdown   Show recent trends and
                                                  evidence-based
                                                  diagnostic observations

  UC-04                   Check GPU activity      Show GPU metrics when
                                                  supported by available
                                                  hardware/API

  UC-05                   Review temperature      Show supported sensor
                                                  readings, or clearly
                                                  report unavailable

  UC-06                   Review past activity    Store and display
                                                  bounded local history

  UC-07                   Protect privacy         Allow pause, clear
                                                  history and export only
                                                  on request
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 4. Scope and release strategy

### Release 0 --- Engineering foundation

-   Confirm Windows versions and hardware test matrix.
-   Create repository, development environment and coding standards.
-   Build a minimal application shell.
-   Implement logging, configuration and safe shutdown.
-   Add automated tests and CI checks.

### Release 1 --- MVP monitoring

-   System overview: CPU, memory, disk and total network throughput.
-   Process list: PID, process name, CPU and memory.
-   Search, sorting and refresh interval controls.
-   Live charts with a bounded in-memory data window.
-   Local settings and clear error states.
-   No administrator requirement for normal operation.
-   No destructive actions.

### Release 2 --- Diagnostics and history

-   SQLite-backed historical samples with retention limits.
-   Process resource trends where collection is reliable.
-   Rule-based diagnostic observations.
-   Explainable recommendations with evidence and confidence labels.
-   Optional user-controlled report export.

### Release 3 --- Hardware expansion

-   GPU metrics through supported vendor APIs.
-   Temperature and fan/sensor readings through a vetted
    hardware-monitoring integration.
-   Clear compatibility matrix and unavailable-sensor handling.
-   Additional Windows performance counters if justified.

### Release 4 --- Advanced analysis

-   Baseline and anomaly detection.
-   User-configurable alerts.
-   Resource usage comparisons across sessions.
-   Optional ML experiments only after a reliable labelled evaluation
    dataset exists.

**Release gate:** Do not start a later release merely because its
feature is interesting. First meet the acceptance criteria and security
checks for the current release.

------------------------------------------------------------------------

## 5. Requirements

### 5.1 Functional requirements

  --------------------------------------------------------------------------
  ID               Requirement                    Priority Acceptance
                                                           condition
  ---------------- ----------------- --------------------- -----------------
  FR-01            Display overall                      P0 Value refreshes
                   CPU utilization                         at configured
                                                           interval and
                                                           handles missing
                                                           data

  FR-02            Display memory                       P0 Values reconcile
                   used, available                         with the chosen
                   and percentage                          Windows/psutil
                                                           definitions

  FR-03            Display disk                         P0 Clearly
                   activity and                            distinguish disk
                   capacity                                space from disk
                                                           I/O

  FR-04            Display total                        P0 Rate is
                   network                                 calculated from
                   upload/download                         counter deltas
                   rates                                   and handles
                                                           counter reset

  FR-05            List running                         P0 Shows PID, name,
                   processes                               CPU and memory;
                                                           handles process
                                                           exit/permission
                                                           errors

  FR-06            Sort and filter                      P0 Sorting and
                   process list                            search work
                                                           without blocking
                                                           the UI

  FR-07            Display live                         P0 Chart history is
                   history charts                          bounded in memory

  FR-08            Persist user                         P0 Invalid or
                   settings                                corrupt settings
                                                           recover safely

  FR-09            Record local                         P1 Database
                   historical                              retention and
                   samples                                 clear-history
                                                           controls work

  FR-10            Produce                              P1 Every observation
                   diagnostic                              includes
                   observations                            evidence, time
                                                           window and
                                                           limitations

  FR-11            Display GPU                          P2 Only supported
                   metrics                                 metrics are
                                                           shown;
                                                           unsupported state
                                                           is explicit

  FR-12            Display hardware                     P2 No fabricated
                   temperatures                            values; source
                                                           and sensor
                                                           availability are
                                                           shown

  FR-13            Export a                             P2 Export is
                   diagnostic report                       user-initiated
                                                           and warns that
                                                           process names may
                                                           be sensitive

  FR-14            Provide alerts                       P3 Alerts are
                                                           opt-in,
                                                           rate-limited and
                                                           explain the
                                                           trigger
  --------------------------------------------------------------------------

### 5.2 Non-functional requirements

-   UI remains responsive during data collection.
-   Monitoring overhead is measured and documented on reference
    hardware.
-   Application handles process churn and unavailable metrics without
    crashing.
-   Data collection has bounded memory and storage usage.
-   No secrets or personal content are collected.
-   Application runs without administrator elevation for core features.
-   Logs are local, size-limited and do not contain sensitive
    command-line arguments.
-   Dependencies are pinned and reviewed.
-   Builds are reproducible to the extent practical and distributed
    artifacts are integrity-checked.

------------------------------------------------------------------------

## 6. Proposed technology stack

Choose the smallest reliable stack. Avoid adding a library unless it
solves a defined requirement.

  -----------------------------------------------------------------------------------
  Layer              Recommended tool        Purpose             Notes
  ------------------ ----------------------- ------------------- --------------------
  Language           Python 3.12+ (64-bit)   Application logic   Confirm exact
                                                                 supported version
                                                                 during setup

  Desktop UI         PySide6                 Windows desktop     Use Qt signals/slots
                                             interface           and worker threads

  System metrics     psutil                  CPU, memory, disk,  Validate
                                             network and process Windows-specific
                                             metadata            semantics

  Windows-specific   Windows Performance     Counters not        Add only when
  metrics            Counters / PDH,         adequately covered  required
                     selectively             by psutil           

  GPU metrics        NVIDIA NVML via         Supported NVIDIA    Optional; handle
                     `nvidia-ml-py`          GPU telemetry       no-NVIDIA systems

  Other GPU vendors  Vendor-supported APIs,  Hardware-specific   Do not promise
                     later                   telemetry           universal GPU
                                                                 support

  Sensor integration LibreHardwareMonitor,   Temperature and     Review licensing,
                     evaluated as optional   sensor readings     provenance,
                     integration                                 packaging and
                                                                 permissions first

  Charts             PyQtGraph               Live time-series    Keep plotted history
                                             charts              bounded

  Database           SQLite via Python       Local history and   Parameterized SQL;
                     `sqlite3`               settings metadata   schema migrations

  Data validation    Pydantic (optional)     Validate            Avoid unnecessary
                                             configuration and   abstraction
                                             structured          
                                             diagnostic records  

  Testing            pytest, pytest-qt       Unit, integration   Use mocks for
                                             and UI tests        hardware-dependent
                                                                 tests

  Static checks      Ruff, mypy (where       Linting and type    Configure in project
                     practical)              checks              

  Packaging          PyInstaller             Initial Windows     Test clean-machine
                                             executable          installation
                                             packaging           

  CI                 GitHub Actions          Automated tests and Do not place secrets
                                             build checks        in repository

  Version control    Git                     Source history and  Use feature branches
                                             review              and tagged releases
  -----------------------------------------------------------------------------------

### Official documentation and project resources

-   Python: https://docs.python.org/3/
-   PySide6 / Qt for Python: https://doc.qt.io/qtforpython-6/
-   psutil: https://psutil.readthedocs.io/
-   psutil project: https://github.com/giampaolo/psutil
-   Windows Performance Counters:
    https://learn.microsoft.com/en-us/windows/win32/perfctrs/about-performance-counters
-   PDH functions:
    https://learn.microsoft.com/en-us/windows/win32/perfctrs/using-the-pdh-functions-to-consume-counter-data
-   NVIDIA NVML: https://developer.nvidia.com/management-library-nvml
-   NVIDIA Python bindings: https://pypi.org/project/nvidia-ml-py/
-   LibreHardwareMonitor:
    https://github.com/LibreHardwareMonitor/LibreHardwareMonitor
-   PyQtGraph: https://www.pyqtgraph.org/
-   SQLite: https://www.sqlite.org/docs.html
-   pytest: https://docs.pytest.org/
-   pytest-qt: https://pytest-qt.readthedocs.io/
-   Ruff: https://docs.astral.sh/ruff/
-   PyInstaller: https://pyinstaller.org/en/stable/
-   GitHub Actions: https://docs.github.com/en/actions

Before selecting or redistributing any third-party component, verify its
current license, supported versions, maintenance status, security
advisories and redistribution requirements. A link in this plan is a
research starting point, not approval to bundle the project.

------------------------------------------------------------------------

## 7. System architecture

### 7.1 High-level data flow

``` text
Windows operating system and supported hardware APIs
                      |
                      v
             Data collector layer
       +--------------+---------------+
       |              |               |
    psutil        Windows APIs     Optional vendor
                                  / sensor adapters
       |              |               |
       +--------------+---------------+
                      |
                      v
              Normalized metrics
                      |
             +--------+---------+
             |                  |
             v                  v
       Live state cache    History writer
             |                  |
             v                  v
       Diagnostic rules      SQLite
             |                  |
             +--------+---------+
                      |
                      v
              Application services
                      |
                      v
                PySide6 UI
```

### 7.2 Architectural rules

-   UI widgets must not call slow operating-system APIs directly.
-   Collectors run in controlled worker threads or a dedicated
    collection service.
-   UI receives immutable metric snapshots through Qt signals.
-   Collection intervals are centrally configured and rate-limited.
-   Each metric includes value, unit, timestamp, source and
    availability/error state.
-   The diagnostic engine consumes normalized metrics; it does not
    access Windows APIs directly.
-   Database access is isolated behind a repository/data-access module.
-   Optional hardware integrations must be isolated so their failure
    cannot crash core monitoring.

### 7.3 Metric data model

Every metric should have a consistent representation:

``` text
MetricSample
- metric_id
- value
- unit
- timestamp_utc
- source
- status: valid | unavailable | permission_denied | error
- details (optional, sanitized)
```

Do not silently substitute zero for unavailable data. Zero means a
measured value of zero; unavailable means no trustworthy measurement was
obtained.

### 7.4 Collection cadence

Initial suggested defaults, to be tuned through profiling:

  ------------------------------------------------------------------------
  Data                              Initial interval Reason
  --------------------- ---------------------------- ---------------------
  CPU and memory                            1 second Responsive overview
  summary                                            without excessive
                                                     polling

  Process list                          2--3 seconds More expensive and
                                                     subject to process
                                                     churn

  Disk/network rates                        1 second Calculate from
                                                     cumulative counter
                                                     deltas

  GPU                                   1--2 seconds Depends on API and
                                                     hardware support

  Temperature                           2--5 seconds Sensor polling can be
                                                     expensive or
                                                     unavailable

  Database persistence                 5--15 seconds Avoid writing every
                                                     UI refresh
  ------------------------------------------------------------------------

Provide a lower-frequency mode. Do not collect faster than necessary.
Measure the application's own CPU and memory usage at each cadence.

------------------------------------------------------------------------

## 8. Suggested repository structure

``` text
sentinel-pc/
├── README.md
├── LICENSE
├── SECURITY.md
├── CONTRIBUTING.md
├── pyproject.toml
├── requirements.lock
├── .gitignore
├── .github/
│   └── workflows/
│       └── ci.yml
├── docs/
│   ├── PRODUCT_PLAN.md
│   ├── ARCHITECTURE.md
│   ├── SECURITY_THREAT_MODEL.md
│   ├── DATA_DICTIONARY.md
│   ├── TEST_PLAN.md
│   ├── COMPATIBILITY.md
│   └── decisions/
│       └── 0001-local-first-read-only.md
├── src/
│   └── sentinel_pc/
│       ├── __init__.py
│       ├── main.py
│       ├── app.py
│       ├── config/
│       │   ├── settings.py
│       │   └── defaults.py
│       ├── collectors/
│       │   ├── base.py
│       │   ├── cpu_memory.py
│       │   ├── disk.py
│       │   ├── network.py
│       │   ├── processes.py
│       │   ├── gpu_nvidia.py
│       │   └── sensors.py
│       ├── models/
│       │   ├── metrics.py
│       │   └── diagnostics.py
│       ├── services/
│       │   ├── collection_service.py
│       │   ├── diagnostic_service.py
│       │   ├── history_service.py
│       │   └── export_service.py
│       ├── diagnostics/
│       │   ├── rules.py
│       │   └── explanations.py
│       ├── storage/
│       │   ├── database.py
│       │   ├── repositories.py
│       │   └── migrations/
│       ├── ui/
│       │   ├── windows/
│       │   ├── widgets/
│       │   ├── viewmodels/
│       │   └── resources/
│       └── security/
│           ├── redaction.py
│           └── safe_export.py
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── ui/
│   ├── fixtures/
│   └── performance/
├── scripts/
│   ├── dev_setup.ps1
│   └── build_windows.ps1
└── build/
```

Do not create every file as empty scaffolding on day one. Add modules as
the corresponding phase begins.

------------------------------------------------------------------------

## 9. Detailed implementation workflow

### Phase 0 --- Validate assumptions

**Tasks** 1. Confirm supported Windows versions and 64-bit requirement.
2. List reference machines: CPU, RAM, GPU vendor/model, Windows build.
3. Check whether the app must support machines without dedicated GPUs.
4. Compare the required metrics against psutil and Windows APIs. 5.
Verify licenses and packaging restrictions for optional dependencies. 6.
Write down known limitations before UI design.

**Deliverables** - `docs/COMPATIBILITY.md` - `docs/DATA_DICTIONARY.md` -
A short dependency/license review.

**Exit criteria** - Every MVP metric has a known data source, unit,
sampling method and failure state.

### Phase 1 --- Repository and development environment

**Tasks** 1. Create a Git repository. 2. Create a Python virtual
environment. 3. Add `pyproject.toml` and pinned dependency lock file. 4.
Configure Ruff and pytest. 5. Add CI for supported Python/Windows
combinations. 6. Add structured, privacy-safe local logging. 7. Create
the minimal PySide6 application window.

**Deliverables** - Reproducible setup instructions. - CI passing on a
clean checkout. - Application launches and exits cleanly.

**Exit criteria** - A second developer can set up the project from the
README without undocumented manual steps.

### Phase 2 --- Core metric collectors

Implement in this order:

1.  CPU utilization.
2.  Memory totals, available memory and utilization.
3.  Disk capacity separately from disk I/O.
4.  Total network upload/download rates from counter deltas.
5.  Process enumeration and per-process CPU/memory.
6.  Error handling for process exit, access denied and unavailable data.

**Tasks** - Define the normalized metric models. - Keep collection
separate from UI. - Add unit conversion in one shared location. - Use
monotonic time for interval calculations. - Handle counter reset,
first-sample warm-up and system sleep/resume. - Avoid repeated expensive
process queries where a single snapshot is sufficient.

**Deliverables** - Collector modules. - Unit tests with mocked
operating-system responses. - A simple console/debug view for validating
readings.

**Exit criteria** - Collectors return valid, timestamped samples or
explicit error states and never crash the application due to a single
inaccessible process.

### Phase 3 --- UI and live dashboard

**Tasks** 1. Build the overview page. 2. Add CPU, RAM, disk and network
cards. 3. Add process table with search and sorting. 4. Add live charts
with a fixed-size ring buffer. 5. Add pause/resume and refresh interval
controls. 6. Add loading, unavailable and error states. 7. Keep UI
updates on the main Qt thread; collectors run separately.

**Deliverables** - Usable MVP interface. - UI tests for core
interactions. - Responsiveness test under process churn.

**Exit criteria** - The UI remains responsive during repeated collection
and does not grow memory without bound.

### Phase 4 --- History and local storage

**Tasks** 1. Define SQLite schema and migration approach. 2. Store only
metrics required for the feature. 3. Add configurable retention period
and database size limit. 4. Add a clear-history action. 5. Handle
database locked, corrupted or unavailable cases safely. 6. Ensure all
SQL uses parameterized statements. 7. Add graceful shutdown and
transaction handling.

**Deliverables** - Local history view. - Database migration tests. -
Retention and clear-history tests.

**Exit criteria** - History survives restart, respects retention and can
be deleted by the user.

### Phase 5 --- Diagnostic engine

Start with transparent rules, not a language model.

Each diagnostic must contain: - Title and severity. - Observation
window. - Measured evidence and thresholds. - Possible explanation, not
unsupported certainty. - Safe suggested checks. - Confidence and known
limitations. - Timestamp and rule version.

Example rule concept:

``` text
IF memory pressure remains high across several samples
AND one or more processes account for a meaningful share
THEN show a "High memory pressure" observation,
list measured contributors,
and suggest reviewing those applications.
```

Rules must account for context. High CPU during a game, compile, update
or video render may be expected. A single spike should not trigger a
persistent warning.

**Deliverables** - Rule catalogue. - Unit tests for positive, negative
and boundary cases. - Diagnostic explanation documentation.

**Exit criteria** - Every warning is reproducible from recorded evidence
and does not claim a root cause that the data cannot establish.

### Phase 6 --- GPU and temperature integrations

**Tasks** 1. Add NVIDIA metrics through NVML where supported. 2. Detect
unsupported GPU/vendor/API conditions. 3. Evaluate LibreHardwareMonitor
integration for temperature sensors. 4. Review project license,
redistribution, process model and required permissions. 5. Test on
hardware with missing or inaccessible sensors. 6. Document sensor naming
and hardware-specific limitations.

**Deliverables** - Optional adapter modules. - Hardware compatibility
matrix. - Tests for no-GPU, unsupported-GPU and unavailable-sensor
states.

**Exit criteria** - Core monitoring remains functional if all optional
hardware integrations fail.

### Phase 7 --- Security, performance and release

**Tasks** 1. Complete threat-model review. 2. Run dependency and static
security checks. 3. Test on a standard non-admin Windows account. 4.
Profile idle and active monitoring overhead. 5. Test long-running
stability and database retention. 6. Build the executable on a clean
Windows runner. 7. Test install, launch, upgrade and uninstall. 8.
Verify artifact hashes and publish release notes. 9. Document known
limitations and data handling.

**Deliverables** - Release candidate. - Test report. - Security review
checklist. - Build and release instructions.

**Exit criteria** - No unresolved critical/high-severity security issue;
core tests pass; monitoring overhead is within the project's documented
budget; all known limitations are disclosed.

------------------------------------------------------------------------

## 10. Security and privacy plan

Security is a design requirement, not a final polishing task.

### 10.1 Threat model

  -----------------------------------------------------------------------
  Threat                  Example                 Mitigation
  ----------------------- ----------------------- -----------------------
  Excessive privilege     App requests admin      Run as standard user;
                          rights for ordinary     isolate optional
                          metrics                 privileged features

  Data leakage            Export includes         Minimize collection;
                          usernames or process    redact exports; user
                          command lines           preview and
                                                  confirmation

  Malicious dependency    Compromised or          Pin dependencies,
                          typosquatted package    verify package names,
                                                  review maintainers and
                                                  advisories

  Unsafe process action   User terminates a       MVP has no kill action;
                          critical system process future action requires
                                                  safeguards and
                                                  confirmation

  Database injection      Malformed values reach  Parameterized queries
                          SQL                     and schema validation

  Local data exposure     Another local user      Store under user
                          reads diagnostic        profile with normal
                          history                 Windows ACLs; avoid
                                                  secrets

  Log leakage             Logs include            Structured allowlisted
                          command-line arguments  logging and redaction
                          or paths                

  Resource exhaustion     Too-frequent polling or Rate limits, bounded
                          unlimited history       buffers, retention and
                                                  database quotas

  UI spoofing or          False diagnosis         Show evidence, source,
  misleading advice       presented as fact       uncertainty and rule
                                                  version

  Update tampering        User runs a modified    Publish signed releases
                          installer               when signing is
                                                  available; provide
                                                  hashes and secure
                                                  distribution
  -----------------------------------------------------------------------

### 10.2 Data minimization

Collect only what is necessary: - Aggregate system metrics. - Process
name, PID and resource counters needed for display. - Sensor values from
supported hardware APIs. - Timestamps and collector status.

Do not collect by default: - Full command lines. - Environment
variables. - File contents. - Browser data. - Keystrokes or
screenshots. - Passwords, tokens or credentials. - Network packet
payloads. - User documents or application content.

Process names and application usage can still reveal personal
information. Treat exported reports as potentially sensitive.

### 10.3 Privilege model

-   Core MVP must run as a normal user.
-   Do not add a Windows service in the MVP.
-   Do not use undocumented kernel drivers.
-   Do not bypass access controls to inspect protected processes.
-   If a future feature genuinely requires elevation, separate it into a
    narrowly scoped, documented component with explicit consent and a
    threat review.
-   Never silently elevate or relaunch as administrator.

### 10.4 Process-management safety

The MVP is read-only. If process termination is ever considered in a
later release: - Make it an explicit user action. - Display process
name, PID, publisher/path when safely available and the impact
warning. - Protect critical Windows processes and deny unsafe targets. -
Require a second confirmation. - Never terminate processes automatically
based only on a diagnostic rule. - Log the user's action locally without
storing unnecessary sensitive details.

### 10.5 Local database and exports

-   Store database in the current user's application-data directory.
-   Apply normal user-only Windows file permissions.
-   Do not store credentials or secrets.
-   Use parameterized SQL.
-   Apply schema migrations and integrity checks.
-   Set retention and size limits.
-   Export only on explicit user request.
-   Show a preview and privacy warning before export.
-   Provide a clear-history function.
-   Do not transmit telemetry in the MVP.

### 10.6 Dependency and supply-chain security

-   Use exact, reviewed dependency names.
-   Pin direct and transitive dependencies in a lock file.
-   Review licenses before bundling.
-   Run dependency vulnerability checks in CI.
-   Update dependencies deliberately and test upgrades.
-   Do not execute downloaded scripts blindly.
-   Keep signing keys and release secrets out of source control.
-   Use protected release workflows and verify build artifacts.

------------------------------------------------------------------------

## 11. Testing strategy

### Unit tests

-   CPU and memory conversion.
-   Network rate calculation from counter deltas.
-   Counter reset and first-sample handling.
-   Process disappearance and permission errors.
-   Diagnostic thresholds and boundary conditions.
-   Data redaction.
-   Retention calculations.
-   Configuration validation.

### Integration tests

-   Collector to normalized metric pipeline.
-   Metrics to database persistence.
-   Database to history view.
-   Diagnostic rules using recorded sample fixtures.
-   Optional GPU/sensor adapter failure isolation.

### UI tests

-   Dashboard displays valid and unavailable states.
-   Sorting and filtering process list.
-   Pause/resume collection.
-   Refresh interval changes.
-   Clear-history confirmation.
-   Export preview and cancellation.

### Performance and reliability tests

-   Measure idle CPU and RAM overhead.
-   Measure overhead at each sampling interval.
-   Run for at least several hours.
-   Simulate hundreds of changing processes where practical.
-   Check memory growth and database size.
-   Test sleep/resume and network disconnect/reconnect.
-   Test on systems without NVIDIA GPUs and without readable temperature
    sensors.

### Security tests

-   Run as standard user.
-   Check no unexpected outbound network traffic.
-   Inspect logs and exports for sensitive fields.
-   Test malformed configuration and database input.
-   Check dependency vulnerabilities.
-   Verify no privileged operation is invoked by ordinary monitoring.

------------------------------------------------------------------------

## 12. Definition of done

A feature is not complete merely because it appears on screen.

A feature is complete only when: 1. Its data source and units are
documented. 2. Normal, unavailable and error states are handled. 3.
Collection does not block the UI. 4. Tests cover normal and failure
cases. 5. It respects privacy and least privilege. 6. It has bounded
CPU, memory and storage cost. 7. It has been tested on a real Windows
machine. 8. User-facing wording does not overstate what the measurement
proves.

### MVP release checklist

-   [ ] App launches and closes reliably.
-   [ ] CPU, RAM, disk and total network metrics work.
-   [ ] Process list supports search and sorting.
-   [ ] Live charts use bounded memory.
-   [ ] Collection runs outside the UI thread.
-   [ ] Missing metrics are not represented as zero.
-   [ ] App runs without administrator privileges.
-   [ ] No automatic process termination or system changes exist.
-   [ ] No telemetry or network upload exists.
-   [ ] Logs are sanitized and bounded.
-   [ ] Unit, integration and UI tests pass.
-   [ ] Long-running test completed.
-   [ ] Clean-machine packaging test completed.
-   [ ] README, compatibility notes and known limitations are current.

------------------------------------------------------------------------

## 13. Development tools and workstation setup

### Required

-   Windows 10/11 64-bit development machine.
-   Python 3.12+.
-   Git.
-   Visual Studio Code or another Python IDE.
-   PowerShell.
-   Internet access for dependency installation and documentation.
-   A standard (non-admin) Windows account for security testing.

### Recommended VS Code extensions

-   Python (Microsoft).
-   Pylance (Microsoft).
-   Ruff.
-   GitHub Actions.
-   GitLens (optional).

### Useful Windows utilities for validation

-   Windows Task Manager --- compare aggregate metrics.
-   Process Explorer --- inspect process details during debugging.
-   Performance Monitor --- validate Windows counters.
-   Event Viewer --- inspect relevant application/system errors.
-   Windows Security --- review local protection status.

These are validation tools, not dependencies that Sentinel PC should
require users to install.

### Initial environment commands

Run in PowerShell from the repository root:

``` powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install PySide6 psutil pyqtgraph pytest pytest-qt ruff
pip freeze
```

After the dependency set is reviewed, create and maintain a proper lock
file. Do not treat `pip freeze` from an arbitrary machine as a reviewed
dependency policy.

------------------------------------------------------------------------

## 14. Suggested project milestones

The estimates below are planning estimates for one developer learning
while building. Actual duration depends on hardware access, debugging
and the level of polish.

  ------------------------------------------------------------------------------
  Milestone               Work                    Completion evidence
  ----------------------- ----------------------- ------------------------------
  M0                      Research and scope      Compatibility and data-source
                                                  matrix

  M1                      Project foundation      App shell, environment, CI

  M2                      Core collectors         Verified
                                                  CPU/RAM/disk/network/process
                                                  readings

  M3                      MVP dashboard           Responsive live UI and process
                                                  table

  M4                      Stability               Error handling, bounded
                                                  buffers and overhead report

  M5                      History                 SQLite persistence, retention
                                                  and clear-history

  M6                      Diagnostics             Tested, explainable rule
                                                  engine

  M7                      Hardware expansion      Optional GPU/sensor support

  M8                      Release                 Security review, packaging and
                                                  user documentation
  ------------------------------------------------------------------------------

**Recommended sequence:** finish M0--M4 before adding history, AI or
optimization features.

------------------------------------------------------------------------

## 15. Research questions to resolve before implementation

These are explicit decisions, not assumptions:

1.  Which Windows versions will be officially supported?
2.  Is Windows 10 support required, or is Windows 11 sufficient?
3.  Which GPU vendors must be supported in the first public release?
4.  Should history be enabled by default, and what should its retention
    period be?
5.  What idle CPU/RAM overhead budget is acceptable on the reference
    laptop?
6.  Is a portable executable sufficient for the first release?
7.  Which sensor integration can be redistributed under its license?
8.  Which diagnostic rules provide useful results without generating
    excessive false alarms?

Record decisions in `docs/decisions/` with date, context, options,
decision and consequences.

------------------------------------------------------------------------

## 16. First implementation sprint

Do not begin by building the complete dashboard.

### Sprint goal

Prove that Sentinel PC can safely collect and display trustworthy core
metrics on Windows.

### Tasks, in order

1.  Create the Git repository and Python environment.
2.  Add the initial project structure.
3.  Create a minimal PySide6 window.
4.  Implement CPU and memory collectors using psutil.
5.  Add unit tests for collector output and unavailable/error cases.
6.  Display CPU and memory in the UI.
7.  Move collection into a worker and communicate through Qt signals.
8.  Measure the application's own CPU and memory usage.
9.  Run it as a standard Windows user.
10. Document results and limitations before adding disk, network or
    process metrics.

### Sprint acceptance criteria

-   Application launches on the target Windows machine.
-   CPU and memory values update at the chosen interval.
-   UI remains responsive.
-   A collector error does not crash the application.
-   No administrator permission is requested.
-   Tests pass.
-   The app's own resource usage is recorded.

------------------------------------------------------------------------

## 17. Final product direction

Sentinel PC should be developed as a **trustworthy local diagnostic
assistant**, not an aggressive optimizer or a decorative dashboard.

Its value should come from: - Accurate and clearly sourced
measurements. - Useful historical context. - Explainable diagnostics. -
Low monitoring overhead. - Safe defaults and strong privacy. - Honest
hardware compatibility reporting.

The first engineering objective is deliberately narrow: build a stable,
low-overhead, read-only Windows monitor for CPU, memory, disk, network
and processes. Once that foundation is measured and tested, expand into
history, diagnostics, GPU and sensor integrations.
