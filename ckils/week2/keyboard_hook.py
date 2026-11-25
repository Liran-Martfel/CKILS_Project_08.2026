"""
Tier 4 safety net, piece 3 of 3 (see gibberish_detector.py for the CBAW
rules, layout_remap.py for "what would another layout have produced"): the
actual keystroke watcher. Phase 1: every suspected-gibberish detection is
recorded through skip_logger. Phase 2 (2026-10-14), only when its own
separate opt-in file (_AUTOCORRECT_FLAG_FILENAME) exists: once a detected
word reaches CORRECTION_TRIGGER_LENGTH keys and then ends (space, Enter,
punctuation — see ends_word), this module asks rule_engine
(through the on_autocorrect callback handed to start()) to switch the
layout. It never posts a layout switch itself — rule_engine owns all
switching bookkeeping, see rule_engine.apply_tier4_correction for why.

PRIVACY, stated as a hard rule, not a hope: the only things this module ever
keeps are (a) the CURRENT in-progress word's characters, in memory only,
cleared on every word boundary and capped at gibberish_detector.IncrementalWordBuffer.MAX_LENGTH
characters (5, as of 2026-10-14), and (b) counts
and reason codes it hands to skip_logger — never the characters themselves.
Nothing here writes a raw keystroke to disk, ever. REPLACE_TIER4_PRIVACY_TEST
in test_regressions.py exists specifically to keep that true — it fails
loudly if any code path here ever reaches a logging/persistence call with
actual typed character content attached.

WHAT IS DELIBERATELY NEVER BUFFERED AT ALL (not "checked and ignored" —
never even added to the buffer, closing off entire categories of risk):
  - Any keystroke typed while Ctrl or Alt is held (a shortcut, not text).
  - Any keystroke while the focused control's IsPassword property is true.
  - Any keystroke flagged LLKHF_INJECTED (synthetic — including CKILS's own
    corrections elsewhere, and any other tool's simulated input).

WHY THE HOOK CALLBACK ITSELF DOES ALMOST NOTHING: a low-level keyboard hook
(WH_KEYBOARD_LL) runs synchronously, system-wide, on every keystroke,
everywhere, before the keystroke reaches the app you're typing into. Real
analysis (UI Automation calls, the CBAW check, the other-layout remap) is
real work with real latency — doing any of that inside the hook callback
would risk making typing itself feel laggy, which is a worse failure mode
than a wrong keyboard language ever was. The callback only records the bare
minimum (which key, up or down, a timestamp) onto a small queue and returns
immediately; a separate consumer thread does everything else.
"""
import collections
import concurrent.futures
import ctypes
import hashlib
import json
import ctypes.wintypes
import queue
import re
import threading
import time

import win32api
import win32con
import uiautomation as auto

import gibberish_detector
import layout_remap
import letter_model
import skip_logger

user32 = ctypes.windll.user32

# Real bug found live, caused a total keyboard freeze until CKILS was killed:
# neither of these two calls had its real return type declared, so ctypes
# defaulted to a plain 32-bit `int` for both. The real Windows type is
# LRESULT — pointer-sized, 64-bit on a 64-bit machine. WH_KEYBOARD_LL's
# contract is that returning ANY NONZERO value from the hook tells Windows
# to swallow that keystroke everywhere, for every app, permanently until the
# hook is removed. With the upper 32 bits of a 64-bit return register left
# as garbage instead of correctly zero-extended, the value Windows actually
# read back could easily be nonzero even when CallNextHookEx's real,
# intended answer was 0 (pass the key through) — silently blocking every
# keystroke system-wide. This is exactly why the keyboard came back the
# instant the process (and its malformed hook) was torn down. Declaring the
# real return types below is the fix — c_ssize_t is pointer-sized on every
# Windows build, unlike c_long, which is always 32-bit even on 64-bit
# Windows (the LLP64 model).
user32.CallNextHookEx.restype = ctypes.c_ssize_t
user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM]
user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.wintypes.DWORD]
user32.UnhookWindowsHookEx.restype = ctypes.c_int
user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104
LLKHF_INJECTED = 0x00000010
VK_CONTROL = 0x11
VK_MENU = 0x12  # Alt
# Shift (generic, left, right) and Caps Lock: type nothing themselves.
# WH_KEYBOARD_LL reports the left/right-specific codes, not just VK_SHIFT.
_MODIFIER_ONLY_VKS = {win32con.VK_SHIFT, win32con.VK_LSHIFT, win32con.VK_RSHIFT, win32con.VK_CAPITAL}

# A key is part of a word if it types a letter in EITHER layout — decided
# in one place, layout_remap.is_letter_key. Anything else either ends the
# word or is an edit key (Backspace, arrows) that cancels it.
VK_A, VK_Z = 0x41, 0x5A

_event_queue = queue.Queue(maxsize=200)  # bounded — a burst of keys never blocks the hook callback
_started = False
_hook_callback_ref = None  # keeps the ctypes callback alive for the hook's lifetime — see _run_hook
_hook_handle = None  # the real HHOOK, once installed — needed by the panic watcher to remove it live

# Real request from the user, after the keyboard-freeze incident: a way to
# recover WITHOUT closing CKILS, since only the process dying (or the
# process unhooking itself) can remove a live low-level keyboard hook, and a
# frozen keyboard can't type anything to trigger the second option. This
# watcher runs on its own thread, checking for one file's existence every
# PANIC_CHECK_INTERVAL_SECONDS — nothing about window focus, nothing about
# what app is active, just that one file. It has NOTHING to do with focus
# changes; it runs continuously regardless of what you're doing. The moment
# the file appears, it removes Tier 4's hook (not the rest of CKILS — Tiers
# 1-3 are untouched and keep running) and deletes the trigger file so it
# doesn't fire again. One-shot per run: once triggered, Tier 4 stays off for
# the rest of this CKILS session (restart to re-arm it), the same lifetime a
# real process-kill would have given it, just without losing the other tiers.
PANIC_TRIGGER_FILENAME = "disable_tier4_now.trigger"
PANIC_CHECK_INTERVAL_SECONDS = 1.5


class LowLevelKeyboardInputEvent(ctypes.Structure):
    """The KBDLLHOOKSTRUCT Windows passes to a WH_KEYBOARD_LL hook."""
    _fields_ = [
        ("vk_code", ctypes.wintypes.DWORD),
        ("scan_code", ctypes.wintypes.DWORD),
        ("flags", ctypes.wintypes.DWORD),
        ("time", ctypes.wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.wintypes.ULONG)),
    ]


def _hook_proc(n_code, w_param, l_param):
    """The actual OS callback — kept intentionally trivial (see module
    docstring). Never calls UI Automation, never runs the CBAW check, never
    does anything that could take a meaningful amount of time.
    """
    try:
        if n_code == 0 and w_param in (WM_KEYDOWN, WM_SYSKEYDOWN):
            event = ctypes.cast(l_param, ctypes.POINTER(LowLevelKeyboardInputEvent)).contents
            if not (event.flags & LLKHF_INJECTED):
                # Modifiers read HERE, at press time — found by /code-review
                # 2026-10-14: reading Shift later, when the consumer thread
                # gets to the event, raced with the user's fingers ("hello!"
                # typed fast lost its "!" once Shift was already released).
                # GetAsyncKeyState is a cheap read; nothing slow runs here.
                shift = bool(win32api.GetAsyncKeyState(win32con.VK_SHIFT) & 0x8000)
                ctrl = bool(win32api.GetAsyncKeyState(VK_CONTROL) & 0x8000)
                alt = bool(win32api.GetAsyncKeyState(VK_MENU) & 0x8000)
                try:
                    _event_queue.put_nowait((event.vk_code, event.scan_code, shift, ctrl, alt, time.monotonic()))
                except queue.Full:
                    pass  # a burst of keys is dropped rather than ever blocking real typing
    except Exception:
        pass
    return user32.CallNextHookEx(None, n_code, w_param, l_param)


# The real HOOKPROC return type is LRESULT — pointer-sized (c_ssize_t), not
# c_long (always 32-bit). See the module-level comment above CallNextHookEx's
# restype declaration for why getting this wrong froze the keyboard.
_HOOK_CALLBACK_TYPE = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t, ctypes.c_int, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM)


class _PerThreadState:
    """Per-consumer-thread state: the current word's decoded characters
    (gibberish_detector.IncrementalWordBuffer) alongside the SAME word's raw
    (vk, scan) pairs, kept in lockstep — the raw pairs are what let this
    re-derive "what would the OTHER layout have produced", something the
    decoded characters alone can't answer. Reset together, always — this
    was violated for a while (see the real bug noted in process_key_event's
    boundary-handling branch, 2026-09-27): a word-boundary reset triggered
    from INSIDE IncrementalWordBuffer.push() only cleared .chars, not the
    sibling .raw_keys here, letting raw_keys silently accumulate across many
    words. Fixed there; kept in lockstep everywhere else already (see
    reset() below, and every _reset_visit_state-style call site).
    """
    def __init__(self):
        """Starts with no word in progress and no raw keys recorded."""
        self.chars = gibberish_detector.IncrementalWordBuffer()
        self.raw_keys = []
        self.pending_correction = None  # (target_hkl, word_length) once a word qualifies; fired at its end
        # The word-end rule needs the word's LAST letter and full length, which
        # the 5-letter buffer stops tracking. Kept as one (vk, scan) pair and a
        # count — still only the current word, still memory only.
        self.last_letter_key = None
        self.letter_count = 0
        # Second-word rule (2026-10-15, user's call): which direction this word
        # was flagged in (the HKL it should have been typed in), and the same
        # for the previous two words. A second flagged word within three
        # switches the layout, whatever the word lengths.
        self.word_flag = None
        self.recent_word_flags = collections.deque(maxlen=2)
        # Whole-word English rules (judged at the word's end): how many English
        # letters, whether any was a vowel, the last two, and whether any was a
        # capital (tickers and acronyms are typed in capitals; Hebrew has none).
        self.en_letter_count = 0
        self.en_has_vowel = False
        self.en_ending = ""
        self.en_capital_seen = False
        # The letter model (letter_model.py) scores the WHOLE word, which the
        # 5-key buffer doesn't keep: every key of the current word, capped
        # just past letter_model.MAX_LETTERS. Still only the current word,
        # memory only, cleared at its end.
        self.word_keys = []
        # A word flag carried across an apostrophe inside an English word
        # ("don't"): the buffer splits the word there, the flag must not.
        self.carried_flag = None
        # True while the current word began right after a quote-mark key:
        # Hebrew acronyms put their last letter there (נדל"ן, בע"מ, תנ"ך), so a
        # lone final letter after it is real Hebrew, not "i" typed on Hebrew.
        self.after_quote = False
        # True while the current word began right after an edit (Backspace,
        # arrows, Delete, a Ctrl/Alt shortcut), so its first letters are
        # unknown. Found live 2026-10-20: "שאמ", Backspace, "ם" — the ם alone
        # looked like "i" typed on Hebrew and switched mid-Hebrew in Gemini.
        self.after_edit = False
        # English capitals typed on purpose mid-Hebrew (the user's habit,
        # 2026-10-20): on the Hebrew layout, holding Shift types English
        # capitals. Counted per word: letter keys, and how many had Shift.
        self.letter_keys = 0
        self.shifted_keys = 0
        # Hebrew prefix letters typed (without Shift) straight before the
        # capitals: ל in לTRAIN, ב in בSHIFT (found live 2026-10-22/23).
        self.prefix_keys = 0

    def reset_word(self):
        """The word ended normally: clears everything about THIS word (the
        buffer and the raw (vk, scan) pairs together, so they can never drift
        out of sync), but keeps what spans words — a pending correction still
        waiting for its word end, and the recent-words history."""
        self.chars.reset()
        self.raw_keys = []
        self.last_letter_key = None
        self.letter_count = 0
        self.word_flag = None
        self.en_letter_count = 0
        self.en_has_vowel = False
        self.en_ending = ""
        self.en_capital_seen = False
        self.word_keys = []
        self.letter_keys = 0
        self.shifted_keys = 0
        self.prefix_keys = 0

    def reset(self):
        """Full reset: the word AND everything spanning words. Every path that
        calls this (focus change, Ctrl/Alt, password field, Backspace/arrows)
        is one where switching the layout at the next word end would be wrong.
        """
        self.reset_word()
        self.pending_correction = None
        self.recent_word_flags.clear()
        self.carried_flag = None
        self.after_quote = False
        self.after_edit = False


_PASSWORD_CHECK_SECONDS = 0.2
_password_cache = {"hwnd": None, "at": 0.0, "value": True}


def _is_password_field_focused():
    """True if the focused control is a password field — then the key is not
    analysed at all. Two fixes from /code-review, 2026-10-21:
      - Fails CLOSED: if UI Automation can't answer (not initialised yet, an
        app not responding, access denied), the key is treated as a password
        key. It used to fail open, letting password letters into the word
        buffer (memory only, but still against the promise).
      - Cached for _PASSWORD_CHECK_SECONDS per window, so a burst of typing
        doesn't make a cross-process call on every key (which could stall
        the consumer and drop keys). Runs on the consumer thread, never in
        the hook callback.
    """
    hwnd = None
    try:
        hwnd = user32.GetForegroundWindow()
        now = time.time()
        if _password_cache["hwnd"] == hwnd and now - _password_cache["at"] < _PASSWORD_CHECK_SECONDS:
            return _password_cache["value"]
        value = _ask_is_password()
    except Exception:
        value, now = True, time.time()
    _password_cache.update(hwnd=hwnd, at=now, value=value)
    return value


# Found live 2026-11-14 15:47: for 74 seconds every part of CKILS stopped at
# once — UI Automation calls wait for the focused app, and an app that stops
# answering holds them all. The keys typed meanwhile were judged afterwards,
# against whatever window was in front by then. The password question now
# gets PASSWORD_ANSWER_SECONDS in a worker thread of its own; no answer in
# time = treated as a password box (fails closed, as before), and the keys
# behind it never wait.
PASSWORD_ANSWER_SECONDS = 0.5
_password_worker = concurrent.futures.ThreadPoolExecutor(
    max_workers=1, initializer=lambda: auto.InitializeUIAutomationInCurrentThread())
_password_pending = {"future": None}


def _ask_is_password():
    pending = _password_pending["future"]
    if pending is not None and not pending.done():
        raise TimeoutError("the last question is still unanswered")
    future = _password_worker.submit(lambda: bool(auto.GetFocusedControl().IsPassword))
    _password_pending["future"] = future
    try:
        return future.result(timeout=PASSWORD_ANSWER_SECONDS)
    except concurrent.futures.TimeoutError:
        _note_stall(skip_logger.REASON_UI_STALLED, "no answer from the focused app")
        raise


# Same finding: a key that reaches the checker this long after it was pressed
# is dropped. Judged late, it would be judged against the wrong window, and
# a switch for it would come too late to help anyway.
STALE_KEY_SECONDS = 1.5
_stall_logged = {}  # reason -> when it was last logged


def _note_stall(reason, detail):
    """Logs a stall at most once a minute, to the skip log (no typed text)."""
    now = time.monotonic()
    if now - _stall_logged.get(reason, -60.0) < 60.0:
        return
    _stall_logged[reason] = now
    try:
        exe_name, title, thread_id = _current_window_identity()
    except Exception:
        exe_name, title, thread_id = "", "", 0
    skip_logger.log_skip(exe_name, title, thread_id, reason, detail)


def process_key_event(vk_code, scan_code, state, current_hkl, ctrl_held, alt_held,
                       shift_pressed=False, caps_lock_on=False):
    """The pure decision function — everything about handling one keystroke
    that ISN'T a raw OS call, fully unit-testable with fakes. Mutates state
    (the caller's _PerThreadState) and returns a dict describing what
    happened (for logging/testing), or None if nothing worth recording
    happened this keystroke. Never touches the disk itself — see
    _run_phase1_check for the one place that calls skip_logger.
    """
    if ctrl_held or alt_held:
        state.reset()  # a shortcut, not text — whatever word was in progress is over
        state.after_edit = True  # Ctrl+Backspace, Ctrl+Z...: the text was edited
        return None

    if vk_code in _MODIFIER_ONLY_VKS:
        # Found 2026-10-14 while building Phase 2's word-end trigger: Shift
        # and Caps Lock type no character — they change the NEXT key. Treating
        # them as a word boundary (the branch below) split every mixed-case
        # word in two, and would cancel a pending correction one keystroke
        # before the "?" or "!" that actually ends the word.
        return None

    other_hkl = ENGLISH_HKL_VALUE if current_hkl == HEBREW_HKL_VALUE else HEBREW_HKL_VALUE
    if not (layout_remap.is_letter_key(vk_code, current_hkl, shift_pressed)
            or layout_remap.is_letter_key(vk_code, other_hkl, shift_pressed)):
        # 2026-10-15: "is this key part of a word" is now ONE question — does
        # it type a letter in either layout (layout_remap.is_letter_key). The
        # old test, "is it A-Z", made the ; , . keys word boundaries even
        # when the user meant Hebrew and they type ף ת ץ — cancelling the
        # pending correction for any Hebrew word with ת after its 5th letter
        # (found by /code-review). Ends only this word: a pending correction
        # and the recent-words history are handled by the consumer loop.
        #
        # Real bug found live, 2026-10-08: this used to ask layout_remap what
        # character this key would produce, and only reset on a boundary if
        # THAT lookup returned one. But layout_remap only ever maps VK_A..VK_Z
        # (see its own module docstring) — Space, Enter, Tab and every real
        # punctuation/digit key always returned None here, so NONE of them
        # ever ended a word. A word that reached MAX_LENGTH without lucking
        # into a letter-key-produces-punctuation case (the one real path that
        # DID work — Hebrew's physical Q/W keys, see the raw_keys fix above)
        # stayed capped forever: silently blind for the rest of the session,
        # across every later window, until Ctrl/Alt or a password field reset
        # it. Confirmed live: typing a 4+ letter word in one window, then
        # switching entirely to another app and typing real wrong-layout
        # gibberish there, produced nothing — the buffer was still capped
        # from the first window. Lowering MAX_LENGTH from 12 to 4 (now 5) earlier the
        # same day made this fire on almost any real word, not just long ones.
        # Fixed by treating ANY non-letter key as an unconditional boundary —
        # it can never be part of a word either way, so there's no reason to
        # ask what character it would decode to first.
        state.reset_word()
        state.after_quote = vk_code == layout_remap.VK_OEM_7  # ' and " — gershayim on the Hebrew layout
        state.after_edit = not is_word_end_key(vk_code, shift_pressed)  # Backspace, arrows, Delete...
        return None

    if len(state.word_keys) <= letter_model.MAX_LETTERS:
        state.word_keys.append((vk_code, scan_code))
    state.letter_keys += 1
    if shift_pressed != caps_lock_on:
        state.shifted_keys += 1
    elif state.shifted_keys == 0 and state.prefix_keys == state.letter_keys - 1 and             layout_remap.remap_key_to_other_layout(vk_code, scan_code, HEBREW_HKL_VALUE) in HEBREW_PREFIX_LETTERS:
        state.prefix_keys += 1  # still a run of prefix letters before any capital

    english = layout_remap.remap_key_to_other_layout(vk_code, scan_code, ENGLISH_HKL_VALUE)
    if english and english.isalpha():
        state.en_letter_count += 1
        state.en_has_vowel = state.en_has_vowel or english in gibberish_detector.ENGLISH_VOWELS
        state.en_ending = (state.en_ending + english)[-2:]
        state.en_capital_seen = state.en_capital_seen or (shift_pressed != caps_lock_on)

    char = layout_remap.remap_key_to_other_layout(vk_code, scan_code, current_hkl, shift_pressed, caps_lock_on)
    if not char or not char.isalpha():
        # A letter only in the OTHER layout (on English, the , key that is ת
        # in Hebrew; on Hebrew, the W key that is ' here but w in English).
        # Mid-word for whoever meant the other language: keep the raw key so
        # the other-layout reading stays whole, but there's no letter to add
        # to this layout's buffer.
        if len(state.raw_keys) < gibberish_detector.IncrementalWordBuffer.MAX_LENGTH:
            state.raw_keys.append((vk_code, scan_code))
        state.last_letter_key = (vk_code, scan_code)
        state.letter_count += 1
        return None

    still_going = state.chars.push(char)
    if not still_going:
        # Real bug found live, 2026-09-27: IncrementalWordBuffer.push() resets
        # ITSELF on a word boundary (see gibberish_detector.py) — but that only
        # clears state.chars, a sibling of state.raw_keys, not state itself.
        # Confirmed from real production data: some gibberish_suspected rows
        # showed length up to 36, impossible under the documented 12-character
        # cap. Root cause: on Hebrew, the physical Q and W keys produce '/' and
        # "'" — both real, common Hebrew punctuation (the apostrophe especially,
        # used for real abbreviations) — which this module's own boundary check
        # correctly treats as ending a word, silently triggering the INTERNAL
        # reset above without ever reaching _PerThreadState.reset(). raw_keys
        # then kept accumulating across every subsequent word typed in that
        # window, for as long as no Ctrl/Alt, password field or window change
        # happened — directly contradicting the "only ever holds the current
        # word" design promise (an in-memory guarantee; nothing typed ever
        # reached the disk either way — log_skip only ever received a language
        # direction and a count, confirmed unaffected). An empty chars buffer
        # right after a failed push is the reliable signal this was a boundary
        # reset (a cap-triggered failure leaves MAX_LENGTH real characters in
        # place), so that's used here to keep raw_keys in lockstep without
        # needing to change IncrementalWordBuffer's own interface.
        # Since 2026-10-15 only letters reach push() — every non-letter ends
        # the word in the branch above — so the boundary path below can no
        # longer be reached (the cap is now MAX_LENGTH = 5, not 12). It stays
        # as a safety net, at no cost.
        if not state.chars.text():
            state.raw_keys = []
            state.word_keys = []
            state.last_letter_key = None
            state.letter_count = 0
        else:
            # Capped, not ended: the word goes on past MAX_LENGTH. Keep its
            # last letter and length current for the word-end rule.
            state.last_letter_key = (vk_code, scan_code)
            state.letter_count += 1
        return None
    state.raw_keys.append((vk_code, scan_code))
    state.last_letter_key = (vk_code, scan_code)
    state.letter_count += 1

    current_language = "hebrew" if current_hkl == HEBREW_HKL_VALUE else "english"
    other_language = "english" if current_language == "hebrew" else "hebrew"
    if english_mid_hebrew(state, current_hkl):
        return None  # capitals on the Hebrew layout: English typed on purpose
    if gibberish_detector.looks_impossible(state.chars.text(), current_language) is None:
        return None  # plausible so far under the current layout — nothing to suspect yet

    other_hkl = ENGLISH_HKL_VALUE if current_language == "hebrew" else HEBREW_HKL_VALUE
    other_text = "".join(
        layout_remap.remap_key_to_other_layout(k_vk, k_scan, other_hkl, shift_pressed, caps_lock_on) or ""
        for k_vk, k_scan in state.raw_keys
    )
    if gibberish_detector.looks_impossible(other_text, other_language) is not None:
        return None  # the alternate reading isn't plausible either — not real evidence either way

    return {
        "current_language": current_language,
        "other_language": other_language,
        "length": len(state.raw_keys),
    }


# Set by start(), read by process_key_event — module-level so tests can patch
# them directly without threading a dozen parameters through every call.
ENGLISH_HKL_VALUE = None
HEBREW_HKL_VALUE = None


def _reset_on_focus_change(state, thread_id, last_thread_id):
    """Returns thread_id, for the caller to carry into the next event as
    its own last_thread_id. Resets state (the word in progress) first if
    thread_id differs from last_thread_id — a genuine window/tab switch.

    Defense in depth alongside the 2026-10-08 non-letter-key fix in
    process_key_event: a word in progress in one window/tab must never
    bleed into a different one reached by a mouse-only switch (no
    keystroke at all in between to trigger that other fix). thread_id, not
    title, is what's compared — Chrome gives each tab its own thread, and
    WhatsApp/Zoom's own known-unstable title (an unread-count badge, see
    UNSTABLE_TITLE_MARKERS in rule_engine.py) never changes it, so this
    can't spuriously reset mid-word just because a badge ticked over.
    """
    if thread_id != last_thread_id:
        state.reset()
    return thread_id


# Tier 4 Phase 2 (2026-10-14). The user's own call: only a word still
# detected at 5 keys qualifies — a 2-4 key detection is the least certain
# kind, and acting on one would be the most likely false positive. A
# qualifying word is then corrected at its END (see ends_word), not at the
# 5th key.
CORRECTION_TRIGGER_LENGTH = 5
_AUTOCORRECT_FLAG_FILENAME = "enable_gibberish_autocorrect.on"
_autocorrect_callback = None  # set by start(); see rule_engine.apply_tier4_correction
_manual_switch_callback = None  # set by start(); see rule_engine.note_user_hotkey


def autocorrect_target(result, current_hkl):
    """Pure decision: given a process_key_event result (or None) and the
    layout the user is actually typing in, returns the HKL Phase 2 should
    switch to, or None if this detection shouldn't trigger a correction
    (no detection, or the word hasn't reached CORRECTION_TRIGGER_LENGTH yet).
    """
    if result is None or result["length"] < CORRECTION_TRIGGER_LENGTH:
        return None
    return ENGLISH_HKL_VALUE if current_hkl == HEBREW_HKL_VALUE else HEBREW_HKL_VALUE


# The user's call, 2026-10-14: never flip the layout mid-word — a qualifying
# word is only marked pending, and the switch fires when that word ENDS:
# space, Enter, Tab or punctuation. Explicit allowlist, not "any non-letter
# key": Backspace, arrows and Delete are non-letters too, but they mean the
# user is editing — they cancel instead (see _handle_non_letter_key).
VK_SPACE, VK_RETURN, VK_TAB = win32con.VK_SPACE, win32con.VK_RETURN, win32con.VK_TAB
_OEM_PUNCTUATION_VKS = {
    layout_remap.VK_OEM_1, layout_remap.VK_OEM_PLUS, layout_remap.VK_OEM_COMMA, layout_remap.VK_OEM_MINUS,
    layout_remap.VK_OEM_PERIOD, layout_remap.VK_OEM_2, layout_remap.VK_OEM_3, layout_remap.VK_OEM_4,
    layout_remap.VK_OEM_5, layout_remap.VK_OEM_6, layout_remap.VK_OEM_7,
}
# The word-end rule (Hebrew never ends in a regular מ/נ/צ/כ) only fires on
# these: an apostrophe or quote mark can end a Hebrew abbreviation (מס',
# מנכ"ל) right after a regular letter.
_WORD_END_RULE_VKS = {VK_SPACE, VK_RETURN, VK_TAB}


def is_word_end_key(vk_code, shift_pressed=False):
    """Space, Enter, Tab, punctuation, or Shift+digit (! @ # ...)."""
    if vk_code in (VK_SPACE, VK_RETURN, VK_TAB):
        return True
    if shift_pressed and 0x30 <= vk_code <= 0x39:
        return True
    return vk_code in _OEM_PUNCTUATION_VKS


def ends_word(vk_code, target_hkl, shift_pressed=False):
    """True if vk_code ends the word for someone typing in target_hkl's
    language (the language they actually meant — the one Phase 2 is about
    to switch to)."""
    if target_hkl == HEBREW_HKL_VALUE and layout_remap.is_letter_key(vk_code, HEBREW_HKL_VALUE, shift_pressed):
        return False  # ; , . type ף ת ץ in Hebrew — part of the word, not punctuation after it
    if continues_word(vk_code, target_hkl, shift_pressed):
        return False
    return is_word_end_key(vk_code, shift_pressed)


def continues_word(vk_code, target_hkl, shift_pressed=False):
    """The apostrophe, for someone who meant English: inside the word
    ("couldn't"), not after it. Found by /code-review 2026-10-14 — it used
    to fire the switch between "could" and "n't"."""
    return target_hkl == ENGLISH_HKL_VALUE and vk_code == layout_remap.VK_OEM_7 and not shift_pressed


def _word_keys(state):
    """Every (vk, scan) of the current word — state.word_keys, or for a word
    longer than letter_model.MAX_LETTERS (which word_keys stops tracking) its
    first 5 keys plus its last letter, as before word_keys existed."""
    if len(state.word_keys) <= letter_model.MAX_LETTERS:
        return list(state.word_keys)
    keys = list(state.raw_keys)
    if state.last_letter_key is not None:
        keys.append(state.last_letter_key)
    return keys


def _readings(keys):
    """The same keys read on each layout, one character per key — the ONE
    definition of a word's two readings, shared by every word-end check.
    Punctuation stays in; each caller keeps what it needs: _letters() for
    scoring, _english_word() for the allowed-word list. layout_remap gives
    None for the ; , . keys on English (it maps letters only), so their
    English punctuation is filled in here — without it "t,v" read as "tv"."""
    def read(hkl):
        return "".join(layout_remap.remap_key_to_other_layout(vk, scan, hkl)
                       or (_ENGLISH_PUNCTUATION.get(vk, "") if hkl == ENGLISH_HKL_VALUE else "")
                       for vk, scan in keys)
    return read(ENGLISH_HKL_VALUE), read(HEBREW_HKL_VALUE)


# What the keys that are Hebrew letters (ף ת ץ) type on the English layout.
_ENGLISH_PUNCTUATION = {layout_remap.VK_OEM_1: ";", layout_remap.VK_OEM_COMMA: ",",
                        layout_remap.VK_OEM_PERIOD: "."}


def _letters(text):
    """Only the letters of a reading. Each reading drops only its OWN
    non-letters, so a key that's a letter in one layout stays in that
    layout's reading: the W key ending "few" on the Hebrew layout (an
    apostrophe there), or the , . ; keys ending a Hebrew word typed on the
    English layout (ת ץ ף) — found by /code-review 2026-10-15, when one
    shared strip dropped them from both readings."""
    return "".join(c for c in text if c.isalpha())


def _english_word(english):
    """The English reading as the allowed-word list sees it: lowercase,
    punctuation after the word dropped, dots dropped (b.t.w is btw). A comma
    inside stays — it's the Hebrew ת, and "t,v" (אתה) is not "tv" (bug found
    live 2026-10-15)."""
    return re.sub(r"[^a-z]+$", "", english.lower()).replace(".", "")


def _comma_between_letters(keys):
    """A comma key with an English letter right before AND after it, inside
    one word: the Hebrew ת mid-word ("t,v" = אתה). English puts a space
    after a comma."""
    vks = [vk for vk, _ in keys]
    return any(vk == layout_remap.VK_OEM_COMMA and 0 < i < len(vks) - 1
               and layout_remap.is_letter_key(vks[i - 1], ENGLISH_HKL_VALUE)
               and layout_remap.is_letter_key(vks[i + 1], ENGLISH_HKL_VALUE)
               for i, vk in enumerate(vks))


# Hebrew attaches these one-letter words to the next word (ו ה ב כ ל מ ש):
# "לTRAIN", "בSHIFT", "וכשCNN". Up to three in a row, like וכש.
HEBREW_PREFIX_LETTERS = set("והבכלמש")
MAX_PREFIX_LETTERS = 3


def english_mid_hebrew(state, current_hkl):
    """True if every letter of the current word was typed with Shift (or Caps
    Lock) on the Hebrew layout. Hebrew has no capitals: those keys type English
    capitals, so this is English the user typed on purpose mid-Hebrew — the
    user's own habit ("CKILS" inside a Hebrew sentence), 2026-10-20 — not a
    wrong layout. A capital only at the start ("Hello" typed on Hebrew by
    mistake) is not all-capitals, and is still corrected.

    Up to three Hebrew prefix letters may come first, without Shift: found
    live 2026-10-22/23 — בSHIFT, לIMAGES, לTRAIN switched to English mid-Hebrew
    because the ל or ב made the word not all capitals."""
    return (current_hkl == HEBREW_HKL_VALUE and state.shifted_keys > 0
            and state.prefix_keys <= MAX_PREFIX_LETTERS
            and state.shifted_keys + state.prefix_keys == state.letter_keys)


def word_end_check(state, current_hkl):
    """The user's word-end rule (2026-10-14): called when a word typed on
    the Hebrew layout ends with a space or Enter. If its last letter is a
    regular מ/נ/צ/כ — impossible at the end of a Hebrew word — and the same
    keys read as plausible English, returns a process_key_event-shaped
    result; else None. Catches short English words typed on the Hebrew
    layout ("can" -> בשמ, "man", "pin") that the 5-letter trigger can't.

    Only space/Enter/Tab (_WORD_END_RULE_VKS), on purpose: in Hebrew, an
    apostrophe or a quote mark ends abbreviations and acronyms (מס', עמ',
    מנכ"ל) right after a regular letter, so treating those as word ends
    would flag real Hebrew.
    """
    if current_hkl != HEBREW_HKL_VALUE or state.last_letter_key is None:
        return None
    if state.letter_count == 1:
        # Found live 2026-10-20: "i have put something" typed on Hebrew switched
        # only at word 4. "i" on the Hebrew layout is ן alone — and a final
        # form (ן ם ך) is never a whole Hebrew word. "I" starts countless
        # English sentences, so this switches at the first word.
        vk, scan = state.last_letter_key
        hebrew = layout_remap.remap_key_to_other_layout(vk, scan, HEBREW_HKL_VALUE) or ""
        english = layout_remap.remap_key_to_other_layout(vk, scan, ENGLISH_HKL_VALUE) or ""
        if (hebrew in gibberish_detector.HEBREW_FINAL_FORMS and english.isalpha()
                and not state.after_quote and not state.after_edit):
            return {"current_language": "hebrew", "other_language": "english", "length": 1}
        return None
    last_vk, last_scan = state.last_letter_key
    last_letter = layout_remap.remap_key_to_other_layout(last_vk, last_scan, HEBREW_HKL_VALUE)
    if not last_letter or not gibberish_detector.hebrew_word_cannot_end_with(last_letter):
        return None
    english, hebrew = _readings(_word_keys(state))
    if gibberish_detector.looks_impossible(english, "english") is not None:
        return None  # not plausible English either — no evidence of a wrong layout
    # Found live twice (2026-10-16, 2026-10-17): a 2-letter piece of a Hebrew
    # word ("הצ" of הצד, a space typed too early) ends in a regular letter just
    # like "an" (שמ) does, so for 2 letters the letter model had to prefer the
    # English reading ("an" +0.96, "of" +2.04 — "הצ" -1.50, "המ" -1.08).
    # Measured 2026-11-25: at every length this rule was undone 21-29% of the
    # time (11 of 47), against 5-11% for the other rules — a typo or an early
    # space in Hebrew. With the model's agreement at every length, on the
    # public word lists: English words caught 96.3% -> 96.1%, Hebrew typos and
    # early spaces switched wrongly 69.6% -> 2.5%. Without the model file, as before.
    margin = letter_model.other_reading_margin(_letters(english).lower(), _letters(hebrew), "hebrew")
    if margin is not None and margin <= letter_model.MARK_THRESHOLD:
        return None
    return {"current_language": "hebrew", "other_language": "english", "length": state.letter_count}


# The user's choice, 2026-10-15: a single English whole-word hit switches the
# keyboard on its own. Measured both ways first: switching alone doubles the
# Hebrew-typed-on-English sentences caught by word 3 (31% -> 61%), at the cost
# of about 1 in 100 correctly typed English sentences switching wrongly
# (short code/chat words the exception list misses). Set False to make hits
# only mark the word for the second-word rule instead.
ENGLISH_WORD_END_SWITCHES_ALONE = True


def english_word_end_check(state, current_hkl):
    """Whole-word English rules (gibberish_detector.english_word_end_suspect)
    for a word typed on the English layout that just ended with space, Enter
    or Tab. Returns a process_key_event-shaped result if the word can't be
    English AND the same keys read as plausible Hebrew; else None. Skipped
    for any word typed with a capital: stock tickers and acronyms (SPDR,
    HTML) are typed that way, and Hebrew has no capitals at all."""
    if current_hkl != ENGLISH_HKL_VALUE or state.en_letter_count < 2 or state.en_capital_seen:
        return None
    keys = _word_keys(state)
    english, hebrew = _readings(keys)
    known_word = _english_word(english) if len(state.word_keys) <= letter_model.MAX_LETTERS else None
    reason = gibberish_detector.english_word_end_suspect(
        known_word, state.en_letter_count, state.en_has_vowel, state.en_ending, _comma_between_letters(keys))
    if reason is None:
        return None
    hebrew_letters = _letters(hebrew)
    if (gibberish_detector.looks_impossible(hebrew_letters, "hebrew") is not None
            or (hebrew_letters and gibberish_detector.hebrew_word_cannot_end_with(hebrew_letters[-1]))):
        return None  # not plausible Hebrew either — no evidence of a wrong layout
    if reason == gibberish_detector.COMMA_INSIDE and not _comma_word_reads_hebrew(english, hebrew_letters):
        return None  # "yes,but": a missing space between two English words
    return {"current_language": "english", "other_language": "hebrew", "length": state.en_letter_count}


def _comma_word_reads_hebrew(english, hebrew_letters):
    """For a word caught only by the comma-inside rule: is it really one
    Hebrew word, or two English words with the space missing? Found by
    /code-review 2026-10-15 — "yes,but" and "sure,thanks" switched to Hebrew.
    The letter model compares the English pieces either side of the comma
    with the Hebrew reading of the whole. Without the model file, the rule
    works as before."""
    pieces = [p for p in re.split(r"[^a-z]+", english.lower()) if p]
    margin = letter_model.pieces_margin(pieces, hebrew_letters)
    return margin is None or margin > letter_model.COMMA_WORD_THRESHOLD


_LETTER_MODEL_OFF_FILENAME = "disable_letter_model.on"


def _letter_model_disabled():
    """The user's off switch for the letter model alone: while this file
    exists next to CKILS, it neither switches nor marks — the rules work as
    before. Checked live, only when a word actually scores high."""
    try:
        return skip_logger.os.path.exists(
            skip_logger.os.path.join(skip_logger._persistent_dir(), _LETTER_MODEL_OFF_FILENAME))
    except Exception:
        return False


def letter_model_check(state, current_hkl):
    """The letter model (letter_model.py), for a word that just ended with
    space, Enter or Tab: is the OTHER layout's reading of the same keys far
    more typical than the one typed? Returns a process_key_event-shaped
    result plus "switch" (True: strong enough to switch on its own; False:
    only marks the word for the second-word rule), or None.

    Each reading keeps only its own letters (_letters). Skipped for words
    typed with a capital and for the allowed English words, like the English
    whole-word rules."""
    if state.en_capital_seen or len(state.word_keys) > letter_model.MAX_LETTERS:
        return None
    english_text, hebrew_text = _readings(state.word_keys)
    english, hebrew = _letters(english_text).lower(), _letters(hebrew_text)
    typed = "english" if current_hkl == ENGLISH_HKL_VALUE else "hebrew"
    # The typed reading must be long enough; on the Hebrew layout the English
    # reading may supply it ("few" is כק + an apostrophe there). Not the other
    # way: a comma after a short English word ("np,") is punctuation, not ת.
    typed_length = len(english) if typed == "english" else max(len(english), len(hebrew))
    if typed_length < letter_model.MIN_LETTERS:
        return None
    if typed == "english" and _english_word(english_text) in gibberish_detector.ENGLISH_WORD_END_OK:
        return None
    margin = letter_model.other_reading_margin(english, hebrew, typed)
    if margin is None or margin <= letter_model.MARK_THRESHOLD or _letter_model_disabled():
        return None
    return {"current_language": typed, "other_language": "hebrew" if typed == "english" else "english",
            "length": len(state.word_keys),
            # A 3-letter word only marks (found live 2026-10-26 VS Code, 2026-10-29
            # PyCharm: short code names switched to Hebrew on the model alone).
            "switch": margin > letter_model.SWITCH_THRESHOLD and typed_length >= MIN_LETTERS_TO_SWITCH_ALONE}


MIN_LETTERS_TO_SWITCH_ALONE = 4


def _autocorrect_enabled():
    """The user's on/off switch for Phase 2: true only while
    _AUTOCORRECT_FLAG_FILENAME exists next to CKILS. Checked live, at the
    moment a correction would fire (rare — once per wrong-layout word at
    most), so creating or deleting the file takes effect immediately, no
    restart. Independent of Phase 1's own opt-in: deleting this file drops
    back to log-only without turning Tier 4 off.
    """
    try:
        return skip_logger.os.path.exists(
            skip_logger.os.path.join(skip_logger._persistent_dir(), _AUTOCORRECT_FLAG_FILENAME))
    except Exception:
        return False


# When the user last typed in each window: (thread_id, title) -> time.time().
# A timestamp only, never what was typed. rule_engine reads it through
# typed_recently() so a screen read never changes the language mid-sentence
# (found live 2026-10-17: claude.ai's "Let's noodle" greeting, read by a
# Tier 3 poll, flipped Hebrew typing to English inside a sentence).
_last_typed = {}


# Which language the user actually typed in each window (the user's idea,
# 2026-10-17): (hwnd, title) -> the language names of the last
# TYPED_WORDS_KEPT finished words — "hebrew"/"english" per word, never the
# word. Kept across focus changes; dropped only when that window is closed
# (forget_closed_windows, called from rule_engine's poll). Memory only.
TYPED_WORDS_KEPT = 20
TYPED_MIN_WORDS = 3     # fewer words than this is no evidence yet
TYPED_MIN_SHARE = 0.6   # the leading language must be at least this share
_typed_languages = {}
_typed_lock = threading.Lock()

# Found live 2026-10-23 08:24 (YouTube): Tier 4 switched to English, the user
# glanced at another window for 4 s, and coming back CKILS switched to the
# window's long-run majority, Hebrew, over what was typed seconds before.
# The language of the last word typed here, if that was this recent, wins.
TYPED_RECENT_SECONDS = 120

# The user's question, 2026-11-02: "I feel I switch by hand a lot more than
# before." The overrides table can't answer it — a switch right after arriving
# counts as carry-over and is never recorded there. This counts every
# Alt+Shift the user presses (CKILS's own presses are injected and never reach
# here), per hour and app — by the hour, so two versions run on the same day
# can be told apart (2026-11-02). PRIVACY: a number per app, nothing typed.
MANUAL_SWITCH_HOURS_KEPT = 60 * 24
_ALT_VKS = {VK_MENU, 0xA4, 0xA5}  # Alt, left Alt, right Alt
_SHIFT_VKS = {win32con.VK_SHIFT, win32con.VK_LSHIFT, win32con.VK_RSHIFT}
_manual_switch_lock = threading.Lock()
_manual_switch_file = None  # set at start; None = counting only in memory (tests)
_manual_switches = {}  # "YYYY-MM-DD HH" -> {exe name -> presses}
_previous_vk = None


def is_language_hotkey(vk_code, shift_pressed, alt_held, previous_vk):
    """True for the key that completes Alt+Shift — not a held key repeating."""
    if vk_code == previous_vk:
        return False
    return (vk_code in _SHIFT_VKS and alt_held) or (vk_code in _ALT_VKS and shift_pressed)


def note_manual_switch(exe_name, hour=None):
    hour = hour or time.strftime("%Y-%m-%d %H")
    with _manual_switch_lock:
        counts = _manual_switches.setdefault(hour, {})
        counts[exe_name] = counts.get(exe_name, 0) + 1
        for old in sorted(_manual_switches)[:-MANUAL_SWITCH_HOURS_KEPT]:
            del _manual_switches[old]
        if _manual_switch_file is None:
            return
        try:
            with open(_manual_switch_file, "w", encoding="utf-8") as f:
                json.dump(_manual_switches, f, ensure_ascii=False, indent=1)
        except OSError:
            pass


def _load_manual_switches(path):
    global _manual_switch_file
    _manual_switch_file = path
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            _manual_switches.update({d: c for d, c in data.items() if isinstance(c, dict)})
    except (OSError, ValueError):
        pass
_typed_last = {}  # (hwnd, title) -> (time, language) of the last finished word

# Found live 2026-10-23 07:25: a Hebrew Google search typed in a new tab
# opened the results page — a new title, so nothing was known about it. Words
# typed under the previous title in the window, just before an Enter, carry
# over to the page that Enter opened (only to a page with no record of its
# own). Language names and times only, memory only.
PAGE_OPENED_BY_TYPING_SECONDS = 10   # the title must change this soon after Enter
CARRIED_WORDS_SECONDS = 60           # the words typed this long before Enter
_recent_typed_words = {}  # hwnd -> deque of (time, title, language)
_last_enter = {}          # hwnd -> time of the last Enter typed there
_seen_title = {}          # hwnd -> the title last seen by note_title

# Found live 2026-10-18: WhatsApp's tab title carries an unread counter —
# "(8) WhatsApp Business" became "(6) ..." while the user stayed in the same
# chat. Both per-window records ignore that counter and the direction marks
# Chrome wraps titles in (same rule as rule_engine's _window_title_key; kept
# separate to avoid a circular import).
_TITLE_COUNTER = re.compile(r"^\(\d+\)\s*")
_DIRECTION_MARKS = re.compile("[\u200e\u200f\u202a-\u202e]")


def _title_key(title):
    """The window title without an unread counter or direction marks."""
    return _TITLE_COUNTER.sub("", _DIRECTION_MARKS.sub("", title or "").strip())


# The record survives a CKILS restart (2026-10-21): saved next to CKILS as
# (hwnd, title FINGERPRINT, language names) — never a readable title or a
# word. Only the running CKILS reads or writes it: start() sets the path, so
# the tests never touch the file. After a restart a window claims its old
# record by fingerprint; windows that no longer exist are dropped on load.
_TYPED_FILE = None
_restored = {}           # (hwnd, title fingerprint) -> deque, from the last run, until claimed
_typed_dirty = False
_typed_saved_at = 0.0
_typed_save_lock = threading.Lock()
TYPED_SAVE_EVERY_SECONDS = 60


# Typing areas (2026-10-21, the user's call): one window can hold places
# typed in different languages — VS Code's code editor (English) and its chat
# box (often Hebrew) are one window to Windows, but UI Automation tells them
# apart (diagnose_vscode_focus.py: class native-edit-context vs
# messageInput_*). rule_engine's area watcher keeps focus_area current; each
# finished word is also counted for the area it was typed in. Memory only.
focus_area = {}       # hwnd -> the focused typing area ("EditControl:<class>"), or None
_typed_by_area = {}   # (hwnd, title key, area) -> deque of language names


def _leader(words):
    """The language with at least TYPED_MIN_SHARE of at least TYPED_MIN_WORDS words, or None."""
    if len(words) < TYPED_MIN_WORDS:
        return None
    hebrew = words.count("hebrew")
    leader, count = ("hebrew", hebrew) if hebrew * 2 > len(words) else ("english", len(words) - hebrew)
    return leader if count / len(words) >= TYPED_MIN_SHARE else None


def typed_language_in_area(hwnd, title, area):
    """The language the user has mostly typed in this area of this window."""
    with _typed_lock:
        # Keyed by the full title, as in the GitHub version. Measured 2026-11-08:
        # keying by the site ("Claude - Google Chrome") shared one area's
        # language across every chat and page of a site, and it switched wrongly.
        words = list(_typed_by_area.get((hwnd, _title_key(title), area), ()))
    return _leader(words)


def _title_fingerprint(title):
    return hashlib.sha256(_title_key(title).encode("utf-8")).hexdigest()[:16]


def _restore_typed_languages(path, is_window):
    """Loads the saved record; keeps only windows that still exist. Any
    entry of the wrong shape is skipped (found by /code-review 2026-10-21:
    a malformed file used to raise inside start() and leave Tier 4 off)."""
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        windows = saved.get("windows", []) if isinstance(saved, dict) else []
    except Exception:
        return
    with _typed_lock:
        for entry in windows if isinstance(windows, list) else []:
            try:
                hwnd, fingerprint, languages = entry
                if not (isinstance(hwnd, int) and isinstance(fingerprint, str) and isinstance(languages, list)):
                    continue
                if is_window(hwnd):
                    _restored[(hwnd, fingerprint)] = collections.deque(
                        [x for x in languages if x in ("hebrew", "english")], maxlen=TYPED_WORDS_KEPT)
            except Exception:
                continue


def _save_typed_languages(force=False):
    """Writes the record at most once a minute; a failure only loses it."""
    global _typed_dirty, _typed_saved_at
    with _typed_save_lock:  # the consumer and the poll thread both save: one at a time
        if _TYPED_FILE is None or not _typed_dirty or (
                not force and time.time() - _typed_saved_at < TYPED_SAVE_EVERY_SECONDS):
            return
        with _typed_lock:
            windows = {(hwnd, _title_fingerprint(title)): list(words)
                       for (hwnd, title), words in _typed_languages.items()}
            for key, words in _restored.items():
                windows.setdefault(key, list(words))
            _typed_dirty = False
        _typed_saved_at = time.time()
        try:
            tmp = _TYPED_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"windows": [[h, fp, w] for (h, fp), w in windows.items()]}, f)
            skip_logger.os.replace(tmp, _TYPED_FILE)
        except Exception:
            pass


def _note_typed_word(state, thread_id, title, current_hkl, fired):
    """A word just ended: record which language it was meant in. A word that
    switched the layout was meant in the other language; a word only marked
    as suspicious is left out (not sure either way); any other word of 2+
    letters counts for the layout it was typed in."""
    if state.letter_count < 2 or (state.word_flag is not None and not fired):
        return
    meant_hebrew = (current_hkl == HEBREW_HKL_VALUE) != fired
    hwnd = _foreground_hwnd_for(thread_id)
    if hwnd is None:
        return
    global _typed_dirty
    with _typed_lock:
        key = (hwnd, _title_key(title))
        if key not in _typed_languages and _restored:
            claimed = _restored.pop((hwnd, _title_fingerprint(title)), None)
            if claimed is not None:
                _typed_languages[key] = claimed
        words = _typed_languages.setdefault(key, collections.deque(maxlen=TYPED_WORDS_KEPT))
        language = "hebrew" if meant_hebrew else "english"
        words.append(language)
        now = time.time()
        _typed_last[key] = (now, language)
        _recent_typed_words.setdefault(hwnd, collections.deque(maxlen=30)).append((now, key[1], language))
        area = focus_area.get(hwnd)
        if area:
            _typed_by_area.setdefault((hwnd, _title_key(title), area),
                                      collections.deque(maxlen=TYPED_WORDS_KEPT)).append(
                "hebrew" if meant_hebrew else "english")
        _typed_dirty = True
    _save_typed_languages()


def typed_language(hwnd, title, now=None):
    """The language of the last word typed in this window if that was within
    TYPED_RECENT_SECONDS; otherwise the language the user has mostly typed
    here; None if there's too little typing or no clear leader."""
    now = time.time() if now is None else now
    with _typed_lock:
        key = (hwnd, _title_key(title))
        last = _typed_last.get(key)
        if last is not None and now - last[0] < TYPED_RECENT_SECONDS:
            return last[1]
        words = list(_typed_languages.get(key, ()))
        if not words and _restored:
            words = list(_restored.get((hwnd, _title_fingerprint(title)), ()))
    return _leader(words)


def typed_language_is_recent(hwnd, title, now=None):
    """True if a word was typed in this window within TYPED_RECENT_SECONDS."""
    now = time.time() if now is None else now
    with _typed_lock:
        last = _typed_last.get((hwnd, _title_key(title)))
    return last is not None and now - last[0] < TYPED_RECENT_SECONDS


def note_enter(hwnd, now=None):
    """Enter was typed in this window: a page it opens may inherit the typing."""
    _last_enter[hwnd] = time.time() if now is None else now


def note_title(hwnd, title, now=None):
    """Called for the focused window on every poll. When its title changes
    within PAGE_OPENED_BY_TYPING_SECONDS of an Enter, and the new page has no
    record of its own, the words typed under the previous title just before
    that Enter become the new page's record. Carried once per Enter."""
    global _typed_dirty
    now = time.time() if now is None else now
    key = _title_key(title)
    with _typed_lock:
        previous = _seen_title.get(hwnd)
        _seen_title[hwnd] = key
        if previous is None or previous == key:
            return
        enter = _last_enter.pop(hwnd, None)
        if enter is None or now - enter > PAGE_OPENED_BY_TYPING_SECONDS:
            return
        if (hwnd, key) in _typed_languages or (hwnd, _title_fingerprint(title)) in _restored:
            return
        carried = [(t, language) for t, k, language in _recent_typed_words.get(hwnd, ())
                   if k == previous and 0 <= enter - t <= CARRIED_WORDS_SECONDS]
        if not carried:
            return
        _typed_languages[(hwnd, key)] = collections.deque(
            (language for _, language in carried), maxlen=TYPED_WORDS_KEPT)
        _typed_last[(hwnd, key)] = carried[-1]
        _typed_dirty = True


def forget_closed_windows(is_window):
    """Drops the record of every window that no longer exists. Moving focus
    away never does this — only the window actually closing."""
    global _typed_dirty
    with _typed_lock:
        for record in (_typed_languages, _restored, _typed_by_area, _typed_last):
            for key in [k for k in record if not is_window(k[0])]:
                del record[key]
                _typed_dirty = True
        for record in (_recent_typed_words, _last_enter, _seen_title):
            for hwnd in [h for h in record if not is_window(h)]:
                del record[hwnd]
    _save_typed_languages()


def typed_recently(thread_id, title, seconds):
    """True if a key was typed in this exact window within `seconds`. Keyed
    by title too, since browser tabs share one thread: typing in one tab
    mustn't hold Tier 3 off a tab you just moved to."""
    return time.time() - _last_typed.get((thread_id, _title_key(title)), 0) < seconds


_detection_checked = {"at": 0.0, "on": True}


def _detection_enabled():
    """True while enable_gibberish_detection.on still exists — checked at
    most every 2 s. Found by /code-review 2026-10-21: the file was read only
    at start, so deleting it (as the guide says) didn't stop the watching."""
    now = time.time()
    if now - _detection_checked["at"] >= 2.0:
        try:
            _detection_checked["on"] = skip_logger.os.path.exists(
                skip_logger.os.path.join(skip_logger._persistent_dir(), _ENABLE_FLAG_FILENAME))
        except Exception:
            _detection_checked["on"] = False
        _detection_checked["at"] = now
    return _detection_checked["on"]


def active():
    """Tier 4 is really on: started, its hook still installed (not removed
    by the panic trigger), and its opt-in file still there."""
    return _started and _hook_handle is not None and _detection_enabled()


def _consumer_loop():
    """Pulls queued key events and runs the real analysis — everything the
    hook callback itself deliberately avoids doing. One _PerThreadState per
    call, since this runs in its own dedicated thread.
    """
    global _previous_vk
    state = _PerThreadState()
    last_thread_id = None
    try:
        # UI Automation (the password check) needs COM set up on THIS thread —
        # found by /code-review 2026-10-21: it never was, so the check failed.
        auto.InitializeUIAutomationInCurrentThread()
    except Exception:
        pass
    while True:
        item = _event_queue.get()
        vk_code, scan_code, shift_pressed, ctrl_held, alt_held = item[:5]
        pressed_at = item[5] if len(item) > 5 else None
        try:
            # Real bug found live, 2026-09-25: keyboard layout is tracked PER
            # THREAD in Windows (the same fact rule_engine.py is built around
            # throughout) — GetKeyboardLayout(0) asks for THIS thread's own
            # layout (the consumer thread itself, which never has a real user
            # typing into it), not the layout of whatever window the user is
            # actually focused on. That silently judged every keystroke
            # against the wrong layout regardless of what was really active,
            # which is why even a guaranteed catch (a Hebrew final-form
            # letter not at the end of a word) never fired. Fixed by looking
            # up the REAL foreground window's thread first, same as
            # rule_engine.py already does everywhere else, and using THAT
            # thread's layout instead of this thread's own.
            try:
                exe_name, title, thread_id = _current_window_identity()
                current_hkl = win32api.GetKeyboardLayout(thread_id) & 0xFFFFFFFF
            except Exception:
                continue  # the focused window vanished mid-keystroke — skip this one event

            last_thread_id = _reset_on_focus_change(state, thread_id, last_thread_id)
            if is_language_hotkey(vk_code, shift_pressed, alt_held, _previous_vk):
                note_manual_switch(exe_name)
                if _manual_switch_callback is not None:
                    try:
                        _manual_switch_callback(thread_id)
                    except Exception:
                        pass
            _previous_vk = vk_code
            if pressed_at is not None and time.monotonic() - pressed_at > STALE_KEY_SECONDS:
                state.reset()  # the word it belonged to can't be judged any more
                _note_stall(skip_logger.REASON_KEYSTROKE_BACKLOG,
                            f"{time.monotonic() - pressed_at:.1f} s late")
                continue
            if not (ctrl_held or alt_held) and vk_code not in _MODIFIER_ONLY_VKS:
                _last_typed[(thread_id, _title_key(title))] = time.time()

            caps_lock_on = bool(win32api.GetKeyState(win32con.VK_CAPITAL) & 0x0001)
            # Normalize to this module's signed HKL constants for comparison —
            # see layout_remap.py's own note on the same sign-representation gap.
            if current_hkl == (ENGLISH_HKL_VALUE & 0xFFFFFFFF):
                current_hkl = ENGLISH_HKL_VALUE
            elif current_hkl == (HEBREW_HKL_VALUE & 0xFFFFFFFF):
                current_hkl = HEBREW_HKL_VALUE
            else:
                continue  # neither layout we know about (e.g. a third installed layout) — nothing to judge

            if not _detection_enabled():
                state.reset()  # opt-in file deleted: stop analysing at once, keep nothing
                continue
            if _is_password_field_focused():
                state.reset()
                continue

            # Phase 2 decisions happen BEFORE process_key_event, which ends the
            # word (and with it this word's letters and flag) on a non-letter.
            # Ctrl/Alt combos are shortcuts, never a word end;
            # process_key_event cancels everything for those.
            if not (ctrl_held or alt_held) and vk_code not in _MODIFIER_ONLY_VKS:
                _handle_word_end(state, vk_code, shift_pressed, current_hkl, thread_id, exe_name, title)
                if vk_code == win32con.VK_RETURN:
                    enter_hwnd = _foreground_hwnd_for(thread_id)
                    if enter_hwnd is not None:
                        note_enter(enter_hwnd)

            result = process_key_event(vk_code, scan_code, state, current_hkl, ctrl_held, alt_held,
                                       shift_pressed, caps_lock_on)
            if result is not None:
                # PRIVACY: only counts and language names ever reach the log —
                # never the characters that were actually typed.
                skip_logger.log_skip(
                    exe_name, title, thread_id, skip_logger.REASON_GIBBERISH_SUSPECTED,
                    f"{result['current_language']}->{result['other_language']} len={result['length']}")
                state.word_flag = ENGLISH_HKL_VALUE if current_hkl == HEBREW_HKL_VALUE else HEBREW_HKL_VALUE

            target_hkl = autocorrect_target(result, current_hkl)
            if target_hkl is not None:
                state.pending_correction = (target_hkl, result["length"])  # fires when this word ends
        except Exception:
            continue  # one bad event must never take down the whole consumer thread


def _handle_word_end(state, vk_code, shift_pressed, current_hkl, thread_id, exe_name, title):
    """Runs for every non-modifier key outside a shortcut, before the key is
    added to (or ends) the word. Three ways a word can trigger a switch when
    it ends, checked in order, at most one switch per word end:
      1. a word that qualified at 5 keys (pending_correction);
      2. the word-end rule — Hebrew never ends in a regular מ/נ/צ/כ;
      3. the second-word rule — this word was flagged and so was one of the
         two words before it, in the same direction (user's call, 2026-10-15:
         catches runs of short wrong-layout words like "and good with").
    Before 3, a word no rule flagged gets the letter model (letter_model.py):
    a strong score switches on its own, a weaker one only flags the word
    for the second-word rule.
    A non-letter that isn't a word end (Backspace, arrows, Delete, a plain
    digit) means the user is editing: everything pending is cancelled."""
    fired = False
    pending = state.pending_correction
    if pending is not None and ends_word(vk_code, pending[0], shift_pressed):
        state.pending_correction = None
        _fire_autocorrect(thread_id, exe_name, title, current_hkl, pending[0], pending[1])
        fired = True

    other_hkl = ENGLISH_HKL_VALUE if current_hkl == HEBREW_HKL_VALUE else HEBREW_HKL_VALUE
    if (layout_remap.is_letter_key(vk_code, current_hkl, shift_pressed)
            or layout_remap.is_letter_key(vk_code, other_hkl, shift_pressed)):
        return  # still inside a word

    # The English-layout checks (Hebrew typed on English) also run when the
    # word ends with punctuation. Found live 2026-10-18: "fcr'" — כבר followed
    # by the Hebrew comma, which is the ' key on the English layout — was never
    # checked, since only space/Enter/Tab ran them; "fcr" has no vowel and
    # would have switched there. The Hebrew-layout rule keeps space/Enter/Tab
    # only (an apostrophe or quote ends Hebrew abbreviations: מס', מנכ"ל).
    english_end = current_hkl == ENGLISH_HKL_VALUE and is_word_end_key(vk_code, shift_pressed)
    on_purpose = english_mid_hebrew(state, current_hkl)
    if on_purpose and is_word_end_key(vk_code, shift_pressed):
        skip_logger.log_skip(exe_name, title, thread_id, skip_logger.REASON_ENGLISH_MID_HEBREW,
                             f"len={state.letter_keys}")
    # 2026-10-21: on the Hebrew layout the letter model also judges a word that
    # ends in punctuation ("what?" typed on Hebrew) — except the quote key,
    # which ends Hebrew acronyms (נדל"ן); the word-end rule itself stays
    # space/Enter/Tab only (word_end_check is called for those alone).
    hebrew_punct_end = (current_hkl == HEBREW_HKL_VALUE and is_word_end_key(vk_code, shift_pressed)
                        and vk_code != layout_remap.VK_OEM_7)
    if not fired and not on_purpose and (vk_code in _WORD_END_RULE_VKS or english_end or hebrew_punct_end):
        end_result = word_end_check(state, current_hkl) if vk_code in _WORD_END_RULE_VKS else None
        if end_result is not None:
            skip_logger.log_skip(
                exe_name, title, thread_id, skip_logger.REASON_GIBBERISH_SUSPECTED,
                f"hebrew->english len={end_result['length']} word-end")
            state.word_flag = ENGLISH_HKL_VALUE
            _fire_autocorrect(thread_id, exe_name, title, current_hkl, ENGLISH_HKL_VALUE, end_result["length"])
            fired = True
        en_result = english_word_end_check(state, current_hkl)
        if not fired and en_result is not None:
            skip_logger.log_skip(
                exe_name, title, thread_id, skip_logger.REASON_GIBBERISH_SUSPECTED,
                f"english->hebrew len={en_result['length']} word-end")
            state.word_flag = HEBREW_HKL_VALUE
            if ENGLISH_WORD_END_SWITCHES_ALONE:
                _fire_autocorrect(thread_id, exe_name, title, current_hkl, HEBREW_HKL_VALUE, en_result["length"])
                fired = True
        lm_result = None if fired else letter_model_check(state, current_hkl)
        if lm_result is not None:
            target = HEBREW_HKL_VALUE if lm_result["other_language"] == "hebrew" else ENGLISH_HKL_VALUE
            # Two independent signals agreeing switch at once (found live
            # 2026-10-15: "ok," typed on Hebrew is םלת — the rules flagged the
            # final ם mid-word, the model preferred "ok", yet nothing switched
            # until the 5th word, because a short flagged word only counted
            # toward the second-word rule and skipped the model).
            agrees = state.word_flag == target
            skip_logger.log_skip(
                exe_name, title, thread_id, skip_logger.REASON_GIBBERISH_SUSPECTED,
                f"{lm_result['current_language']}->{lm_result['other_language']} len={lm_result['length']} "
                f"letter-model{' + rule' if agrees else '' if lm_result['switch'] else ' mark'}")
            if state.word_flag is None:
                state.word_flag = target
            if lm_result["switch"] or agrees:
                _fire_autocorrect(thread_id, exe_name, title, current_hkl, target, lm_result["length"])
                fired = True

    flag = state.word_flag or state.carried_flag
    state.carried_flag = None
    if flag is not None and continues_word(vk_code, flag, shift_pressed):
        # "don't" on the Hebrew layout: the apostrophe splits the buffer's word,
        # but for English it's inside the word. Carry this part's flag to the
        # word's real end instead of losing it (found live, 2026-10-15).
        state.carried_flag = flag
        return
    if flag is not None and ends_word(vk_code, flag, shift_pressed):
        if not fired and flag in state.recent_word_flags:
            _fire_autocorrect(thread_id, exe_name, title, current_hkl, flag, state.letter_count)
            fired = True
        state.recent_word_flags.append(flag)
        _note_typed_word(state, thread_id, title, current_hkl, fired)
    elif is_word_end_key(vk_code, shift_pressed):
        state.recent_word_flags.append(None)
        _note_typed_word(state, thread_id, title, current_hkl, fired)
    elif not (state.pending_correction and continues_word(vk_code, state.pending_correction[0], shift_pressed)):
        state.reset()  # an edit key: the user is changing the text, not ending a word
        return
    if fired:
        state.recent_word_flags.clear()  # the layout just changed: count from scratch


def _fire_autocorrect(thread_id, exe_name, title, from_hkl, target_hkl, word_length):
    """Hands a ready correction to rule_engine — only if Phase 2's on/off
    file is present right now and focus is still on the window the word was
    typed in. Never raises."""
    try:
        if from_hkl == target_hkl:
            # Found by /code-review 2026-10-14: the layout already changed
            # since the word qualified (Tier 3, or the user's own click on the
            # language bar). "Correcting" it would log a fake correction and
            # make Tier 3 stand down for the rest of the visit.
            return
        if _autocorrect_callback is None or not _autocorrect_enabled():
            return
        hwnd = _foreground_hwnd_for(thread_id)
        if hwnd is not None:
            _autocorrect_callback(hwnd, thread_id, exe_name, title, from_hkl, target_hkl, word_length)
    except Exception:
        pass


def _foreground_hwnd_for(thread_id):
    """The current foreground window's hwnd, but only if it still belongs to
    thread_id — the window this keystroke was actually judged against.
    Events are processed slightly after they happen; if focus moved on in
    between, correcting whatever is focused NOW would switch the wrong
    window. Returns None in that case.
    """
    import win32gui
    import input_window
    try:
        hwnd = win32gui.GetForegroundWindow()
        fg_thread, _ = input_window.thread_and_pid(hwnd)
        return hwnd if fg_thread == thread_id else None
    except Exception:
        return None


def check_panic_trigger_once():
    """Checks, once, whether PANIC_TRIGGER_FILENAME exists next to CKILS. If
    it does: removes the live keyboard hook (Tiers 1-3 are untouched — this
    only ever affects Tier 4), deletes the trigger file, and returns True.
    Returns False if the file wasn't there, or if there's no hook to remove
    yet (checked separately from _started so this is safe to call at any
    point). Never raises — a failure here must not be able to crash the
    watcher thread that calls this in a loop.
    """
    global _hook_handle
    try:
        trigger_path = skip_logger.os.path.join(skip_logger._persistent_dir(), PANIC_TRIGGER_FILENAME)
        if not skip_logger.os.path.exists(trigger_path):
            return False
        if _hook_handle is not None:
            user32.UnhookWindowsHookEx(_hook_handle)
            _hook_handle = None
        try:
            skip_logger.os.remove(trigger_path)
        except Exception:
            pass
        print("  [keyboard_hook] Tier 4 disabled live via panic trigger — CKILS itself keeps running")
        return True
    except Exception:
        return False


def _panic_watcher_loop():
    """Calls check_panic_trigger_once() every PANIC_CHECK_INTERVAL_SECONDS,
    forever — one-shot in effect, since once the hook is removed there's
    nothing left to disable, but this keeps running harmlessly for the rest
    of the session rather than needing its own shutdown signal.
    """
    while True:
        time.sleep(PANIC_CHECK_INTERVAL_SECONDS)
        check_panic_trigger_once()


def _current_window_identity():
    """Returns (exe_name, title, thread_id) for the currently focused
    window — same shape as rule_engine.py's own lookups, kept separate here
    to avoid a circular import.
    """
    import psutil
    import win32gui
    import input_window
    hwnd = win32gui.GetForegroundWindow()
    title = win32gui.GetWindowText(hwnd)
    thread_id, pid = input_window.thread_and_pid(hwnd)  # a Store app's own typing thread
    if pid not in _exe_by_pid:  # one process lookup per program, not per key
        if len(_exe_by_pid) > 500:
            _exe_by_pid.clear()
        _exe_by_pid[pid] = psutil.Process(pid).name()
    return _exe_by_pid[pid], title, thread_id


_exe_by_pid = {}


_ENABLE_FLAG_FILENAME = "enable_gibberish_detection.on"


def start(english_hkl, hebrew_hkl, on_autocorrect=None, on_manual_switch=None):
    """Starts Tier 4 — OFF BY DEFAULT. Requires an explicit opt-in file
    (_ENABLE_FLAG_FILENAME) next to CKILS, the inverse of skip_logger's
    kill-switch: this feature watches keystrokes, so it must be deliberately
    turned ON, never silently active. Registers the real OS hook and starts
    the consumer thread; never raises. on_autocorrect (Phase 2) is
    rule_engine.apply_tier4_correction — only ever called while
    _AUTOCORRECT_FLAG_FILENAME also exists (checked live).
    """
    global _started, ENGLISH_HKL_VALUE, HEBREW_HKL_VALUE, _autocorrect_callback, _TYPED_FILE, _manual_switch_callback
    try:
        if _started:
            return
        if not skip_logger.os.path.exists(
                skip_logger.os.path.join(skip_logger._persistent_dir(), _ENABLE_FLAG_FILENAME)):
            print(f"  [keyboard_hook] not started: opt-in file {_ENABLE_FLAG_FILENAME} not present")
            return
        ENGLISH_HKL_VALUE, HEBREW_HKL_VALUE = english_hkl, hebrew_hkl
        _autocorrect_callback = on_autocorrect
        _manual_switch_callback = on_manual_switch
        _started = True
        # Load the letter model now, not at the first word end of the
        # session — parsing it there would hold up typing (/code-review).
        letter_model.models()
        import win32gui
        _TYPED_FILE = skip_logger.os.path.join(skip_logger._persistent_dir(), "typed_languages.json")
        _restore_typed_languages(_TYPED_FILE, win32gui.IsWindow)
        _load_manual_switches(skip_logger.os.path.join(skip_logger._persistent_dir(), "manual_switches.json"))
        threading.Thread(target=_consumer_loop, daemon=True).start()

        def _run_hook():
            """Registers the real WH_KEYBOARD_LL hook and pumps messages
            forever — WH_KEYBOARD_LL requires a live message loop on the
            thread that installed it, so this runs on its own dedicated
            thread rather than sharing rule_engine.py's own PumpMessages().
            """
            global _hook_callback_ref, _hook_handle
            # Kept as a module-level global, not a local — a ctypes callback
            # object must stay alive for as long as Windows might call it;
            # storing it only as a local here would be relying on this one
            # stack frame never unwinding, which PumpMessages() blocking
            # forever happens to guarantee, but a module-level reference
            # removes any doubt rather than depending on that.
            _hook_callback_ref = _HOOK_CALLBACK_TYPE(_hook_proc)
            hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, _hook_callback_ref, None, 0)
            if not hook:
                print("  [keyboard_hook] failed to install the low-level keyboard hook")
                return
            _hook_handle = hook  # exposed module-level so check_panic_trigger_once() can remove it live
            import win32gui
            win32gui.PumpMessages()
        threading.Thread(target=_run_hook, daemon=True).start()
        threading.Thread(target=_panic_watcher_loop, daemon=True).start()
        print(f"  [keyboard_hook] Tier 4 active — auto-correction "
              f"{'ON' if _autocorrect_enabled() else 'OFF (log-only)'} via {_AUTOCORRECT_FLAG_FILENAME}; "
              f"create {PANIC_TRIGGER_FILENAME} next to CKILS.exe to disable Tier 4 live, no restart needed")
    except Exception as e:
        print(f"  [keyboard_hook] failed to start: {e}")
