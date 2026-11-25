# CKILS Project Journey

A running log of this project, from the first ask to the day it's declared done. Updated as
milestones happen — new entries get appended at the bottom, oldest first.

**Note on how progress is tracked:** the training platform's "mark reviewed & merged" checkboxes
are saved locally in your browser only — Claude cannot see them remotely. Instead, this log gets a
timestamped entry each time finished lesson code comes back to a Claude Code chat for review,
which is the natural checkpoint in the workflow anyway.

---

## 2026-08-26 — Kickoff & planning

**21:03** — Project started. Asked for a plan to execute the POC described in
`POC - Proof Of Concept - theory.docx`, using an (at the time empty) `Welcome_page_explaining`
file to explain the project. Read the full theory doc: it specifies **CKILS** (Contextual Keyboard
Input Locale Switcher) — a Windows background service that auto-switches keyboard input language
(Hebrew/English) based on which app/window has focus, with a 3-tier detection architecture, 9
measurable success criteria, a 5-case test matrix, and a 6-week roadmap.

Mid-planning, a separately pasted draft plan turned out to describe a *different* project (a
UI-language/translation website) based on a mismatched guess rather than the actual theory doc.
Confirmed with you that the real docx content — CKILS — is the target; the pasted draft was set
aside.

Clarified through discussion:
- Initial tech-stack pick was Rust (`windows-rs`) for direct Win32 access.
- Revealed this is a **course project for learning to code and build AI**, not a delivery task —
  reframed everything around learning, not just output.
- Switched the stack decision to **Python** (`pywin32`), since it reaches the same Win32 APIs with
  far less ceremony than Rust, fitting a first coding project.
- A "website" idea was clarified to mean a **learning-guide site**, not the POC itself (a browser
  can't control other native apps' keyboard state, so it can't be the actual product).
- Timeline: up to 4 weeks, less if possible. Scope: "do as much as we can," prioritized so a
  partial build still yields a valid answer per the charter's own Go/Go-with-Conditions/No-Go
  framework.
- Landed on a two-track plan: **Track A** — a learning-guide site, built entirely by Claude — and
  **Track B** — the actual CKILS Python code, written by you, reviewed and merged in by Claude
  after each lesson.

Plan approved. Saved at `C:\Users\liran\.claude\plans\hi-i-want-to-scalable-book.md`.

**21:05–21:10** — Execution began:
- Initialized a git repository in the project folder.
- Wrote `Welcome_page_explaining.md` (replacing the empty placeholder) — the project's plain-language
  explainer: the problem, the core hypothesis, the 3-tier architecture, scope, success criteria,
  and current status.
- Created the `ckils-poc/` folder for Track B's code, plus a `.gitignore` for the Python venv.

**21:15** — Built and published the Track A learning-guide site as a Claude Artifact — you named it
**the training platform**. Live at:
`https://claude.ai/code/artifact/f6d5d3c8-41c7-467e-b4d6-16313baaa78c`

First version shipped Week 1's three lessons (environment setup, focus-change detection, process
identification) plus an outline preview of Weeks 2–4.

**21:35** — Feedback: the first version of the lessons used fill-in-the-blank code stubs with
hints, assuming knowledge you don't have yet ("most of the thing i dont know"). Clarified your
baseline: comfortable with Python up through concepts like PCA (i.e. general Python fluency from a
data-science-flavored course), but new to OS-level/Win32 programming specifically.

Rewrote all three Week 1 lessons: full working code shown upfront (no blanks), a "new words"
glossary per lesson for jargon (library, handle, callback, hook, process, PID, etc.), and a
line-by-line walkthrough of what each piece of code does and why, before asking you to type and run
it. Republished to the same link.

**21:43** — Requested this journal, to document the project from here through to completion.

---

## 2026-08-27 — Lesson 1.1 complete

**09:18** — Brought back working code for Lesson 1.1 (say hello to Win32): correctly used
`win32gui.GetForegroundWindow()` to get the focused window's handle and `win32gui.GetWindowText()`
to read its title, with accurate comments showing real understanding of what each call does.
Asked a sharp clarifying question — correctly noticed that neither `GetWindowText` nor the
suggested `GetClassName` stretch can identify *language*, only *which window/app is focused*.
Confirmed: window identity is just the lookup key for a language-rule table that gets built in
Week 2 — it was never meant to reveal language itself. Reviewed, correct, merged into
`ckils-poc/week1/hello_win32.py`.

---

## 2026-08-27 — First real bug: `SetWinEventHook` isn't in pywin32

**09:36** — Lesson 1.2 hit `AttributeError: module 'win32api' has no attribute 'SetWinEventHook'`.
Verified against pywin32's actual C source (`win32apimodule.cpp`) — confirmed `SetWinEventHook` is
genuinely not wrapped by pywin32 at all; it's one of the Win32 API's gaps in that library. The fix,
confirmed against a working real-world example, is calling it via `ctypes.windll.user32` directly
instead, with the callback explicitly typed via `ctypes.WINFUNCTYPE` and kept alive in a variable
(a Python-garbage-collection pitfall specific to handing callbacks to raw C functions). A second,
unrelated bug was also caught in the same code: `win32gui.pumpMessages()` needed a capital P
(`PumpMessages`) — Python is case-sensitive.

This was a mistake in the lesson content itself (an unverified assumption baked into the original
Week 1 teaching material), not a learner error. Corrected `ckils-poc/week1/focus_watcher.py`, and
updated both Lesson 1.2 and 1.3 on the training platform to the verified `ctypes`-based approach so
the same wall isn't hit twice.

---

## 2026-08-27 — Consolidated onto the real project folder

**09:49** — Discovered a folder mismatch: all setup so far (git repo, docs, Week 1 code) had been
built in `Language Change Project`, a folder with no GitHub connection — while the user was
actually coding in PyCharm inside `C:\Users\liran\Personal_Project`, which turned out to already be
a real, working project: its own venv, a git repo, and a remote already pointed at
**github.com/Liran-Martfel/CKILS_Project_08.2026**, with one commit ("version 1.0") already pushed.
The user had also already applied the `ctypes` fix from the previous entry directly into
`Personal_Project/ckils-poc.py` independently.

Consolidated everything onto `Personal_Project` as the single real project home: copied the theory
doc, `Welcome_page_explaining.md`, and this journal over; restructured code under `week1/`
(`hello_win32.py` for lesson 1.1, `focus_watcher.py` for lesson 1.2 — moved from the root-level
`ckils-poc.py`); added a `.gitignore` (none existed yet, and `.venv` wasn't being tracked but also
wasn't formally excluded). The `Language Change Project` folder is retired — no further work will
happen there. Nothing has been pushed to GitHub as part of this cleanup; the user is handling
commits/pushes themselves going forward.

---

## 2026-08-27 — Finding: Alt-Tab fires multiple foreground events

**09:55** — Running `focus_watcher.py`, noticed `Focus changed!` prints multiple times per single
Alt-Tab switch. Confirmed this is real Windows behavior, not a bug: Alt-Tab shows a temporary
switcher overlay before landing on the target window, and that overlay itself briefly takes
foreground, firing its own `EVENT_SYSTEM_FOREGROUND` — so one Alt-Tab can fire 2-3 events.

Noted as a real design constraint for Week 2's rule engine: it can't react blindly to every event
fired and will need to check whether the window/process actually changed from the last one it
acted on before applying a language switch, to avoid redundant/flickery switching from event
bursts like this.

---

## 2026-08-27 — Week 1 complete; Week 2 lessons built

**10:23** — Week 1 finished: `hello_win32.py` (1.1), `focus_watcher.py` (1.2, fixed and confirmed
working), and lesson 1.3 (process identification, fixed a tuple-unpacking bug independently along
the way) all working. Along the way, confirmed a real OS finding: Alt-Tab fires multiple
`EVENT_SYSTEM_FOREGROUND` events per switch (its overlay briefly takes foreground itself) — noted
as a constraint for Week 2's rule engine. Also clarified that tab-level detection (switching Gmail
↔ Google Search in one browser window) is out of scope for Week 1 by design — no focus event fires
for tab switches at all, since the window itself never loses focus; that's Week 3 territory
(matches the charter's own TC-02 test case).

User asked whether leaving Week 2 as an outline meant self-directed research was expected — clarified
that was never the intent; per the plan, later weeks were deliberately left light only until Week 1
was actually finished. Verified the Week 2 Win32 mechanics properly this time before writing
anything (learned from the Week 1 `SetWinEventHook` mistake): confirmed `win32api.GetKeyboardLayoutList()`,
`win32api.GetKeyboardLayout(thread_id)`, and `win32con.WM_INPUTLANGCHANGEREQUEST` are all real,
pywin32-wrapped functions. Built and published all four Week 2 lessons in full teaching style
(2.1 force-switch by hand, 2.2 rule engine, 2.3 override guard, 2.4 latency measurement).

---

## 2026-08-27 — Lesson 2.2 debugging: three real bugs, one real finding

**11:29** — Working through lesson 2.2 (rule engine) surfaced a genuinely productive debugging
session:

1. **Blocking import bug:** `from week1.focus_watcher import WinEventProcType` executed that
   entire module on import — including its own blocking `PumpMessages()` call at the bottom — so
   the script never reached its own hook registration. Fixed by removing the unused import.
2. **Case-sensitivity bug:** `RULES` used lowercase keys (`'notepad.exe'`), but `psutil` reported
   `'Notepad.exe'` (capital N) on this machine — an exact-match dict lookup silently failed every
   time. Fixed with `RULES.get(exe_name.lower())`.
3. **Real architecture finding, not a bug:** Windows 11's built-in Calculator doesn't run as
   `calculator.exe` — its window belongs to `ApplicationFrameHost.exe`, a wrapper Windows puts
   around modern Store-style apps. Worse, even after matching that process name, the actual
   switch silently did nothing: `ApplicationFrameHost.exe` is only the title-bar/frame window: the
   real app content (and the thread actually receiving keystrokes) lives in a separate child
   window, usually owned by a different process. `PostMessage` succeeded but landed on the wrong
   thread. Confirmed this isn't a one-off guess — the charter's own test matrix already separates
   "Modern Windows (UWP)" as its own testbed category for exactly this reason. Decision: treat
   proper UWP-app targeting as Week 3/4 "edge case" work, not something Week 2's simple rule engine
   needs to solve — swapping the Hebrew test app to a classic (non-UWP) app instead to keep Week 2
   moving.

Also reconfirmed along the way: `-0xfc2fbf3` (Hebrew HKL from lesson 2.1) is correct — proven by
the identical code path already working for English/Notepad.

---

## 2026-08-27 — Lesson 2.2 working end to end

**11:38** — Confirmed working: Alt-Tabbing between two apps now visibly switches the keyboard
language automatically. Two more fixes along the way, found independently:

1. **Bad test app, not a bug:** confirmed Calculator (`ApplicationFrameHost.exe`) genuinely
   doesn't work with this approach, as diagnosed earlier. Swapped the test pair to **Chrome and
   Notepad** — both ordinary desktop apps — which resolved it immediately.
2. **Duplicate Hebrew layout entries:** the machine has more than one installed layout matching
   LCID `0x040D` (Hebrew) — an easy trap, since filtering by LCID alone doesn't guarantee a unique
   match if more than one is registered. Confirmed by testing: **`-0xfc2fbf3` is the correct one**;
   an earlier attempt used a different Hebrew-matching entry that didn't actually work.

Lesson 2.2 (rule engine) is now genuinely complete and verified working, not just "no errors
thrown." Next: 2.3 (override guard) and 2.4 (latency measurement).

---

## 2026-08-30 — "My code disappeared" — a stale-path bug in the lessons

**14:23** — User reported all Week 2 code missing from PyCharm. Investigated: nothing was
actually lost — `week2/list_layouts.py` and `week2/rule_engine.py` were sitting safely committed
in git, just nested under `ckils-poc/week2/` instead of the expected flat `week2/` (matching
`week1/`). Root cause: the training platform's Week 2 lesson instructions still said
`"Create ckils-poc/week1/..."` / `"ckils-poc/week2/..."` — leftover paths from before the project
was consolidated onto `Personal_Project` directly, never updated after that move. The user
followed the (wrong) instructions correctly; this was a lesson-content bug, not user error, same
category as the earlier `SetWinEventHook` mistake.

Fixed properly: moved both files from `ckils-poc/week2/` to `week2/` via `git mv` (preserving
history, staged but left uncommitted per the user's own commit workflow), removed the now-empty
`ckils-poc/` folder, and stripped every stale `ckils-poc/` prefix from all six affected lesson
instructions (1.1, 1.2, 1.3, 2.1, 2.2, 2.3) on the training platform so future lessons don't repeat
this.

---

## 2026-08-30 — One code folder: `week1/` and `week2/` moved under `ckils/`

**14:26** — At the user's request, tidied the project structure: both `week1/` and `week2/` now
live under a single parent folder, `ckils/` (`ckils/week1/`, `ckils/week2/`), instead of sitting
loose at the project root. Moved via `git mv` (staged, uncommitted — left to the user). Updated
every affected lesson path on the training platform to match (`ckils/week1/...`,
`ckils/week2/...`), so future weeks (3, 4, ...) land in the right place from the start instead of
repeating the stale-path issue from earlier today.

---

## 2026-08-30 — The "stuck on Hebrew" mystery: a deep multi-stage investigation

**17:25** — Long debugging session on lesson 2.3 (override guard), worth recording in full since it
took several rounds of hypothesis-and-test to actually nail down.

**Symptom:** switching Chrome → Notepad almost always failed to visibly switch to English;
waiting didn't help; Notepad → Chrome and a fresh cold-start on Notepad both worked fine. Ruled
out several plausible causes in order, each with concrete evidence:

1. *Windows' "different input method for each app window" setting* — a real Windows 11 feature
   that independently remembers/restores per-app language, which would explain this exact pattern.
   Ruled out: the user confirmed the setting was already off.
2. Added a debug print of `actual_hkl` vs `target_hkl` on every event — showed everything matching
   correctly at the moment of focus, no anomaly visible yet.
3. Added delayed re-checks (via background threads, since a `SetWinEventHook` callback can't safely
   `sleep()` without stalling the whole hook) peeking at the layout again +0.5s and +1.5s after each
   focus event. **This caught it directly:** Notepad's layout was correct (English) at the moment
   of focus, then flipped to Hebrew on its own about half a second later — with nothing in
   `rule_engine.py` ever telling it to do that (`RULES` only ever maps Notepad to English). This is
   also what was triggering false "manual override detected" messages on the next visit — the
   guard correctly detected a divergence, but had no way to know it wasn't the user causing it.

**Ruled out (4):** a stray duplicate `python.exe` process — checked `tasklist` while
`rule_engine.py` was actively running: exactly one process, no duplicates.

**Root cause, confirmed (5):** swapped the English test target from Notepad to **Visual Studio
Code** (`Code.exe`), keeping Chrome unchanged. VS Code stayed perfectly stable across every check
(focus time, +0.5s, +1.5s), zero reversions, over many repeated switches. This isolates the bug
entirely to **Notepad itself** — most likely modern Windows 11 Notepad's own internal text-service
behavior (it's been substantially rebuilt in recent years, unlike the old immutable version)
reasserting its own remembered state shortly after gaining focus. Not a flaw in CKILS's mechanism
(`ctypes` + `SetWinEventHook` + `PostMessage`/`WM_INPUTLANGCHANGEREQUEST` + the override guard all
verified working correctly against VS Code) — an app-specific quirk, in the same spirit as the
Calculator/UWP finding from lesson 2.2. Test apps going forward: prefer VS Code (or another
confirmed-stable app) over Notepad for the English side.

---

## 2026-08-30 — A second scare that turned out to be correct behavior

**17:39** — After the Notepad finding above, swapped the Hebrew test app to Zoom (`Zoom.exe`,
Code.exe still English) and saw what looked like a second mystery: both Zoom and VS Code triggered
"manual override detected." This time it wasn't a bug — confirmed the user had pressed their usual
manual-switch hotkey out of habit during the test, without intending to. The override guard
correctly detected it, backed off for both windows, and resumed normally afterward. A useful
reminder: not every unexpected override-detection is a bug — sometimes it's genuinely the feature
working, especially given the user's own lifelong habit of manually switching layouts is exactly
what this project exists to reduce. Lesson 2.3 is now fully confirmed working end to end.

---

## 2026-08-30 — Override guard redesigned: no timer, fully automatic

**18:11** — At the user's request, redesigned the override guard from lesson 2.3 to drop the
15-second cooldown timer entirely (`OVERRIDE_COOLDOWN`/`suppressed_until` removed) — it was making
manual testing fragile and timing-dependent, and the user specifically wanted no visible mechanism
at all (no button, no wait, invisible to the end user).

**New design:** once a manual override is detected on a window, CKILS leaves it alone indefinitely
— tracked via a new `overridden` set. The reset trigger is now purely event-based, not
time-based: the instant focus moves to a *different* window, whichever window was just left gets
its override memory wiped (`overridden.discard(...)`, `last_set.pop(...)`) via a new
`previous_hwnd` tracker at the top of `on_focus_change`. Its next visit is then treated as
completely fresh, rule re-applied automatically. Confirmed this requires no special handling for
"closing the app" — the reset only needs a switch to another window, which the user confirmed is
the actual desired trigger. The grace-period fix (`SWITCH_GRACE`/`last_switch_time`, from earlier)
is unrelated and was left untouched. Applied directly to `ckils/week2/rule_engine.py`, and updated
Lesson 2.3 on the training platform to teach this exact design instead of the old timer-based one.

**Decided for the final phase (not yet started):** debug `print()` output stays as-is until the
project is otherwise complete. At that point, logging moves from console prints to an external
database — **Neon Console** (Postgres) — instead. Captured here so it isn't lost before then.

Also updated `Welcome_page_explaining.md` with the current real status (Week 1 done, Week 2 nearly
done) and filled in the "how to build/run" section, which had been a placeholder since the start.

---

## 2026-08-30 — Master goal set: the project must finish AI-driven

**18:30** — Clarified the project's actual finish line: it must end up related to AI, not stop at
the rule-based tiers. The mandatory end state — CKILS recognizes the screen (image/vision) and how
the user is typing, and *decides* the right language autonomously from that understanding, instead
of relying on a fixed per-app rule map. This promotes the theory doc's "Tier 3, content-aware"
layer from an optional stretch goal to the required final phase.

Weeks 1-2 (focus detection, Tier 1 rule engine, override guard) are unchanged — they're still the
learning foundation this builds on top of, not replaced by it. Updated `Welcome_page_explaining.md`
with a new "The master goal" section near the top and a "Where this is headed" note before the
status section, and updated the training platform with the same framing so the two stay in sync.

---

## 2026-08-30 — Plan revised: two new mandatory weeks for the AI phase

**19:15** — Asked whether the current path was still correct given the master goal, then asked to
update the plan and timeline. Confirmed the architecture already supports it cleanly: Weeks 1-2's
mechanism (focus detection, `PostMessage` switching, the override guard) is fully decoupled from
*how* the target language gets decided — right now a `RULES` dict lookup, later a drop-in AI call.
Nothing already built needs to change; Week 4's old "optional stretch" framing was the only thing
that no longer fit, since a real screen-recognition + typing-intent decision engine is a much
bigger problem than the one-line `langdetect` idea originally sketched there.

Updated `C:\Users\liran\.claude\plans\hi-i-want-to-scalable-book.md`:
- Timeline revised from "up to 4 weeks" to **up to 6 weeks total**, while noting actual pace has
  run well ahead of one-milestone-per-week so far.
- Added a **Master goal** section documenting Tier 3 as mandatory, not optional.
- Week 4 keeps its original scope (test matrix + findings on the rule-based system) but is now a
  real standalone checkpoint, not a stepping stone with a stretch goal bolted on.
- Added **Week 5** (research/prototype the AI decision engine offline, against recorded examples —
  correctness first, no latency budget yet) and **Week 6** (integrate it as the `RULES.get(...)`
  replacement, re-measure SC-02 latency, re-run the TC-01…TC-05 test matrix against the AI-driven
  version, decide explicitly whether the <150ms target needs relaxing for the decision step vs. the
  switch-execution step).

---

## 2026-08-30 — Every lesson now shows the complete file, not just a snippet

**19:40** — Motivated by a real confusion on lesson 2.4: its instructions said to add timing
"right before the PostMessage call," but the lesson only showed a short fragment with no visible
PostMessage call nearby, and the reference solution (2.3) used "..." elisions ("same imports as
2.2, plus:") instead of a complete file. That ambiguity led to code being added in the wrong place
in the actual function — before the rule lookup and override guard even ran, effectively bypassing
both.

Added a collapsible **"Full file, exactly as it should look after this lesson"** block to every
lesson (1.1 through 2.4) on the training platform — always the complete, standalone,
copy/paste-ready file(s) for that checkpoint, no ellipses. For 1.1–1.3, 2.1, and 2.2 this reuses
what was already complete in those lessons; 2.3 and 2.4 (previously incomplete) are now written
out in full, matching the actual reviewed/merged design (previous_hwnd-based override reset,
`perf_counter`-timed switch). Verified the underlying JS still parses cleanly before republishing.

---

## 2026-08-30 — Lesson 2.4 complete: latency measured, SC-02 passes

**20:05** — Working through 2.4 (latency measurement) surfaced a genuinely useful string of small,
repeated typos — good practice reading error messages carefully:

1. `time.pref_counter()` / `time.pred_counter()` → `time.perf_counter()` (typo'd twice, two
   different ways).
2. `{elapsed_ms.f1}` → tried as `{elapsed_ms:.f1}` next → finally correct as `{elapsed_ms:.1f}` —
   an f-string format spec (`:.1f`, one decimal place) is easy to garble character-by-character.
3. Placement bug: the timing block was first added at the very top of `on_focus_change`, before
   `exe_name`/`target_hkl` existed yet, with its own extra `PostMessage` call — which would have
   bypassed the rule lookup and the override guard entirely, forcing a switch on every focus event
   regardless of overrides. Corrected placement: wrap the one real, guarded `PostMessage` call
   near the bottom of the function instead — never add a second call.
4. A leftover duplicate `print(...)` (the pre-2.4 version, without timing) stuck around for a
   couple of rounds after the timed one was added — removed once flagged.

**Result, confirmed by the user:** switches print consistently at ≤0.5ms, one cold-start outlier
at 3.1ms (expected — first-call OS/Python warm-up, not a real number to worry about). Comfortably
passes the charter's SC-02 target (<150ms). Re-ran the override-guard sequence on this same edited
file afterward — manual override still detected and respected, and still resumes automatically
after switching to a different window and back. **Week 2 is now fully complete**: rule engine,
override guard, and latency measurement, all verified working end to end.

Merged `ckils/week2/rule_engine.py` as-is (a few harmless leftovers remain — the unused
`check_layout_later`/`threading` import and some commented-out debug lines from the override-guard
investigation earlier today — functionally inert, optional cleanup only, not blocking).

---

## 2026-08-30 — Docs synced to "Week 2 complete"; 2.4 gets a proper test procedure

**20:20** — Cleanup pass after Lesson 2.4's completion:

- Training platform's Lesson 2.4 "Type it and run it" section replaced with a proper **"How to
  test it"** step-by-step (open both apps, run it, Alt-Tab and read the numbers, check against
  SC-02, note that a single higher first reading is normal warm-up — and explicitly re-run 2.3's
  override check on the same file, since an edit here could silently break the previous lesson's
  guard without it being obvious).
- `Welcome_page_explaining.md` and `README.md` both updated from "Week 2 nearly done" to **Week 2
  done**, with the measured latency result (well under 1ms per switch) called out specifically.

---

## 2026-08-31 — Week 3 built out in full on the training platform

**09:15** — Built and published all three Week 3 lessons, replacing the old outline placeholder:

- **3.1 — Rules that check the title too (Tier 2).** `RULES` now accepts either a plain HKL
  (simple, always-one-language apps) or a list of `(title keyword, HKL)` pairs, resolved by a new
  `resolve_target(exe_name, title)` helper — needed because one process (e.g. `chrome.exe`) can
  host completely different windows (Gmail vs. an English site) that a process-only rule can't
  tell apart.
- **3.2 — Catch a tab switch without ever leaving the window.** The real gap Tier 2 alone doesn't
  close: switching *tabs* inside one window never fires `EVENT_SYSTEM_FOREGROUND` at all, since the
  window itself never loses focus — the charter's own TC-02 case, and something every mechanism
  built since Week 1 is blind to. Researched and verified (not assumed) a second Win32 event,
  `EVENT_OBJECT_NAMECHANGE`, which fires when a window's title text changes even without a focus
  change — confirmed via Microsoft's own engineering blog (Raymond Chen, "The Old New Thing") and
  double-checked directly against this project's own venv that pywin32 already wraps all three
  constants needed (`EVENT_OBJECT_NAMECHANGE`, `OBJID_WINDOW`, `CHILDID_SELF` — no `ctypes` gap
  this time, unlike `SetWinEventHook` itself back in Week 1). Registers a second hook pointed at
  the same callback, filtered to just the currently-focused window's own title changing.
- **3.3 — Test it against real apps.** Deliberately open-ended, no new code: extend `RULES` to
  Edge/Firefox (expected to behave like Chrome) and go find out — genuinely untested here, not
  assumed — whether Slack/Teams change their window title per-channel the way browsers do per-tab.

Verified before publishing: the JS still parses cleanly, and both full-file code listings (3.1,
3.2) were extracted and byte-compiled with the project's own Python (`py_compile`) to confirm they
run, not just read correctly.

---

## 2026-09-01 — Real finding: Chrome's multi-window shared thread broke the override guard

**09:40** — Testing 3.1 for real (two separate Chrome windows, Gmail + Google Docs) surfaced
repeated false <code>"manual override detected"</code> messages without ever touching the keyboard
manually. Investigated with evidence rather than guessing: added a debug print of `hwnd` and
`thread_id` together, Alt-Tabbed (and minimized) between the two Chrome windows, and confirmed
directly from the output — both windows reported the exact same `thread_id` (`18984`), despite
being two different `hwnd`s.

**Root cause:** keyboard layout is a per-*thread* OS property (established back in 2.1), not
per-window. Chrome's separate top-level windows commonly share one underlying UI thread, so
switching one window's layout silently changes it for every other window on that same thread.
2.3's override guard assumed `hwnd`-keyed bookkeeping told it about one window's independent true
state — an assumption that's simply false once two windows share a thread. The user's own
"it happens when I minimize" observation turned out to be a red herring pointing at the right
culprit: minimizing one Chrome window just happened to hand focus to its same-thread sibling,
triggering the same collision as any other switch between them.

**Fix:** re-keyed the guard's bookkeeping — `last_set`, `last_switch_time`, `overridden`, and the
reset trigger (`previous_hwnd` renamed `previous_thread`) — from `hwnd` to `thread_id` throughout.
`resolve_target`'s per-window title decision was untouched (it was never the problem). This costs
nothing for single-window apps like VS Code (one window, one thread — identical behavior either
way) and fixes the false positives for Chrome. Applied to `ckils/week2/rule_engine.py` and folded
directly into Lesson 3.1 (as the corrected, canonical version — not a bolted-on patch) and 3.2 on
the training platform, same pattern as the 2.3 override-guard rewrite.

**Confirmed fixed** — re-ran the same Gmail/Docs/minimize sequence with a debug print of
`hwnd`/`thread_id`/`actual`/`last` on every event: zero false "manual override detected" messages,
every `actual` reading matched `last` before each switch. 3.1 is genuinely done, not just
"no errors thrown."

Also broadened the standing "keep the journal updated" practice at the user's explicit request:
going forward, a real finding like this one gets the training platform's lesson content corrected
automatically too, not just a journal entry — without needing to be asked for the website update
specifically.

---

## 2026-09-01 — Lesson 3.2 confirmed working

**11:05** — Added the `EVENT_OBJECT_NAMECHANGE` filter and second hook to `rule_engine.py`. Two
small typos caught along the way: `if event = win32con...` (assignment `=` instead of comparison
`==`, which is what PyCharm's `':' expected` error was actually pointing at) and
`EVENT_OBJECT_NAMECHANGED` (extra trailing "D" — the real constant has none).

Tested with `Ctrl+Tab` switching between a Gmail tab and a Google Docs tab, never leaving the
window: confirmed via the debug print that `hwnd=264214` stayed identical across the entire
sequence (proving no focus/window change ever happened), while the language still correctly
flipped Hebrew ↔ English on every tab switch. **Lesson 3.2 is done** — CKILS now reacts to tab
switches, something no mechanism before this lesson could see at all.

Week 3's core mechanism (3.1 + 3.2) is now fully built and verified. 3.3 (testing against
Edge/Firefox/Slack/Teams) remains open.

---

## 2026-09-01 — Lesson 3.3 done; Week 3 complete

**11:20** — Tested Edge against 3.1 and 3.2: confirmed working exactly like Chrome (title-based
rules and tab-switching both fine — expected, since Edge is Chromium-based). Firefox and
Slack/Teams were **not tested** — the user doesn't have them installed, not a failure or an
assumption either way. Recorded honestly rather than guessed at: Edge is genuine, independent
confirmation only insofar as it's a second Chromium-family browser; real cross-engine (Firefox)
and non-browser (Slack/Teams title-per-channel) confirmation remains open for whenever those apps
are available to test.

**Week 3 is complete** — 3.1 (title-based Tier 2 rules), 3.2 (tab-switch detection via
`EVENT_OBJECT_NAMECHANGE`), and 3.3 (real-app testbed check) all done and verified. Next up per
the plan: Week 4 (the charter's TC-01…TC-05 test matrix, remaining success criteria, and a
Go/Go-with-Conditions/No-Go decision on the rule-based system as it stands).

---

## 2026-09-01 — Week 4 built out in full on the training platform

**12:10** — Re-extracted the actual theory doc text directly (the earlier read was Hebrew,
mojibake'd in the terminal on first attempt — re-ran it writing straight to a UTF-8 file instead
of printing through the console, since the console's codepage was garbling multi-byte characters)
to get the charter's real SC/TC definitions verbatim rather than working from memory, matching this
project's own "verify before teaching" rule.

Built and published all three Week 4 lessons, replacing the outline placeholder:

- **4.1 — Run the test matrix (TC-01–TC-05).** Two of five already genuinely satisfied by earlier
  work (TC-02 by 3.2's tab test, TC-04 by 2.3/3.1's override testing) — the lesson connects those
  dots rather than re-running them. Three are new: TC-01 (type immediately after switching,
  count first-character errors — different from 2.4's raw switch-speed measurement), TC-03 (an
  unconfigured app must be left completely alone), TC-05 (a password field's window still
  switches normally, without CKILS ever touching the field's content — architecturally guaranteed,
  verified behaviorally once).
- **4.2 — Check the remaining success criteria.** SC-01 (honest tally against the charter's own
  10-app testbed), SC-04 (first-character error rate, fed by 4.1's TC-01 data), SC-06 (password
  protection, both architectural — no code path reads field content at all — and behavioral),
  SC-08 (explicitly marked out of scope: it's Nice-to-have and its own measurement method needs a
  5-user study, genuinely not applicable to a solo learning POC), SC-09 (a real 8-hour background
  run, no shortcuts).
- **4.3 — Write the findings + decision.** Teaches the charter's own three-way framework verbatim
  (Go / Go with Conditions / No-Go) and asks for the SC/TC evidence to drive the verdict, rather
  than asserting one — deliberately left as the user's own conclusion to write, not pre-decided
  here.

---

## 2026-09-01 — Lesson 4.1 done: all five test cases pass

**12:40** — Ran all five of the charter's test cases against `rule_engine.py`:

- **TC-01 (Rapid Focus Switching):** 5 switch-then-type attempts, **0 wrong first characters**.
  Small sample — the charter's own <3% target is easier to trust with 10+ runs, so this is a good
  early signal rather than a fully confident number; worth noting honestly as such in 4.2 rather
  than treating 5/5 as proof.
- **TC-02 (Tab Context):** already satisfied by 3.2 — no new run needed.
- **TC-03 (Fallback Handling):** confirmed — an app with no `RULES` entry is left completely
  alone, no output, no switch attempt.
- **TC-04 (User Override):** already satisfied by 2.3/3.1 — no new run needed.
- **TC-05 (Security Sandbox):** confirmed — clicking into a real password field is a non-event for
  CKILS; it only ever reads window title and process name, never field content.

**Lesson 4.1 is done.** Next: 4.2 (remaining success criteria), which uses this TC-01 data
directly for SC-04.

---

## 2026-09-01 — SC-01 progress: Windows Terminal works, Settings confirmed incompatible

**13:05** — Testing two more apps from the charter's SC-01 testbed:

- **Windows Terminal — confirmed working.** First guess (`'cmd.exe'`) was wrong: modern Windows
  Terminal's window belongs to `WindowsTerminal.exe`, not the shell process running inside it.
  Fixed via a temporary `exe_name` debug print rather than guessing further. Confirmed switching
  correctly, consistently, once `RULES` used the right key.
- **Windows Settings — confirmed incompatible, same root cause as Calculator.** Its window also
  reports `ApplicationFrameHost.exe` (the same generic UWP wrapper Calculator uses — meaning the
  two can't even be told apart by exe name alone). The switch *looked* successful in the debug
  print (`actual` matched `target` right after "switched"), but nothing changed on screen — the
  wrapper's own thread state can shift while the real Settings content, owned by a separate
  child window/thread, never receives the message. Removed the `RULES` entry entirely rather than
  leave a misleading always-"succeeds" print for something that doesn't actually work.

**Running SC-01 tally**, against the charter's 10-app testbed: **working** — Chrome, Edge, Google
Docs/Gmail (web), Windows Terminal (4/10, 40%). **Confirmed incompatible** — Calculator, Settings
(both `ApplicationFrameHost.exe`-wrapped UWP apps). **Quirky/unreliable** — Notepad. **Untested** —
Firefox, Word, Slack/Teams. Still below the charter's 70% target as of this entry; three apps
remain untested.

---

## 2026-09-01 — Word confirmed working for SC-01; tally now 5/10

**13:20** — Tested Word (`WINWORD.EXE`) despite not having an active Office subscription — Word's
own nag/activation screen blocks normal document editing, so instead of typing, the OS-level
taskbar language indicator was checked directly (keyboard layout is tracked by Windows, not by
Word itself, so this works regardless of subscription state). **Confirmed working** on the first
attempt — the indicator switched correctly the instant Word gained focus. A second attempt was
blocked by the nag screen retaking focus before a repeat test could run; one confirmed switch is
sufficient evidence here (SC-01 isn't the criterion asking for repeated reps — that's SC-03's
separate 100-transition measurement, which isn't required per individual app).

**Updated SC-01 tally**, against the charter's 10-app testbed: **working** — Chrome, Edge, Google
Docs/Gmail (web), Windows Terminal, Word (**5/10, 50%**). **Confirmed incompatible** — Calculator,
Settings. **Quirky/unreliable** — Notepad. **Untested** — Firefox, Slack/Teams. Getting closer to
the charter's 70% target; two apps remain untested (Slack/Teams may stay permanently untested —
not installed on this machine).

---

## 2026-09-01 — SC-01 hits the charter's 70% target: Firefox and Teams both confirmed

**13:50** — Tested the last two apps on the charter's SC-01 testbed:

- **Firefox — confirmed working, fully.** Real exe name confirmed via debug print
  (`firefox.exe`) rather than guessed — one early attempt (`'firefox.exe.EXE'`) didn't match for
  exactly that reason. Once fixed, both mechanisms tested independently of Chromium: 3.1's
  title-based window rules and 3.2's tab-switch detection (`EVENT_OBJECT_NAMECHANGE`) both work
  correctly on Firefox's Gecko engine — real, independent confirmation that neither mechanism was
  quietly Chromium-specific.
- **Teams — confirmed working**, via a simple process-level rule.

**SC-01 now stands at 7/10 (70%)** against the charter's own representative testbed — **hitting
the Must-criterion target exactly**: Chrome, Edge, Firefox, Word, Windows Terminal, Google
Docs/Gmail (web), and Teams all confirmed working. Calculator and Settings remain confirmed
incompatible (both `ApplicationFrameHost.exe`-wrapped UWP apps — an architectural limit, not a
CKILS bug); Notepad remains quirky/unreliable. This is a real pass on one of the charter's Must
criteria, not a rounding-up — first genuine data point toward Week 4's Go/No-Go decision in 4.3.

---

## 2026-09-01 — Overall progress check: ~90% of the charter, ~40-45% of the master goal

**14:10** — Asked for an honest overall "how much is right" number. Answered with two separate
figures rather than one, since they measure genuinely different things:

- **Against the original charter** (the rule-based POC, Weeks 1-4): roughly **90%**. 7 of 8 Must
  success criteria confirmed passing with real evidence (SC-01 at 7/10, SC-02, SC-03, SC-04, SC-05,
  SC-06, SC-07). Only SC-09 (8-hour stability) is still open, and that's a matter of time, not risk.
  SC-08 is Nice-to-have and correctly scoped out.
- **Against the project's actual master goal** (AI-driven, no rule table at all): closer to
  **40-45%**. Weeks 1-4 are a solid, well-tested foundation, but Weeks 5-6 — the mandatory AI phase
  — haven't started at all, and that's explicitly the hardest, least-proven part of the whole
  project.

Updated `README.md` and `Welcome_page_explaining.md` with both figures and the current Week 4
status (test matrix passed, SC-01/04/06/08 done, SC-09 + the 4.3 write-up still open), so the
project's real state is visible without needing to read the full journal.

---

## 2026-09-01 — Week 4's real results folded into the training platform

**14:25** — Added "Results, tested for real" sections to Lessons 4.1 and 4.2 on the training
platform, so the actual outcomes (not just instructions on how to test) are visible there too:
TC-01's 5/5 result, TC-03/TC-05 confirmations, and the full SC-01 breakdown — 7/10 passing, the
Calculator/Settings `ApplicationFrameHost.exe` connection, and the Windows Terminal
(`WindowsTerminal.exe`, not `cmd.exe`) trap. SC-09 marked as not yet run.

---

## 2026-09-02 — SC-09 passes: no crashes over an extended real-world run

**08:15** — `rule_engine.py` ran continuously from 2026-09-01 afternoon through the morning of
2026-09-02 — well past the charter's 8-hour target, including a stretch of roughly 8 hours with no
user interaction at all. Confirmed: the process stayed alive and responsive the entire time, no
crash, no silent death, no restart needed. **SC-09 (0 crashes over 8 continuous hours) passes.**

That closes out every success criterion in 4.2. One separate, real problem surfaced during this
same run, unrelated to stability: switch reliability degraded badly over the long run — down to
roughly 20% success, affecting both Chrome and non-Chrome apps (Code.exe), with the console still
printing "switched" even when the layout visibly didn't change. Investigating this now as its own
issue before writing up 4.3 — the leading question is whether this is a long-uptime degradation
(testable by comparing a fresh restart against the same long-running process) or something more
architectural.

---

## 2026-09-02 — Reliability regression traced to long uptime, not a logic bug

**08:45** — After SC-09's long run, switch reliability had degraded badly (~20% success, affecting
Chrome *and* non-Chrome apps like `Code.exe` — the console printed "switched" but the layout
often didn't visibly change). Investigated by comparing behavior on a fresh restart of the exact
same code, with an upgraded debug line (`title` added alongside `hwnd`/`thread_id`/`actual`/`last`)
rather than guessing at a cause.

**Result: a fresh process was reliable again**, close to 100% across Code.exe, pycharm64.exe,
WindowsTerminal.exe, and multiple Chrome/Gemini tabs. Exactly one "manual override detected" fired
in the whole test — traced through the logic and confirmed it was the override-reset mechanism
working correctly (override detected on Gemini → cleared automatically the moment focus moved to
a different thread → resolved cleanly on the next visit), not a new bug.

**Conclusion:** the reliability collapse was caused by something accumulating over many continuous
hours of runtime (likely message-queue pressure or general resource buildup), not a flaw in the
switching logic itself. Documented as a real, honest finding rather than chased down to its exact
root cause, which is out of scope for this POC: **CKILS is reliable under normal use; very long
continuous uptime (8+ hours) can degrade switch reliability over time, and a fresh restart fully
restores it.** This nuances SC-09's pass — the *process* survives 8+ hours without crashing
(confirmed), but *switch reliability* under that same long uptime is a separate, now-documented
caveat worth carrying into 4.3's findings.

---

## 2026-09-02 — Week 4 findings + decision: Go with Conditions

**09:30** — Before writing this up, worth recording why this matters beyond the coursework: this
project isn't just a school exercise — the goal is to actually fix one of the most persistently
annoying parts of using a computer in two languages, switching keyboard layout on every window or
tab, for real, for good. That's the bar this decision is measured against, not just "did the demo
work."

**All results gathered, from 4.1/4.2:**
- TC-01–TC-05: all five pass (TC-01: 5/5 switch-then-type attempts correct, small sample).
- SC-01 (environment coverage): **70% (7/10)** — Chrome, Edge, Firefox, Word, Windows Terminal,
  Google Docs/Gmail, Teams confirmed working; Calculator and Settings confirmed incompatible
  (`ApplicationFrameHost.exe`); Notepad quirky.
- SC-02 (latency), SC-03 (process attribution), SC-05 (no admin), SC-07 (override): pass, proven
  across Weeks 2-3.
- SC-04 (first-character accuracy): pass (0/5 errors, small sample).
- SC-06 (password fields): pass, architecturally and behaviorally.
- SC-08: correctly out of scope (Nice-to-have, needs a 5-user study).
- SC-09 (8-hour stability): **pass** — no crash across an extended real run, including 8 hours
  with zero interaction.

**Two real findings from actually living with it, beyond the formal checklist:**

1. **Local-app workflows expose a real limitation of pure rule-based switching.** Workflows that
   bounce through a terminal window just to launch or restart something local (e.g. starting
   Jupyter) force that terminal's own language rule every time it's focused — even when you're not
   really "working" there, just passing through. A per-window rule has no way to distinguish
   "briefly passing through" from "about to actually type here." This is a genuine, lived case
   *for* the master goal: only real content/context awareness (Tier 3) can make that judgment —
   rules alone can't. Flagged as something to address, not urgently blocking, but real.
2. **Switch reliability degrades over very long continuous uptime** — already root-caused
   separately (see the 2026-09-02 08:45 entry): confidence going into this testing round was
   roughly **90%**; after living with the long SC-09 run, actual observed reliability felt closer
   to **20-30%**. A fresh restart of the identical code restored near-100% reliability immediately,
   confirming this is an accumulation-over-uptime issue, not a fundamental flaw — but it's a real,
   felt gap between "passes the test" and "trustworthy all day, every day," worth continued
   attention. Not yet confirmed whether this connects to the local-app/terminal friction above or
   is fully separate — flagged as something to keep testing.

**Decision, applying the charter's own framework:** despite the confidence drop during real
testing, the underlying mechanism has real, demonstrated potential — process/window-level
switching (Tiers 1-2) is fast, accurate, and survives extended real use; the gaps found are about
polish and long-run robustness, not a broken foundation, and a plain restart already proves it can
return to ~90%+ reliability. There is no content/context understanding (Tier 3) at all yet, which
is exactly what the charter's "Go with Conditions" language describes. **Decision: Go with
Conditions** — window/app-level switching ships as the proven foundation; the two findings above,
plus Tier 3 itself, are the specific conditions to work through next, in Weeks 5-6.

---

## 2026-09-02 — Week 5 begins: direction chosen, Lesson 5.1 built

**10:30** — Worked through the real design decision for the AI phase: a fully local, free,
trained-by-the-user model (not calling an existing pretrained model, and not a cloud API), given
the goal of eventually selling this and potentially patenting it. Landed on: **UI Automation
finds the exact focused control's screen region → Windows' own built-in OCR reads the text inside
it → a small, custom-trained model (built and trained by the user, not an existing one) decides
Hebrew or English from that text.** Chosen over an end-to-end raw-pixel model (skip OCR entirely)
after walking through real numbers: the text-based route is buildable in roughly 1-2 weeks with no
GPU needed, versus 4-8+ weeks and a real risk of needing more data/hardware than available for a
raw-pixel version. Flagged clearly (twice) that OCR-licensing-for-commercial-use and patent
eligibility are real legal questions for an actual attorney, not something to treat as settled
here — the one concrete, non-legal-opinion fact worth acting on: most patent systems (US included)
have a limited window after first public disclosure/sale before the right to patent is lost, so
that conversation should happen before showing this publicly, not after.

**Lesson 5.1 built and verified**: UI Automation's `GetFocusedControl()` and
`.BoundingRectangle` — confirmed against the actual `uiautomation` library source (not guessed),
then installed into the project's venv and run for real, returning genuine data with no errors.
This is the first building block Week 5's OCR/model steps will target instead of reading the whole
screen indiscriminately.

**14:00** — Lesson 5.1 confirmed working end to end: after fixing an early testing-methodology gap
(the script was reading its own PyCharm window because it checked focus instantly at launch, before
there was time to Alt-Tab elsewhere — fixed by adding a 3-second pause before `GetFocusedControl()`
runs), it correctly reported different, precise rectangles for different real controls.

---

## 2026-09-02 — Lessons 5.2 through 5.5 written and published

**14:30** — Authored all four remaining Week 5 lessons on the training platform, each verified for
real before being written (same rule as every lesson so far), not assumed from documentation:

- **5.2 — Read it (OCR).** Installed the actual `winrt` OCR packages plus `pillow` into the
  project's venv and ran real OCR against a live screen region before writing anything. **Real
  finding:** Hebrew OCR is *not* installed by default — `OcrEngine.try_create_from_language` for
  `"he"` returned `None` on this machine even though the Hebrew keyboard layout has worked since
  Week 1; the Hebrew *language pack's OCR feature* is a separate install (Settings → Language &
  region → Hebrew → enable "Optical character recognition"), confirmed via Microsoft's own docs.
  Also confirmed OCR isn't perfect — real misreads on real on-screen code (`sleep` → `steep`) — so
  the lesson explicitly teaches that noise as expected, not a bug to chase. The code runs both the
  English and Hebrew engines and keeps whichever recognized more text, since a single engine can't
  read a script it wasn't built for. Only the English half could be verified end-to-end on this dev
  machine (no Hebrew OCR installed here) — the user needs to confirm the Hebrew half after
  installing that language feature.
- **5.3 — Collect real examples.** A dataset-building script that reads whatever's focused (reusing
  5.2), guesses a label from Unicode script range, and asks the user to confirm/correct it into
  `training_data.csv` — deliberately built from real OCR captures of the user's own usage rather
  than a downloaded corpus, both to match real OCR noise and for originality given the stated
  patent interest.
- **5.4 — Train your own model.** Installed `scikit-learn` into the venv and ran the exact intended
  pipeline (TF-IDF over character n-grams → `LogisticRegression` → `joblib` save/reload) end to end
  against a stand-in dataset before writing the lesson. Chosen specifically because it matches every
  answer from the earlier 8-question elicitation quiz: lightweight/fast on an i5 laptop, simple to
  explain, and fully inspectable ("see exact info it used") — unlike a black-box neural net.
- **5.5 — Wire it into CKILS.** A `decide_hkl()` function that only *refines* the existing `RULES`
  lookup — falling back to it whenever OCR finds no text (an empty field) or the model's confidence
  is below a threshold — rather than replacing Tier 1/2 outright. This is a direct, literal
  application of the Week 4 "Go with Conditions" decision: rule-based switching stays the proven
  foundation, content-awareness sits on top of it. Flagged explicitly as untested for latency
  against the charter's <150ms target (SC-02) — that's the first thing to measure once this is
  actually wired into the user's live `rule_engine.py`.

All four lessons show complete, runnable code (no fill-in-the-blank hints, per standing instruction)
and are published to the training platform. Not yet done: the user writing/running this code
themselves and Claude reviewing it — that's the next real milestone for Week 5.

---

## 2026-09-02 — Real bug found testing 5.2: multi-monitor screenshots came back black

**16:00** — User wrote `ocr_reader.py` correctly (matched the lesson exactly, no typos) and tested
it on Notepad with real English text, but got an empty result every time. Root-caused with a debug
script rather than guessing: it printed the focused control's rectangle as
`left=-695 top=289 right=-209 bottom=662` — negative coordinates, meaning Notepad was on a *second*
monitor positioned to the left of the primary one in Windows' virtual desktop layout. Saved and
inspected the actual captured image directly — solid black.

**Confirmed the cause and the fix directly** (not guessed): `PIL.ImageGrab.grab(bbox=...)` on
Windows only captures the primary monitor unless `all_screens=True` is passed — for a rectangle on
any other monitor, it silently returns black instead of raising an error. Verified on the user's
actual machine: the exact same rectangle came back as solid black (`getextrema() == (0, 0)`)
without the flag, and showed real on-screen text once `all_screens=True` was added.

**Fixed in both places**, per standing instruction — a genuine finding, not a typo:
- Lesson 5.2 on the training platform: the `ImageGrab.grab()` line now includes `all_screens=True`
  by default, with the reasoning and the finding documented directly in the lesson.
- The user applies the same one-line fix to their own `ocr_reader.py`.

This is a real example of exactly the kind of gap this project's testing approach is meant to
catch — the code was "correct" by the lesson as originally written, and only broke because of the
user's actual hardware setup (multiple monitors), which no amount of single-monitor testing on the
dev side would have caught on its own.

**16:20** — Fix confirmed working: with `all_screens=True` added to `ocr_reader.py`, OCR correctly
read real English text off the second monitor. **Lesson 5.2 is done.**

---

## 2026-09-02 — Bigger finding: Windows' built-in OCR doesn't support Hebrew at all

**19:00** — Testing the Hebrew half of 5.2 (garbled output, `?1Dbw nn`) led to a much bigger finding
than expected. Root-caused with debug output showing `engines available: ['en']` — no `'he'` engine
ever got built. Checked directly on the machine with
`Get-WindowsCapability -Online | Where-Object { $_.Name -like "Language.OCR*" }`: over two dozen
languages listed (Arabic, Japanese, Korean, Chinese, most of Europe), every single one either
`Installed` or `NotPresent` (installable) — **no Hebrew entry at all**. Not "not installed yet" —
Microsoft's own OCR simply has no Hebrew model to offer. Confirmed with a second source too
(Microsoft Q&A acknowledging Hebrew as a known gap elsewhere in their OCR/Form Recognizer products).

Since reading Hebrew text is half of what CKILS's whole content-aware phase needs to do, this
wasn't a patchable bug — the OCR engine itself had to change project-wide, not just this one lesson.

**Switched to Tesseract** (free, open-source, Apache 2.0 — no restriction on commercial use or
patent filing, which matters given the stated goal to sell this and potentially patent it).
Installed for real (`winget install --id UB-Mannheim.TesseractOCR -e`), confirmed its installer only
ships English data, downloaded Hebrew's `heb.traineddata` from Tesseract's official repository, and
ran a real combined Hebrew+English recognition test before touching any lesson content.

**Two more real findings along the way:**
1. Tesseract's install folder is under Program Files, which needs admin rights to write to — so
   adding the downloaded Hebrew data there directly isn't possible without elevation. Fix: a
   project-local `tessdata` folder (with a copy of `eng.traineddata` plus the downloaded
   `heb.traineddata`), pointed at directly via `--tessdata-dir` — no admin rights needed anywhere.
2. The first real Hebrew OCR test looked like a total failure — a wall of `□□□□` boxes printed to
   the terminal. It wasn't: writing the result to a file and checking the actual Unicode character
   codes showed Tesseract had read every Hebrew letter correctly (`U+05E9`, `U+05DC`, ... — real,
   correct Hebrew codepoints). The boxes were only the Windows terminal failing to display Hebrew
   glyphs, not an OCR error. A genuinely easy trap to fall into without checking the real bytes.

**Bonus, not just a fix:** Tesseract can take `lang="eng+heb"` and read both scripts in one call,
directly handling a field with mixed Hebrew/English content — better than the old two-engine "race"
approach, and a direct, working answer to the "how does it handle mixed languages in one field"
question from the original design discussion.

Rewrote the user's live `ocr_reader.py` and Lesson 5.2 on the training platform to match, and fixed
the two downstream lessons (5.3, 5.5) whose code called the old async/two-engine version of
`read_region()`. Not yet confirmed: the user re-testing the new Tesseract-based `ocr_reader.py` for
real on their machine — that's the next step.

**19:30** — Confirmed working on the user's machine: the Tesseract-based `ocr_reader.py` correctly
reads real English and Hebrew text. **Lesson 5.2 is genuinely done now**, on real infrastructure
that actually supports both languages CKILS needs.

---

## 2026-09-02 — Lesson 5.3 done: 82 real, balanced training rows collected

**21:00** — User ran `collect_data.py` repeatedly across real usage — websites, chat apps, code
editors, news sites, social media, financial tools — building `training_data.csv` up to 83 rows,
nicely balanced between Hebrew (42) and English (41). One notable real bug hit along the way, worth
recording: OCR can only read what's inside a genuinely *focused, editable* control — static chat
response text (e.g. a generated list of example sentences) isn't focusable at all, so
`GetFocusedControl()` kept returning whatever real input box still had focus instead. Fixed
practically by pasting that kind of content into Notepad first, which *is* a real focusable control.

**Reviewed the dataset before moving to training** (per the "verify before teaching" habit, applied
here to reviewing data quality rather than a new API): found and removed one contaminated row that
had accidentally captured text from this very chat conversation (the earlier "thabks" keyboard-typo
tangent) rather than real language content — 82 clean rows remain, balance essentially unchanged.
The rest of the dataset is genuinely useful, real-world-messy OCR text, exactly the kind of noise
5.4's model needs to learn to handle rather than a clean, artificial dataset would.

**Lesson 5.3 is done.** Next: 5.4, training the actual classifier on this data.

---

## 2026-09-02 — Lesson 5.4 done: trained the classifier, one honest calibration finding

**21:20** — Trained the real classifier (TF-IDF over character n-grams + logistic regression) on
the actual 82-row dataset from 5.3. Held-out test accuracy: 100% (8/8 English, 9/9 Hebrew) — expected
at this stage, since Hebrew and English use entirely different character sets, so this mainly proves
the model learned that basic separation correctly, not much more.

**Tested it against genuinely new text it never saw**, including deliberately tricky cases: clean
English sentences, clean Hebrew sentences, a mixed Hebrew+English string, pure digits with no
language content at all, and short one-word inputs. Every prediction was directionally correct.

**One real, honest finding:** confidence is often weak — some clearly-correct predictions barely
clear 50% (`"ok"` → english at 53.6%, `"123456"` → hebrew at 51.2%, essentially a coin flip, which
is arguably the *right* uncertainty for text with no real language signal). Likely just a function
of only having 82 training rows — more data (going back to 5.3) should sharpen this over time. This
matters directly for 5.5: the planned 0.65 confidence threshold will cause the model to defer to the
rule-table fallback for a fair number of real, correctly-guessed-but-low-confidence cases — which is
actually safe, conservative behavior (better to defer than overrule a working rule on a weak guess),
but worth knowing going in rather than being surprised by it during 5.5 testing.

**Lesson 5.4 is done.** Next: 5.5, wiring this into the actual switching decision.

---

## 2026-09-02 — Lesson 5.5: wired the trained model into rule_engine.py for real

**22:10** — At the user's explicit request, wired Tier 3 directly into the live `rule_engine.py`
(not just a standalone reference file this time). Changes: three new imports (`uiautomation`,
`ocr_reader.read_region`, `predict_language.predict_language`), a new `decide_with_content()`
function next to `resolve_target()`, one change to how `target_hkl` gets its value inside
`on_focus_change()`, and one `InitializeUIAutomationInCurrentThread()` call added before the
message loop starts. Uses the project's real `English_HKL` / `Hebrew_HKL` constants throughout,
not placeholders. Verified to compile cleanly; not yet run live (needs the user's real UI
interaction to test, same limitation as every OCR-dependent script this week).

**One deliberate design change from the original 5.5 outline, made during real wiring:** the
handler no longer bails out immediately when `resolve_target()` returns `None` (an app with no
rule at all) — it now lets the content layer attempt a decision from the real on-screen text first.
This means Tier 3 can now make switching decisions for entirely unconfigured apps, not just refine
already-ruled ones — a genuine capability improvement over the original design, matching the
master goal more directly (less dependence on a maintained rule table over time).

**A new, honest risk surfaced specifically by wiring this into the real event flow (not
theoretical — a direct consequence of how this file already works):** `on_focus_change()` also
fires on every `EVENT_OBJECT_NAMECHANGE` (the Week 3 browser-tab mechanism), and some apps fire
that repeatedly for the same window — e.g. while a page title is still loading, or possibly while
typing in an address bar. Each such event now triggers a full OCR read. Logged `content_ms` on
every single check specifically so this can be measured with real numbers rather than guessed at.
If it turns out to cause noticeable lag in practice, the likely fix is restricting
`decide_with_content()` to genuine focus changes only — but that's a decision for real testing to
make, not something to pre-optimize away without evidence.

**Lesson 5.5 is wired in.** Not yet tested live — that's the next step.

---

## 2026-09-02 — Real live test of 5.5 found a severe latency bug, root-caused and fixed

**22:40** — First live run of the wired-in Tier 3 immediately surfaced a serious problem: logged
`content_ms` values of **1,000-15,296 ms** per check — 7 to over 100 times past SC-02's 150ms
target, not just "somewhat slower." The switch itself was waiting on this before happening at all,
making every focus change feel broken/unresponsive regardless of whether the eventual decision was
even correct.

**Root-caused with two direct benchmarks before touching any fix** (same rule as every other
finding this project):
1. Latency scales with the *amount of text* Tesseract has to recognize — roughly 3-4ms per
   character, confirmed across four image sizes (40k px → 1,335ms/304 chars; 3.6M px →
   43,959ms/9,918 chars). A dense code editor or browser pane can easily have thousands of visible
   characters, explaining the worst numbers directly.
2. Even a **nearly-empty tiny image** ("hi", 100x30px) still took 530-656ms — a large *fixed* cost
   independent of content, because `pytesseract` spawns a fresh `tesseract.exe` process and reloads
   its language model files from scratch on every single call.

Combined, this means the current OCR approach cannot hit 150ms even in the best case, and gets far
worse with real content-dense windows — an architectural mismatch, not a tunable parameter.

**Fix: decoupled Tier 3 from the blocking switch entirely.** `on_focus_change()` now performs the
rule-based switch exactly as it always has since Week 2 (unchanged, sub-millisecond, immediate) —
Tier 3 runs afterward in a background thread (`apply_content_correction()`), and only issues a
*second*, corrective switch if it disagrees, is confident, the window is still actually focused
(checked via `GetForegroundWindow()`, since the user may have moved on during the multi-second OCR
delay), and the user hasn't manually overridden that window in the meantime. This directly follows
what the original 6-week plan itself anticipated for exactly this scenario: "keep the rule table as
an instant fallback while the model result is still pending," rather than forcing an artificial
speed-up of Tesseract itself.

**Known, accepted limitation, not yet addressed:** the background thread and the main message-loop
thread now both touch shared state (`last_set`, `last_switch_time`, `overridden`) without a lock.
Python's GIL prevents low-level corruption, but logical races (a stale read/write ordering) are
possible in principle. Not fixed yet — flagged honestly rather than silently left unmentioned;
worth adding a `threading.Lock()` if real testing surfaces an actual symptom from this.

Verified to compile; **not yet re-tested live** with this fix — that's the immediate next step,
along with a separate, still-open question from the user about specific cases where the model
"didn't recognize" expected content, not yet diagnosed with a concrete example.

---

## 2026-09-02 — Second real bug, found on the very next live test: COM needs per-thread init

**23:10** — User re-tested and, correctly, suspected something was wrong ("maybe override, or the
rule is set and that's it") — real evidence confirmed it immediately: every single `[content]` line
printed `skipped ([WinError -2147221008] CoInitialize has not been called)`. Tier 3 had been
silently failing on every check since the background-thread fix, always falling back to the rule
table — exactly matching the user's own description of what they were observing.

**Root cause:** COM, which `uiautomation` is built on, initializes per *thread*, not once for the
whole process. `InitializeUIAutomationInCurrentThread()` was called once in the main thread before
`PumpMessages()` starts — correct for the main thread, but the previous fix (running Tier 3 in a
background thread) means a brand new thread gets spawned for every single focus change, and none of
those ever received that initialization. **Fix:** call it again at the top of
`apply_content_correction()` itself, since that's what actually executes inside each new thread.

This is now the second real, live-testing-only bug found in the Tier 3 wiring (the first being the
latency issue) — both were invisible from code review or `py_compile` alone, both only surfaced by
actually running it. Verified to compile; **still not yet confirmed working live** — that's next.

---

## 2026-09-02 — Tier 3 confirmed working live, plus a latency optimization

**23:40** — After the COM fix, added debug logging to `decide_with_content()` (the actual OCR'd
text, predicted label, and confidence for every check, since "no change" was ambiguous between an
empty field, low confidence, or genuine agreement). Re-tested live: **Tier 3 genuinely works.** Real
examples from the log: a real Hebrew news site (ynet) correctly triggered a Hebrew correction at
0.94 confidence; an English-language Gemini conversation correctly triggered an English correction;
low-confidence Zoom caption text (0.63-0.74) correctly deferred to the rule table instead of
guessing. Two minor errors also surfaced (`cannot write empty image`, one COM event-subscriber
hiccup) — both caught safely by the existing try/except, no crash, just a graceful "no change."

**User asked to reduce the latency further.** Tried `tesserocr` (keeps one Tesseract engine loaded
in memory instead of respawning a process per call — would directly target the ~500-650ms floor
cost found earlier) — not viable right now: needs Tesseract's native dev libraries to compile
against, not set up on this machine, and no pre-built wheel exists for this Python version.

**Verified a simpler, already-available fix instead:** latency scales with how much text there is
to recognize, not raw pixel area — measured 6,805ms OCRing a dense 1920x1080 pane versus 523ms on
the same content cropped to 300x100. Capped the OCR region to a fixed 400x150 maximum in
`decide_with_content()`. Real tradeoff, accepted deliberately: a huge focused pane (a whole code
editor, a whole webpage) now only gets read from its top-left corner, not read in full — reasonable
given Tier 3 was always meant for judging a small field you're about to type into, not OCRing an
entire document.

---

## 2026-09-02 — Cleanup: RULES moved out of the code, dead code removed

**00:10** — Started preparing the project to actually be shared/downloaded, not just run from this
dev machine. First step: the hardcoded `RULES` dictionary (Liran's personal apps and ML-course-topic
keywords baked directly into the code) moved out into `rules_config.json` — a plain JSON file,
gitignored, that a real user edits themselves without touching any Python. A clean,
generic `rules_config.example.json` (committed to git) ships instead, auto-copied into place on
first run if no personal config exists yet — verified both the real-config-parsing path and the
fresh-install auto-copy path directly before committing.

Also removed dead code found during cleanup: `check_layout_later()` (an old debug helper, confirmed
via search to be called nowhere in the actual program), a stale leftover comment block documenting
an old expected `KeyboardInterrupt` traceback, and added a `DEBUG` flag gating the verbose
`[debug]`/`[content]` diagnostic prints — on for now (still actively testing), meant to be `False`
for a real end-user-facing run. Meaningful status lines (switches, overrides, corrections) stay
visible either way.

Next: packaging this into a standalone Windows `.exe` so it can be downloaded and run without
installing Python — not started yet.

---

## 2026-09-02 — First working standalone CKILS.exe

**00:20** — Installed PyInstaller and built a real one-file `CKILS.exe` bundling `rule_engine.py`
plus every Python dependency (`pywin32`, `psutil`, `uiautomation`, `pytesseract`, `Pillow`,
`scikit-learn`/`joblib`), the trained `language_model.joblib`, the `tessdata` folder, and
`rules_config.example.json`. Build command:

```
pyinstaller --onefile --console --name CKILS --add-data "language_model.joblib;." --add-data "tessdata;tessdata" --add-data "rules_config.example.json;." rule_engine.py
```

Two DLL warnings during build (`UIAutomationClient_VC140_X86/X64.dll not found`) — not yet
confirmed whether these matter in practice. **Verified directly:** the built exe launches and runs
as a genuine, stable Windows process for several seconds with no crash and normal CPU/memory —
strong evidence the bundling itself works (an import or missing-DLL failure would have exited
immediately). Did not yet confirm full behavior (does switching/OCR actually work from inside the
bundle) — that needs a real hands-on test, same limitation as every OCR-dependent script so far.

**Deliberately not yet bundled: Tesseract itself.** It's a separate program with its own DLL
dependency tree (not a Python package), and reliably embedding that inside a PyInstaller bundle is
a materially harder, higher-risk task than bundling Python libraries. For now, Tesseract remains a
documented one-time prerequisite install (the same `winget install --id UB-Mannheim.TesseractOCR -e`
command used in Lesson 5.2) rather than silently assumed to be bundled.

`build/`, `dist/`, and the generated `.spec` file added to `.gitignore` — these are rebuildable
outputs, not source. The actual `CKILS.exe` itself is not committed to the repo (32MB binary,
plus tied to this specific machine's Tesseract path); if real distribution is wanted later, the
standard approach is attaching it to a GitHub Release, not committing it to source control.

---

## 2026-09-02 — Real bug from the user's first exe test: bare relative model path

**00:35** — User ran the actual packaged `CKILS.exe` (not my own smoke test) and hit a real crash
in the background thread on every content check: `FileNotFoundError: language_model.joblib`.
Root cause: `predict_language.py` looked up the model with a bare relative filename
(`"language_model.joblib"`), which only ever worked by coincidence when running
`python rule_engine.py` from inside its own folder — the current working directory happened to
match. Packaged into the standalone exe, bundled data files extract to a different location
entirely, so the bare filename resolved nowhere.

**Fixed** using the same pattern already verified working in `ocr_reader.py` for `tessdata`
(`os.path.join(os.path.dirname(os.path.abspath(__file__)), ...)`), confirmed the resolved path
exists and a real prediction still works, then rebuilt the exe. Quick relaunch confirmed it still
starts cleanly. Not yet confirmed whether this specific fix resolves the issue for the user's next
real test — that's next.

**00:40** — Second exe bug, also real: `ModuleNotFoundError: No module named 'sklearn'`.
`sklearn` is never directly `import`ed in `rule_engine.py` — it's only needed indirectly when
`joblib` unpickles the saved model — so PyInstaller's static import scan never detected it as a
dependency at all. Fixed by rebuilding with `--collect-all sklearn` explicitly. Exe size jumped
32MB → 79MB, confirming it's actually bundled this time.

**01:00** — Third bug, and the most serious one: user reported the model correctly reading Hebrew
but never actually switching. Traced through the real log and found the true cause — **not** a
model or confidence problem. A Chrome window that fires `EVENT_OBJECT_NAMECHANGE` repeatedly in
quick succession was spawning **multiple concurrent background correction threads for the same
window**, all racing to update the same shared `last_set` state with no coordination. One thread's
result landing after another's made the OS's real keyboard layout disagree with what `last_set`
believed had been applied — which the override-guard then misread as "the user must have changed
this by hand," permanently blocking every future correction for that window. This is the exact
theoretical race flagged (but not yet fixed) back when Tier 3 was first wired in.

**Fixed** with a `content_check_in_progress` set: only one correction can be in flight per window
at a time; a new `NAMECHANGE` event while one is already running simply skips spawning a redundant,
racing one. The guard covers the whole `apply_content_correction()` function via `try/finally`, not
just the OCR portion — releasing it too early would have left the exact same race open around the
part that actually mutates shared state. Rebuilt and smoke-tested (launches, no crash); the user's
next real test is what actually confirms this fixes the observed symptom.

**01:20** — Fourth real bug, and an important one: user correctly noticed the rule table still
seemed to "win" even after Tier 3 made a confident correction. Traced through the log and found it:
the fast path re-applies `resolve_target()`'s raw answer on **every single event**, with no memory
that Tier 3 already decided this window moments ago. Confirmed directly in the log — a correction
to Hebrew, immediately undone by the very next title-change event re-asserting the rule's English
answer, for a window the user never even left. Since events (especially repeated title-changes)
fire far more often than corrections arrive, the rule was effectively always winning the tug-of-war.

**Fixed with `content_decision`**, a thread_id → HKL map: once Tier 3 makes a confident call for a
window, that decision now sticks as what the fast path applies for the rest of that visit, instead
of the raw rule reasserting itself every event. Resets to rule-first the moment the user actually
leaves that window (added to the existing `previous_thread` reset logic, unconditional on thread
change now, not just when overridden). This directly reflects what the user asked for: the trained
model should decide the language for a window with real content, with the rule only mattering as
the very first guess before real content is available — not a design change that was quietly
already true, but one this bug had been silently working against.

**Two more real findings from the same test session, not yet acted on:**
- **UI Automation's `GetFocusedControl()` is unreliable for complex web apps.** On this Google Docs
  page specifically, it frequently returned either an empty region or — more concerning — text from
  an unrelated part of the page entirely (OCR reads like `'771" אנרגיה עוד +'`, matching news-feed
  or ad content, not the actual document). Native apps (VS Code, PyCharm) consistently read the
  right thing; complex browser-rendered editors do not. This is a known, industry-wide
  accessibility weak point of rich web editors, not obviously fixable with a quick patch — worth
  investigating whether UI Automation's TextPattern (real accessible text, no OCR/pixels at all)
  is more reliable for at least some apps, as a separate follow-up.
- Also fixed in this pass: `decide_with_content()`'s call to `predict_language()` now has the same
  try/except protection the OCR call already had (this is literally why the earlier `sklearn`/path
  bugs surfaced as raw tracebacks instead of graceful fallbacks — any *future* error in that
  pipeline would have done the same). And `on_focus_change()`'s process/window lookup is now
  wrapped too — a window or process that vanishes between the event firing and this lookup (short-
  lived popups, permission-restricted elevated windows) now skips that one event instead of
  potentially crashing the Windows event callback itself.

Rebuilt and smoke-tested. The user's next real test is what confirms whether the sticky-decision
fix actually resolves the "rule keeps winning" symptom in practice.

---

## 2026-09-03 — Replaced the hand-written RULES table with a learned memory

**09:30** — After a full day of real testing (2026-09-02) exposed how much the hand-written
`rules_config.json` (Gmail→Hebrew, Google Docs→English, ML-course-topic keywords — all written
just to exercise the system while building it) was quietly still deciding outcomes, the user asked
directly: they want the *rules* to reflect what the *model* was trained on, not a human's testing
assumptions. Framed as a real architecture question — two honest options: (a) an empty field is
simply left untouched until real content exists to judge, the purest "AI decides everything"
version, but gives up the founding use case (the right language ready *before* you start typing
into a blank field); or (b) CKILS remembers the last confident language the model itself decided
for each app, and uses that as its own instant first guess next time — built entirely from what the
model observed, not a person's guess. User chose (b).

**Built `learned_defaults.json`**: a small `exe_name → "english"/"hebrew"` memory, gitignored
(per-machine, not shared), written only by `apply_content_correction()` whenever Tier 3 makes a
confident decision — never hand-authored. `resolve_target()` and the whole `RULES`/
`rules_config.json`/`rules_config.example.json` mechanism removed entirely, along with all
per-title keyword matching (Tier 3's own per-window content decision already handles that far
better than a keyword match ever could). Verified the save/load logic directly before wiring it in.

**What this actually changes, honestly:** a genuinely new app CKILS has never seen decide
confidently gets *no* instant guess on its first visit — same limitation as option (a) for that one
case. But every app it *has* seen decide confidently before gets an instant, correct-so-far guess
from then on, entirely self-taught. This is a real, direct answer to yesterday's closing question
("is it AI-driven or rule-driven?") — the instant-guess mechanism itself is now built from the
model's own observations, not a person's assumptions, though it's still gated by the same
underlying problem from yesterday (Tier 3 needs a confident read to ever teach it anything, and
complex web apps like Google Docs still aren't reliably giving it one — that diagnostic is still
the next real step).

Rebuilt the exe, smoke-tested (launches, no crash). Not yet run through a real, extended session —
that's next, alongside finally running `diagnose_focus.py` to find out why Google Docs keeps
starving the model of real content.

---

## 2026-09-03 — Root-caused the web-app blindness: two real, different problems

**10:30** — Ran `diagnose_focus.py` for real against Google Docs, Gemini, and Google Chat (Hebrew
and English messages). This was the actual breakthrough of the day — concrete evidence instead of
guessing, and it revealed **two genuinely different problems**, not one:

1. **Google Docs**: the focused control's `BoundingRectangle` came back as
   `top=-13318` — nowhere near any real screen. Root cause: UI Automation reports this control's
   position in the *document's own scroll coordinates*, not real screen pixels — once you've
   scrolled into a long document, that position can land far outside any monitor. OCRing there is
   a guaranteed-blank capture, every single time, which is exactly why it always read as empty.
2. **Gemini**: the rectangle is genuinely on-screen and correct, but it's the *entire* conversation
   pane (nearly the full browser window) — the 400×150 crop, anchored to the top-left corner, was
   landing on blank padding, not the actual message text further down.
3. **Google Chat (real, positive finding)**: the focused control's `Name` property — a standard
   accessibility field — contained the **entire real message text**, in both the Hebrew and English
   examples tested. Some apps expose real content directly through accessibility data; OCR isn't
   the only way in, and where it's available it's faster and immune to problem #1 entirely.

**Fixed with two changes to `decide_with_content()`, verified against the real diagnostic data
before rebuilding:**
- Try the control's own `Name` first; only trust it when it's substantial (≥20 characters) so
  short generic labels (Google Docs' own control is literally named "תוכן מסמך" — "document
  content," not real content) don't get misread as the actual text.
- Before falling back to OCR, check whether the rectangle is actually on-screen at all, using the
  real virtual-desktop bounds from `GetSystemMetrics` (this machine's: `x: -1920 to 1280`,
  `y: -104 to 976`) — an off-screen rectangle skips OCR entirely instead of wasting ~500ms+ on a
  capture that can only ever come back blank.

Verified the on-screen check directly against all three real captured rectangles before wiring it
in (Docs correctly classified off-screen, Gemini and Chat correctly classified on-screen). Rebuilt,
smoke-tested. **Honest limitation not fully solved by this:** the `Name`-length heuristic isn't
perfect — a `DocumentControl` reporting its tab/page *title* through `Name` (as Gemini's own top-
level element did, separately from the crop-position issue) could occasionally be long enough to
be mistaken for real content when it's genuinely just a title. Not yet a confirmed real problem in
practice, just a known imperfection to watch for in further testing.

---

## 2026-09-03 — The flagged imperfection became real, plus a much bigger bug underneath it

**11:30** — A real extended test session (English vs. Hebrew CVs in different tabs, Google Docs,
Gemini, Segment Studio) surfaced three concrete, connected problems from a single log:

1. **The biggest one — Chrome shares ONE `thread_id` across every tab in the same window.**
   Confirmed directly: `hwnd=197900 thread=18984` appeared identical across Google Docs, Gemini,
   Segment Studio, and multiple PDF tabs. `content_decision` is keyed by `thread_id` — so a
   decision made on one tab was leaking straight into every other tab sharing that thread. This is
   the real explanation for Google Docs "acting like a coin flip": it wasn't random at all, it was
   just inheriting whatever the *last different tab* had decided.
2. **The flagged imperfection from 5.7 turned out to be real, not hypothetical.** `control.Name`
   returned the exact page title for both "Segment Studio Checklist" and Gemini's own top-level
   element — metadata, not the actual visible content — and both got confidently classified from
   that title text instead of the real page.
3. **The actual cause of the English CV reading as Hebrew:** Chrome's own PDF viewer exposes a
   generic Hebrew status message through `Name` — `'מסמך ה-PDF מכיל 2 דפים'` ("This PDF document
   contains 2 pages") — for *every* PDF, regardless of what's actually in it. The accessible-text
   shortcut from 5.7 was reading browser chrome, not the resume.

**Fixed, verified against the exact real strings from the log before rebuilding:**
- `last_title_by_thread`: a title change on a shared thread (e.g. a genuine Chrome tab switch) now
  resets `content_decision` even when `thread_id` didn't change — closing the tab-bleeding hole.
- `_looks_like_real_content()`: rejects accessible text that's just an echo of the window's own
  title (`accessible_text in title`), and rejects the specific Chrome PDF-viewer boilerplate
  pattern (containing both "מכיל" and "דפים"). Ran all five real strings from the log through this
  function directly before wiring it in — all five now classify correctly (2 title-echoes and the
  PDF message correctly rejected, 2 real Google Chat messages correctly accepted).

Rebuilt, smoke-tested. Honest note: the PDF-viewer rejection is a narrow, pattern-specific fix for
this one observed browser message, not a general solution — a different generic browser-chrome
message elsewhere could still slip through the same way. Watching for that in further testing,
not pre-solving it without evidence it's needed.

---

## 2026-09-03 — Full bug list compiled; added page-level learned memory

**12:30** — After an extended real testing session (English/Hebrew CVs, Telegram, Discord,
Explorer, a login page with a language toggle), compiled the full list of everything found so far —
11 fixed, 5 open and connected by one root cause (OCR/accessible text reading generic UI
boilerplate instead of real content: Telegram's "Write a message..." placeholder, Discord's
sidebar channel-list metadata, Explorer's generic "תיקיית קבצים"/File Folder type label, a login
page's fixed "English" toggle button), plus 2 rare/lower-priority items (a 25-second COM stall,
already-handled minor COM errors).

Agreed on direction with the user: chasing each app's specific boilerplate string doesn't scale.
Two real next steps identified — reading the focused control's actual `ValuePattern` (the literal
typed value, immune to placeholders and OCR noise) for real typed content, not yet built; and,
at the user's request, a way to "recognize the page and decide before typing" without hand-writing
assumptions.

**Built the second one now: `page_learned_defaults.json`.** `learned_defaults` alone (per-app) is
nearly useless for a browser hosting wildly different sites. This adds a second, more precise
memory layer keyed by `(exe_name, exact window title)` — "this Gmail inbox is Hebrew," "this
Google Doc is Hebrew" — individually, still entirely self-taught from real confident Tier 3
decisions. Layered fallback, most specific first: this visit's own decision → this exact page's
learned history → this app's general learned history → nothing. Verified the layering logic
against simulated real/unknown page and app cases before wiring it in. Rebuilt, smoke-tested.

Honest limitation: apps with volatile titles (Telegram's unread-count badge changes on every
message) build up many near-duplicate keys instead of one reusable one — harmless, just less
effective for those apps specifically.

---

## 2026-09-03 — Real decisions database, plus a serious persistence bug caught before shipping

**13:00** — Built `ckils_decisions.db` (SQLite, two tables: `decisions` logs every content check —
text read, source, predicted label, confidence, whether it was applied; `overrides` logs every
manual override) and `review_decisions.py`, the review-assisted monthly pass discussed with the
user: NOT a blind auto-retrain (real testing already proved confident-but-wrong decisions happen —
the PDF-viewer message was 0.72-0.75 confident before it was found to be wrong), but a script that
surfaces only entries actually worth a human's time — borderline confidence (0.50-0.80), or
followed within 8 seconds by a real manual override (free, genuine evidence a decision was wrong).
Verified the SQL candidate-selection queries against four constructed cases (clear-correct,
borderline, near-override, far-override) before trusting it — all four classified correctly.

**Caught a serious bug in the same pass, before it could quietly break everything:** in the packaged
`.exe`, `__file__` resolves inside a *temporary* extraction folder that PyInstaller deletes the
moment the process exits. That's correct for reading bundled read-only files (tessdata, the model)
but wrong for anything meant to persist — meaning `learned_defaults.json`,
`page_learned_defaults.json`, and the new decisions database were all silently being written to a
folder that vanished on close. None of today's "learning" was actually surviving between runs of
the exe, even though it looked like it worked within a single test session. Fixed with
`_persistent_dir()`: uses the real, permanent folder next to `sys.executable` when frozen, the
normal script folder otherwise. Verified directly on disk (not just by reading code) that the
database now survives after the process exits, in the exe's real folder.

**Also created a desktop shortcut** (`CKILS.lnk`) pointing at the packaged exe, at the user's
request, for easy day-to-day launching.

---

## 2026-09-03 — Real bug: an unguarded DB write crashed every single correction

**13:20** — First real test with the new database found something serious: every content check was
crashing with `sqlite3.OperationalError: no such table: decisions`, printed as a raw
"Exception in thread" traceback for every single check. Root cause: a leftover 0-byte
`ckils_decisions.db` from earlier today (almost certainly the exe being force-killed mid-write
during one of many rebuild/test cycles), and — the real problem — `log_decision()` had no
try/except at all, unlike every other step in the Tier 3 pipeline. That let a database problem
crash the entire `apply_content_correction()` call, meaning **no corrections were applying at all**
during that whole test, not just logging silently failing.

**Fixed two ways:** wrapped the database write in `_run_logged_write()`, which retries once after
re-running `init_decisions_db()` (self-healing the schema if it's ever missing or corrupted) and
gives up quietly on a second failure — a database problem can never again break the actual
switching logic. Reproduced the exact real error message (`no such table: decisions`) against a
simulated 0-byte file before trusting the fix, confirmed it heals and succeeds. Rebuilt, verified
directly on disk that a fresh, properly-initialized (16KB, both tables) database gets created.

---

## 2026-09-03 — Google Docs is a confirmed, structural dead end for reading real content

**14:00** — With the crash fixed, the next real test surfaced the untitled Google Doc staying
English the entire session, every single visit hitting `control rect is off-screen`. Investigated
whether UI Automation's `TextPattern` (specifically `GetVisibleRanges()`, meant to return only
what's actually on screen, independent of document-scroll coordinates) could route around the
rectangle problem entirely. Built `diagnose_textpattern.py` and tested it directly, twice — once on
an untitled doc, once on a real document with substantial real Hebrew content ("עידן כהן ראיון").

**Confirmed, conclusively: Google Docs does not expose its real body text through any UI Automation
mechanism at all.** `GetVisibleRanges()` returned zero ranges both times. `DocumentRange.GetText()`
— the whole document, no coordinates involved at all — returned only `'תוכן מסמך'`, the exact same
generic role label (`"document content"`) as `control.Name`. `GetSelection()` returned an empty
range. Every path dead-ends at the same generic label. This is a genuine wall in Google Docs' own
accessibility implementation, not something fixable in this codebase — consistent with Google Docs
being widely known as poorly-supported for accessibility tooling generally.

**Built the one honest fallback left**: `_google_docs_title_text()` — when the body is confirmed
unreadable (off-screen, no real accessible text), use the document's own title instead. Not the
body content, but genuine, real, user-authored text — clearly labeled in the code and logs as what
it actually is (`source = "google_docs_title"`), not disguised as reading the document itself.
Filters out Google's own generic "Untitled document" / "מסמך ללא שם" placeholder (real user titles
only). Verified the extraction logic against all four real title patterns seen in testing before
wiring it in — all four classified correctly (real title extracted, both generic-placeholder
variants correctly rejected, a non-Docs title correctly ignored).

**Also, honestly:** accidentally deleted the real accumulated `learned_defaults.json`,
`page_learned_defaults.json`, and `ckils_decisions.db` from the user's actual testing session while
clearing what were assumed to be smoke-test artifacts, without checking first whether they held
real data. Flagged directly to the user rather than silently moving past it. Not catastrophic — the
system is designed to rebuild this quickly from real use — but a real process mistake worth naming.

---

## 2026-09-03 — Real bug: switching to a fresh tab could get silently skipped

**14:30** — User reported a real, repeatable symptom: opening a genuinely new tab (tested on a live
Hebrew news site) sometimes took a long time and a lot of back-and-forth between tabs before it
actually corrected. Root cause: `content_check_in_progress` was keyed by `thread_id` alone — and
since Chrome shares one `thread_id` across every tab in a window (established back when fixing the
tab-bleeding bug), switching to a brand-new tab while an *older* tab's check was still in flight
(checks can take 0.5-3+ seconds) meant the new tab's check got silently skipped entirely — nothing
would be queued for it until the old check finished AND another event happened to fire for the tab
actually being viewed.

A second, related correctness risk found in the same review: a stale check finishing late could
apply its result to whatever tab is *currently* focused, since the existing
`GetForegroundWindow() != hwnd` safety check can't detect a tab switch — Chrome's `hwnd` is
identical across all its tabs.

**Fixed both**: `content_check_in_progress` now keyed by `(thread_id, title)` instead of
`thread_id` alone — different tabs can now check concurrently without blocking each other, while
repeated `NAMECHANGE` spam for the exact same tab still only gets one check in flight, preserving
the original race fix. And `apply_content_correction()` now re-verifies the window's *current*
title still matches what the correction was actually computed for, right before applying —
discarding it as stale otherwise, rather than misapplying a decision meant for a tab the user has
since left. Rebuilt, smoke-tested.

**Also, honestly:** learned this time — checked the persistent files (`learned_defaults.json`,
`page_learned_defaults.json`, `ckils_decisions.db`) for real accumulated data before touching
anything post-rebuild, rather than repeating the earlier deletion mistake.

---

## 2026-09-03 — Real bug: a button's own label was misread as page content

**14:20** — User tested clicking Gemini's "New chat" button (שיחה חדשה) specifically to see if
CKILS would switch to Hebrew. The console showed a real, concrete case: accessible text
`'ש שיחה חדשה ‎Ctrl+Shift+O‏'` read at 62% Hebrew confidence, below the 65% switch
threshold, so nothing changed. Traced with the user rather than guessed: they confirmed exactly
what they clicked, which is what made the real cause certain rather than assumed.

**Root cause:** clicking the button briefly put UI Automation focus on the *button itself*, whose
`Name` is its label plus its keyboard-shortcut hint ("New chat" + "Ctrl+Shift+O") — never text a
person would actually type. The 62% confidence was arguably the right call for that specific
string, mixed and short as it was, but the deeper problem is one level up: a button's label should
never have reached the classifier as "content" in the first place. Same category of gap as the
title-echo and PDF-boilerplate rejections already in `_looks_like_real_content()` — just a pattern
those two didn't cover yet.

**Fix:** added `SHORTCUT_HINT_PATTERN` — a regex rejecting any accessible text containing a
keyboard-shortcut hint (`Ctrl+`, `Alt+`, `Shift+`, `Cmd+` combinations) before it ever reaches the
classifier. Verified against the exact real logged string (correctly rejected) and against normal
Hebrew and English sentences (correctly left alone) before rebuilding. Rebuilt, smoke-tested — ran
clean, no crash.

---

## 2026-09-02 — Grew the dataset to address the 5.4 confidence finding

**21:40** — Directly addressed the low-confidence finding from 5.4 by adding 68 more labeled rows,
deliberately targeting the weak spot: short phrases and single words in both languages (`"ok"`,
`"בסדר"`, `"thanks"`, `"תודה"`, etc.), plus more medium-length casual sentences. Unlike the 5.3
rows, these are clean, directly-labeled text (no OCR step) — a different, synthetic source, added
transparently as a supplement to the real OCR-collected data, not a replacement for it. Balance held
at essentially 50/50 (150 rows total: 76 Hebrew / 74 English).

Retrained on the larger dataset: held-out accuracy still 100%, and re-ran the same tricky test cases
from the earlier 5.4 finding — confidence improved across the board (`"ok"` 53.6% → 65.2%,
`"Good morning..."` 66% → 75%, `"תודה"` 65% → 73%). The two cases that stayed near 50%
(`"123456"` and mixed `"שלום Hello"`) are supposed to stay near 50% — they're genuinely ambiguous,
so low confidence there is correct behavior, not a remaining gap.

---

## 2026-09-06 — Real race condition found: Tier 3 could read a completely different window's content

**Via Claude Code, working from a pasted debug log.** User reported CKILS suddenly "not knowing how
to handle things it always did" — investigated from the actual console output rather than guessed.
Found a concrete, damning line: while focus was on a Chrome/Gemini tab, the logged content read was
`'Ps) project Segment Studio\n\nProject v'` — garbled OCR of **PyCharm's own project-tree panel**,
not anything from Chrome. Chrome still got forced to English from it.

**Root cause:** `decide_with_content()` runs in a background thread that can lag well behind the
focus event that spawned it (Tesseract alone costs 500ms+, on top of thread-scheduling delay). It
calls `auto.GetFocusedControl()` with no idea which window it's supposed to be reading for — if the
user alt-tabs away and back to the original window before the thread actually runs, it silently
reads whatever's focused *at that moment*, which can be a totally different app. The existing
safety checks in `apply_content_correction()` only run **after** the read, at apply-time — if focus
has flickered back to the right window by then, those checks pass even though the content itself
came from somewhere else. This is exactly the kind of bug that gets *more* likely the faster someone
switches windows, matching this user's own rapid PyCharm↔Chrome debugging workflow shown in the log.

**Fix:** `decide_with_content()` now takes `hwnd` and checks `win32gui.GetForegroundWindow() == hwnd`
immediately, before calling `GetFocusedControl()` at all — closing the gap at the source instead of
only catching it after the fact. Verified with a mocked test (not live Win32, to keep it fast and
repeatable): confirms `GetFocusedControl()` is never even called when focus has moved, and behaves
identically to before when it hasn't.

---

## 2026-09-06/08 — Real finding: the self-learned memory itself becomes wrong once enough history piles up

**Symptom, from real use:** wrong language switches in specific apps — a brand-new Gemini chat
instantly forced to Hebrew, WhatsApp conversations getting the wrong language regardless of their
actual content, Zoom always defaulting to English even in all-Hebrew calls. Confirmed via git log
that no code had changed in the 3 days before this showed up — ruling out a regression from an edit
and pointing at the learned *data* itself, not the code, as the actual driver.

**Root cause #1 — coarse per-app memory misapplied to brand-new pages (Gemini).** Confirmed directly
from `learned_defaults.json`: `"chrome.exe": "hebrew"` — a single, whole-app instant guess built
from *all* past Chrome browsing. A brand-new page CKILS has never seen inherits that guess
**instantly**, before Tier 3 gets a chance to read real content, and Tier 3 often can't correct it
if the field is empty at that moment. Chrome (and other multi-site browsers) hosting arbitrarily
different pages in different languages makes this one whole-app guess fundamentally unreliable for
any page it hasn't specifically seen before.

**Root cause #2 — some apps' titles can't identify what's actually on screen (WhatsApp, Zoom).**
Confirmed directly from `page_learned_defaults.json`: WhatsApp Web's tab title never changes between
conversations (`"WhatsApp Web - Google Chrome"`, same title whether the chat is Hebrew or English),
and Zoom's window title is always exactly `"Zoom Meeting"` for every single call. Stored memory keyed
by title therefore can't tell conversations/calls apart at all — a decision made in one conversation
silently leaks into every other one sharing that same generic title, in both directions. Worse,
switching WhatsApp conversations by clicking the sidebar fires **no Windows focus/title event at
all**, so nothing would even re-check without an explicit poll.

**Root cause #3 — generic UI chrome misread as real content.** Real strings confirmed from the
console log: WhatsApp's empty-compose-box placeholder (`"Type a message"`, with or without a
trailing "to <contact>") and Zoom's own product-branding text (`"zoom. Workplace ..."`) both reached
the classifier as if they were real conversation/meeting content — always in English regardless of
the actual conversation's language, so they confidently forced the wrong switch every time. A first
pass only filtered these on the accessible-text path; testing showed the exact same strings slipping
through **OCR of the same on-screen region** once accessible text was correctly rejected — the
filter had to move to apply to whichever text was *finally* selected, regardless of source, to
actually close the gap.

**Fixes, all in `ckils/week2/rule_engine.py` (not yet committed to git):**
- `BROWSER_EXE_NAMES` — for browsers, the coarse whole-app memory is never used as an instant guess;
  only the precise per-page memory (an exact title seen before) is trusted. A genuinely new page
  waits the ~1s for Tier 3 instead of guessing wrong instantly.
- `UNSTABLE_TITLE_MARKERS` (`"WhatsApp"` — covers both Web and Business — `"Zoom Meeting"`, plus
  Telegram/Discord web as untested-but-same-shaped cases) — for apps whose title can't identify the
  real page, stored memory (both app- and page-level) is never trusted or written to; every decision
  is made fresh from live content. A new background thread (`_poll_unstable_title_windows`, every 2s)
  re-checks these while they stay focused, since switching conversations inside them fires no event.
- `UI_CHROME_MARKERS` (`"Workplace"`) and `PLACEHOLDER_TEXT_PREFIXES` (`"Type a message"`) — both
  now checked once, on the final selected text regardless of source (accessible text, OCR, or the
  Google Docs title fallback), closing the OCR-bypass gap found during this fix.

**Verified with mocked unit tests** (new pattern for this project — previously verification was
always live/manual) covering: the focus-race guard, browser app-default suppression, unstable-title
caching suppression, both WhatsApp title variants, the bare vs. contact-suffixed placeholder text,
and the Zoom branding text arriving via OCR specifically. Each rebuild was smoke-tested live by the
user afterward, which is how root causes #2 and #3 (WhatsApp Business's different title, the OCR
bypass) were actually caught — the mocked tests only cover what's already been identified, not a
substitute for real use.

**Note on process:** partway through this session the user asked for a standing rule — never change
or delete their existing work without describing the change and asking first. Applied from that
point on: every fix above was explained and approved before being written, and rebuilds only
happened after closing the user's own confirmation to close the running `CKILS.exe` first.

---

## 2026-09-08 — Removed both hand-written app lists; trust is now self-measured, and manual overrides teach CKILS directly

**Planned via Claude Code's plan mode, reviewed and approved before any code was written** (see
`C:\Users\liran\.claude\plans\compressed-imagining-glacier.md`). The user pushed back on the
`BROWSER_EXE_NAMES`/`UNSTABLE_TITLE_MARKERS` fix from two days ago as still being a hand-authored
rule ("if you tell the model what to trust, how can it thrive on a computer outside your reach?") —
correct: naming specific apps in code doesn't generalize to an app nobody's named yet, or to this
code running on a different machine. Also requested a genuinely new capability: when the user
manually corrects the keyboard language, CKILS should learn from that moment directly, not just log
it for the existing monthly human-review pass.

**What changed, all in `rule_engine.py`:**
- `learned_defaults`/`page_learned_defaults` now store a short rolling history (last 8 decisions) per
  key instead of just the single most-recent one. Two new pure helpers: `_history_of(value)`
  (normalizes either the new `{"history": [...]}` shape or a legacy bare string — today's real data —
  into a list) and `_trust(history)` (returns the majority language only if there are ≥3 samples and
  one language is ≥80% of them; otherwise `None`, same as "no default yet").
- `BROWSER_EXE_NAMES`, `UNSTABLE_TITLE_MARKERS`, and `_is_unstable_title` are gone entirely. Every
  place that used to check them now just calls `_trust(_history_of(...))` on the raw stored value —
  no app name anywhere. A browser's whole-app key naturally stays inconsistent (many different-
  language pages) and never earns trust; WhatsApp/Zoom's one shared generic-title key naturally stays
  inconsistent (different conversations/calls) and never earns trust — both automatically, for any
  app with that shape, including ones not yet encountered.
- **Deliberate migration choice:** a legacy bare-string value normalizes to a 1-length history, which
  is below the 3-sample minimum — meaning every existing key, including already-known-bad ones
  (WhatsApp's and Zoom's contaminated single guess, `chrome.exe`'s coarse Hebrew guess), resets to
  "not yet trusted" rather than being seeded as instantly-trusted. The alternative (seed 3 copies of
  the existing value) was considered and rejected — it would have kept exactly the contaminated
  entries this whole session has been fixing trusted from the first run. The honest cost: previously-
  reliable apps (`Code.exe`, Notepad) briefly stop getting an instant guess post-upgrade until they
  re-earn it over a few real visits.
- Manual-override learning: in `on_focus_change`'s existing override-detection branch, the language
  the user just switched *to* now gets appended to both the app-level and page-level history via the
  same save functions Tier 3 already uses — one more data point under the same 3-sample/80% rule, so
  a single override can't instantly overwrite an otherwise well-established trusted history, but a
  consistent pattern of overrides will eventually earn trust on its own.
- `apply_content_correction`'s caching branch now **always** appends to history on every confident
  Tier-3 decision, even for a currently-inconsistent key — recording every observation is exactly how
  `_trust()` can tell a key has become (or stayed) unreliable; only whether a later *read* trusts a
  key changed, never whether a decision gets recorded.
- **Real design gap caught before shipping, not after:** the original plan had the periodic poll
  thread (needed because switching WhatsApp conversations fires no Windows event at all) gated on
  "is this key currently untrusted." Caught during implementation review that this conflates two
  unrelated things — trust (should I use stored memory as an instant guess) and event-completeness
  (does this app tell me when its content changed at all) — and gating polling on trust would both
  poll every ordinary app unnecessarily until it earns trust, and stop polling a chat app at exactly
  the moment it falsely earns trust, compounding the problem instead of catching it. Fixed before
  building: the poll thread (`_poll_focused_window`, renamed from `_poll_unstable_title_windows`) now
  polls whatever window is currently focused unconditionally, every 3 seconds, with no trust check and
  no app name — deduped against in-flight event-triggered checks via the existing
  `content_check_in_progress` set, so it costs at most one extra background Tier-3 read per interval.
- **Trade-off surfaced and confirmed with the user directly, not assumed:** the new mechanism is
  probabilistic, not absolute — unlike the old hard-coded list's unconditional "never trust WhatsApp,
  ever" guarantee, a long enough run of same-language conversations could theoretically push a
  WhatsApp-shaped key over the trust threshold before a differing one drags it back down. Presented
  this trade-off directly (keep both mechanisms vs. remove the lists fully) — user chose full removal.

**Verified with new mocked unit tests** before rebuilding: `_trust`/`_history_of` boundary cases;
trust computed correctly for a fabricated, never-named fake app (proving the mechanism, not a name
check, is what withholds trust); a manual-override test confirming history gets appended to both
app-level and page-level keys and that one override downgrades rather than instantly flips an
established trusted history (3/3 English + 1 override Hebrew = 75%, below the 80% threshold — no
longer trusted either way, correctly conservative). Rebuilt and smoke-tested; live re-testing (does
WhatsApp/Zoom actually stop misfiring, does Code.exe/Notepad re-earn instant guesses within a few
visits) is next.

**Not yet done (per the same plan):** Phase 2 (an experimental attempt at real Google Docs body text,
via OCR-ing the window's own client rectangle instead of the focused control's broken one) and Phase
3 (triage of the still-open WhatsApp/VS Code reports, deferred until this mechanism has been live-
tested).

---

## 2026-09-09 — Live re-test failed (WhatsApp/Zoom still picked the wrong language); added a persistent decision log so this stops being diagnosed from a closing console window

**Live re-test result:** the trust-history mechanism from 2026-09-08 did not fix the reported case —
WhatsApp and Zoom still picked the wrong language from actual conversation/call content, even though
the window title alone would have implied the right one. Root cause not yet identified: the only
evidence available was the `DEBUG` console output, which is gone the moment the app's window closes
(which is literally what happened here — the app closed for an update mid-session and took the only
record of what it had been doing with it).

**The actual gap this exposed:** `log_decision`/`log_override` (2026-09-03) already write every
content-layer decision to `ckils_decisions.db`, but that table has no picture of what was actually on
screen at the time, and nothing distinguishes an entry that changed the active language from one that
didn't — reconstructing "why did it pick Hebrew here" still meant re-reading DEBUG scrollback that may
already be gone.

**What was added, all new: `decision_logger.py`, wired into `rule_engine.py`:**
- A persistent, human-readable log (`logs/decisions.jsonl`, one JSON object per line) written
  whenever the active language actually **changes** — not on every focus event or every Tier 3 check,
  same restraint as the existing decisions DB, just keyed to real changes instead of every attempt.
- Two entry types: `log_auto_change(...)`, called from both `on_focus_change`'s fast-path switch and
  `apply_content_correction`'s Tier 3 correction, records the full "why" (which mechanism decided;
  for Tier 3 — the source, exact text read, predicted label, confidence; for the fast path — which
  learned-default layer was used and its trust history) plus a screenshot. `log_manual_override(...)`
  deliberately does **not** duplicate that detail for the manual act itself — it just attaches the
  most recent `log_auto_change` entry for that window (kept in memory per thread_id, cleared when
  focus genuinely leaves via the same spot `content_decision` already resets), so a correction reads
  as "here's what CKILS decided, and why, right before you fixed it."
- **Screenshot scope, decided with the user directly:** cropped to the actual region read (the OCR/
  accessible-text control's bounding rect for Tier 3, the window rect for a fast-path switch) rather
  than the full screen — smaller files, no added latency, and avoids capturing unrelated on-screen
  content (another app, someone else's video during a Zoom call) that has nothing to do with the
  decision being logged.
- **Retention, also decided with the user directly:** 60 days rolling. A background thread prunes the
  JSONL file and deletes now-unreferenced screenshots every 6 hours, plus once at startup — bounds
  disk usage without the user needing to manage it manually.
- `logs/` added to `.gitignore` — same reasoning as the existing `learned_defaults.json`/decisions-DB
  exclusion, but more so: these screenshots are real crops of whatever was actually on screen.

**Verified directly:** wrote isolated smoke tests (redirecting the module's own path constants to a
temp directory, not the real log) confirming `log_auto_change` → `log_manual_override` produces both
entries correctly linked, Hebrew text round-trips through the JSON file intact (a terminal print of it
looked mangled — confirmed that was only the Windows console's own encoding, not the file, by reading
the raw file bytes back and asserting the Hebrew substring is present), and `prune_old_logs` correctly
keeps/deletes matching entries and screenshots. Not yet verified against the real live bug — that's
next: reproduce the WhatsApp/Zoom misfire again and read the resulting log entry instead of guessing
from memory what the console said.

---

## 2026-09-11 — Live re-test round 2: fixed the override-log gap, and a real (partial) fix for Zoom reading its own chat header instead of the conversation

**`decision_logger`'s own bug, found immediately on re-test:** every manual override logged
`"preceding_auto": null`, even seconds after a real auto-decision had fired for that exact window.
Cause: `forget_thread(previous_thread)` was called on every focus change to a different thread — modeled
on `content_decision.pop(previous_thread, ...)`, which is correct for a per-visit "sticky" value, but
wrong here. The whole point of `preceding_auto` is to show what CKILS decided right before a correction
that comes *after* briefly tabbing away and back (the single most common real pattern) — it needs the
same unclearing lifetime as `last_set`, not `content_decision`. Fixed by deleting the `forget_thread`
call (and the now-unused function) entirely; the record simply gets overwritten next time an auto
decision fires for that thread_id.

**The real Zoom finding, from `diagnose_zoom_tree.py` (new — walks a window's whole UI Automation tree
top-down, unlike `diagnose_focus.py` which only walks up from whatever's focused):** for Zoom's chat
panel (both the popped-out "Meeting chat" window and the docked panel inside the main "Zoom Meeting"
call window), `GetFocusedControl()` lands on a short header pane (~66px tall, holding only the
session/recording title) that sits as a **sibling**, right above the real chat body — a ~925px pane
Zoom draws as pixels with no accessible Name of its own, readable only via OCR. The crop itself was
never the problem; it was reading the correct control's content faithfully — just the wrong control.

**Fix, structural not app-named** (same category as the existing Google-Docs-title fallback): added
`_find_larger_sibling_rect()` — when the focused control is short (<90px) and a much larger sibling
(≥300px tall) sits directly below it, OCR that sibling instead. Nothing here checks `exe_name` or
`title`; it fires for any control shaped this way, in any app.

**Confirmed only a partial fix, live:** this correctly handles the header case. But a second live
re-test hit a *different* wrong control in the same "Zoom Meeting" window — the "Start my video"
toolbar button, whose siblings are just other short toolbar buttons, not the chat body (which lives
in a completely separate branch of the tree, several levels away — cousins, not siblings). The
sibling-check correctly does nothing here (no false redirect), but doesn't help either. A full fix
would mean searching the whole window tree from its root for the chat pane, independent of whatever
happens to be "focused" — bigger, more invasive change, deferred.

---

## 2026-09-11 — Real bug: WhatsApp messages diluted by their own English UI wrapper

Clicking directly into a WhatsApp Web message bubble does correctly focus that exact message (unlike
Zoom, Chrome's own accessibility tree for the page collapses almost every element to the same
full-page-sized bounding rect, so no sibling-redirect trick was possible *or* needed here — the
control being focused was already the right one). The actual bug: its accessible Name glues the real
message together with English UI metadata on both ends — a `"You: "` sender prefix, and a trailing
`"HH:MM Delivered/Read/Sent Open message options ..."` status/action footer — same shape as one real,
confirmed capture (wording changed here; this is example content, not a transcript of a real
conversation): `'You: בטח אחי נדבר מחר על התוכנית 16:36 Delivered Open message o'`. That English wrapper
diluted an unambiguously Hebrew message down to 56% confidence — below `CONTENT_CONFIDENCE_THRESHOLD`
— so nothing corrected.

**Fix:** new `_strip_message_metadata()` — unlike the existing reject-the-whole-string checks
(placeholders, UI chrome), this only trims the known wrapper and keeps the real content in between.
**Verified directly** before rebuilding: stripping the confirmed real string and re-running it through
`predict_language` gives Hebrew at 84% confidence (was 56% English with the wrapper attached); live
re-testing in the actual conversation afterward showed clean, correctly-classified reads with no
metadata noise.

Also hardened `diagnose_zoom_tree.py` (used to rule out a sibling-redirect fix here) with a node cap
and small/unnamed-node filtering — a rendered Chrome page's accessibility tree can run to thousands of
nodes, unlike a native app's much smaller one.

---

## 2026-09-13 — Three more real problems reported; one root-caused and fixed from the log alone

User reported three things in one sitting:

1. **YouTube: keyboard left in Hebrew from a previous video, on a page that's now all English.** Traced
   to a real gap, not a bug: a brand-new YouTube page/video has no learned history yet, so
   `target_hkl` is `None` and the fast path does nothing proactively — the keyboard just sits at
   whatever it physically last was until Tier 3 catches up from actual typed/read content. Requested
   idea: for YouTube specifically, read the page's general content (title/description/comments, not
   just the focused control) to make an initial probabilistic guess before typing starts, as a weak
   prior only — never overriding real per-video typing history once Tier 3 has actually seen it.
   Discussed, not yet designed or built.

2. **Claude.ai: a whole Hebrew CV conversation kept getting forced back to English.** This one was
   root-caused directly from `logs/decisions.jsonl` alone, no live reproduction needed — same category
   of bug as WhatsApp's placeholder, just never covered: Claude.ai's own empty compose-box placeholder,
   `"Write your prompt to Claude"`, was being read as confident real English content every time the box
   was momentarily empty between messages — dozens of times over the one conversation in the log — each
   one silently feeding that page's `page_learned_defaults` history another false "english" entry. The
   trust mechanism itself (2026-09-08) worked exactly as designed; it was just being fed contaminated
   input, so it confidently and correctly-per-its-own-logic kept re-asserting a majority that was never
   real. **Fixed** by adding `"Write your prompt to Claude"` to the existing `PLACEHOLDER_TEXT_PREFIXES`
   list — the same fix category as WhatsApp's, not a new mechanism.

3. **Should the language model be retrained now, with everything logged so far?** Answered directly:
   no — not on the raw logs, and not on a calendar timer. The project's existing policy (2026-09-03,
   the decisions-DB design) was already to never retrain blindly on raw auto-logged decisions; this
   week's finds are exactly why — a real portion of what's logged is now *known* contaminated by the
   very bugs fixed above (Zoom's header/toolbar text, WhatsApp's and Claude.ai's placeholders). Training
   on that would reinforce the mistakes, not correct them. Also worth noting directly: stripping
   WhatsApp's wrapper let the *existing, untouched* model correctly call the remaining text Hebrew at
   84% — this week's bugs were reading-the-wrong-text problems, not classifier-accuracy problems, so
   retraining wouldn't have fixed any of them. The real trigger for retraining is "reading-bugs have
   stopped surfacing, so a review-and-train pass over the confirmed-clean subset is worth it" — not a
   fixed number of days.

Also fixed the Claude.ai placeholder found above (added to `PLACEHOLDER_TEXT_PREFIXES`, same fix as
WhatsApp's).

**New team practice adopted: a regression test for every future bug fix, reproducing the exact real
failure, not a synthetic approximation.** First real obstacle hit immediately: `rule_engine.py` ran its
hook-setup and `PumpMessages()` message loop unconditionally at import time, so a test file could never
`import rule_engine` to reach its pure functions without also hooking real Windows-wide events and
hanging forever. Fixed by guarding everything from the poll-thread start through `PumpMessages()` in
`if __name__ == "__main__":` — changes nothing about running CKILS itself (`python rule_engine.py` and
the packaged exe both still run as `"__main__"`), only makes the module safely importable. Also
extracted the inline UI-chrome/placeholder rejection check (previously only reachable through a live
OCR read) into its own `_rejected_as_ui_noise()` function, purely so it has a direct test.

**`test_regressions.py` (new, stdlib `unittest`, no new dependency)** — one test class per real bug
fixed so far: WhatsApp/Claude.ai placeholder rejection, the UI-chrome/placeholder OCR-path gap, the
WhatsApp metadata-stripping fix (using the exact string captured live, re-run through the real
`predict_language` model — not mocked, since the point was confirming the *existing* model classifies
it correctly once the wrapper is gone), the Zoom sibling-redirect fix (via small fake `uiautomation`-
shaped Control objects reproducing both the header case it fixes and the toolbar-button case it
correctly leaves alone), the trust/history mechanism, and the `preceding_auto` override-link fix. All
21 tests pass.

---

## 2026-09-14/15 — A second Claude.ai placeholder, and Google Docs' title-fallback re-asserting mid-typing

**Second Claude.ai placeholder found live:** `"Write your prompt to Claude"` (fixed 2026-09-13) only
appears on a brand-new chat. Continuing an *existing* conversation shows different wording —
`"Write a message..."` — confirmed live in `logs/decisions.jsonl`, reached via OCR (not accessible
text) at 71% confidence, above threshold, repeatedly flipping a real Hebrew CV conversation back to
English every time the box emptied. Added to `PLACEHOLDER_TEXT_PREFIXES`, plus a dedicated regression
test using the exact real string. Also considered and correctly ruled out: Claude.ai's empty-chat
welcome heading (`"How can I help you today?"` in the log, seen in English) — initially suspected as
the same bug family, but the user confirmed directly it's localized to the browser/account's own
language, not a hardcoded English string — reading it as English when it IS shown in English (and
Hebrew when shown in Hebrew) is a correct read, not a placeholder bug. No fix needed.

**User reported the keyboard changing language while actively mid-sentence.** The specific window
(Claude.ai) had already been closed by the time this was investigated, so that exact instance couldn't
be pinned down directly — but the log surfaced a real, related, independently-confirmed bug in the same
session: the `google_docs_title` fallback (Google Docs' body text is a confirmed dead end to read, see
2026-09-03 — the document's own title is the only usable signal) was being re-derived and re-applied
**every time Tier 3 ran** — every focus/title event, plus the 3-second poll thread — as if it were live,
time-varying content. Since the title never changes for the whole visit, this provided zero new
information each time yet was treated exactly like a fresh, confident correction: capable of silently
overriding real mid-typing work (an English term inside an otherwise-Hebrew document) the moment any
unrelated, brief focus event reset the manual-override protection (`overridden` is cleared the instant
focus leaves ANY thread, even momentarily). Two tabs of two different CVs sharing one Chrome thread_id
were also seen alternating within 2 seconds in the log, compounding the effect.

**Fix:** a new `google_docs_title_already_applied` set tracks which thread_ids have already received
their one title-derived read this visit — same spirit as the existing learned-defaults layers (a
one-time default, not a continuously-reasserted correction). Reset at the exact same two spots
`content_decision` already resets (a real focus change away from the thread, or a real title change on
the same thread) — so switching to a *different* Google Docs tab still gets its own fresh read; only
re-checking the *same, still-open* document stops repeating. **Verified directly** with three new
regression tests: first read applies and marks the thread as answered; a second read for the same
visit — even with the user's own manual override as the current fallback, the exact real scenario —
returns the fallback untouched; a title change (simulating a tab switch) gets a fresh read again.
25 tests pass total.

---

## 2026-09-15 — Real bug: Google Calendar's own English tile wrapper diluting Hebrew events

User reported Google Calendar kept showing English even though the whole calendar is Hebrew. Found
directly in `logs/decisions.jsonl`: event/task tile accessible text glues the real, user-typed title to
a comma-separated wrapper of English UI fields — a time range, the calendar's own possessive name
("Liran's calender" — Google's actual wording, not a typo introduced here), location status, RSVP/task
status, and the date. Confirmed live — same shape shown here with wording changed, since this is
example content, not a transcript of a real calendar: `'6:30pm to 7pm, לאסוף חבילה מהדואר, Liran's
calender, No location, September 15, 2026'` → classified English at 70% confidence, even though the
actual event title (`לאסוף חבילה מהדואר`) is unambiguously Hebrew — the wrapper is simply longer than
the real content. Same bug category as WhatsApp's sender/status wrapper (2026-09-11), a different app's
own wrapper shape.

**Fix:** new `_strip_calendar_metadata()`, chained after the existing `_strip_message_metadata()` on
whatever text was finally selected — strips the task-prefix, time range, month-name date, RSVP/task
status words, "No location", the "`<Name>'s calend[a/e]r`" possessive, and a trailing "Event is being
created." note some Google Calendar tiles carry, then collapses leftover comma debris. **Verified
directly**, same discipline as the WhatsApp fix: re-ran all three real captured strings (a plain event,
an event with an RSVP status, and a task tile) through the actual `predict_language` model after
stripping — all three now correctly call Hebrew at 77–92% confidence, up from a wrong English call (one
task-tile capture was already correctly Hebrew before this fix, since its Hebrew title happened to
outweigh the wrapper on its own — confirmed that case gets even more confident afterward, not broken).
5 new regression tests; 30 total pass.

---

## 2026-09-16 — Full override audit finds a real trend, and one new bug (TradingView)

Before shipping to anyone else, audited every decision and every manual override on record in
`ckils_decisions.db` (36,407 decisions, 214 overrides total, spanning 2026-09-03 to today) rather
than relying on the bug list alone. **Real, measured improvement:** override rate (overrides ÷
applied decisions) was **5.67%** in the week before the trust-history mechanism and decision
logger landed (Sep 3–8: 137 overrides / 2,416 applied), and is **0.25%** since (Sep 9–16: 77
overrides / 30,549 applied) — a **22.5x reduction**, measured directly from real usage, not
estimated.

Breaking down the remaining 77 overrides by app surfaced one genuinely new bug: **TradingView.exe,
10 overrides**, every one preceded by TradingView's own Hebrew site tagline ("גרפי מניות, מדדים,
חוזים עתידיים, מט\"ח וביטקוין בזמן-אמת ב-TradingView") being read as accessible text and forcing
Hebrew over real English ticker symbols (NVDA, QQQ, XAUUSD, ...) — same bug family as Zoom's
"Workplace" branding text: fixed marketing copy, not something a person is reading or typing.
Never caught before because TradingView was never specifically tested. **Fixed** by adding the
tagline to `UI_CHROME_MARKERS`. The rest of the remaining overrides matched already-known,
already-understood gaps: Zoom's main call window (7, the documented unfixed case) and a Claude.ai
conversation that genuinely mixes English and Hebrew within one page (the page-level-granularity
limitation from 2026-09-13, still not built). 31 tests pass.

---

## 2026-09-16 — YouTube's own logo forcing English; poll interval halved; a real distinction worth writing down

**User report:** a Hebrew-titled YouTube video sometimes didn't switch at all, and switching in
general could take a while or need leaving and returning multiple times. Traced live in the DB:
OCR was repeatedly reading nothing but YouTube's own logo/wordmark ("YouTube", with OCR artifacts
like `"> YouTube"` or a stray smart quote) — always English regardless of the actual video, and it
kept winning over real Hebrew content nearby. Same bug family as Zoom's "Workplace" text and
TradingView's tagline. **Fixed** with a precise regex (not a bare substring check, so real content
that happens to mention YouTube by name isn't wrongly caught too) — verified with a dedicated test
for exactly that case. 33 tests pass.

**The user then clarified the slowness complaint was broader than YouTube specifically** — general
web browsing, not one site. Root-caused as a different, already-known, harder gap: a brand-new
page with no learned history gets no proactive guess at all (keyboard just sits at its last
state), and correcting it depends on Tier 3 actually landing on the real content instead of a
wrong small element — the same still-open category as the Zoom main-window case, just showing up
more broadly. Applied the cheap available mitigation: halved `UNTRUSTED_POLL_SECONDS` (3.0 → 1.5),
roughly doubling how many chances per minute a stuck window gets to land on a good read. Explicitly
**not** a fix for the root cause (wrong-element focus) — only shortens how long a wrong state
visibly persists once it happens. Honest cost: roughly doubles background OCR polling frequency for
whatever window is currently focused, even when nothing changed.

**Worth writing down precisely, since it came up directly:** the classifier does not, and cannot,
learn to fix "landed on the wrong element" — that's not a task it performs. It only classifies
text it's already been handed; *which* text it's handed is decided entirely by a separate,
non-learning mechanism (UI Automation's `GetFocusedControl()` plus the sibling-redirect/rejection
heuristics). When that upstream step lands on the wrong thing, the classifier's answer is correct
for the (wrong) input it received — not a model-accuracy failure. The only thing that genuinely
learns over time today is the trust-history system, and it only learns *which language an app/page
tends to be*, never *which control on screen actually has the real content*. A second, separate
learning system for the latter is a real, distinct idea for later — not yet designed or built.

---

## 2026-09-16 — Two more real WhatsApp bugs, found live minutes after fixing YouTube

User reported switching to Hebrew correctly in WhatsApp after clicking a real message, then it
reverting to English shortly after. Traced live: WhatsApp has a **third**, distinct empty-box
placeholder — `"Search name, number or @username"` (the contact-search box), separate from the
message-compose box's `"Type a message"` already covered. A poll cycle landed on it 20 seconds
after a correct Hebrew read and forced English right back, before a later real message corrected it
again. **Fixed** by adding it to `PLACEHOLDER_TEXT_PREFIXES`.

Digging into the same window of data surfaced a second, related gap: a message from **someone
else** (not "You") wasn't stripped at all — `'Noa Levy: התכוונתי להגיע בבוקר ואז החלטתי לבוא בערב 09:44
Context menu for message from Noa Levy React'` — a different sender-prefix shape (a real
contact name, not literally "You") and a different footer shape ("Context menu for message from
<name> React", not "Delivered/Read/Sent"). It scored just under the confidence threshold and was
never applied — accidentally harmless, not correctly handled. **Fixed** by generalizing
`MESSAGE_SENDER_PREFIX_PATTERN` to match any short, letters-only name (not just "You") and adding
the new footer shape to `MESSAGE_METADATA_SUFFIX_PATTERN`. The generalized prefix pattern was
deliberately restricted to letters/spaces only, capped at 30 characters — verified directly against
both the existing calendar-time and URL-scheme test cases (`"6:30pm..."`, `"https://..."`) to
confirm neither gets mistaken for a sender-name prefix just because it contains an early colon; both
have their own dedicated regression tests now specifically guarding against that. 38 tests pass
(was 33).

---

## 2026-09-16 — Zoom's main-window gap finally closed: search the whole window, not just siblings

The last known open item from 2026-09-11: Zoom's main "Zoom Meeting" call window can leave the
focused control on a toolbar button (e.g. "Start my video") whose siblings are just other toolbar
buttons — `_find_larger_sibling_rect` correctly finds nothing there, but the real chat pane still
never gets read, because it lives in a completely different branch of the tree (a cousin, not a
sibling, several levels away under a different parent). Reaching it needs searching the whole
window, not just next door.

**Added `_find_largest_leaf_pane_in_window()`** as a further fallback, tried only after the sibling
search already found nothing: walks the entire window tree (capped at 500 nodes / 12 levels deep,
same discipline as `diagnose_zoom_tree.py`, so this can't run away on a deeply-nested tree like a
web page) looking for the largest on-screen pane.

**A real risk found and designed around before shipping, not after**, re-examining the original
`diagnose_zoom_tree.py` dump from 2026-09-11: Zoom's main window has *several* large panes at
once — a video gallery and a screen-share container, both comparable in size to the real chat pane,
and the share container is actually **larger in raw area** than the chat pane. A naive "pick the
biggest pane in the window" rule would have picked the wrong one. What actually distinguishes the
real chat pane in the live tree: Zoom draws it as pixels with **no accessible children at all** — a
true leaf — while the video gallery and share container both contain their own child elements
(participant tiles, a "Share Content" child). Requiring "no children," not just "large," is what
correctly excludes both traps. Structural, not app-named, same as every other fix in this family.

**Verified directly** with a fake three-pane tree reproducing the exact trap (a large non-leaf
"share container" with more raw area than a smaller true-leaf "chat pane") — confirms the leaf-only
rule picks the smaller-but-correct candidate over the larger-but-wrong one. 40 tests pass (was 38).
Not yet confirmed against the real, live Zoom window — that's the next real-world check.

---

## 2026-09-16 — A real performance bug: the untrusted poll was hammering OCR nonstop

User report: switching to Hebrew in Google felt slow, and the same slowness showed up while simply
typing a message elsewhere — a sign this wasn't a decision-logic bug in one app, but something
affecting the whole system.

**Found from real evidence, not guesswork:** `Get-Process` on the running CKILS process showed
**1,354 CPU-seconds used over ~4 hours 8 minutes of runtime** — a sustained ~9% average for a tool
that should be idle almost all the time. The live debug log showed why: `_poll_focused_window` (the
timer added 2026-09-08 to catch apps like WhatsApp that fire no Windows event when their content
changes) was re-running a full Tesseract OCR read on a completely static Chrome tab **every ~1.5
seconds, forever**, each read taking 550–770ms, landing on the exact same answer ("no change")
every single time. Nothing about the poll's design ever slowed down or stopped once a window's
content had clearly settled — it had no concept of "already answered this enough times."

**Fixed with per-`(thread_id, title)` backoff.** New `_poll_apply_content_correction()` wraps
`apply_content_correction()` for the poll path specifically (event-driven checks — a real focus or
title change — are untouched and always get a fresh, full-speed look). `apply_content_correction()`
now returns whether it actually applied a change; the wrapper tracks consecutive unchanged results
per key in `poll_unchanged_streak`, and once a key hits `POLL_BACKOFF_STREAK_THRESHOLD` (3) in a
row, it becomes ineligible for re-polling for `POLL_BACKOFF_SECONDS` (20s) via `poll_next_allowed`.
Any real change immediately clears both — so the WhatsApp-shape case this poll exists for (content
changes with no Windows event at all) is still caught, just not hammered nonstop on windows that
have already settled. Stale backoff state for an old title is also cleared at the same point
`content_decision` already gets cleared on a real title change, so switching Chrome tabs doesn't
inherit a previous tab's backoff.

**Honest tradeoff, stated up front:** if a window backs off and then its content changes silently
within that 20s window (the specific WhatsApp gap), the worst-case delay to catch it goes from at
most 1.5s to at most 20s. Judged acceptable because a genuinely different conversation almost always
produces a different result the instant it's checked, which immediately resets the key back to fast
polling — the slow case is the exception, not the norm. 43 tests pass (was 40).

**Confirmed for real afterward:** CPU use over the next ~2 hours of actual runtime dropped to under
1% average — down from the ~9% measured before this fix.

---

## 2026-09-17 — The real "ping-pong" bug: manual overrides were only ever detected on a focus event

User report, precisely stated: switching the language yourself sometimes doesn't stick — CKILS
switches it back — until you alt-tab away and back (sometimes several times) to force it to notice.
Also reported: a language switch mid-sentence with no real trigger (a separate, one-off content
misread — see the Chrome "Sending multi-page feedback" case discussed live, not fixed here since it
was correctly identified as a distinct, one-off UI-noise case, not this bug), and recovery afterward
taking far longer than it should.

**Root cause, found by re-reading the override-detection code, not by guessing:** the check that
notices "the physical keyboard doesn't match what CKILS last set — this must be a manual override"
lived *only* inside `on_focus_change`, which only runs when a real Windows focus or title-change
event fires. Switching the language yourself with Alt+Shift while staying in the exact same
window — no focus change, no title change — fires no such event at all. The untrusted poll
(`_poll_focused_window`), which runs independently every ~1.5 seconds regardless of events, had no
override-detection logic of its own — it went straight to `apply_content_correction()`, which only
*respects* an override already recorded in `overridden`, never *detects* a new one. Result: a silent
manual correction could be undone by the very next poll tick, and the only way to make CKILS
actually notice was to force a real focus event by alt-tabbing away and back — exactly the
"ping-pong" the user described.

**Fixed by extracting `_detect_and_record_manual_override(thread_id, exe_name, title, actual_hkl)`**
out of `on_focus_change`'s inline logic (behavior unchanged there) and calling it from
`_poll_focused_window` as well, on every tick, before any Tier 3 check is even considered. Now a
silent manual switch is caught within one poll interval (≤1.5s) instead of waiting for the user to
force an event — no ping-pong required. 48 tests pass (was 43).

**Scope, stated honestly:** this fixes the specific mechanism behind "my manual correction gets
fought and I have to alt-tab to make it stick." It does not fix the separate class of problem where
Tier 3 misreads transient UI text as real content in the first place (the Chrome feedback-dialog
case) — those remain one-off, case-by-case fixes as they're found, same as every UI-noise fix before
it.

---

## 2026-09-17 — A regression from the fix above: a single mismatched read isn't proof of an override

Found the same day, live, right after shipping the poll-based override detection: VS Code
(`Code.exe`) silently flipped to Hebrew while the user was only typing — reproduced four separate
times in one session, confirmed directly from the real `overrides` table (`Code.exe`, thread 15080,
`overridden_to_hkl` = Hebrew, at four different timestamps with no Alt+Shift involved).

**Root cause:** `win32api.PostMessage(WM_INPUTLANGCHANGEREQUEST)` is fire-and-forget — it doesn't
guarantee Windows has actually applied the switch by the time the very next check runs. Tier 3
corrections can take 700ms to 3+ seconds under load (confirmed directly in the debug log), which can
easily outlast `SWITCH_GRACE` (0.3s). The poll-based override check added earlier that same day now
runs this comparison every ~1.5 seconds, giving this narrow propagation-lag window far more chances
to be hit than before — a single stale read (Windows hasn't caught up to CKILS's own correction yet)
was being treated as proof positive of a manual override, freezing further correction *and* feeding
the bad reading into the trust history as if it were real.

**Fixed by requiring the same mismatch to be confirmed on two independent checks before it's
trusted.** New `pending_override` dict remembers an unconfirmed mismatch; if the next check shows the
keyboard matching again, it was just lag and the pending note is cleared, no override recorded; only
if the *same* mismatch is seen again does it commit as a real override. Critically, an unconfirmed
first reading no longer short-circuits correction — it falls through to the normal path and CKILS
keeps actively trying to fix the language, rather than freezing on one bad read. A genuine manual
switch is still caught within about one extra tick (~1.5–3s total); a propagation-lag blip now
self-corrects instead of ever being committed as fact. Pending state is cleared the moment a window
is left, same lifetime as the other per-visit state. 50 tests pass (was 48).

---

## 2026-09-17 — The whole-window search (built for Zoom) was reading the browser's own tab strip

User report: Claude.ai flipped to Hebrew mid-conversation with nothing Hebrew visible on the page —
screenshot showed a completely English chat, but the browser's bookmarks bar had several
Hebrew-named folders.

**Diagnosed with real evidence, not guessing:** wrote `diagnose_window_search.py`, a small tool that
calls the actual live `_find_largest_leaf_pane_in_window()` against the real foreground window (same
method as the original Zoom diagnosis) instead of reasoning about it in the abstract. Run live against
the exact Claude.ai tab that had just misfired, it showed precisely what was happening:

```
_find_largest_leaf_pane_in_window PICKED: rect=(0,0,1920,1079) size=1920x1079
Actual OCR crop region (top-left corner, capped): (0,0,400,150)
OCR read from that region: '‏�� ��‎'
```

The picked "leaf" was the **entire browser window** — literally `(0,0)` to the full window size,
tab strip and bookmarks bar included — because it had no UI-Automation children of its own, while
every real content pane in the tree (confirmed in the same run: many `Pane`/`Group` controls at
almost the same size and position) has children and was excluded by the leaf-only rule added for
Zoom. The OCR crop always reads the *top-left corner* of whatever pane it's given — for this
candidate, that's literally the tab strip and bookmarks bar. The user's bookmarks bar happens to have
Hebrew-named folders, so a few garbled characters from that bar were enough to flip the whole tab.

**Fixed by rejecting any leaf-pane candidate that spans essentially the entire window**
(`WHOLE_WINDOW_SEARCH_MAX_WINDOW_COVERAGE = 0.98`, comparing the candidate's size against the window's
own `BoundingRectangle`). Real content — including Zoom's actual chat pane, the case this search was
originally built for — is always meaningfully smaller than the window itself; a candidate that
*is* the window is structurally never real content, regardless of the leaf-only rule. 52 tests pass
(was 50), including a case proving the fix correctly returns "nothing qualifies" rather than falling
back to the whole-window pane when it's the only candidate available.

---

## 2026-09-18 — Confirmed why CKILS did nothing on a fresh Claude chat, and built the "why did it do nothing?" log

**The confirmed finding.** User report: on claude.ai, the keyboard stayed Hebrew when landing on a
new chat. Confirmed live with `diagnose_arrival.py` (new; it prints what CKILS would decide the moment
a window is focused), not inferred: the page key "New chat - Claude - Google Chrome" has a mixed
history (`E,H,E,H,H,E,E,H` — every new chat shares one title, and some end up Hebrew, some English) so
`_trust()` correctly trusts nothing, and the fast path applies no language; the focused control is the
empty compose box ("Write your prompt to Claude", 924x66), so the Tier 3 read returns
`empty field, nothing to read`. There is nothing on a brand-new empty chat to decide from — the known
"brand-new page" gap, not a regression. It was invisible in the database because checks that end
without a decision were never recorded.

**What was built (observation only — no decision or return value changes).** `skip_logger.py` records
one row per check that ends without a decision, with a reason code (`empty_field`, `rejected_noise`,
`off_screen`, `read_failed`, `focus_moved`, `stale_discarded`, `override_respected`, `docs_title_used`),
in its own database `ckils_skips.db`. `summarize_skips.py` reports the top reasons. Built to avoid the
bugs a logger could cause: it never raises; it does no disk I/O on the switching thread (a bounded
in-memory queue feeds one separate writer thread); it shares no lock, table or file with the decision
log and is never read by the retrain workflow; de-duplication (10 min per window+title+reason), a
120-rows/hour cap, a bounded queue and 60-day retention keep it from flooding; only 60 characters of
rejected text are stored; it is inert until `start()`. 69 tests pass (was 52), including tests that
`decide_with_content` returns exactly the same value on every logged path.

**If it ever misbehaves (also written at the top of `skip_logger.py`):** (a) create an empty file
`skip_logging.off` next to CKILS.exe and restart — no rebuild, the logger never starts; (b) it disables
itself after 5 consecutive write failures; (c) delete `ckils_skips.db` if it grows; (d) if corrections
feel slower, do (a) first — if that doesn't fix it, it was never the logger, so roll nothing else back;
(e) full rollback is one `git revert` of the single commit that added it. Never fix a logger problem by
editing decision logic.

**How success is judged — a 72-hour window, not 24** (every past regression surfaced ~36-40 hours after
a change): deployed 2026-09-18 ~19:10; the check is on 2026-09-21 ~19:10. Pass = all tests green; a fresh
empty Claude chat produces exactly one `empty_field` row; no repeated rows for one window+reason inside
10 minutes and under ~2,000 rows/day; average CPU still under 1%; no new console errors; override rate
still at or under 0.3%; and `summarize_skips.py` names the top 3 causes of "no decision".

---

## 2026-09-19 — The real cause of the "false override": Windows shares the layout across windows

**The finding.** User report: moved to claude.ai (language went Hebrew), moved to VS Code — stayed Hebrew;
it only changed after pressing the Claude tab and returning. The new skip log showed the exact moment:
12:52:34 CKILS recorded an "override to Hebrew" in VS Code, and at 12:52:36 an `override_respected` row
showed the correct English correction being thrown away because of it. The user said they never switch by
hand — and the data agreed: the "override" is not a manual switch, it fires on ANY mismatch between the
real layout and what CKILS remembers for the window. Windows' "different input method for each app window"
setting is off here (`DefaultInputMethodOverride` empty), so the language is shared across windows: arriving
in B keeps whatever CKILS just set in A. Measured over the real log: **38 of 51 recorded "overrides" (29/37 on
Sep 17, 4/5 Sep 18, 5/9 today) equalled the language CKILS itself had last set in a DIFFERENT window.** The
other 13 are not explained by this data and are not guessed at. This means the Sep 17 "confirm twice" fix
(which blamed propagation lag) was incomplete: carry-over is a real, persistent mismatch, so two checks
agree. It also means every false override was fed into the learned defaults as if the user had chosen it.

**Fix (`matched_this_visit`, `_handle_carry_over`, `_reset_visit_state`).** A real manual switch is a change
that appears in a window whose layout CKILS has already SEEN match on this visit. A mismatch present since
arrival is carry-over: no override is recorded and nothing is learned. If CKILS decided something this visit
it re-posts that decision (up to `MAX_REASSERT_ATTEMPTS` = 2, since Windows may re-sync right after a post);
otherwise, or after the attempts, it adopts the layout Windows shows as the new baseline, so any later change
is judged as real. Leaving a window (or a shared thread's title changing) ends the visit. Outcomes are
visible in the skip log as `carryover_reasserted` / `carryover_accepted`. 78 tests pass (was 69), including
a replay of the 12:52 sequence. The failure plan (dial `MAX_REASSERT_ATTEMPTS` to 0 first; one `git revert`
as the last step) is in the docstring of `_handle_carry_over`.

**Consequences still open.** (1) The override-rate metric — including the 22.5x figure on the disclosure page's
investor section — counts these false detections, so it needs an audit before it can be quoted as "how often the
user had to correct CKILS". (2) The learned-defaults files already contain false "overrides" (e.g. stray
"hebrew" in VS Code's history); cleaning them is user data and needs the user's OK. (3) The empty-new-chat gap
(nothing to read) is a separate, known limitation. Verification: normal use for 72 hours; expected result is no
`Code.exe -> hebrew` overrides on entry and a much lower override count.

---

## 2026-09-19 (later) — Correcting the published numbers, and cleaning the learned defaults

**The "22.5x fewer corrections" claim is withdrawn.** Audit of `dist/ckils_decisions.db`, two independent flaws:
1. *The numerator counted false detections.* On the days a comparison log exists (Sep 15-19), 57 of 79 recorded
   overrides (72%) equalled the language CKILS itself had last set in another window (carry-over — see the entry
   above). Sep 3-14 predates `decisions.jsonl`, so those days cannot be tested at all — how many of the 137 "before"
   overrides were real is unknown.
2. *The denominator grew ~15x.* Applied decisions per active day: ~403 (Sep 3-8) → ~5,915 (Sep 9-16) → ~903 (Sep 17-19).
   The jump is the background poll (added Sep 9, commit 44d88d8) logging a decision on every tick, not more usage.
   A rate whose denominator is inflated by polling frequency cannot show reliability.
What the data does support: recorded overrides per active day 22.8 (Sep 3-8) → 14.0 (Sep 9-16) → 17.0 (Sep 17-19) —
roughly 1.6x fewer in the middle period, then up again during the regressions (and mostly false). The disclosure
page's investor table, this README, and the numbers given in chat are corrected accordingly; a clean baseline is
measured from the Sep 19 fix onward (the user never switches by hand, so genuine overrides should be ~0).
Other published figures re-verified: background CPU ~9% → ~0.25% (161 CPU-seconds over 17.8 h, measured); code/test
counts refreshed (100 commits / 20 fixes / ~2,900 + ~1,180 lines / 78 tests).

**Learned defaults cleaned (user-approved).** Every recorded override had been written into the trust history as if
chosen by the user. Keys never touched by any recorded override were left exactly as they were; the 98 page keys and 13
app keys that were touched were rebuilt by replaying, in time order, the reliable events available (confident Tier 3
corrections from `decisions.jsonl` + the overrides NOT classified as carry-over). Result: 74 page histories changed, 43
emptied (mostly single-entry, untrusted anyway), trusted keys among the touched ones 19 → 14 — a small, temporary loss of
instant defaults that CKILS re-learns in normal use; e.g. VS Code's page went from a mixed history (untrusted) to
all-English (trusted). Originals are kept as `*.bak-before-carryover-cleanup` next to the files in `dist/`. Method and
limits: rebuilt histories only see events since 2026-09-15 (the log's coverage), which is why some older-but-fine
histories were lost rather than kept.

---

## 2026-09-24 — A minimum length before a Tier 3 read is trusted at all

User report: writing in English, the language flipped to Hebrew mid-sentence. Found from the real log,
not guessed: `'הם'` — a 2-character OCR read, likely a misread icon or scrollbar arrow — scored 0.665
confidence, just over `CONTENT_CONFIDENCE_THRESHOLD` (0.65), and flipped "Exam B - Machine Learning
(Calculations)" (a genuinely English page) to Hebrew. A short string gives the classifier almost
nothing to actually be confident about; the confidence threshold alone doesn't guard against that.

**Fix:** `_rejected_as_ui_noise()` now also rejects any read under `MIN_CLASSIFIED_TEXT_LENGTH` (5)
real characters, after stripping direction marks (LRM/RLM/LRE/RLE/PDF) which carry no linguistic
content of their own. This is the same rejection path already used for placeholders and UI chrome, so
it's logged the same way (`skip_logger`'s `rejected_noise`).

**Honest limit, found while writing the test:** a second real capture the same day ("TEST -ML -
Liran_Martfel_part_2", confidence 0.70, text `'ר וא ה-- ‏ ‎ll‏'`) is NOT caught by
this — after stripping direction marks it's still 12 characters once spaces and dashes are counted,
even though only a few are meaningful letters. This fix is deliberately scoped to what was approved: a
plain length floor, not a "mostly punctuation padding a few real letters" detector. That would need
counting letters specifically rather than raw length — a separate decision, not made here. 82 tests
pass (was 78).

---

## 2026-09-24 (later) — Tier 4, Phase 1: a gibberish-typing safety net (log-only, off by default)

The user's own long-standing idea (written down 2026-09-03) built for real, in its first phase. Every
other tier decides the language from something AROUND the user — the app, the page, the screen. This
is the first mechanism that watches what the user is actually TYPING, to catch the one case nothing
else can: a real word coming out garbled because the keyboard is in the wrong layout, mid-sentence.

**Design, shaped directly by the user's own feedback during planning, not just my own proposal:**
- **Detection is rule-based ("CBAW" — the user's term, "can't become a word"), not a trained model.**
  `gibberish_detector.py`'s one deterministic rule: Hebrew's five final-form letters (ך ם ן ף ץ) can
  never appear except as the LAST letter of a word — a real, absolute fact of the alphabet, not a
  guess (matches the user's own "ןמ" example exactly). A small, explicitly-labeled seed list of
  impossible bigrams handles a few more (the user's "זש" example) for Hebrew and English. Deliberately
  NOT a real-word dictionary: usernames, code identifiers, chat shorthand ("tbh", "idk"), and invented
  names are all real, ordinary typing that no dictionary would recognize — none of them are actually
  IMPOSSIBLE combinations, which is the narrower, safer claim this only ever makes.
- **Checked incrementally, capped at 12 characters — the user's own design, adopted over my original
  "check only at a word boundary" plan.** `IncrementalWordBuffer` judges the word as it's being typed,
  so a real correction could land after 4-6 characters instead of waiting for the whole word — and,
  as the user pointed out, capping at 12 also means long passwords/paths/identifiers are never
  evaluated as a whole at all, without ever needing to recognize them as such.
- **The actual mechanism:** `layout_remap.py` asks Windows (`ToUnicodeEx`) what character the SAME
  physical key would have produced under a DIFFERENT layout than the one active — the real technique
  behind "wrong layout" correction, not a guess. A word is only ever flagged if it's impossible under
  the current layout AND the same keys read as plausible under the other one — both conditions,
  never one alone.
- **A real bug caught before it ever ran live:** `ctypes.wintypes.HANDLE` sign-extends this codebase's
  negative HKL representation (`Hebrew_HKL = -0xfc2fbf3`) to a 64-bit value instead of the real 32-bit
  bit pattern Windows expects — confirmed directly by constructing one and inspecting it. Fixed by
  masking to 32 bits first, with a regression test.
- **Built ON TOP of the existing pipeline, not a parallel system** — the user's explicit requirement.
  A Phase 2 correction (not built yet) would use the exact same `PostMessage`/`decision_logger` call
  Tier 3 already uses, just tagged as Tier 4 — meaning the EXISTING override-detection code would
  already handle a reverted Tier 4 correction with zero new code, matching the user's "an override is
  an override" instruction.
- **Privacy, enforced structurally, not just promised:** the keyboard hook (`keyboard_hook.py`) never
  buffers a keystroke typed with Ctrl/Alt held (a shortcut), never buffers one while the focused
  control's `IsPassword` is true, and never buffers an injected (synthetic) keystroke. Only the
  CURRENT in-progress word is ever held, capped at 12 characters, cleared on every word boundary —
  never a history of anything typed before it. What reaches the log is language names and a key COUNT
  only, NEVER the characters typed — checked by a dedicated test asserting a flagged result's fields
  can only ever be `{current_language, other_language, length}`.
- **Off by default, opt-in required** — the inverse of `skip_logger`'s kill-switch: this watches
  keystrokes, so it must be deliberately turned on (`enable_gibberish_detection.on` next to CKILS.exe),
  never silently active, for anyone including the user himself.
- **Phase 1 is log-only.** Nothing about this ever changes the keyboard. It only records, via
  `skip_logger`'s new `gibberish_suspected` reason code, "this would have been flagged" — the entire
  purpose being to measure real false-positive/miss rates from real typing before Phase 2 (actual
  correction) is even considered, a separate future decision gated on this week's real data.

114 tests pass (was 82). **Verification: 1 week of real use with Phase 1 enabled**, before any Phase 2
work starts. Not yet done: updating the consent/disclosure page to describe this capability (it exists
in the code now, disabled, but the page doesn't mention it yet) — flagged for the user's own sign-off
on the wording, given what this feature touches.

---

## 2026-09-24 (later still) — A real, serious bug: Tier 4's hook froze the keyboard system-wide

User report: enabled Phase 1 to test it (per the plan), tried to type, and the keyboard stopped
responding entirely — in every app, not just CKILS. Closing CKILS immediately fixed it. Opt-in file
removed at once and confirmed absent before any further work.

**Root cause, found from real code inspection, not a guess:** neither `CallNextHookEx` nor the hook
callback itself (`_hook_proc`) had its real Windows return type declared anywhere. The true type is
`LRESULT` — pointer-sized, 64-bit on a 64-bit machine — but with nothing declared, ctypes silently
assumed a plain 32-bit `int` for both. `WH_KEYBOARD_LL`'s contract is that returning ANY nonzero value
blocks that keystroke, system-wide, for every app, until the hook is removed. With the upper 32 bits
of the real 64-bit return register left as whatever garbage happened to be there — instead of
correctly zero-extended — the value Windows actually read back was often nonzero even when the real,
intended answer was always "0, let it through." That's the exact mechanism behind "every keystroke,
everywhere, stopped working" and why killing the process (tearing down the malformed hook) fixed it
instantly — Windows never got a chance to read the broken value again.

**Fixed** by explicitly declaring `restype`/`argtypes` for `CallNextHookEx` and `SetWindowsHookExW`
(pointer-sized types — `c_ssize_t` for the LRESULT-returning one, `c_void_p` for the handle-returning
one) and building the hook callback itself with a `c_ssize_t` return type instead of `c_long` (`c_long`
is always 32 bits on Windows, even in a 64-bit build — the LLP64 data model, not the mistake it looks
like at a glance). Also hardened: the ctypes callback object is now kept as a module-level reference
rather than only a local variable, removing any doubt about premature garbage collection during the
hook's lifetime. 5 new tests exist specifically to make this exact class of mistake — an undeclared
Windows return type on a hook/callback — impossible to reintroduce silently, not just to check today's
specific fix. 119 tests pass (was 114).

**What this means for the rollout:** Tier 4 remains off (opt-in file not recreated) until the user
explicitly chooses to re-test, this time fixed and with the recovery method (killing the process,
already confirmed to work, mouse-only) understood in advance. The 1-week observation window has not
started yet — it starts from whenever the user re-enables it after this fix, not from the original
ship date.

---

## 2026-09-25 — A panic switch for Tier 4: disable it live, no restart needed

The user's own request, directly after the keyboard-freeze incident: "I don't want to close and open
the program every time." Only two things can remove a live `WH_KEYBOARD_LL` hook — the process dying,
or the process unhooking itself — and a frozen keyboard can't type anything to trigger the second
option, which is exactly the trap the freeze bug created.

**Fixed with a background watcher, unrelated to anything else CKILS is doing.** A dedicated thread
(`_panic_watcher_loop`) checks, every 1.5 seconds, whether `disable_tier4_now.trigger` exists next to
`CKILS.exe` — nothing about window focus, the active app, or any per-window state; only that one
file's existence (a real misunderstanding raised and corrected while designing this — it does NOT
"release on a focus change"). The moment it exists, `check_panic_trigger_once()` removes Tier 4's hook
via `UnhookWindowsHookEx` and deletes the trigger file — **Tiers 1-3 are completely untouched and keep
running the whole time.** Since only the keyboard was ever affected by the freeze bug (the mouse is a
separate input path `WH_KEYBOARD_LL` never touches), the user can always create this file with the
mouse alone (right-click → New → Text Document, named correctly) even with the keyboard fully frozen.

**Honest limit, stated directly:** this only helps because the freeze was a *return-value* problem,
not a hung process — the watcher thread itself only keeps working because the rest of CKILS was never
actually stuck. If some future bug froze the whole process instead, this wouldn't help, and closing
CKILS would still be the only recovery. One-shot per run: once triggered, Tier 4 stays off for the
rest of that session; a restart re-arms it.

124 tests pass (was 119), including one confirming the check's own source never references focus/
window lookups at all — not just a comment saying so.

**Then, with this safety net in place, Tier 4 was re-enabled for the user's own live test** (5 examples:
a real Hebrew word typed on English, a real English word typed on Hebrew, and three negative controls
— a real word typed correctly, a real Hebrew word typed correctly, and a short code-like token, to
confirm the false-positive guards hold). Results of that test are the next entry once run.

---

## 2026-09-25 (later) — Tier 4's live test results: a real bug (wrong-thread layout) and a real rule gap

**The user's own live test, 6 words** (5 planned + one extra): a Hebrew word typed on English (screen
result `akuo`), an English word typed on Hebrew (screen result `יקךךם`), the same two words typed
correctly, `hkl` typed correctly, and `hkl`'s physical keys typed on Hebrew (screen result `ילך` — which,
by coincidence, is itself a real Hebrew word, "he will go"). **Result: zero `gibberish_suspected` rows
for any of them** — including `יקךךם`, which contains `ך` (a final-form letter) not at the end of the
word, followed by more letters — the single most deterministic rule in `gibberish_detector.py`, with
its own dedicated test. That case should have fired with certainty. It didn't, which was the signal
this was a real bug, not just a rule-coverage gap.

**Root cause, found from re-reading the code, not guessed:** `_consumer_loop` called
`win32api.GetKeyboardLayout(0)` — and per the Windows API, thread ID `0` means "the calling thread",
i.e. the consumer thread itself, which no user ever types into. Keyboard layout is tracked PER THREAD
in Windows (the exact fact `rule_engine.py` is built around everywhere else), so this was silently
judging every keystroke against an unrelated background thread's layout instead of the real focused
window's — regardless of what the user actually had active. That's precisely why even the guaranteed
final-form-letter catch never fired: with the wrong layout assumed, the code read `יקךךם`'s underlying
physical keys back out as plain English "hello" (a real word — nothing to flag) instead of testing the
actual Hebrew text for impossibility.

**Fixed** by looking up the real foreground window's thread first (`_current_window_identity()`,
already used elsewhere in this file) and calling `GetKeyboardLayout(thread_id)` with THAT thread,
never `0`. A new test confirms the real thread ID is used and the literal `0` never is. 125 tests pass
(was 124).

**The separate, honest finding, not a bug:** `akuo` (the garbled English-layout result of typing
שלום) was not flagged even in principle, because it violates none of `gibberish_detector.py`'s current
seed rules — a real, expected gap in a seed rule list, exactly the kind of miss Phase 1 exists to
surface. Left as-is for now rather than patched under pressure; a candidate for a future rule addition
once more real misses like it accumulate.

**A related idea raised and declined:** connecting to an English/Hebrew dictionary (via a free MCP) to
compare typed words directly, instead of the CBAW rules. Discussed and declined for two reasons: (1) it
would reintroduce the exact false-positive risk this design was built to avoid — usernames, code
identifiers, and chat shorthand are real, ordinary typing that no dictionary recognizes, and would
constantly misfire; (2) sending typed fragments to any external service, even a free/local one, breaks
the "nothing typed ever leaves this machine" privacy guarantee this whole feature is built on. Decision:
stay rule-based and fully offline, expanding CBAW rules from real Phase 1 misses as they're found.

---

## 2026-09-25 (later still) — The real, final bug: ToUnicodeEx doesn't work for a non-active layout

**Diagnosed live, not guessed, using a new tool built for exactly this** (`diagnose_keyboard_hook_live.py`,
reusing the real `process_key_event`/`remap_key_to_other_layout` functions directly, printing every
step). With the wrong-thread fix already in place, the user typed the physical keys for "hello" while
on Hebrew — and `decoded_char=None` printed for every single key, even though the layout was correctly
detected as Hebrew. That ruled out the thread-lookup bug and pointed at the remap itself.

**Root cause, confirmed by calling the raw Windows API directly, isolating exactly where it breaks:**
`ToUnicodeEx`'s `dwhkl` parameter — the whole mechanism this design depended on for "what would the
OTHER layout have produced" — only reliably works when the target layout is the CALLING THREAD's own
currently active one. Confirmed directly: feeding it the exact, correct, installed Hebrew layout ID
(cross-checked against the real system's own `GetKeyboardLayoutList()` — it matched exactly) still
returned failure (0) from a thread whose own active layout was English. Also confirmed `LoadKeyboardLayout`
and `ActivateKeyboardLayout` don't fix this from an unfocused background thread — this isn't a missing
step, it's a hard limitation of asking a background thread (which owns no real input queue) about a
layout other than its own.

**Fixed by replacing the live API call with a static lookup table.** Since CKILS only ever needs to
tell English and Hebrew apart (by design — see README), `layout_remap.py` now hardcodes the standard
SI-1452 Hebrew keyboard mapping instead of asking Windows dynamically. Seven of the 26 letter mappings
(h, e, l, o, k, a, u) were independently cross-verified against real typed evidence from the same day's
tests — "hello" → `יקךךם`, "hkl" → `ילך`, and שלום's physical keys → `akuo` on the English layout all
agree with each other on the shared letters — before the table was written, not guessed after. The
remainder are the same published, decades-unchanged standard. This is a strictly SMALLER, simpler
design than what it replaced: no ctypes calls, no thread-association requirements, fully offline,
fully deterministic, and every caller (`keyboard_hook.py`, both diagnose tools) needed zero changes,
since only `layout_remap.py`'s internals changed — confirmed by grepping every caller first.

**Verified directly against the real captured evidence**, not just unit tests: re-running the exact
"hello"/"hkl" sequences through the new table reproduces `יקךךם`/`ילך` character-for-character.
126 tests pass (was 125). Tier 4 is being relaunched now for a real end-to-end retest.

---

## 2026-09-25 (later still) — Tier 4 confirmed working end-to-end; the 1-week clock starts now

First real `gibberish_suspected` row ever recorded: `ONENOTE.EXE 'Sticky Notes (new)' hebrew->english
len=4`, from physically typing "hello" on the Hebrew layout in a fresh window with no learned history
to interfere. Confirms the whole chain works together for real: detected correctly (`hebrew->english`,
matching what was actually typed), detected fast (after 4 keystrokes, not the full 5 — `יקךך` already
breaks the Hebrew final-form rule before "o" is needed, the incremental design catching it mid-word as
intended), and privacy held exactly as designed (`detail` is language names and a count only — never
`יקךך`, never `hell`, nothing actually typed). Typing "hello" correctly afterward correctly produced no
second entry.

Three real bugs were found and fixed today before reaching this point — the ctypes ABI mismatch
(froze the keyboard), the wrong-thread `GetKeyboardLayout(0)` lookup, and `ToUnicodeEx`'s cross-thread
limitation — plus the panic switch, all now confirmed against real physical typing, not only unit
tests with fakes.

**The 1-week Phase 1 observation window starts from this confirmed-working moment, 2026-09-25 ~11:41**,
not from any of today's earlier, broken attempts. Check-in: **2026-10-02 ~11:41.**

---

## 2026-09-25 (later still) — Removed three genuinely redundant early scripts

User asked whether the project has files nothing actually uses. Checked properly — grepped every
`.py` file in the repo, `test_regressions.py`, and `CKILS.spec` for any import of each candidate,
rather than guessing — and confirmed nothing anywhere imports `debug_capture.py`, `find_focus.py`, or
`list_layouts.py`; none were ever part of the built exe either (PyInstaller only follows
`rule_engine.py`'s own import chain). `debug_capture.py` did strictly less than the newer
`diagnose_focus.py`; `find_focus.py` and `list_layouts.py` were the very first Week 2 exploration
scripts, whose findings (the `English_HKL`/`Hebrew_HKL` constants, the Windows-OCR-has-no-Hebrew
finding) are already fully captured in `rule_engine.py` and the journal itself. Deleted after
confirming the full test suite (126 tests) still passes unchanged. Every other diagnose_*.py tool and
both Week 1 files were kept deliberately — each is the real record of how a specific past bug was
found, or the project's own stated learning history, not accidental clutter.

---

## 2026-09-27 — A real bug found in Tier 4's first 2 days of real data: raw_keys never reset on a boundary

User asked to review the first real data, two days into Phase 1's observation week. 36
`gibberish_suspected` rows, ALL `hebrew->english`, several with `len` values up to 36 — impossible
under the documented 12-character cap, and itself the tell that something was wrong, not just noisy.

**Root cause, confirmed by reading the actual code, not guessed:** `IncrementalWordBuffer.push()`
(`gibberish_detector.py`) resets ITSELF the moment a word-boundary character arrives — but that only
clears `state.chars`, a sibling of `state.raw_keys` inside `_PerThreadState`, never touched by that
internal reset. On the Hebrew layout, the physical **Q** and **W** keys produce `/` and `'` —
real, ordinary Hebrew punctuation (the apostrophe especially, used for genuine abbreviations), which
this module's own boundary check correctly treats as ending a word. Every time that happened,
`raw_keys` silently kept accumulating across every subsequent word typed in that same window, until an
unrelated Ctrl/Alt, password field, or window change finally cleared it via the proper full
`_PerThreadState.reset()`. That also explains the `hebrew->english`-only pattern: once `raw_keys` grew
long enough, it became close to random text, which easily slips past the narrower English seed rules —
so even a real, correct Hebrew final-form violation elsewhere could look like a "confirmed" wrong-layout
typo purely because the corrupted "other reading" comparison text was too long and generic to ever
look impossible.

**What this was, and wasn't:** nothing typed ever reached disk either way — `skip_logger` only ever
received a language direction and a count, confirmed unaffected by this bug. What broke was the
in-memory promise that Tier 4 only ever holds the CURRENT word — it was silently holding many words'
worth of keys for as long as a window stayed focused.

**Fixed** by treating an empty `state.chars.text()` right after a failed `push()` as the reliable
signal that this specific failure was a boundary reset (a cap-triggered failure leaves the full 12
characters in place, never empty), and clearing `raw_keys` in that case — keeping the two back in
lockstep without changing `IncrementalWordBuffer`'s own interface. New test reproduces the exact real
shape: a short word, a letter key whose Hebrew output is punctuation, then a second word — confirms
`raw_keys` reflects only the second word afterward. 127 tests pass (was 126).

**Honest process note, not just a code note:** this ran live for 2 full days before anyone looked at
the data — including me. The 1-week observation plan had one distant check-in date, not ongoing
monitoring, and nothing prompts a check between now and then except someone actually asking. Going
forward this gets checked more often, not just at the one date originally picked.

---

## 2026-10-08 — Phase 1 check-in: the `raw_keys` fix holds; a one-directional pattern is real usage, not a bug

Reviewed the full history of `gibberish_suspected` rows (62 total, spanning both before and after the
2026-09-27 `raw_keys` fix). Confirmed from real data, not assumption: every one of the 21 post-fix
rows has `len` between 2 and 12 — none exceed the documented cap, so the fix genuinely holds under
real continued typing, not just the one regression test. Separately, all 62 rows (both pre- and
post-fix) are `hebrew->english`; zero are `english->hebrew`. Asked the user directly whether this
reflects real usage or a detection gap — their answer: it mostly happens hebrew-to-english for them
in practice, consistent with the already-documented rule asymmetry (Hebrew's final-form rule is a
hard, deterministic fact that fires readily; the English seed rules are narrower and rarer to trigger)
rather than a sign Tier 4 is structurally blind to the other direction.

**Follow-up request the same day:** lower `IncrementalWordBuffer.MAX_LENGTH` from 12 to 4 — the
user's own call, to narrow the window Tier 4 ever looks at even further. Changed in
`gibberish_detector.py`; updated the two hardcoded-word unit tests that happened to exceed 4
characters (`IncrementalWordBufferTests`) to use shorter words instead, since they'd otherwise have
silently started asserting against truncated text. 127 tests still pass. Rebuilt, relaunched, confirmed
running (PID checked, exe timestamp newer than source).

---

## 2026-10-08 (later) — Two real bugs found live: a capped word could get permanently stuck

User ran a manual two-direction gibberish test in Chrome's address bar right after the len=4 change and
got nothing — no detection in either direction, where the earlier len=12 build had at least logged
something. Rather than guess, ran `diagnose_keyboard_hook_live.py` while the user retyped the exact
same test, watching every keystroke's buffer state in real time.

**Root cause #1, confirmed directly from the live trace:** the buffer got capped at 4 characters from
unrelated typing in VS Code (this very chat), then **never reset** — not when that message was sent,
not when focus moved to Chrome, not for the rest of the test. `process_key_event`'s non-letter branch
asked `layout_remap.remap_key_to_other_layout` what character a key like Space, Enter or Tab would
produce before deciding whether it was a boundary — but that function only ever maps `VK_A..VK_Z` (see
its own docstring), so it always returned `None` for exactly these keys, and the boundary check
(`if char and is_word_boundary_char(char)`) silently never fired for any of them. The ONE path that
ever did reset a word was the 2026-09-27 fix's own case — a letter key that happens to remap to
punctuation under the active layout (Hebrew's Q/W). With a 12-character cap this was rare enough to go
unnoticed for weeks; lowering it to 4 earlier today made it fire on almost any real word, since most
English and Hebrew words are at least 4 letters.

**Root cause #2, found while fixing #1:** even with real boundary characters working, nothing compared
"is this still the same window as the last keystroke" — switching apps by mouse alone, mid-word, with
no keystroke in between, let a capped or in-progress word from the OLD window silently continue into
the NEW one.

**Fixed both.** `process_key_event`'s non-letter branch now resets unconditionally — no remap lookup
needed, since a non-letter key can never be part of a word either way. A new `_reset_on_focus_change`
helper, called from `_consumer_loop` every event, resets the buffer whenever the focused window's
**thread ID** changes since the last keystroke — thread ID, not title, specifically because
WhatsApp/Zoom's own already-known-unstable titles (`UNSTABLE_TITLE_MARKERS`) must never cause a
spurious mid-word reset just because an unread-count badge ticked over; Chrome gives each tab its own
thread, so a real tab switch is still caught. Four new regression tests reproduce both shapes directly
(capped-but-no-boundary-ever-seen; a thread-id change resetting an in-progress word; the `None`
sentinel on the very first event). 131 tests pass (was 127).

**Verified live, immediately after rebuilding:** the user reran the same two-direction test. Both
directions now log a `gibberish_suspected` row — `hebrew->english len=4` twice, a few minutes apart,
matching a real back-and-forth retest rather than one lucky case.

**The Phase 1 observation clock restarts from here, 2026-10-08 ~19:46**, not continued from
2026-09-25 — today changed too much about how Tier 4 actually behaves (the cap dropped from 12 to 4,
plus both bugs above) for the rest of the original week to still mean anything. Same length as before,
the user's own call: **1 week. Check-in: 2026-10-15 ~19:46.**

---

## 2026-10-09 — The VS Code / Claude Code extension's own UI read as real content

User reported it directly: a separate VS Code window, an entirely Hebrew Claude Code conversation, and
"every time i come to the app, it changes to english" — with their own diagnosis already correct:
"it sees the text bar, and because the VS program is in english, it would be automatic in english".

**Confirmed from the decisions log first:** dozens of reads over roughly 20 minutes, all in `Code.exe`,
all classified `english` at real confidence (0.76-0.89) and applied, with `text` holding VS Code's own
UI — never the conversation itself: the menu bar (`File Edit Selection View Go Run Terminal Help`), an
accessible-text region label (`Claude Code conversation`), and a keybinding hint next to the input box
(`ctrl esc to focus or unfocus Claude`, OCR'd once with its leading letters clipped as `[irl esc to...`).

**Then confirmed live with `diagnose_focus.py`**, the same tool built for Zoom's wrong-focused-element
bug: asked the user to click into the actual Hebrew chat text in that separate window, waited 5 seconds,
then checked what `GetFocusedControl()` actually landed on. Twice — once on the wrong (this) window by
accident, once correctly on the real Hebrew one — it was the SAME idle input box both times, showing
its placeholder (`Queue another message...`) or its keybinding hint depending on exactly where OCR's
window-search landed. Root cause, now directly observed rather than inferred: clicking anywhere in this
extension's chat panel refocuses the compose box, not the message text under the cursor — so
`GetFocusedControl()` lands here almost every single time the user "comes back to the app", regardless
of where in the panel they actually clicked.

**Fixed exactly like every prior app-specific UI-chrome finding** (Zoom's "Workplace" branding,
TradingView's tagline, WhatsApp's placeholders) — no new mechanism needed, just new entries in the
existing lists: `"Queue another message"` added to `PLACEHOLDER_TEXT_PREFIXES`; `"esc to focus or
unfocus Claude"` (matched on the stable middle portion, so the OCR-clipped variant still catches),
`"File Edit Selection View Go"`, and `"Claude Code conversation"` added to `UI_CHROME_MARKERS`. 4 new
tests, one per string. 135 tests pass (was 131).

---

## 2026-10-11 — The live diagnostic tool itself gave a false "stuck" reading

User deliberately typed gibberish, saw nothing logged for a bit, then retyped it live while
`diagnose_keyboard_hook_live.py` watched. The tool showed the buffer stuck on an old 4-letter word
("ttvr") through several more letters and a window switch into a Hebrew-titled Chrome window — looking
exactly like the 2026-10-08 stuck-buffer bug had come back. Checked the REAL skip log for the same
moment first, before touching any code: `gibberish_suspected hebrew->english len=4` had logged
correctly, seconds after the window switch the diagnostic claimed never registered. The real app was
right the whole time; the diagnostic tool was lying.

**Root cause:** the tool predates both 2026-10-08 fixes and was never updated to use either. It only
ever watched `VK_A..VK_Z` in its own polling loop, so Space/Enter/Tab — which `process_key_event` now
resets on unconditionally — were invisible to it; and it called `process_key_event` directly without
ever calling `_reset_on_focus_change`, so its own local `state` had no way to know a real window switch
had happened, unlike the real `_consumer_loop`. Two fixes landed in the pipeline three days ago; the
tool built to watch that pipeline silently kept simulating the OLD one.

**Fixed:** the tool now watches Space/Enter/Tab alongside the letters and calls the same
`_reset_on_focus_change` the real consumer loop calls, on every event, before anything else — so its
`state` can no longer drift from what the real app is doing. No change to any shipped code; this is a
test-tool-only fix, not rebuilt into CKILS.exe.

---

## 2026-10-11 (later) — Expanded English's CBAW rules; gibberish_suspected exempted from dedupe

Live-testing with the user surfaced two real gaps, both fixed the same day.

**Gap 1 — English's rules missed real wrong-layout words.** The user deliberately typed a batch of
wrong-layout test words; none were caught. `rutv` turned out to physically spell **רואה** ("sees") under
the Hebrew layout — a real word, so even a perfect check couldn't flag it (the whole point of the
plausible-in-the-other-language guard). But `vcghv`/`cghv`/`capv` were genuinely missed gaps: legal
under English's narrow rules, not because they're real English, just because nothing checked those
specific letter pairs. Checked each candidate bigram from the batch by hand against ordinary English
vocabulary (no dictionary/corpus was available on this machine, and using one at runtime was already
ruled out earlier for privacy/false-positive reasons) and added only the ones confirmed absent from real
words: `vc`, `cg`, `hv`, `pv`. Explicitly rejected `nx` (jinx, lynx), `ua` (usual, language), `ao`
(chaos), `ap` (happy), `jr` (surnames, "Jr."), `ru`/`ut` (rule, cut), `gh`/`ch`/`he`/`ea` (night, chat,
the, eat) — adding any of those would have reintroduced the exact false-positive risk a dictionary
approach was rejected for. `xn`/`tj` left out too — lower confidence either way, not added without real
evidence.

**Gap 2 — a second real detection in the same window could be silently dropped.** `skip_logger.log_skip`
dedupes repeats of the same (thread, title, reason) within a 10-minute window — correct for noisy
reasons like `empty_field`, but the user explicitly asked that every Tier 4 detection be counted,
since Phase 1's whole purpose is an accurate count. `gibberish_suspected` is now exempt from that dedupe
window specifically (the hourly cap still applies as a safety net); every other reason keeps the old
behavior unchanged.

4 new tests (2 per gap). 139 tests pass (was 135).

---

## 2026-10-11 (later still) — One more English bigram: zv

User's own real typing ("nv zv") went uncaught. Checked both by hand before deciding, same bar as
every other addition today: "nv" is common in ordinary English — convenient, environment, invent,
convene, canvas, unveil — and must never be added; "zv" is genuinely rare-to-absent from ordinary
vocabulary, so added. 2 new tests (one confirming `zv` is now caught, one confirming `nv` is correctly
still not). 140 tests pass (was 139).

---

## 2026-10-12 — Chrome's own "Translate selected text" feature forced Hebrew onto an English page

User reported it directly, in Hebrew, mid-frustration: on an entirely English page (Microsoft's own
careers site), the keyboard kept landing on Hebrew for no visible reason.

**Confirmed from the decisions log, dumped to a UTF-8 file to read the real Hebrew text properly**
(the terminal itself still mangles Hebrew via cp1252/cp437, a known, already-documented cosmetic-only
issue): selecting text on the page had triggered Chrome's own right-click context menu item —
**"תרגום הטקסט שנבחר לעברית"** ("Translate selected text to Hebrew"), shown in Hebrew only because
that's the OS/browser's own display language — read as accessible text and classified Hebrew at 0.84
confidence, applied. Then Chrome actually opened its translation popup, always titled **"מתורגם"**
("Translated"), containing a REAL, correctly-read Hebrew translation of the selected English job
description — not OCR noise, not UI boilerplate, genuinely Hebrew text, just not the user's own content
to read or type. Classified Hebrew at 0.91-0.94 confidence, applied, repeatedly.

**Two different shapes, two different fixes, both in `rule_engine.py`:**
1. The menu item itself → added to `UI_CHROME_MARKERS` (same mechanism as Zoom's "Workplace" branding,
   TradingView's tagline), matched on the stable prefix so it catches any target language Chrome offers.
2. The translation popup's real-but-incidental content → a NEW mechanism, `EXCLUDED_WINDOW_TITLES`,
   since content-level rejection can't work here (the text genuinely IS Hebrew) — windows with this
   exact title (direction marks stripped first, since Chrome wraps it as `‫מתורגם‬`, not plain
   text) are now skipped entirely, before any control lookup or OCR/accessible-text read is even
   attempted.

3 new tests. 143 tests pass (was 140).

---

## 2026-10-12 (later) — Manual-override detection investigated live; confirmed working, one real gap found, not yet fixed

User reported a manual keyboard switch in a VS Code window not being detected/respected by CKILS at
all. Investigated live, with real evidence at every step rather than guessing:

- Confirmed the override mechanism genuinely works: watched it fire correctly, live, on a Chrome
  window — mismatch detected, confirmed on the second check ~1.5s later, recorded, respected
  afterward. Not dead in general.
- The "it stopped recognizing anything" follow-up complaint was explained by the session's own
  extensive back-and-forth testing: every successful override test intentionally freezes
  auto-correction for that window, by design, and several windows had accumulated that state.
  Restarting CKILS (which clears all in-memory override/visit state) resolved it.
- A real, plausible structural gap was found (but not confirmed end-to-end): `_detect_and_record_
  manual_override`'s poll-path check only runs if `thread_id in last_set` — and `last_set` for a
  given thread is only written on a genuine arrival/focus-change event, or when a content-based
  correction actually CHANGES something. A window that's already correct, visited continuously
  without a real focus-change event (e.g., right after a fresh restart, never truly alt-tabbed away
  from), may have no `last_set` entry at all, silently disabling override detection for it with no
  error or log trace. A temporary diagnostic (`diag_poll.log`, added and removed same session, see
  the commit) showed exactly this during two live attempts on the VS Code window in question;
  a third attempt (alt-tab away and back, confirmed a decision DID populate `last_set` at 17:02:30)
  still didn't cleanly reproduce a held Hebrew switch being detected, most likely a real-world
  multi-step testing-sequence timing issue rather than disproof of the gap.

**Status: real mechanism confirmed healthy; this specific "no last_set baseline yet" gap is a
plausible but NOT fully confirmed root cause, not yet fixed.** Revisit if a real (not deliberately
constructed) case of "override not respected" recurs — ideally reproduced by leaving a window, letting
CKILS make its one fast-path/content decision on arrival, and ONLY THEN manually switching, so the
baseline-populated and baseline-missing cases can be told apart cleanly.

---

## 2026-10-14 — Phase 1 check-in passed; Tier 4 Phase 2 (real auto-correction) built

**Phase 1 check-in, a day early at the user's call.** 211 `gibberish_suspected` rows since the
2026-10-08 restart: zero over the cap (no regression of the stuck-buffer bugs), 150 hebrew->english and
61 english->hebrew (the reverse direction went from near-zero to real volume after the 2026-10-11 rule
additions), across Chrome, a Store app, VS Code and Zoom. The one judgment only the user could make —
true vs false positives — he gave directly: most were real wrong-layout moments. I'd recommended
holding Phase 2 until after the 2026-10-27 deadline; the user disagreed ("I'm not rushing it"), and on
reflection the risk was smaller than I'd framed it: the switch itself isn't new code, Tiers 1-3 post the
same `WM_INPUTLANGCHANGEREQUEST` thousands of times a day; Phase 2 only wires Tier 4's already-validated
detection into it. Phase 2 went ahead.

**Design decisions, made with the user before any code:**
- **Trigger at 5 keys, never fewer** (the user's number). `MAX_LENGTH` raised 4->5 so a detection can
  actually reach 5. Lengths 2-4 stay log-only — the least certain detections never move the keyboard.
- **A manual override always wins** — Tier 4 checks the same `overridden` set; same lifecycle (clears when
  focus leaves and returns).
- **Kept out of learned defaults** — a narrow structural signal shouldn't write into trust history built
  around full content reads. Logged via `decision_logger` instead, tagged `tier4_gibberish`, with NO
  screenshot (one would capture the garbled text just typed — breaking Tier 4's privacy guarantee).
- **Its own on/off switch** — `enable_gibberish_autocorrect.on`, separate from Phase 1's opt-in, checked
  live at the moment a correction would fire: delete it to drop back to log-only, no restart.

**Two traps caught while designing, before they could ship:**
1. *Tier 4 would have registered as the user's own manual override.* Posting the switch from
   keyboard_hook.py directly would leave `last_set` stale; the override detector would see "layout !=
   what CKILS last set" and record it as a manual override — the exact 2026-09-17/19 false-override bug
   class, freezing correction and poisoning learned defaults. So keyboard_hook never posts the switch
   itself; it calls `rule_engine.apply_tier4_correction` through a callback, which updates `last_set`/
   `last_switch_time` like every other CKILS switch. It's a callback, not an import, on purpose: the
   packaged exe runs rule_engine as `__main__`, so `import rule_engine` from keyboard_hook would load a
   second copy with its own empty `overridden` set and silently break override respect.
2. *Tier 3 would have fought Tier 4.* The poll uses `last_set` as Tier 3's baseline; after Tier 4
   switches to Hebrew, Tier 3 reading English UI chrome would flip it straight back. New
   `tier4_corrected` set: Tier 3 holds off (new skip reason `tier4_respected`) for the rest of that
   visit, cleared in `_reset_visit_state`. Deliberately separate from `overridden` — Tier 4 respects
   `overridden`, so reusing it would make a second Tier 4 correction in the same visit block itself.

**Known limitation, not addressed:** apps whose title changes on their own (WhatsApp/Zoom unread
counters) start a new "visit" on each change, clearing `tier4_corrected` — Tier 3 may then re-decide
mid-conversation. Watch for it in real use before designing around it.

18 new tests (pure trigger decision, the live switch, consumer-loop wiring incl. focus-moved and
privacy of the callback's arguments, rule_engine bookkeeping, override respect, learned-defaults
isolation, no screenshot, Tier 3 holding off). 161 tests pass (was 143). Shipped with Phase 2 OFF —
only Phase 1's opt-in file exists until the user turns it on.

---

## 2026-10-14 (later) — Phase 2 live; correction moved to the end of the word

**First live tests.** Turned on at 18:18. An English-layout test sentence typed meaning Hebrew
(`akuo nv akunl' ... rtaubv kphmr`) triggered nothing — none of those words break the English rules, so
Phase 1 never detected them, so Phase 2 had nothing to act on (the known weak-English-rules gap, not a
Phase 2 fault). The strong direction worked first try: `hello` typed on the Hebrew layout (`יקךךם`)
switched to English at the 5th key, in VS Code (18:20:43) and in a Chrome tab (18:21:23), both logged as
`tier4_gibberish`.

**Why VS Code was on Hebrew to begin with — our own test.** Traced from the logs: this window's page
history was 7/8 English (trusted) until the deliberate test switch to Hebrew at 18:18:02 was recorded
as a real manual override and appended to it — 6/8 = 75%, just under the 80% trust bar. Coming back
from a Hebrew Chrome tab, Windows carried Hebrew over; the fast path no longer had a trusted default to
post; Tier 3 had only UI chrome / an empty box to read. Not a bug — correct learning from bad evidence
we supplied. Self-heals after a few confident English reads.

**The user's change: no mid-word flip.** A word that qualifies at 5 keys is now only marked pending;
the switch fires when the word ENDS — space, Enter, or punctuation (the user's choice, over space-only,
so a wrong-layout last word before Enter still triggers). Explicit allowlist, not "any non-letter":
Backspace (user is fixing it), arrows, Ctrl/Alt shortcuts and a focus change all CANCEL the pending
switch. Two real subtleties handled:
- On the Hebrew layout `;` `,` `.` type ף ת ץ — letters. When the user means Hebrew, those keys are
  part of the word, not its end; only when they mean English are they punctuation.
- Shifted digits (`!` `@`...) end a word. And Shift itself must not cancel the pending switch, or
  `hello?`/`hello!` would lose it one key before the `?`/`!`.

**A real Phase 1 bug surfaced by that last point:** Shift and Caps Lock were being treated as word
boundaries (any non-letter key reset the buffer), so every mixed-case word was split in two and
detection restarted mid-word. They type nothing themselves; now ignored.

13 new tests, most driving the REAL detector through the real consumer loop (`hello` on the Hebrew
layout, then each word-end/cancel key). 174 tests pass (was 161).

---

## 2026-10-14 (evening) — Chrome's own Hebrew labels flipped English typing to Hebrew

User reported typing English in Google and the layout switching to Hebrew mid-query. Traced from the
decision log (dumped to UTF-8 — the terminal still mangles Hebrew): it was Tier 3, not Tier 4. The
accessible Name of a focused text box is its LABEL, not what's typed in it. Chrome's address bar is
**"שורת חיפוש וכתובות אתרים"** ("Address and search bar") and Google's search box is **"כאן אפשר לשאול
מה שרוצים"** ("Ask anything here") — Hebrew only because that's the Windows display language. Read as
content, classified Hebrew, applied: four times in 12 minutes (19:54-20:06).

**Phase 2 earned its keep here:** in both address-bar cases, Tier 4 caught the wrong-layout word and
flipped back to English at the word end (19:58:21, 20:06:38) — the safety net doing exactly its job,
on its first evening live.

**Fix:** both labels added to `PLACEHOLDER_TEXT_PREFIXES` (not `UI_CHROME_MARKERS`) on purpose: that list
is also checked by `_looks_like_real_content`, so the label is skipped and the read falls through to
OCR of the box itself — which shows what's actually being typed, rather than skipping the read
entirely. 2 new tests, incl. one confirming the fall-through reads the typed English. 176 pass.

**Also surfaced, not yet acted on (awaiting the user's call):**
- Phase 2 never fired on a ~25-character wrong-layout run ("e and good checklist with cl"): the words
  were short (Phase 1 flagged "good" and "with", both under the 5-key trigger), and "checklist" only
  reveals itself at letters 6-7 (ךן), past the 5-letter cap. Proposed: switch at a word end once 2 of
  the last 3 words were flagged, whatever their length.
- One switch to Hebrew at ~20:07 has no CKILS switch logged before it, yet was recorded as a manual
  override; the user says they pressed nothing. Unexplained — needs a live capture.
- The /code-review of the word-end commit (674fdfa) found real issues, chiefly that ת/ץ/ף keys cancel
  a pending Hebrew correction. The user is reviewing them before deciding.

---

## 2026-10-15 — Two real-use findings; a new word-end rule

**Gemini renamed the chat, and the layout flipped to English** (10:41:07) — no focus change, nothing
typed. The new title had no page history, so the fast path fell back to Chrome's app-wide default
(English). Then three manual corrections back to Hebrew (10:41, 10:43, 10:47): Chrome's tabs here share
one input thread, so each return from an English tab carried English in. After the third, the page's
own history was trusted and CKILS took over (10:48:18). Proposed, not built: on a same-tab title change
with no trusted page history, keep the current language instead of the browser-wide default.

**A pasted "rule specification" was reviewed and mostly rejected.** Most of its rules false-positive on
real words (`האהבה` breaks its 3-gutturals rule, `queue` its 4-vowels rule, `hmm`/`brb`/`TV` its
vowel rule) and its cross-layout examples were wrong mappings (`the` on the Hebrew layout is `איק`, not
`אהע`). One idea was right and the user asked for it:

**Word-end rule: a Hebrew word never ends in a regular מ/נ/צ/כ.** Checked when a word typed on the Hebrew
layout ends with space or Enter; if the last letter is one of those and the same keys read as plausible
English, it switches right away, whatever the word's length — it judges a complete word, unlike the
5-letter trigger's partial one. Catches short English words the 5-letter trigger never could: `can` ->
`בשמ`, `man`, `garden` -> `עשרגקמ` (the giveaway is letter 6, so the hook now keeps the word's last letter
and full length past the 5-letter buffer — still one key and a count, memory only). Two deliberate
exclusions: **פ** (loanwords end in it — טיפ, אפ, סקייפ), and **apostrophe/quote word ends** (מס', מנכ"ל
put a regular letter right before them). 7 new tests through the real detector. 183 pass.

**Later the same day: every /code-review finding fixed, plus the second-word rule.**
- **One answer to "is this key a letter"** — `layout_remap.is_letter_key`, now also knowing that ; , .
  type ף ת ץ on Hebrew (unshifted). A key belongs to the word if it's a letter in EITHER layout. This
  fixes the main finding: those keys used to end the word and cancel a pending Hebrew correction, so a
  Hebrew word with ת after letter 5 (-ות) was never corrected. The test that missed it now runs the
  real sequence in one go.
- **Word end vs. editing are now different things.** A word end (space, Enter, Tab — new — punctuation,
  Shift+digit) ends only the word; Backspace/arrows/Delete mean the user is editing and cancel
  everything pending. The apostrophe no longer ends a word the user meant in English ("couldn't").
- **No fake corrections:** nothing fires if the layout is already the target one by the word end.
- **Shift/Ctrl/Alt are read inside the hook, at press time**, and queued with the key — not later, after
  a fast typist has let go of Shift.
- **Raw key codes replaced with names** (`win32con.VK_SHIFT`, `layout_remap.VK_OEM_7`, ...).
- **Second-word rule (user's call, "in addition" to the 5-letter one):** a word flagged in the same
  direction as one of the two words before it switches at its end, whatever the lengths. Catches "and
  good with" — `good` (עםםג) and `with` ('ןאי) are both flagged but both under 5 letters.

On the user's question of which ML model this is: none. Tier 4 is deliberately rule-based (his own
earlier choice over a dictionary or a trained model): each rule is a fact about spelling, explainable
and fixable one at a time, with no training data needed and no latency on every keystroke. Tier 3's
content classifier is the ML part — character 1-3-gram TF-IDF into logistic regression.

16 new tests. 191 pass.

**The Gemini rename, fixed — conservatively, at the user's request ("smartly, don't enter anything not
correct").** When the SAME window's title changes and both titles name the same site the same way
(`page - site - app`, e.g. both end "Google Gemini - Google Chrome"; direction marks and a leading
"(3) " counter ignored), and the new page has no trusted history of its own, the fast path keeps the
language you're on now instead of Chrome's app-wide default — for a browser that default is the
weakest guess there is. Anything else changes nothing: a trusted page history still wins, a different
site still gets today's behavior, a title that doesn't parse cleanly is ignored, and arriving from
another window doesn't count as a rename. Tier 3 still checks the content afterward. Logged as fast-path
source `same_site_title_change`. 5 new tests (incl. the real Gemini titles). 196 pass.

**Tier 3 model comparison (read-only, at the user's request — no code or model file touched).**
Logistic regression vs. Naive Bayes vs. linear SVM, same features, 5-fold cross-validation on the 228
labeled examples: accuracy 99.1% / 98.2% / 99.6%; LR acts on 92.5% of reads and was never wrong when it
did; NB acts on 97.4% at 99.6%; SVM has no confidence score, which CKILS needs. With ~46 examples per
fold the differences are one or two examples — effectively equal. Kept LR. (My earlier claim that NB's
confidence is badly calibrated was wrong on this data — its log loss was lower, 0.050 vs 0.186.)

**Measuring Tier 4 instead of guessing — and what it found.** A read-only script now "types" every real
word from `training_data.csv` through the real detector on the wrong layout (should be caught) and on
the right one (false alarms). Baseline: Hebrew typed on English is caught for only **5.6%** of words and
**0%** of sentences by their third word; English typed on Hebrew, 53.4% / 83%. The measured gap now
has numbers.

It also found **real bugs in the original seed rules, live under Phase 2**: Hebrew pairs חכ/כח (מחכה,
שכחת), סט/טס (היסטוריה, אינסטגרם, הסטארטאפ, טס), and English `dg` (edge, judge, bridge) occur in ordinary
words — typing היסטוריה or "judge" correctly could switch the keyboard at the word end. Removed, plus
שז (שזיף). Hebrew false-alarm words: 1.1% -> 0.5%; what remains is OCR noise in the data (words glued
without spaces, `ישלךשאלה`) or abbreviations the measuring script split at the quote mark — not real
typing. The user's own `זש` stays: no real word found with it. 1 new test with the real words. 197 pass.

**English whole-word rules — the Hebrew-typed-on-English gap, measured and narrowed.** The user typed a
real Hebrew sentence on the English layout (`tuhh tz to tbh t,jhk krauo nkt cgcrh,` = אויי אז אם אני
אתחיל לרשום מלא בעברית) and nothing switched until word 8 — 7 words broke no English rule, and two of
them (`to`, `tbh`) ARE English. He asked whether English has spelling rules, and attached a guide he'd
had three AI assistants write. Its letter-level rules were usable; its dictionary, grammar, meaning
and coherence checks (most of it) were not — they'd need whole sentences kept in memory (breaking
Tier 4's only-the-current-word privacy promise) or a dictionary (rejected earlier), and some of its
examples were wrong for this use (`tb` is in football, notebook).

Each candidate was scored on real words before going in. Added, judged at the word's end:
**no vowel in 3+ letters** (the user's pick over 4+, `y` counts as a vowel), **ends in v** (Hebrew ה),
**ends in j** (Hebrew ח), **ends in hh** (Hebrew יי); with an exception list for real short words,
chat and code abbreviations (`tbh`, `html`, `tv`, `env`, `ctx`, `ppl`...), and skipped entirely for a
word typed with a capital (stock tickers, acronyms — Hebrew has no capitals). Three identical letters
was measured and left out: 0.2% gain, and chat elongation ("yesss") would hit it.

Because English has real exceptions, a hit only **marks** the word — it counts toward the second-word
rule, never switches alone. Measured both ways:

| | Before | Marks only (shipped) | Would switch alone |
|---|---|---|---|
| Hebrew-on-English words caught | 5.6% | 29.3% | 29.3% |
| ...sentences switched by word 3 | 0% | **31.1%** | 61.1% |
| English typed correctly: sentences wrongly switched | 0% | **0%** | 1.0% |

The measurement lowercases the English data, so its false-alarm figure is pessimistic (real tickers
are typed in capitals and skipped). **Then, the user's call: single hits switch on their own**
(`ENGLISH_WORD_END_SWITCHES_ALONE = True`) — 61% of sentences by word 3, accepting ~1% of correct
English sentences switching wrongly. His own sentence now switches at word 1 (`tuhh`, ends in hh).
Marks-only stays available behind the same constant and is still tested. 201 pass.

**Tier 3 retrained — and swapped in with a live rollback switch.** The user hand-labeled 700 real texts
from the decision log on a local labeling page (built from the log read-only, with each text's page
title and, where one existed, the cropped screenshot CKILS read; nothing uploaded): 336 English, 258
Hebrew, 106 "not real text". The first finding was uncomfortable and important: on real screen text
the model is ~92% accurate, not the 98-99% the clean training set suggested, and it acted on more than
half of the junk (menus, labels, garbled OCR) — the main source of wrong switches. Three options were
compared, all on held-out real texts (5 rounds): the current model (33 wrong switches, acted on junk 65
times), a plain retrain (30, junk 74 — worse on junk), and a retrain with a third answer, "noise" (23,
junk 53). The 3-answer model also held at 99.1% / 0 wrong on the original 228. Its one cost: it acts on
81% of real text instead of 89% — more "not sure, do nothing", fewer wrong switches.

Swapped in on the user's condition that the old model is kept and he can return to it any time:
`language_model_v2.joblib` (new) and the untouched `language_model.joblib` (old) are both bundled; the
file `use_old_language_model.on` next to CKILS.exe selects the old one, checked on every read, so it
works live. A "noise" answer is never a language decision — logged as `rejected_noise`. `train_model.py`
now takes optional data/model paths so a new model never overwrites the running one; the new training
file (real screen text) is git-ignored like the original. 3 new tests. 204 pass.

**A whole Hebrew sentence missed — two fixes.** The user typed "t,v juac aha scrho atpar kgau, fsh"
(אתה חושב שיש דברים שאפשר לעשות, כדי) on the English layout; Tier 4 switched only at the 7th word.
Replayed key by key through the real detector (read-only) to find why. First, a bug: the English
exception check dropped every non-letter, so "t,v" (אתה) was read as "tv" — an allowed word. Now only
punctuation after the word is dropped. Second, a new rule: on the English layout, a comma with a
letter right after it is the Hebrew ת mid-word — English puts a space after a comma. Measured on local
data first: 10% of Hebrew words have a mid-word ת, 28% of Hebrew sentences have one in their first 3
words, and 0 of 6,822 real English words had a comma between letters. The same sentence now switches
at word 1. Known edge: code like `x,y` typed in an editor would switch (`f(a,b)` doesn't — the Hebrew
reading fails). The other missed words (juac, scrho...) look like possible English letter by letter;
catching them needs a statistical comparison of both readings, not another rule. 3 new tests. 207 pass.

**The letter model — Tier 4's own small ML model.** Every Tier 4 rule asks "is this word impossible in
English (or Hebrew)?" — and English letters allow almost anything, so "juac" (חושב) and "atpar"
(שאפשר) pass. A person compares instead: "juac" is an odd English word, חושב a very common Hebrew one.
`letter_model.py` does that comparison: a letter-trigram model per language (how likely each letter is
after the two before it, interpolated with bigram and single-letter odds), and at each word end it
scores both readings of the same keys. Average log-probability per letter, so long and short words
compare fairly.

Training data: public word-frequency lists only (FrequencyWords, OpenSubtitles 2018 — MIT code,
CC-BY-SA-4.0 content), each word weighted by the square root of its frequency (plain counts, log and
equal weights all measured within ~2 points). Never anything the user typed or saw. Built by
`build_letter_model.py` into `letter_model.json` (250 KB). Tested on the user's own labeled screen
text, which the model never saw — an honest held-out test.

Measured before going in (read-only, scratchpad), then again through the real hook:

| | Rules only | With the letter model |
|---|---|---|
| Hebrew typed on English, sentences caught by word 3 | 65% | 93% |
| English typed on Hebrew, sentences caught by word 3 | 82% | 94% |
| Correct English sentences wrongly switched by word 3 | 2.2% | 2.2% |
| Correct Hebrew sentences wrongly switched by word 3 | 3.4% | 3.4% |

Two levels, chosen from the numbers: a word over 1.25 (the other reading ~3.5x more likely per letter)
switches alone; over 0.5 it only marks the word for the second-word rule. A single level at 1.0 caught
slightly more but added wrong switches on Hebrew. The few English words it newly misjudged were mostly
allowed abbreviations (csv, mkt — now skipped) and stock tickers (typed in capitals live — skipped).
3+ letters only; punctuation after the word is dropped from both readings. It keeps the whole current
word's keys in memory (the 5-key buffer is too short) — still only the current word, cleared at its
end. Off switch: `disable_letter_model.on` next to CKILS.exe, live, turns only the model off. A missing
model file means rules only, never a crash. 10 new tests; two older second-word-rule tests now turn
the model off, since it catches their "and" by itself. 217 pass.

**/code-review of the comma rule and the letter model — 10 findings, all fixed.** Five real bugs, two
confirmed by replaying keys through the real code before fixing:
1. "yes,but" and "sure,thanks" switched to Hebrew under the comma rule — a missing space in English
   chat. The "0 of 6,822" check had used screen text, where that typo hardly appears. Now a comma word
   switches only if the letter model says its Hebrew reading beats the English pieces either side of
   the comma ("t,v": +1.34; "yes,but": -1.30).
2. "npx" and "zsh" switched; "url" and "afk" marked. Added to the allowed list with a few more terminal
   words (and cnn/knn/rgb, found by the re-measurement).
3. "few", "now", "new" on the Hebrew layout lost their W (an apostrophe in Hebrew) — too short to judge.
4. Hebrew words ending in ת/ף/ץ typed on English lost their last letter — the strongest end clue.
5. The allowed-word check still read "t,v" as "tv" — and so did the earlier fix: layout_remap returns
   nothing for the , . ; keys on English, so the comma never reached the reading. The comma rule had
   been catching it first, hiding this.
Behind 3–5 was one cause: three checks each built the word's readings their own way. Now one shared
`_readings()`, where each reading keeps only its own letters, and one `_english_word()` for the allowed
list (dots dropped, so b.t.w is btw). The comma rule moved into `english_word_end_suspect`, after the
allowed list, and is worked out from the word's keys instead of two extra per-keystroke flags. The
model now loads when CKILS starts, not at the first space.

Re-measured through the real hook, with new checks for the comma cases: Hebrew on English caught by
word 3 93%, English on Hebrew 95%; correct English sentences wrongly switched by word 3 fell 2.2% ->
1.6% (Hebrew unchanged, 3.4%). An English word with a comma after it switches no more often than
without one (0.94% vs 0.95%), after one more fix: a 2-letter word before a comma ("np,") is too short
to judge — the comma isn't ת there. 96% of Hebrew words with a mid-word ת are caught. 6 new tests. 223
pass.

**Rule and model agreeing switch at once; the apostrophe keeps a word's flag.** Found live the same
evening: "ok, so we don't need anything" typed on the Hebrew layout switched only at the 5th word. The
log showed why. "ok," (םלת) was flagged at once — a final ם mid-word is impossible Hebrew — but a short
flagged word only counted toward the second-word rule, and skipped the letter model, which on its own
preferred "ok" strongly enough (1.30) to switch. Now the model runs on flagged words too, and a rule
flag plus a model mark in the same direction — two independent signals — switch at once. Second,
"don't": the apostrophe splits the buffer's word (it's no letter in either layout), and the flag on
"don" was dropped there instead of reaching the word's end; it's now carried across. The sentence now
switches at word 1. Re-measured: English typed on Hebrew caught by word 3 94.6% -> 95.7%; English
unchanged; one more Hebrew test word switched wrongly — "ףויש", garbled OCR that starts with a final
ף, not something anyone types. 2 new tests; 2 older tests now isolate their own rule. 225 pass.

**2026-10-17 — A screen read switched the language mid-sentence.** The user was typing Hebrew on
claude.ai when the layout flipped to English inside a sentence, with nothing typed wrong. The log
showed Tier 3, not Tier 4: the regular re-read of the window read claude.ai's own new-chat greeting,
"Let's noodle", as English content (0.67, just over the 0.65 bar) and switched. The existing guard
only held Tier 3 off after a Tier 4 correction in the same visit, and a window change had started a
new visit. Fixed at the root instead of adding one more greeting to a marker list (the greetings
rotate): Tier 3 never changes a window's language within 10 seconds of the user typing in that
window. While someone is typing, the keystrokes are the evidence and Tier 4 watches them. The hook
records only when each window was last typed in — a timestamp per (thread, title), never a key —
and keyed by title too, since browser tabs share a thread. Logged as `typing_respected`. 4 new tests.
229 pass.

**The language you typed in a window wins when you return to it (the user's idea).** Until now, coming
back to a window used learned histories (80% agreement needed) and screen reads — never the best
evidence there is: what the user actually typed there. Now the hook records, per window (hwnd +
title), the language of each finished word of 2+ letters — a language name per word, never the word,
memory only, the last 20. A word that switched the layout counts for the language it was meant in; a
word only marked as suspicious counts for nothing. On arrival, if at least 3 words were typed and one
language has 60%+, CKILS switches to it at once — ahead of every learned history (fast-path source
`typed_in_this_window`) — and Tier 3 may not contradict it (`typed_respected`). The user's rule for
memory: moving focus away keeps the record; only closing the window drops it (checked on every poll
with IsWindow). 5 new tests. 234 pass.

The other idea from the same conversation — once a confident read decided a window, a later weaker read
may not overturn it in the same visit — was checked against the log first: of 560 Tier 3 flips within
a visit, the 258 weaker-than-before ones were corrected by hand 11% of the time, the 302 stronger ones
10%. No clear sign the weaker flips are the bad ones, and the typing guard and typed-language rule
already cover the case that started it. Not built — at first.

**Then built after all, at the user's call — and a 2-letter rule fixed.** Minutes later the user hit
another mid-sentence switch on claude.ai ("...על הצs vnemugh chu,r?" — הצד המקצועי ביותר). The log
showed it was NOT Tier 3 this time: the new typing guard had just blocked a screen read (16:16:33,
`typing_respected`). It was Tier 4's word-end rule at 16:16:57: "הצ" — the start of הצד, with a space
typed too early — ends in a regular צ exactly like "an" (שמ) does, and switched to English. Second
live hit of a case flagged for watching the day before. For 2-letter words the rule now also needs
the letter model to prefer the English reading: real English scores high ("of" +2.04, "an" +0.96, "am"
+0.89), Hebrew fragments low ("הצ" -1.50, "המ" -1.08, "אנ" -0.92). Measured: English typed on Hebrew
caught by word 3 unchanged (95.7%); correct Hebrew words wrongly flagged 0.59% -> 0.48%, sentences
wrongly switched by word 3 3.8% -> 3.4%. The one loss: "if" (ןכ, +0.07) no longer switches alone —
its mid-word ן still flags it for the second-word rule.

The user also asked to build the weaker-read rule after all: within a visit, a later Tier 3 read may
change the language only if it's at least as confident as the read that set it (`weaker_read`). The
log had shown no clear harm either way; it is a cheap safeguard on top of the typing guard, and a
clear read of genuinely new content (a new WhatsApp chat under the same title) still switches. 5 new
tests. 239 pass.

**2026-10-18 — WhatsApp: an unread counter is not a new page; punctuation ends a word too.** "fi tbh
husg fcr' ,usv" (כן אני יודע כבר, תודה) typed on English in WhatsApp switched only at word 5. Two
causes in the log. First, half a minute earlier, the tab title went "(8) WhatsApp Business" -> "(6)
WhatsApp Business" — only the unread count — and CKILS treated it as a new page, applying that title's
learned English. A title change that differs only by the counter (and direction marks) is now the same
page and the same visit: nothing switches; the typed-language record and the typing guard ignore the
counter too. Second, "fcr'": the Hebrew comma is the ' key on the English layout, and the English-layout
checks ran only at space/Enter/Tab — so a word ending in punctuation was never checked, though "fcr"
has no vowel. They now also run at punctuation on the English layout (the Hebrew-layout rule keeps
space/Enter/Tab, for מס' and מנכ"ל). Replayed: the sentence switches at word 4; English contractions
and paths (don't, i'm, let's, and/or, usr/bin — "usr" added to the allowed list) stay English. The
first two words remain: "fi" (כן) is too short to judge, and "tbh" (אני) is on the allowed list by the
user's choice. Also seen in the log since the last build: the weaker-read rule held once (Google
Calendar), the typed-language rule once. 4 new tests. 243 pass.

**A manual switch belongs to its page (same evening).** A whole Hebrew sentence typed on English in
Google ("nv t,v guav atbh hfuk kgau, ..." — מה אתה עושה שאני יכול לעשות, ...) never switched,
though the log shows every word detected. One row explained it: `override_respected tier4`. Two
minutes earlier the user had switched to Hebrew by hand in Chrome's New Tab page; Chrome's tabs share
one thread, and a manual override lasted until focus left the THREAD — so it kept "protecting" every
tab, even after another tab had set English and the user's own choice (Hebrew) was no longer on the
keyboard. Two fixes: a new page (title change) on the same thread now ends the override, like
leaving the window; and Tier 4 respects an override only while the layout is still the one the user
chose. 2 new tests, 1 updated. 245 pass.

**A clean measure of manual corrections — `measure_corrections.py` (future idea, built).** The number
that says whether CKILS saves corrections was muddy: every layout change CKILS didn't make is recorded
as a "manual override", and many aren't real corrections. The hand audit of 2026-10-15 became a tool:
it sorts every recorded override as CKILS's own lag (within 5 s of its own switch in that window),
carried over (what CKILS had just set in another window, within 10 s), a deliberate test session, or
real — and splits real ones into "undid CKILS" (CKILS switched that window within 2 minutes and the user
switched it back: a wrong decision) and "on your own" (no CKILS action just before: CKILS didn't
anticipate). Since usage varies, it also reports corrections per 100 automatic switches. Read-only.

First result, 467 overrides since Sep 15: 196 undid CKILS, 145 on your own, 73 lag, 27 tests, 26
carried over. Real corrections per 100 automatic switches: 4.1 (Sep 15-19) -> 6.2 (Sep 20-30) -> 9.0
(Oct 1-14) -> 4.3 (Oct 15-18); undid-CKILS 4.9 -> 2.0. About half after this week's fixes — but only 4
days, with lighter use than usual: a promising sign, not proof yet. Re-run after the freeze for the
submission. 5 new tests. 250 pass.

**Learning which text is an app's own interface — `interface_text.py` (future idea, built).** The
future idea was "learn where the real text is". Measured first: of 2,966 Tier 3 switches, the ones
the user undid were mostly the SAME interface strings read again and again — Chrome's address bar,
YouTube's player label, the Gemini/Google/Claude input placeholders, the translate notice, WhatsApp's
chat-list header, "Claude Code conversation". Every one of those had been found by hand and added to a
hand-written list over the past month. The general signal: real content changes from page to page,
interface text repeats. So CKILS now learns it: per app (per site in a browser), it counts on how many
different pages (titles, unread counter ignored) each exact text was read; once a text has been read on
3 other pages, Tier 3 rejects it as interface text and keeps the current language.

Checked before building, on the log: the rule would have blocked 410 switches, and all 26 distinct
texts behind them were interface text. The undone rate of blocked vs kept switches was the same (8-9%)
— the honest reason being that on pages where the user only watches (YouTube), a wrong language is
never undone; a switch decided on interface text is wrong by definition. After building, the learner
was pre-trained from the local decision database (76,895 reads, 10,889 distinct texts) and 112 texts
came out as interface — all 112 checked by eye: interface or OCR noise (player labels, toolbars,
placeholders, price strips, sidebar chat names), none of the user's writing.

Privacy: only fingerprints (16 hex chars of SHA-256) of the app/site, the text and the page title are
stored in `interface_text.json` — never readable text, titles or site names (a test checks the saved
file). Personal data like the learned defaults: git-ignored, never packaged; the teacher's copy starts
empty and learns. The tests write to a temporary folder. 5 new tests. 255 pass.

**Text kept a year, screenshots 60 days — and the reads database finally gets a limit.** The user's
call: keep text 365 days, so there is more real data to label and train on later; keep screenshots 60
(the logs were ~18 MB/day, almost all screenshots — a year of them would be ~6.5 GB). The decision log
now keeps entries 365 days and drops each entry's screenshot reference at 60 (the files themselves
are deleted then); the skip log keeps 365 too. Found while doing it: `ckils_decisions.db` — the text
of every read and every manual override — had no retention at all and had kept everything since Sep 3,
although the page told the reader "60 days". It is now pruned to 365 days at startup like the rest.
The teacher's page lists it in the storage table and in how to clear your data. Also checked, at the
user's request, whether the retrained Tier 3 model is really better on real use: since the swap, 0 of
174 screen-read switches were undone by hand (old model: 12% of 995, though other fixes landed at the
same time); on the SAME 3,179 real reads, the old model acted on 107 junk reads the new one refused
(search URLs, "Editor Group 1 (empty)", garbled OCR), and the new one acted on 358 more, 344 of them a
single English-site header. Kept. 2 new tests. 257 pass.

**A false "manual switch" blocked a whole message — typing now outvotes an override.** The user typed a
whole English message on the Hebrew layout in VS Code and nothing switched, though the log shows almost
every word flagged, including two "letter-model + rule" hits. One row explained it: at 22:32:24 CKILS
had recorded a manual switch to Hebrew — which the user confirmed they never made (they switched only
after sending). Most likely cause: arriving from Chrome (Hebrew), CKILS set English, the layout matched
once, and Windows re-synced the previous window's language a few seconds later — read as the user's
switch, since only changes BEFORE the first match counted as carry-over. A second, smaller miss in
Google: "avatar" (שהשאשר) scores -0.07 (looks Hebrew-ish), "the" only marked, and "seven" (1.49) was
completed by clicking a suggestion — a mouse click is no word end for the keyboard hook.

Fixed at the level that covers any cause: OVERRIDE_OUTVOTE_WORDS = 2 switch-strength wrong-layout words
after a "manual switch" drop it and switch (`override_outvoted`). After a real manual switch the user
types in the language chosen, so it never triggers; after a false one it fixes the layout at the
second word. Manual overrides now also log `seconds_since_arrival`, to confirm or rule out the
re-sync theory from real data. 1 new test. 258 pass.

**2026-10-19 — Chrome's address bar: switching by the user's own hotkey.** A Hebrew search typed on the
English layout in Chrome's address bar ("cshe, nvhru, cze chi ktunh" — בדיקת מהירות בזק בין לאומי)
came out in English to the end, though Tier 4 switched at the 2nd word — and afterwards CKILS saw nothing
wrong. Diagnosed live with the user, step by step: in a slow test the switch worked; the language
indicator showed ENG until the next word; and a read-only recorder of window focus and layouts (no keys)
showed Windows reporting Hebrew for Chrome 15 ms after CKILS's switch. So the switch reached Windows at
once, but Chrome's text fields keep a separate typing layer (the one input methods use) that caught up
only later — words later when typing fast — while CKILS, reading Hebrew from Windows, judged the English
keys as valid Hebrew. A real press of the language hotkey moves both layers together. In Chrome and
Edge, Tier 4 now switches by pressing the user's own hotkey (read from Windows' setting; Alt+Shift by
default) — only with exactly 2 layouts installed (the hotkey toggles; with 3 it could land on a third)
and an Alt/Ctrl+Shift hotkey; otherwise, and in every other app, the message as before. The hook already
ignores injected keys. Live test, typed fast: switched at the 2nd word, and every later word Hebrew. The
plan was address bar only, but the live log showed the hotkey used on claude.ai too: this Chrome reports
keyboard focus on its main window inside web pages as well, so the check couldn't tell them apart. It
worked in both, so the code now says what it really does: Chrome and Edge.

A mistake of mine on the way: after that simplification, older tests that name "chrome.exe" pressed a
real Alt+Shift on the user's machine while running (twice, since I re-ran before fixing). The test file
now replaces the key-press function with a no-op before any test runs; the tests that check the presses
use their own recorder. 5 new tests. 263 pass.

**The typing safety net's progress, replayed version by version.** For the teacher's page the user asked
for a graph of the models' progress. Numbers measured on different days had used different test sets, so
instead every version of the safety net in Git history (12 commits, Oct 14-18) was checked out into a
temporary worktree and re-run, read-only, through its own real consumer loop on the SAME 266 Hebrew and
371 English sentences (first 3 words each; ת ץ ף typed on the same physical keys for every version):

| Version | Hebrew on English, by word 3 | English on Hebrew | Correct English switched wrongly |
|---|---|---|---|
| Oct 14 start (switch at 5 wrong-layout letters) | 1.9% | 65.8% | 0% |
| Hebrew word-end rule | 1.9% | 77.9% | 0% |
| Second-word rule | 1.5% | 82.5% | 0% |
| English whole-word rules | 57.5% | 81.9% | 2.2% |
| Comma rule | 65.4% | 81.9% | 2.2% |
| Letter model | 93.2% | 94.3% | 2.2% |
| Review fixes, rule + model agreement (today) | 93.2% | 95.7% | 1.6% |

This corrects the "before" quoted until now: 65% was the stage just before the letter model; the real
start was under 2%. The README and the teacher's page now say 2% -> 93%, and state the price plainly:
correct English switched wrongly was 0% before the English rules existed, 1.6% now. The page was also
redesigned (Apple-style, at the user's request) and shortened, with the progress chart, an old-vs-new
screen-reading model comparison, and the Sep 19 false-override bug as the one bug told in full.

**Standard metrics, at the user's request — and what they show.** Computed 2026-10-19, read-only.
Screen-reading model on the 700 hand-labeled real texts (258 Hebrew, 336 English, 106 not real text),
5-fold held out (the new model never trained on the fifth it was tested on), counted the way CKILS acts
(a decision only at confidence >= 0.65; "not real text" counts as no decision); precision/recall/F1 are
macro averages over Hebrew and English:

| | Old | New |
|---|---|---|
| Accuracy | 76.3% | 73.1% |
| Precision | 85.4% | 87.6% |
| Recall | 82.1% | 76.5% |
| F1 | 83.2% | 81.3% |
| Switched to the wrong language | 33 | 23 |
| Acted on text that isn't content | 65 | 53 |

The new model is more precise and makes fewer mistakes, but switches less often, so its recall, F1 and
accuracy are lower. It stays in use because a wrong switch costs the user (typing in the wrong language)
while a missed one is covered by the safety net and the learned memory; in real use 0 of its 174 switches
were undone. This is stated as-is on the teacher's page.

Typing safety net, 1,274 sentences (637 wrong-layout, 637 correct), by the 3rd word, from the replay:
start (Oct 14) accuracy 69.2%, precision 98.4%, recall 39.1%, F1 56.0%; today 96.2%, 97.6%, 94.7%, 96.1%.
On a balanced test; real typing is mostly correct, so real precision will be a little lower.

**2026-10-20 — "I" typed on Hebrew.** "i have put something in" typed on the Hebrew layout in VS Code
switched only at word 4: "i" is one letter (never judged), "have" scored 1.01 (a mark, under 1.25),
"put" 0.46 (under the 0.5 mark), "something" switched. "i" on the Hebrew layout is ן alone, and a final
form (ן ם ך) is never a whole Hebrew word, so a lone final letter now switches at word 1 — except right
after a quote-mark key, since Hebrew acronyms end there (נדל"ן, בע"מ, תנ"ך). Measured: English typed on
Hebrew caught by word 3 95.7% -> 96.8%. The same measurement shows correct Hebrew switched wrongly 3.4% ->
7.5%, but it is an artifact of the test text: it is OCR'd screen text, where icons read as lone "ם"
("7 ם א ס ם 4 ם ם"), and the tokenizer splits acronyms at the quote, so נדל"ן arrives as "נדל" + "ן"; a
person typing Hebrew never types a lone ם, and the acronym case is now guarded (tested). Watch the log
for real cases. 3 new tests. 266 pass.

**English capitals mid-Hebrew stay Hebrew (the user's habit).** The user writes an English word inside a
Hebrew sentence by holding Shift on the Hebrew layout, which types English capitals ("CKILS"). Tier 4
read the same keys as Hebrew letters (בלןךד), saw gibberish, and switched the keyboard to English. Hebrew
has no capitals, so a word typed ENTIRELY with Shift (or Caps Lock) on the Hebrew layout is English on
purpose: it raises no flag, runs no word-end check, and never counts for the second-word rule. A capital
only at the start ("Hello" typed on Hebrew by mistake) is not all-capitals and is still corrected. At the
user's request each such word is logged as `english_mid_hebrew` (exempt from the log's dedupe), so they
can be counted and studied later — the window and the letter COUNT only, never the letters, keeping the
promise that typed letters never reach the disk. 3 new tests. 269 pass.

**Two fixes the same afternoon, one of them for a bug of mine from that morning.** (1) In Gemini, typing
Hebrew, the layout flipped to English and back a second later, twice. The log rows said `len=1 word-end`:
the new lone-final-letter rule. Most likely "שאמ", Backspace, "ם": an edit key resets the word, so the ם
looked like a one-letter word ("i" typed on Hebrew). The rule now needs a real word start — the word must
begin after a space or punctuation, never after Backspace, arrows, Delete or a Ctrl/Alt shortcut
(`after_edit`). (2) Arriving in VS Code from Gemini (Hebrew), CKILS recorded a "manual switch" to Hebrew —
which the user never made — and the new `seconds_since_arrival` field said 1.9 s: the late-re-sync theory
from Oct 18 (~3 s then), now confirmed with data. Typing had already outvoted it at the second strong word
(`override_outvoted`), but it is now fixed at the source: a mismatch within ARRIVAL_RESYNC_SECONDS = 5 of
arriving is treated as carry-over (CKILS re-asserts its own decision) instead of the user's switch. The
user's real manual switch earlier that day came 34 s after arriving, so it would still be respected.
4 new tests. 273 pass.

**2026-10-21 — Submitted; then the first items from the after-submission list.** The user sent the
project to the class early, after confirming GitHub was fully in sync and publishing Release v2.0.0 (a zip
with only `CKILS.exe` and `SETUP.txt`; no logs, databases, learned memory or training data). The daily
reminder routine was turned off. Then, from the future list, what could be done without more time or
more data:
- *Cleanup:* old diagnostic dumps deleted from `dist` (Sep 2-16; some held screen text); an outdated
  comment corrected (the word buffer holds 5 letters, not 12, and its boundary branch is unreachable since
  Oct 15 — kept as a safety net).
- *A busy laptop:* that afternoon reads were discarded as "too late" while a Zoom lesson ran, with the CPU
  at 77% and memory at 94% (a dev server had been running in `--reload` mode for three days). Every screen
  read now logs how long it took (`read_ms`), and so does a read discarded as too late, to see when and
  how much load matters.
- *Letter model on punctuation, Hebrew layout:* "what?" typed on Hebrew is now judged (marked); the quote
  key is excluded, since it ends Hebrew acronyms.
- *The typed-language record survives a restart:* saved next to CKILS as (window, title FINGERPRINT,
  language names); a window claims its old record by fingerprint; closed windows are dropped. Only the
  running CKILS touches the file; git-ignored.
- *A new labeling page* (176 texts read since the new model, mostly unsure or "not real text", plus 60
  sure ones as a check), for the next retrain, whenever the user has time.
- *VS Code, code vs chat:* `diagnose_vscode_focus.py` records only what kind of element has focus. First
  reading: the Claude chat box is an EditControl with class `messageInput_...`, so telling it from the
  code editor looks possible — to be confirmed with a reading from the editor.
- *Future plans:* the WhatsApp-identity and YouTube-guess ideas dropped at the user's call; Linux and
  macOS versions added as the next big step.
3 new tests. 276 pass.

**Typing areas: each place inside a window learns its own language (the user's call).** In VS Code the
user codes in English and writes to Claude in Hebrew — one window to Windows, so its learned history was
mixed and CKILS left whatever language it arrived with. The diagnostic (`diagnose_vscode_focus.py`, no text
recorded) showed UI Automation tells the places apart: the code editor is an EditControl of class
`native-edit-context`, the chat box `messageInput_...`, the file list a TreeControl. Now a light watcher
(every 0.5 s, started only with Tier 4) notes the focused typing area — an EditControl, named by its class —
and keyboard_hook counts each finished word for that area as well as for the window. Clicking into an area
where the user has mostly typed one language (3+ words, 60%) switches to it, like arriving in a window.
Never mid-typing (1 s), never over a manual switch; learned from typing, never named per app; memory only.
Mechanism `typing_area` in the decision log. 5 new tests. 281 pass. To be tried live in VS Code.

**Update check, then a real in-place update; versions kept; two security steps (the user's calls).** The
packaged CKILS asks GitHub at most once a day for the latest release; if newer, a small corner window (navy
on beige) offers Update or Close, with an arrow for a summary. The user then asked that Update install
directly instead of opening the release page (the sample had pointed at a not-yet-published tag, so its
page was a 404). Now Update downloads only this repository's release files, accepts the zip only if its
SHA-256 matches the `.sha256` published with it, keeps the current exe in `previous_versions/`, and hands
over to a small script that swaps the files once CKILS exits and restarts it; the user's data is never
touched; any failure installs nothing and offers the release page instead. The swap was tested live on
two harmless Windows programs in a temp folder. Security, steps 1 and 2 of five offered: every release now
carries its fingerprint (`make_release.py` prepares zip + `.sha256` locally; `SETUP.txt` shows how to check
it by hand), and `pip-audit` found 8 known vulnerabilities in Pillow 12.3.0 (image-file parsing; low risk
here, since CKILS only grabs its own screen) — upgraded to 13.0.0, tests, screenshots and OCR re-checked,
audit clean; exact versions recorded in `requirements.txt`. Process, at the user's rule: nothing reaches
GitHub until the user has tested it and says so; every build is kept in `versions/` by
`build_version.py`, together with the exe it replaced. 11 new tests. 292 pass.

**/code-review of the day's work, then of the whole code — 20 findings, all fixed.** Kept in local commits,
not pushed, until the user has tested them.
- *Privacy.* A fast-path switch took a screenshot of the whole window, which put typed text on disk for 60
  days; it now reads nothing, so it saves no screenshot. The password-field check now fails closed: when it
  can't tell, it treats the field as a password and analyses nothing.
- *Robustness.* One bad tick used to end the poll thread for good; now it survives any exception. A
  corrupt memory file is set aside instead of stopping CKILS from starting, and every memory file is
  written atomically. A space in the user's folder name ("John Smith") broke every OCR read; it now passes
  the folder through `TESSDATA_PREFIX`.
- *Tier 4.* In Chrome the switch is an Alt+Shift toggle, so two quick words could press it twice and flip
  back; a switch to where the keyboard already is, or just went, is now skipped. Deleting
  `enable_gibberish_detection.on` now stops the analysis at once; it used to wait for a restart. The
  typing-area watcher now obeys the off switches and remembers areas per app, so opening another file in
  VS Code keeps what it learned.
- *Retrain tools.* `train_model.py` used to write over `language_model.joblib`, the kept rollback model.
  It now trains the v2 model CKILS uses and keeps the model it replaces.
- *Updater.* The file swap was a `.cmd` script, which can't read a Hebrew folder name, so the update
  silently did nothing there. It is now a PowerShell script saved as UTF-8; a test runs it in a folder
  named `תוכנות [שלי] it's`. If a move fails, the old exe goes back and starts, so CKILS is never left
  missing, and a kept version is never overwritten. An install error now shows the fallback instead of
  hanging on "Installing". A failed check is retried within the hour; it used to wait a day. Releases are
  now **signed** (Ed25519). The fingerprint alone only proves the download arrived whole: anyone able to
  change the release could change both files. The signature needs the private key, which stays in
  `%USERPROFILE%\.ckils_release_key\` and is never in the repo; the updater holds the public key and
  refuses anything unsigned or signed by another key. `make_release.py` signs the zip. It also refuses to
  pack an exe unless `build_version.py` recorded it for this exact version, from the current commit, with
  nothing uncommitted. `cryptography` 50.0.2 added; `pip-audit` clean.

21 new tests. 313 pass.

**Then a startup crash, found by the user the same evening.** One of the robustness fixes made CKILS
crash on start, every time (`NameError: _history_of`). Code that runs while rule_engine loads called a
function defined further down. Only a memory file holding old-style entries reached that line, and the
user's real one had 63; the test files had none. The function moved up. A new test reads the code
itself: anything run at import may only call functions already defined. A lesson about checking too: a
CKILS process seen right after a build was only PyInstaller's small launcher. "Running" now means the
real program is alive after 30 seconds and writing its log. 2 new tests. 315 pass.

**2026-10-23 — Six problems from two days of testing, each traced in the logs first.** The user kept
notes with times; every one was found in the decision and skip logs before anything was changed.
- *Shift words switched to English (20:02, 10:53, 14:42).* The 5-letter words just before each switch
  matched בSHIFT, לIMAGES and לTRAIN: a Hebrew prefix letter typed straight onto the capitals. Replaying
  those keys through the real detector gave the exact logged pattern. The prefix letter, typed without
  Shift, made the word not "all capitals". Up to three prefix letters (ו ה ב כ ל מ ש) may now come first.
- *Sticky Notes: a whole Hebrew line typed on English, never fixed (07:47).* Sticky Notes is a Store
  app. Its window belongs to ApplicationFrameHost.exe, but typing goes to the app's own window, on
  another thread. CKILS read the frame's layout, believed Hebrew, and judged the keys as correct Hebrew.
  The day before, its switches there had bounced back within 0.7 s and were logged as manual switches.
  CKILS now reads the hosted app's own thread (`input_window.py`) and switches Store apps with the
  language hotkey.
- *File Explorer read as Hebrew in an English folder (07:46).* With Windows in Hebrew, the screen read
  took Explorer's own column headers ("תאריך שינוי", "גודל") as content, at 0.86-0.90. Explorer is now
  judged by the file names in its list, without extensions. Its learned memory, built from the headers
  (46 pages, 30 of them Hebrew), was reset at the user's call, with a backup kept.
- *YouTube: a fix undone 8 seconds later (08:24).* Tier 4 switched to English. The user glanced at
  another window, and on return CKILS switched back to the window's long-run Hebrew majority. The last
  word typed in a window within 2 minutes now decides.
- *Google AI answer: English after a Hebrew search (07:25).* The search opened a results page with a
  new title, and nothing was known about it. Words typed just before an Enter now carry over to the page
  that Enter opened, if that page has no record of its own.
- *A new Claude chat stayed Hebrew (07:28).* As the user guessed: nothing readable, so CKILS kept the
  keyboard it came with. The user chose to keep that rule.

20 new tests. 335 pass.

**2026-10-31 — Five more notes from a week of testing; one was a bug from the last round.** The user
asked whether GitHub held the latest version, ready to submit. It didn't: the last week's work was only
in local commits, held back for testing. The new notes were traced first.
- *Sticky Notes: the keyboard flipped mid-sentence (26.10 12:45).* This was last round's own change.
  Store apps are now switched with Alt+Shift, a toggle. Arriving pressed it, and 0.3 s later the
  typing-area watcher, still seeing the old layout, pressed it again; the two presses cancelled out.
  Every press is now recorded per window, and nothing presses there again for 1.5 s.
- *PyCharm and VS Code: Hebrew while writing code (29.10 14:33, 26.10 12:42).* The letter model switched
  by itself on a 3-letter code name. A 3-letter word now only marks; a second suspicious word is needed.
- *WhatsApp: the English message box was ignored (29.10 16:10).* It was read at 0.94, but the window's
  older Hebrew typing blocked it. A 0.9+ read of the focused box now beats typing history, but not
  typing from the last 2 minutes.
- *LinkedIn and AllJobs: the wrong language on arrival (29.10 16:23, 16:25).* The first read after a tab
  switch caught the previous tab's screen before Chrome repainted: LinkedIn got drushim's Hebrew text
  word for word, AllJobs got LinkedIn's. The weaker-read rule then kept that wrong answer. A read
  identical to another tab's last read in the same window, within 30 seconds, is now thrown away.

13 new tests, 1 updated (a lone 3-letter word like "few" on Hebrew now waits for the next word). 348 pass.

**2026-11-01 — The new guard blocked a correct switch back.** In Google's answer box a typo (a Hebrew
word ending in a regular מ) made Tier 4 switch to English by mistake. 1.3 s later "מילואים", typed on
English, was a clear switch back, but the 1.5 s hotkey guard added the day before blocked it, so one
more word came out wrong before "למי" got through. The first idea ("undo your own switch at once") was
dropped when a replay showed the switch back had already been decided; the guard was the cause. It now
waits only while the layout hasn't shown the last press yet (each press is recorded with its target).
Once it has, a new press is a real correction. 2 new tests. 350 pass.

**2026-11-02 — "I switch by hand a lot more than before."** The user felt they were switching by hand
about three times as often. The overrides table showed no rise (2–9 a day since 23.10, against 10–54 in
the first week), but it can't answer the question: a switch made right after arriving counts as
carry-over and is never recorded there, and the skip log keeps one row per window and reason per 10
minutes. What the logs did show: CKILS's own switches fell from about 450 a day (23–25.10) to 88–190,
almost all in "typed in this window", which forgets everything when Chrome restarts. They also showed four concrete problems:
- *Intel's English form stayed Hebrew (02.11 07:43).* Chrome's translate bubble (titled "מתורגם")
  got a fast-path switch to Hebrew from its learned history, and a screen picture caught its Hebrew
  preview at 0.98. The English fields read after it closed (0.82) were blocked as weaker reads. Now the
  popup changes nothing, its "תרגום הדף המלא" text counts as Chrome's interface, and a 0.8+ read of the
  focused box beats an earlier screen picture (not an earlier box read).
- *The "previous tab" rule was too broad.* Since 31.10 it threw away 30–40 reads a day, mostly true
  repeats: PyCharm files in one project, Zoom windows, WhatsApp's unread counter. It now applies only to
  screen pictures in a browser, where the 29.10 cases happened.
- *A file "Open" dialog flipped six times in 13 s (01.11 22:19)*, between its Hebrew file names and the
  English shortcuts in its side panel. A dialog with a file list is now judged by its file names, like
  Explorer.
- *No real number.* Every Alt+Shift the user presses is now counted per day and app in
  `manual_switches.json` (a number only; CKILS's own presses are injected and not counted), so the next
  answer is measured, not estimated.

10 new tests, 1 test class moved to screen-picture reads. 360 pass.

**2026-11-08 — A measured comparison: the newest version was worse, and why.** With the Alt+Shift
counter in both, the GitHub version (823f6f3, 2.11–6.11, 36 hours of use) needed 9.8 presses per 100
automatic switches; the newest (de79061, 6.11–8.11, 21 hours) needed 12.5, and 2.9 presses an hour
against 1.6. The user had said "it can't detect the focused screen as well as it did." Reading was
not the cause (median read 465 ms against 535; fewer Chrome reads only because the GitHub period had
long sessions on one page). The cause was the typing-area switch: 19 switches against 2. Three changes
from the 21.10 code review made it fire too often and wrongly: coming back to a window counted as
entering its box again (VS Code, 7.11 14:57: three fights in a row with the window's own language),
an area's learning was shared by the whole site (every claude.ai chat, every Wix page), and box names
lost their endings so different boxes merged (every Wix box became "input": switched to Hebrew and
corrected back to English 5 times in half an hour on 8.11). All three were put back exactly as in the
GitHub version; only the safety guards stay (panic switch, never pressing Alt+Shift twice, Store apps).
A lesson: a code-review fix that sounds right is still a change to behaviour, and needs measuring.
3 tests replaced, 2 new. 362 pass.

**2026-11-13 — v2.1.0 released; the next round of problems.** With the typing-area switch restored,
v2.1 measured 8.6 manual presses per 100 automatic switches over 47 hours (8.11–13.11), against 9.8
for the previous version, so it was released as v2.1.0 (signed, verified by downloading it the way the
updater does). The user reported many problems anyway; every manual switch was traced:
- *The desktop:* its icon labels ("Visual Studio Code") were read as English, and the user switched
  straight back to Hebrew 4 times.
- *File Open/Save dialogs:* decisions from the file names (added 2.11) were undone 4 times out of 6.
  The name you type has nothing to do with the names already there.
- *Two wrong switches to Hebrew in an English statistics chat (13.11 16:17):* a 3-letter tech term
  with no vowel (likely "gpt"; typed letters are never saved, so the word itself is unknown).
- *Does the model need retraining?* No. Reads undone within a minute were 2–3% at every confidence
  level from 0.65 to 0.90+. The model isn't unsure where it fails; it is shown the wrong text (icons,
  file names, Google's own Hebrew interface).

Fixes: the desktop and file dialogs join the translate popup as windows CKILS leaves alone (no read,
no switch, no re-assert, no typing-area switch; the typing safety net still works there). 17 tech terms
added to the allowed English words. Left out on purpose: sdk, dns, rss, which typed on Hebrew are real
words (דגל, גמד, רדד). The dialog-file-names tests were replaced. 364 pass.

**2026-11-14 — "It doesn't switch after 2–3 gibberish words, and it doesn't follow the focus."** The new
build had only about 25 minutes of use, but they held one clear event. From 15:47:33 to 15:48:47
every part of CKILS went silent at once (no reads, no switches, no typing checks), then everything
resumed in the same second. Ten typing detections and three switches were judged in that second,
credited to the taskbar's menu for VS Code, which happened to be in front by then. Keys were
still queued during the freeze, so the hook itself kept working; what stopped was everything that asks UI
Automation about the focused box, which waits for the focused app to answer. Smaller backlogs of the
same kind: one each on 7.11 and 12.11, none in the 2.11–6.11 GitHub-version period.
The typing checker no longer waits: the password-box question gets 0.5 s in a thread of its own (no
answer = treated as a password box, failing closed as before), and a key reaching the checker more
than 1.5 s after it was pressed is dropped instead of judged against the wrong window. Both are now
logged (`ui_stalled`, `keystroke_backlog`, at most once a minute) to show how often it happens. Screen
reads still wait on a hung app; switching on arrival never used UI Automation, so that is unaffected.
2 new tests, 1 updated. 366 pass.

**2026-11-25 — Eleven days on build 2f2bd40: a full check.** Overall it looked far worse: 20.3 manual
presses per 100 automatic switches, against 8.6 for v2.1.0. Per app, per hour of use in that app, the
picture is different: Chrome was flat across all versions (1.00, 1.12, 1.05 an hour), VS Code improved
(0.57, 0.54, 0.38), and only the Claude desktop app got worse (0.67, 0.44, 1.16). The user also used that
app 56 hours this time against 6–9, and most presses there were their own switching while writing mixed
Hebrew/English prompts. The per-100 measure is skewed by such a shift: a chat window needs few automatic
switches. From now on, compare per app, per hour.
The fixes from 14.11 held: in 11 days the password question timed out 7 times and one key arrived late,
with no misjudged backlog. The real failure found: in the Claude app, all 6 of the safety net's switches
that the user undid were the Hebrew word-end rule (a Hebrew word ending in a regular מ/נ/צ/כ). Over all
data since 16.10 that rule was undone 11 times out of 47 (21–29%), against 5–11% for every other rule:
a typo or a space typed too early in Hebrew. The letter model had to agree only for 2-letter words; now at
every length. Measured on the public word lists the model was built from: English words caught 96.3% ->
96.1%; Hebrew typos and early spaces switched wrongly 69.6% -> 2.5% (גורמ, read "durn", still slips
through). 1 new test. 367 pass.

**2026-11-25 (later) — Your own Alt+Shift is a manual switch, for certain.** Since September, CKILS
only guessed manual switches from the layout changing, and the guess had to be strict: Windows carries
a language between windows, and in September 38 of 51 recorded "switches" were that carry-over. So a
switch soon after arriving, or before the layout had ever matched, was treated as carry-over: not
recorded, not learned from, sometimes even switched back. The Alt+Shift counter showed the cost: 38
of 57 real presses recorded (2.11–6.11). The keyboard hook already sees the user's own presses (CKILS's
are injected and never reach it), so now it tells the engine, and a layout change within 3 s of a press
in that window is recorded at once: no carry-over guess, no 5-second wait, no second check, never
switched back. The log marks these `"by_press": true`. The old guess stays for language-bar clicks.
While adding the tests, the late-key test from 14.11 got the case it was missing: a key on time is
judged. 3 new tests. 370 pass.

---

## Future ideas (not yet implemented)

Ideas worth keeping for later, written down as they come up so they don't get lost — not scheduled,
not designed in detail yet, just captured.

**2026-09-16 — A second learning system: which control actually has the real content**
**Status:** built — 2026-10-18, as interface_text.py: learns which text is an app's own interface (see that day's entry).


Everything CKILS learns today is about *language* — which app/page tends to be Hebrew or English.
Nothing learns *where to look* — that's fixed, hand-written logic (the sibling-redirect heuristic,
the rejection lists), fixed one app at a time as real cases surface (Zoom's header, YouTube's logo,
TradingView's tagline, ...). The idea: a second, separate learned memory — per app (or per app+
control-shape), remember *which specific control reliably had real content last time*, the same
"trust built from evidence, not hand-named" spirit as the language trust system, but pointed at
"where," not "what language." Would directly address the still-open wrong-element-focus problem
(Zoom's main window, general web browsing) without hand-fixing every app one string at a time.
Not designed in any real detail — just the germ of the idea, written down before it's lost.

**2026-09-13 — Page-language guess for a brand-new YouTube page**
**Status:** dropped — 2026-10-21, the user's call (small gain: YouTube is mostly watched, not typed in). Kept here for the record.

User's idea: on YouTube specifically, a fresh page/video with no learned history yet leaves the
keyboard at whatever it last physically was (see 2026-09-13 entry above) instead of making any
proactive guess. Proposed fix: read the page's general content (title/description/visible comments,
not just the empty focused comment box) to make an initial probabilistic guess at the likely typing
language, scoped to YouTube only by title suffix (same pattern as the existing Google Docs title
special-case) — and only as a weak prior for a page with no history yet, never overriding real
per-video typing history once Tier 3 has actually seen it. Honest limitation flagged directly: this
is inherently probabilistic (an English video with a Hebrew comment is common), not a guaranteed fix.
Not yet designed in detail or built.

**2026-09-03 — Gibberish-typing fallback (Tier 4 safety net)**

User's idea: as a last-resort backstop underneath everything else (focus detection, learned
defaults, content-aware correction), watch what the user is actually *typing*. If CKILS fails to
switch the language in time — a bug, a slow/failed content check, a case it doesn't recognize — and
the user starts typing, the keystrokes will come out as "gibberish": real words typed in the wrong
keyboard layout produce a garbled string of characters that isn't a real word in either language
(e.g. Hebrew intended, typed in the English layout, or vice versa). The idea is to detect that
pattern *mid-sentence*, as it's happening, and correct the keyboard language automatically —
without waiting for a focus change or relying on the content-reading pipeline at all.

**Why this matters:** every other mechanism CKILS has today (rule fallback, learned defaults,
content-aware OCR/accessible-text correction) depends on reading something *around* the user —
the app, the page, the screen. This would be the first mechanism that reacts to the user's own
typing directly, catching exactly the cases where everything upstream failed or hasn't caught up
yet. A genuine safety net, not a replacement for the existing tiers.

**Open questions to work out when this gets designed for real (not answered yet, on purpose):**
- How to reliably detect "this is gibberish" from a short, in-progress keystroke sequence, without
  false-positiving on real short words, abbreviations, passwords, code, or intentional gibberish
  (e.g. usernames). Likely needs a real dictionary/character-pattern check per language, tested
  against real typing samples — not guessed.
- How to actually correct mid-sentence: what happens to the already-typed garbled characters —
  are they auto-corrected/retyped in the right layout, or does the layout just switch going
  forward and the user fixes the start themselves?
- How to capture keystrokes system-wide without becoming, in effect, a keylogger — needs a design
  that only ever looks at very recent, transient keystroke patterns for the gibberish check itself,
  never logs or stores raw keystrokes anywhere (including the decisions database), and is scoped
  narrowly enough to explain and defend that distinction clearly if this project is ever shown to
  anyone outside personal use.
- Where this sits relative to the existing 3-tier architecture and the content-aware correction
  layer — likely a 4th, independent tier that can fire regardless of what the other three decided.

**Status:** built — Tier 4. Phase 1 (log-only) from 2026-09-25, Phase 2 (real switching) from
2026-10-14. See the dated entries above.

---

**2026-09-08 — A real page-identity signal for title-less chat apps (WhatsApp, Zoom, ...)**

The `UNSTABLE_TITLE_MARKERS` fix (see 2026-09-06/08 above) is an honest patch, not a real solution:
it stops these apps from *learning the wrong thing*, but it also means they can never benefit from
the self-learned instant-guess at all — every single visit waits for a fresh Tier 3 read, forever,
because their window title can never identify what's actually on screen. A hand-maintained list of
app names is also, structurally, the same kind of hand-authored assumption the whole learned-defaults
architecture was built to get away from (see the 2026-09-03 RULES-removal entries) — it's about
*trust in stored memory*, not *the language itself*, but it's still something a person had to notice
and name, one app at a time.

**The idea:** find a real, per-conversation identity signal for these apps that doesn't depend on
the window title — e.g. UI Automation reading the open contact/channel name as its own element
(separate from the title bar), so `page_learned_defaults` could key on "WhatsApp + Ron Katz"
instead of "WhatsApp + (whatever the tab title happens to say)." That would let these apps get the
same fast, self-taught instant guess every other app gets, instead of being permanently exempted
from it.

**Open questions:** whether WhatsApp Web/Business and Zoom expose a stable, reliable UI Automation
element for "which conversation/call is this" at all (not yet checked); whether such an element
would itself be reliable across the apps' own updates; whether this is worth the fragility of
depending on another app's internal UI structure versus just accepting the "always decide fresh"
cost for this specific category of app.

**Status:** dropped — 2026-10-21, the user's call, in favour of Linux and Mac versions (below). Kept here for the record.

**2026-10-15 — Stronger detection for Hebrew typed on the English layout**

Tier 4 catches English typed on the Hebrew layout far better than the reverse. Hebrew has a hard
spelling rule the detector can check (final letters only at the end of a word, and now the mirror rule
for מ/נ/צ/כ at the end); English has only a handful (doubled j/q/v, q without u, ~35 letter pairs). So a
Hebrew word typed on the English layout usually comes out as legal-looking English and goes unflagged
(`rutv`, `akunl`, `cshev`). Needs more English rules that are true facts about English spelling, each
checked against real words before it goes in — never a dictionary.

**Status:** built — 2026-10-15/16: English whole-word rules, the comma-inside rule, and the letter model (letter_model.py). Hebrew typed on English caught by word 3: 65% -> 93%.

**2026-10-15 — Retrain the Tier 3 classifier on more data**

The content classifier was trained on 228 labeled examples. The decision log now holds thousands of
real reads, and `review_decisions.py` exists for exactly this. More (reviewed) examples would make the
confidence scores more trustworthy, especially for short and mixed-language text.

**Status:** built — 2026-10-15: retrained on 228 + 700 hand-labeled texts with a third answer, "noise"; in use as language_model_v2.joblib, the old model kept as a live rollback.

**2026-10-15 — A clean measure of manual corrections**

Recorded manual corrections per day haven't dropped since the 2026-09-19 fix (22.8 -> 21.5 -> 23.8),
but the log still counts some false detections, and deliberate test switches, as real corrections.
Needs a way to tell real corrections apart (e.g. an override right after a CKILS switch vs. one with no
CKILS switch nearby) before the number means anything.

**Status:** built — 2026-10-18: measure_corrections.py (see that day's entry).

**2026-10-21 — CKILS for Linux and macOS**

The user's choice for the next big step, replacing the WhatsApp and YouTube ideas above. Everything
platform-specific lives in a few places, so the port is mostly about replacing those, not rewriting
the logic:
- *Keyboard hook* (Tier 4, `keyboard_hook.py`, `WH_KEYBOARD_LL`): macOS — a Quartz `CGEventTap`
  (needs the Accessibility / Input Monitoring permission); Linux — X11 `XRecord`, or `evdev` reading
  `/dev/input` (Wayland deliberately blocks global key capture, so Wayland needs `evdev` + the input
  group, or an input-method framework such as IBus/Fcitx).
- *Switching the layout* (`WM_INPUTLANGCHANGEREQUEST`, `GetKeyboardLayout`): macOS — Text Input
  Sources (`TISSelectInputSource`, `TISCopyCurrentKeyboardInputSource`); Linux — the desktop's own
  mechanism (`gsettings` / D-Bus for GNOME's input sources, `setxkbmap`/`xkb-switch` on X11, the
  IBus/Fcitx API).
- *Which window is in front* (`win32gui`, `psutil`): macOS — `NSWorkspace` frontmost application +
  Accessibility for the window title; Linux — `_NET_ACTIVE_WINDOW` on X11, compositor-specific on Wayland.
- *Reading the screen* (UI Automation + Tesseract): macOS — the Accessibility API (`AXUIElement`,
  focused element's value) and a screen capture for OCR; Linux — AT-SPI (`pyatspi`) and a screenshot.
- Unchanged everywhere: the models, the letter model, the rules, the learning, the logs.

A sensible order: first pull the four platform pieces behind one small interface (so Windows keeps
working exactly as now and the tests still pass), then macOS (one coherent API, one permission
model), then Linux X11, then Wayland. Not designed in detail yet.

**Status:** planned — the user's next big step, after the submission.

---

## Reference

- **Project home:** `C:\Users\liran\Personal_Project` (GitHub: `Liran-Martfel/CKILS_Project_08.2026`)
- **Theory doc:** `POC - Proof Of Concept - theory.docx`
- **Welcome page:** `Welcome_page_explaining.md`
- **Execution plan:** `C:\Users\liran\.claude\plans\hi-i-want-to-scalable-book.md`
- **Training platform (Track A):** https://claude.ai/code/artifact/f6d5d3c8-41c7-467e-b4d6-16313baaa78c
- **Code (Track B):** `ckils/week1/`, `ckils/week2/`, etc.
