"""Regression tests, one per real bug found and fixed live. Standard library
unittest only (no pytest dependency) — run with: python test_regressions.py

Per the team's own practice going forward: every future bug fix should add a
test here reproducing the exact failure that was found, not a synthetic
approximation of it. importing rule_engine is safe for testing because its
hook-setup / message-loop code is guarded by `if __name__ == "__main__":` —
see that guard's own comment for why.
"""
import base64
import collections
import ctypes
import datetime
import hashlib
import io
import zipfile
import json
import os
import queue
import shutil
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

import rule_engine
import decision_logger
import skip_logger
import gibberish_detector
import layout_remap
import keyboard_hook
import interface_text

# The tests must never write the real learned file: point it at a temporary
# folder for the whole run, starting empty.
interface_text.FILE = os.path.join(tempfile.mkdtemp(prefix="ckils_tests_"), "interface_text.json")
interface_text._data.clear()

# Found 2026-10-19: Tier 4 can now press the user's language hotkey (in Chrome
# and Edge). No test may ever press a real key on the machine running it —
# tests that check the key presses patch this with their own recorder.
rule_engine.win32api.keybd_event = lambda *args, **kwargs: None


class PlaceholderRejectionTests(unittest.TestCase):
    """Real bug: an app's own empty-compose-box placeholder read as if it were
    real typed content, confidently forcing the wrong language. Confirmed for
    WhatsApp ("Type a message") on 2026-09-0x and Claude.ai ("Write your
    prompt to Claude") on 2026-09-13 — same fix, different apps."""

    def test_whatsapp_placeholder_rejected(self):
        """Whatsapp placeholder rejected."""
        self.assertFalse(
            rule_engine._looks_like_real_content("Type a message", title="WhatsApp"))

    def test_whatsapp_placeholder_with_contact_name_rejected(self):
        """Whatsapp placeholder with contact name rejected."""
        self.assertFalse(
            rule_engine._looks_like_real_content(
                "Type a message to Ron Katz", title="WhatsApp"))

    def test_whatsapp_contact_search_placeholder_rejected(self):
        """Whatsapp contact search placeholder rejected."""
        # Real bug (2026-09-16): a THIRD, distinct WhatsApp placeholder (the
        # contact-search box, not the message-compose box) forced English
        # back over a real Hebrew message that had just been read correctly.
        self.assertIsNotNone(
            rule_engine._rejected_as_ui_noise("Search name, number or @username"))

    def test_vscode_claude_code_placeholder_rejected(self):
        """VS Code Claude Code extension's own empty-input placeholder
        rejected."""
        # Real bug (2026-10-09), reported directly by the user ("every time
        # i come to the app, it changes to english") and confirmed live with
        # diagnose_focus.py: clicking anywhere in the chat panel refocuses
        # this same idle input box, so this placeholder was read as real
        # content almost every time the user returned to a genuinely Hebrew
        # conversation.
        self.assertFalse(
            rule_engine._looks_like_real_content(
                "Queue another message...", title="Claude Code"))

    def test_chrome_address_bar_and_google_search_box_labels_rejected(self):
        """Real bug (2026-10-14): the accessible Name of Chrome's address bar
        and of Google's search box is their Hebrew UI label, not what's typed
        — read as content, it flipped English typing to Hebrew mid-word, four
        times in 12 minutes. Exact strings from the real decision log."""
        for label in ("שורת חיפוש וכתובות אתרים", "כאן אפשר לשאול מה שרוצים"):
            self.assertFalse(rule_engine._looks_like_real_content(label, title="Google - Google Chrome"))
            self.assertIsNotNone(rule_engine._rejected_as_ui_noise(label))

    def test_claude_placeholder_rejected(self):
        """Claude placeholder rejected."""
        self.assertFalse(
            rule_engine._looks_like_real_content(
                "Write your prompt to Claude", title="Claude"))

    def test_claude_existing_conversation_placeholder_rejected(self):
        """Claude existing conversation placeholder rejected."""
        # Real bug (2026-09-14): Claude.ai's placeholder wording is DIFFERENT
        # once you're continuing an existing conversation ("Write a
        # message...") vs. starting a brand-new one ("Write your prompt to
        # Claude") — confirmed live, reached via OCR and kept flipping a real
        # Hebrew CV conversation back to English every time the box emptied.
        # The exact real capture (confidence 0.71 — above threshold — is what
        # actually flipped the real conversation back to English each time).
        self.assertIsNotNone(rule_engine._rejected_as_ui_noise("Write a message..."))

    def test_real_message_not_rejected_as_placeholder(self):
        """Real message not rejected as placeholder."""
        # A real, unrelated long message must NOT get caught by the same check.
        self.assertTrue(
            rule_engine._looks_like_real_content(
                "בטח אחי נדבר מחר על התוכנית ונסגור הכל", title="WhatsApp"))


class UiNoiseRejectionTests(unittest.TestCase):
    """Real bug: Zoom's own product-branding text ("zoom. Workplace ...") and
    WhatsApp's placeholder both reached the classifier via OCR, bypassing the
    accessible-text-only checks above, because the old code only checked
    UI_CHROME_MARKERS/PLACEHOLDER_TEXT_PREFIXES inline at one call site.
    _rejected_as_ui_noise() is that same check, extracted so it's testable
    directly instead of only reachable through a live OCR read."""

    def test_zoom_workplace_branding_rejected(self):
        """Zoom workplace branding rejected."""
        self.assertIsNotNone(
            rule_engine._rejected_as_ui_noise("zoom. Workplace communication, redefined."))

    def test_whatsapp_placeholder_rejected_via_ocr_path_too(self):
        """Whatsapp placeholder rejected via ocr path too."""
        self.assertIsNotNone(rule_engine._rejected_as_ui_noise("Type a message"))

    def test_tradingview_tagline_rejected(self):
        """Tradingview tagline rejected."""
        # Real bug found by auditing every manual override on record: this
        # exact tagline kept forcing Hebrew over real English ticker symbols.
        self.assertIsNotNone(
            rule_engine._rejected_as_ui_noise(
                "גרפי מניות, מדדים, חוזים עתידיים, מט\"ח וביטקוין בזמן-אמת ב-TradingView"))

    def test_vscode_keybinding_hint_rejected(self):
        """VS Code Claude Code extension's keybinding hint rejected, even
        with OCR noise clipping its leading letters."""
        # Real bug (2026-10-09), same investigation as the placeholder test
        # above: this hint sits right next to the input box and was read as
        # real content via OCR and accessible text alike. Matched on both the
        # clean read and the real OCR misread confirmed live ("[irl" instead
        # of "ctrl" — the leading letters clipped, the rest intact).
        self.assertIsNotNone(
            rule_engine._rejected_as_ui_noise("ctrl esc to focus or unfocus Claude"))
        self.assertIsNotNone(
            rule_engine._rejected_as_ui_noise("[irl esc to focus or unfocus Claude"))

    def test_vscode_menu_bar_rejected(self):
        """VS Code's own menu bar rejected — never something a person typed,
        in any VS Code window, in either language."""
        # Real bug (2026-10-09): CKILS's window-search fallback repeatedly
        # landed on the menu bar instead of the real chat content, confirmed
        # from the decisions log (confidence up to 0.89, applied every time).
        self.assertIsNotNone(
            rule_engine._rejected_as_ui_noise("File Edit Selection View Go Run Terminal Help"))

    def test_chrome_translate_menu_item_rejected(self):
        """Chrome's own right-click 'Translate selected text to...' menu
        item rejected, regardless of which language it offers."""
        # Real bug (2026-10-12): on an entirely English page (Microsoft's
        # careers site), selecting text surfaced this Hebrew-language menu
        # label (Hebrew because that's the OS/browser display language) as
        # if it were real page content, confirmed from the decisions log
        # (confidence 0.84, applied, forcing Hebrew over a real English page).
        self.assertIsNotNone(
            rule_engine._rejected_as_ui_noise("תרגום הטקסט שנבחר לעברית"))

    def test_vscode_claude_code_region_label_rejected(self):
        """The Claude Code extension's own accessible-text region label
        rejected — not something a person typed either."""
        # Real bug (2026-10-09): reached the classifier via the
        # accessible-text path, confirmed from the decisions log.
        self.assertIsNotNone(
            rule_engine._rejected_as_ui_noise("Claude Code conversation"))

    def test_youtube_logo_only_rejected(self):
        """Youtube logo only rejected."""
        # Real bug: OCR repeatedly read nothing but YouTube's own logo/
        # wordmark on a Hebrew-titled video, forcing English over real
        # Hebrew content. Exact real captures, including OCR artifacts.
        self.assertIsNotNone(rule_engine._rejected_as_ui_noise("YouTube“"))
        self.assertIsNotNone(rule_engine._rejected_as_ui_noise("> YouTube"))
        self.assertIsNotNone(rule_engine._rejected_as_ui_noise("YouTube"))

    def test_real_comment_mentioning_youtube_not_rejected(self):
        """Real comment mentioning youtube not rejected."""
        # Must NOT catch real content that happens to mention YouTube by name.
        self.assertIsNone(
            rule_engine._rejected_as_ui_noise("I loved this YouTube video, thanks for sharing!"))

    def test_real_content_not_rejected(self):
        """Real content not rejected."""
        self.assertIsNone(rule_engine._rejected_as_ui_noise("היי, מה קורה מחר?"))

    def test_a_two_character_ocr_read_is_rejected_as_too_short(self):
        """Real bug (2026-09-24): a 2-character OCR read (a misread icon,
        confidence 0.665 — just over threshold) flipped an English exam page,
        "Exam B - Machine Learning (Calculations)", to Hebrew mid-sentence.
        A read this short is noise regardless of how confident the model is."""
        self.assertIsNotNone(rule_engine._rejected_as_ui_noise("הם"))

    def test_direction_marks_alone_do_not_count_toward_length(self):
        """Direction marks contribute no linguistic content, so a string that
        is otherwise too short doesn't get padded past the threshold by them
        (a 4-letter word wrapped in marks is still 4 real characters)."""
        self.assertIsNotNone(rule_engine._rejected_as_ui_noise("‏שלום‎"))

    def test_a_short_real_word_is_still_rejected(self):
        """Length is judged independently of confidence or plausibility —
        even a genuine short word isn't enough evidence on its own."""
        self.assertIsNotNone(rule_engine._rejected_as_ui_noise("Hi"))

    def test_a_five_character_read_is_not_rejected_for_length(self):
        """The boundary: exactly MIN_CLASSIFIED_TEXT_LENGTH real characters passes."""
        self.assertIsNone(rule_engine._rejected_as_ui_noise("Hello"))


class MessageMetadataStrippingTests(unittest.TestCase):
    """Real bug (2026-09-11): a real, unambiguously Hebrew WhatsApp message
    was glued to English UI metadata (sender prefix + timestamp/status/action
    footer), diluting classifier confidence from ~84% Hebrew down to 56%
    English — below threshold, so nothing corrected. String shape preserved
    from the real live capture; wording changed (see PROJECT_JOURNEY.md for
    why — this is example content, not a transcript of a real conversation)."""

    def test_strips_sender_prefix_and_status_footer(self):
        """Strips sender prefix and status footer."""
        raw = "You: בטח אחי נדבר מחר על התוכנית 16:36 Delivered Open message o"
        self.assertEqual(
            rule_engine._strip_message_metadata(raw),
            "בטח אחי נדבר מחר על התוכנית")

    def test_reclassifies_correctly_after_stripping(self):
        """Reclassifies correctly after stripping."""
        raw = "You: בטח אחי נדבר מחר על התוכנית 16:36 Delivered Open message o"
        stripped = rule_engine._strip_message_metadata(raw)
        label, proba = rule_engine.predict_language(stripped)
        self.assertEqual(label, "hebrew")
        self.assertGreaterEqual(proba[label], rule_engine.CONTENT_CONFIDENCE_THRESHOLD)

    def test_strips_other_contacts_sender_prefix_and_context_menu_footer(self):
        """Strips other contacts sender prefix and context menu footer."""
        # Real bug (2026-09-16): a message from someone else (not "You")
        # wasn't stripped at all - different sender-name prefix, different
        # footer shape ("Context menu for message from <name> React").
        raw = ("Noa Levy: התכוונתי להגיע בבוקר ואז החלטתי לבוא בערב "
               "09:44 Context menu for message from Noa Levy React")
        self.assertEqual(
            rule_engine._strip_message_metadata(raw),
            "התכוונתי להגיע בבוקר ואז החלטתי לבוא בערב")

    def test_reclassifies_other_contacts_message_correctly_after_stripping(self):
        """Reclassifies other contacts message correctly after stripping."""
        raw = ("Noa Levy: התכוונתי להגיע בבוקר ואז החלטתי לבוא בערב "
               "09:44 Context menu for message from Noa Levy React")
        stripped = rule_engine._strip_message_metadata(raw)
        label, proba = rule_engine.predict_language(stripped)
        self.assertEqual(label, "hebrew")
        self.assertGreaterEqual(proba[label], rule_engine.CONTENT_CONFIDENCE_THRESHOLD)

    def test_does_not_strip_a_leading_time_as_a_sender_prefix(self):
        """Does not strip a leading time as a sender prefix."""
        # The generalized sender-prefix pattern must NOT catch a calendar
        # time range ("6:30pm...") or a URL scheme ("https://...") just
        # because they contain an early colon - both stay letters-only-free.
        raw = "6:30pm to 7pm, לאסוף חבילה מהדואר, Liran's calender, No location, September 15, 2026"
        self.assertEqual(rule_engine._strip_message_metadata(raw), raw)

    def test_does_not_strip_a_url_scheme_as_a_sender_prefix(self):
        """Does not strip a url scheme as a sender prefix."""
        raw = ("example-link-preview.example.com https://example-link-preview.example.com/ "
               "17:49 Read Open message options React Forward media")
        stripped = rule_engine._strip_message_metadata(raw)
        self.assertTrue(stripped.startswith("example-link-preview.example.com"))

    def test_leaves_unrelated_text_untouched(self):
        """Leaves unrelated text untouched."""
        # No "You:" prefix, no HH:MM+status footer — must pass through as-is.
        text = "Search or start a new chat chat-list-filters Archived Chat list"
        self.assertEqual(rule_engine._strip_message_metadata(text), text)

    def test_does_not_over_strip_a_real_link_preview_message(self):
        """Does not over strip a real link preview message."""
        # Real shape (a link-preview message, status footer, no "You:" prefix)
        # — only the trailing footer should go, the URL content must stay.
        # example.com is the reserved documentation domain (RFC 2606) —
        # deliberately not a real site, unlike the URL this was first written
        # against, which turned out to belong to an unrelated project of the
        # user's and had no business being an example in this public repo.
        raw = ("example-link-preview.example.com "
               "https://example-link-preview.example.com/ "
               "17:49 Read Open message options React Forward media")
        stripped = rule_engine._strip_message_metadata(raw)
        self.assertIn("example-link-preview.example.com", stripped)
        self.assertNotIn("Delivered", stripped)
        self.assertNotIn("Read", stripped)


class CalendarMetadataStrippingTests(unittest.TestCase):
    """Real bug (2026-09-15): Google Calendar event/task tiles glue the real,
    user-typed title to a comma-separated wrapper of English fields (time
    range, calendar's own possessive name, location, RSVP/task status, date)
    — often longer than a short Hebrew title, flipping the classification to
    English. String shapes preserved from the real live capture; wording
    changed (this is example content, not a transcript of a real calendar)."""

    def test_strips_event_tile_wrapper(self):
        """Strips event tile wrapper."""
        raw = "6:30pm to 7pm, לאסוף חבילה מהדואר, Liran's calender, No location, September 15, 2026"
        self.assertEqual(rule_engine._strip_calendar_metadata(raw), "לאסוף חבילה מהדואר")

    def test_strips_event_tile_with_rsvp_status_and_trailing_note(self):
        """Strips event tile with rsvp status and trailing note."""
        raw = ("8am to 9am, לקנות מצרכים לשבת, Liran's calender, Accepted, No location, "
               "September 11, 2026 Event is being created.")
        self.assertEqual(rule_engine._strip_calendar_metadata(raw), "לקנות מצרכים לשבת")

    def test_strips_task_tile_wrapper(self):
        """Strips task tile wrapper."""
        raw = ("task: לסיים לקרוא את הפרק הבא בספר ולהכין סיכום קצר לפני הפגישה, "
               "Not completed, September 11, 2026, 10:30am")
        self.assertEqual(
            rule_engine._strip_calendar_metadata(raw),
            "לסיים לקרוא את הפרק הבא בספר ולהכין סיכום קצר לפני הפגישה")

    def test_reclassifies_event_tile_correctly_after_stripping(self):
        """Reclassifies event tile correctly after stripping."""
        raw = "6:30pm to 7pm, לאסוף חבילה מהדואר, Liran's calender, No location, September 15, 2026"
        stripped = rule_engine._strip_calendar_metadata(raw)
        label, proba = rule_engine.predict_language(stripped)
        self.assertEqual(label, "hebrew")
        self.assertGreaterEqual(proba[label], rule_engine.CONTENT_CONFIDENCE_THRESHOLD)

    def test_leaves_unrelated_text_untouched(self):
        """Leaves unrelated text untouched."""
        text = "Search or start a new chat chat-list-filters Archived Chat list"
        self.assertEqual(rule_engine._strip_calendar_metadata(text), text)


# Fake uiautomation-style Control objects — just enough surface area
# (BoundingRectangle, GetParentControl, GetFirstChildControl,
# GetNextSiblingControl) for _find_larger_sibling_rect to walk, without
# needing a real window or the uiautomation library's live tree.
class _FakeRect:
    """A minimal stand-in for uiautomation's real rect type — just left/top/
    right/bottom plus width()/height(), enough for the code under test.
    """
    def __init__(self, left, top, right, bottom):
        """Stores the four raw edge coordinates."""
        self.left, self.top, self.right, self.bottom = left, top, right, bottom

    def width(self):
        """Returns right - left."""
        return self.right - self.left

    def height(self):
        """Returns bottom - top."""
        return self.bottom - self.top


class _FakeControl:
    """A minimal stand-in for a real uiautomation Control — just enough
    surface area (BoundingRectangle, GetParentControl, GetFirstChildControl,
    GetNextSiblingControl via _link_siblings) for the tree-walking functions
    under test to operate on, without a real window or live UI tree.
    """
    def __init__(self, rect, parent=None, name=""):
        """Builds a fake control with the given rect/parent/name and no
        children yet (append to self._children directly to add some).
        """
        self.BoundingRectangle = rect
        self.Name = name
        self._parent = parent
        self._children = []

    def GetParentControl(self):
        """Returns the parent passed at construction time, or None."""
        return self._parent

    def GetFirstChildControl(self):
        """Returns the first child added to self._children, or None."""
        return self._children[0] if self._children else None


def _link_siblings(children):
    """Wires up GetNextSiblingControl on each fake control in children so a
    caller can walk the list as a real sibling chain, ending in None.
    """
    for i, child in enumerate(children):
        child._next_sibling = children[i + 1] if i + 1 < len(children) else None

        def _get_next_sibling(self=child):
            """Returns this fake control's next sibling, or None if last."""
            return self._next_sibling

        child.GetNextSiblingControl = _get_next_sibling


class SiblingRedirectTests(unittest.TestCase):
    """Real bug (2026-09-11), diagnosed with diagnose_zoom_tree.py: Zoom's chat
    panel puts GetFocusedControl() on a short header pane (~66px) that sits as
    a sibling right above the real ~925px chat body, which Zoom draws as
    pixels with no accessible Name — OCR was reading the header every time,
    not the conversation. Reproduces that exact tree shape, plus the second,
    still-unfixed shape (a toolbar button with only other short siblings) to
    lock in that this fix correctly does nothing there instead of misfiring."""

    def test_redirects_from_header_to_large_sibling_body(self):
        """Redirects from header to large sibling body."""
        # Positive, monitor-agnostic coordinates deliberately (not the real
        # negative multi-monitor ones captured live) — _is_onscreen() depends
        # on the ACTUAL current virtual screen bounds (win32api.GetSystemMetrics
        # at import time), which varies by machine/monitor arrangement; a fixed
        # negative-coordinate rect would only be "on screen" on a matching
        # multi-monitor setup, making this test flaky across machines.
        parent = _FakeControl(rect=_FakeRect(100, 78, 700, 1069))
        header = _FakeControl(rect=_FakeRect(100, 78, 700, 144), parent=parent)  # 66px tall
        body = _FakeControl(rect=_FakeRect(100, 144, 700, 1069), parent=parent)  # 925px tall
        parent._children = [header, body]
        _link_siblings(parent._children)

        result = rule_engine._find_larger_sibling_rect(header)
        self.assertIs(result, body.BoundingRectangle)

    def test_no_redirect_when_only_small_siblings_exist(self):
        """No redirect when only small siblings exist."""
        # The "Start my video" toolbar-button case: short control, but its
        # siblings are other short toolbar buttons, not a real content pane.
        # Positive coordinates deliberately — see the note in the test above.
        parent = _FakeControl(rect=_FakeRect(0, 1003, 1320, 1076))
        buttons = [
            _FakeControl(rect=_FakeRect(12, 1003, 144, 1076), parent=parent),
            _FakeControl(rect=_FakeRect(144, 1003, 291, 1076), parent=parent),
            _FakeControl(rect=_FakeRect(382, 1003, 577, 1076), parent=parent),
        ]
        parent._children = buttons
        _link_siblings(parent._children)

        result = rule_engine._find_larger_sibling_rect(buttons[0])
        self.assertIsNone(result)

    def test_does_not_redirect_to_a_sibling_above_it(self):
        """Does not redirect to a sibling above it."""
        # A large sibling ABOVE the focused control is not "the body under the
        # header" — must not redirect to it.
        parent = _FakeControl(rect=_FakeRect(0, 0, 500, 1000))
        big_sibling_above = _FakeControl(rect=_FakeRect(0, 0, 500, 900), parent=parent)
        header = _FakeControl(rect=_FakeRect(0, 900, 500, 966), parent=parent)
        parent._children = [big_sibling_above, header]
        _link_siblings(parent._children)

        result = rule_engine._find_larger_sibling_rect(header)
        self.assertIsNone(result)


class WholeWindowSearchTests(unittest.TestCase):
    """Real bug (2026-09-16), diagnosed with diagnose_zoom_tree.py: Zoom's main
    call window can leave the focused control on a toolbar button whose
    siblings are just other toolbar buttons — no larger sibling exists, but
    the real chat pane still isn't read, because it lives in a completely
    different branch of the tree (a cousin, not a sibling, several levels
    away). Also locks in a real risk found while designing the fix: a video
    gallery and a screen-share container are BOTH large enough in the real
    tree to be false positives, and the share container is even LARGER in raw
    area than the real chat pane — only requiring the candidate to be a true
    leaf (no children at all), matching exactly how Zoom draws real pixel-
    based chat content (unlike the gallery/share panes, which both have their
    own child elements), correctly excludes both."""

    def setUp(self):
        """Remembers the real auto.ControlFromHandle so tests can patch it
        with a fake tree and this can restore it afterward.
        """
        self._orig_control_from_handle = rule_engine.auto.ControlFromHandle

    def tearDown(self):
        """Restores the real auto.ControlFromHandle patched in setUp."""
        rule_engine.auto.ControlFromHandle = self._orig_control_from_handle

    def test_finds_the_leaf_pane_even_when_larger_non_leaf_panes_exist(self):
        """Finds the leaf pane even when larger non leaf panes exist."""
        root = _FakeControl(rect=_FakeRect(0, 0, 2000, 1000))

        video_gallery = _FakeControl(rect=_FakeRect(0, 0, 200, 900), parent=root)
        video_gallery._children = [_FakeControl(rect=_FakeRect(0, 0, 200, 150), parent=video_gallery)]

        # Largest raw area of any candidate here — but has a child (a nested,
        # unrelated small element), so it must be excluded despite the size.
        share_container = _FakeControl(rect=_FakeRect(200, 0, 1200, 900), parent=root)
        share_container._children = [_FakeControl(rect=_FakeRect(200, 0, 400, 50), parent=share_container)]

        # Smaller raw area than share_container, but a true leaf — this is
        # the one that must win.
        chat_body_leaf = _FakeControl(rect=_FakeRect(1200, 0, 1700, 900), parent=root)

        root._children = [video_gallery, share_container, chat_body_leaf]
        _link_siblings(root._children)
        _link_siblings(video_gallery._children)
        _link_siblings(share_container._children)

        rule_engine.auto.ControlFromHandle = lambda hwnd: root

        result = rule_engine._find_largest_leaf_pane_in_window(hwnd=12345)
        self.assertIs(result, chat_body_leaf.BoundingRectangle)

    def test_returns_none_when_nothing_qualifies(self):
        """Returns none when nothing qualifies."""
        root = _FakeControl(rect=_FakeRect(0, 0, 500, 500))
        small = _FakeControl(rect=_FakeRect(0, 0, 100, 100), parent=root)
        root._children = [small]
        _link_siblings(root._children)

        rule_engine.auto.ControlFromHandle = lambda hwnd: root

        result = rule_engine._find_largest_leaf_pane_in_window(hwnd=12345)
        self.assertIsNone(result)

    def test_rejects_a_leaf_that_spans_the_entire_window(self):
        """Rejects a leaf that spans the entire window."""
        # Real bug found live, 2026-09-17, confirmed with
        # diagnose_window_search.py against the actual live window: on a
        # Chrome/Claude.ai tab, this search picked a leaf spanning (0,0) to
        # the full window size — tab strip and bookmarks bar included —
        # because it had no UI-Automation children, while the real chat
        # content (which does have children) was excluded by the leaf-only
        # rule. The subsequent OCR crop then read the browser's own tab
        # strip/bookmarks bar (which happened to have Hebrew-named folders)
        # instead of the page, flipping the tab to Hebrew with nothing
        # Hebrew actually on screen. A candidate covering essentially the
        # whole window must never win — real content is always meaningfully
        # smaller than the window itself.
        root = _FakeControl(rect=_FakeRect(0, 0, 1920, 1079))

        # The exact real shape: a leaf with no children spanning (almost)
        # the entire window — must be rejected even though it's a true leaf
        # and easily the largest candidate by raw area.
        whole_window_leaf = _FakeControl(rect=_FakeRect(0, 0, 1920, 1079), parent=root)

        # Smaller than the whole-window leaf, but a real, meaningfully
        # bounded true leaf — this is the one that must win.
        real_content_leaf = _FakeControl(rect=_FakeRect(400, 180, 1900, 1000), parent=root)

        root._children = [whole_window_leaf, real_content_leaf]
        _link_siblings(root._children)

        rule_engine.auto.ControlFromHandle = lambda hwnd: root

        result = rule_engine._find_largest_leaf_pane_in_window(hwnd=12345)
        self.assertIs(result, real_content_leaf.BoundingRectangle)

    def test_still_returns_none_when_only_the_whole_window_leaf_qualifies(self):
        """Still returns none when only the whole window leaf qualifies."""
        root = _FakeControl(rect=_FakeRect(0, 0, 1920, 1079))
        whole_window_leaf = _FakeControl(rect=_FakeRect(0, 0, 1920, 1079), parent=root)
        root._children = [whole_window_leaf]
        _link_siblings(root._children)

        rule_engine.auto.ControlFromHandle = lambda hwnd: root

        result = rule_engine._find_largest_leaf_pane_in_window(hwnd=12345)
        self.assertIsNone(result)


class GoogleDocsTitleOneTimeDefaultTests(unittest.TestCase):
    """Real bug (2026-09-15): Google Docs' body text is a confirmed dead end to
    read, so the only signal decide_with_content has is the document's own
    TITLE — which never changes for the whole visit. It was being re-derived
    and re-applied every time Tier 3 ran (every focus/title event, plus the
    3-second poll thread) as if it were live content, capable of silently
    overriding real mid-typing work (e.g. an English term inside an otherwise-
    Hebrew document) the moment an unrelated focus blip reset the manual-
    override protection. Fixed to behave as a one-time default per visit,
    same spirit as the learned-defaults layers."""

    def setUp(self):
        """Clears google_docs_title_already_applied so no state leaks in
        from a previous test.
        """
        rule_engine.google_docs_title_already_applied.clear()

    def tearDown(self):
        """Clears google_docs_title_already_applied so no state leaks into
        the next test.
        """
        rule_engine.google_docs_title_already_applied.clear()

    @staticmethod
    def _fake_offscreen_doc_control():
        """Builds a fake control with the real off-screen, document-scroll-
        coordinate rect shape Google Docs is confirmed to report.
        """
        # Real captured shape: Google Docs reports its focused control's rect
        # in document-scroll coordinates, often far outside any real monitor.
        return _FakeControl(rect=_FakeRect(1076, -13318, 1921, -13292), name="")

    def test_first_read_uses_the_title_and_marks_it_applied(self):
        """First read uses the title and marks it applied."""
        hwnd = 12345
        title = "קורות חיים - לירן - Google Docs"
        with patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=hwnd), \
             patch.object(rule_engine.auto, "GetFocusedControl", return_value=self._fake_offscreen_doc_control()):
            hkl, reason = rule_engine.decide_with_content(hwnd, None, title, "chrome.exe", thread_id=999)

        self.assertEqual(hkl, rule_engine.Hebrew_HKL)
        self.assertEqual(reason["source"], "google_docs_title")
        self.assertIn(999, rule_engine.google_docs_title_already_applied)

    def test_second_read_same_visit_does_not_reassert(self):
        """Second read same visit does not reassert."""
        # Reproduces the exact real scenario: the first read applies Hebrew
        # from the title, then the poll thread re-checks a few seconds later
        # while the user's own manual English override is the current
        # fallback — this must NOT get silently overwritten back to Hebrew.
        hwnd = 12345
        title = "קורות חיים - לירן - Google Docs"
        with patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=hwnd), \
             patch.object(rule_engine.auto, "GetFocusedControl", return_value=self._fake_offscreen_doc_control()):
            rule_engine.decide_with_content(hwnd, None, title, "chrome.exe", thread_id=999)
            hkl, reason = rule_engine.decide_with_content(
                hwnd, rule_engine.English_HKL, title, "chrome.exe", thread_id=999)

        self.assertEqual(hkl, rule_engine.English_HKL)  # fallback returned untouched
        self.assertIsNone(reason)

    def test_new_visit_after_title_change_gets_a_fresh_read(self):
        """New visit after title change gets a fresh read."""
        # Switching to a DIFFERENT Google Docs tab (same shared Chrome
        # thread_id, confirmed real quirk) must still get its own one-time
        # title-derived read — this fix must not disable the mechanism
        # entirely, only stop it repeating within the same still-open
        # document. on_focus_change resets google_docs_title_already_applied
        # on any title change for a thread (see rule_engine.py) BEFORE calling
        # decide_with_content — simulated directly here since this test
        # targets decide_with_content in isolation, not the full event path.
        hwnd = 12345
        rule_engine.google_docs_title_already_applied.add(999)  # "קורות חיים" already answered
        rule_engine.google_docs_title_already_applied.discard(999)  # on_focus_change's title-change reset
        new_title = "Resume - Liran Martfel - Google Docs"
        with patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=hwnd), \
             patch.object(rule_engine.auto, "GetFocusedControl", return_value=self._fake_offscreen_doc_control()):
            hkl, reason = rule_engine.decide_with_content(hwnd, None, new_title, "chrome.exe", thread_id=999)

        self.assertEqual(hkl, rule_engine.English_HKL)
        self.assertEqual(reason["source"], "google_docs_title")
        self.assertIn(999, rule_engine.google_docs_title_already_applied)  # now marked for THIS title


class TrustHistoryTests(unittest.TestCase):
    """Real design (2026-09-08): trust must be earned from CKILS's own observed
    history for a key, never assumed from a hand-named app list. A brand-new,
    never-named fake app is used deliberately here to prove the mechanism
    itself withholds/grants trust — not a name check."""

    def test_below_minimum_samples_is_not_trusted(self):
        """Below minimum samples is not trusted."""
        self.assertIsNone(rule_engine._trust(["hebrew", "hebrew"]))

    def test_consistent_history_is_trusted(self):
        """Consistent history is trusted."""
        # 4/5 = 80% — exactly at TRUST_AGREEMENT_THRESHOLD.
        self.assertEqual(
            rule_engine._trust(["hebrew", "hebrew", "hebrew", "hebrew", "english"]), "hebrew")

    def test_inconsistent_history_is_not_trusted(self):
        """Inconsistent history is not trusted."""
        self.assertIsNone(
            rule_engine._trust(["hebrew", "english", "hebrew", "english"]))

    def test_history_of_normalizes_legacy_bare_string(self):
        """History of normalizes legacy bare string."""
        self.assertEqual(rule_engine._history_of("hebrew"), ["hebrew"])

    def test_history_of_normalizes_new_dict_shape(self):
        """History of normalizes new dict shape."""
        self.assertEqual(
            rule_engine._history_of({"history": ["hebrew", "english"]}),
            ["hebrew", "english"])

    def test_history_of_handles_missing_key(self):
        """History of handles missing key."""
        self.assertEqual(rule_engine._history_of(None), [])


class DecisionLoggerOverrideLinkTests(unittest.TestCase):
    """Real bug (2026-09-11): log_manual_override always recorded
    "preceding_auto": null, even seconds after a real auto-decision fired for
    that same window, because forget_thread() cleared it on every focus
    change to a different thread — the correct lifetime for a per-visit
    sticky value (content_decision), not for this. Fixed by removing that
    clearing entirely; this locks in that the link survives across an
    intervening focus change to a different window, which is exactly the
    real pattern that broke it (tab away, come back, then correct it)."""

    def setUp(self):
        """Redirects decision_logger's log/screenshot paths to a fresh
        temp directory, so this test never touches the real log file.
        """
        self._tmp_dir = tempfile.mkdtemp()
        self._orig_logs_dir = decision_logger.LOGS_DIR
        self._orig_screenshots_dir = decision_logger.SCREENSHOTS_DIR
        self._orig_log_file = decision_logger.LOG_FILE
        decision_logger.LOGS_DIR = self._tmp_dir
        decision_logger.SCREENSHOTS_DIR = self._tmp_dir
        decision_logger.LOG_FILE = f"{self._tmp_dir}/decisions.jsonl"
        decision_logger._last_auto_decision.clear()

    def tearDown(self):
        """Restores decision_logger's real paths and deletes the temp
        directory created in setUp.
        """
        decision_logger.LOGS_DIR = self._orig_logs_dir
        decision_logger.SCREENSHOTS_DIR = self._orig_screenshots_dir
        decision_logger.LOG_FILE = self._orig_log_file
        decision_logger._last_auto_decision.clear()
        shutil.rmtree(self._tmp_dir, ignore_errors=True)

    def test_override_links_to_preceding_auto_decision(self):
        """Override links to preceding auto decision."""
        decision_logger.log_auto_change(
            "zoom.exe", "Zoom Meeting", 6384, "english", "hebrew",
            {"mechanism": "tier3_content", "source": "ocr", "text": "x",
             "predicted_label": "hebrew", "confidence": 0.9, "screenshot_rect": None})

        decision_logger.log_manual_override("zoom.exe", "Zoom Meeting", 6384, "english")

        with open(decision_logger.LOG_FILE, encoding="utf-8") as f:
            import json
            lines = [json.loads(line) for line in f]
        override_entry = lines[-1]
        self.assertEqual(override_entry["event_type"], "manual_override")
        self.assertIsNotNone(override_entry["preceding_auto"])
        self.assertEqual(override_entry["preceding_auto"]["new_language"], "hebrew")


class PollBackoffTests(unittest.TestCase):
    """Real bug found live, 2026-09-16: the untrusted poll re-ran a full
    Tesseract OCR read on whatever window was focused every ~1.5s, forever,
    even once it had already confirmed the identical answer many times in a
    row. Confirmed directly from a live 4+ hour run: one static Chrome tab
    got re-OCR'd nonstop, ~600ms per read, over 1,300 CPU-seconds total, with
    "no change" every single time. Fixed with per-(thread_id, title) backoff:
    _poll_apply_content_correction (the poll path's wrapper around
    apply_content_correction) tracks consecutive unchanged results and, past
    a threshold, makes that exact key ineligible for re-polling for a while."""

    def setUp(self):
        """Clears the backoff state dicts so no state leaks in from a
        previous test.
        """
        rule_engine.poll_unchanged_streak.clear()
        rule_engine.poll_next_allowed.clear()

    def tearDown(self):
        """Clears the backoff state dicts so no state leaks into the next
        test.
        """
        rule_engine.poll_unchanged_streak.clear()
        rule_engine.poll_next_allowed.clear()

    def test_repeated_unchanged_results_trigger_backoff(self):
        """Repeated unchanged results trigger backoff."""
        check_key = (999, "Static Page - Google Chrome")
        with patch.object(rule_engine, "apply_content_correction", return_value=False):
            for _ in range(rule_engine.POLL_BACKOFF_STREAK_THRESHOLD):
                rule_engine._poll_apply_content_correction(
                    12345, 999, "chrome.exe", rule_engine.English_HKL,
                    "Static Page - Google Chrome", check_key)

        self.assertEqual(
            rule_engine.poll_unchanged_streak[check_key],
            rule_engine.POLL_BACKOFF_STREAK_THRESHOLD)
        self.assertIn(check_key, rule_engine.poll_next_allowed)
        self.assertGreater(rule_engine.poll_next_allowed[check_key], time.time())

    def test_below_threshold_does_not_back_off_yet(self):
        """Below threshold does not back off yet."""
        check_key = (999, "Static Page - Google Chrome")
        with patch.object(rule_engine, "apply_content_correction", return_value=False):
            for _ in range(rule_engine.POLL_BACKOFF_STREAK_THRESHOLD - 1):
                rule_engine._poll_apply_content_correction(
                    12345, 999, "chrome.exe", rule_engine.English_HKL,
                    "Static Page - Google Chrome", check_key)

        self.assertNotIn(check_key, rule_engine.poll_next_allowed)

    def test_a_real_change_resets_any_existing_backoff(self):
        """A real change resets any existing backoff."""
        # Reproduces the WhatsApp-shape case this poll exists for: a window
        # backs off after settling, then its content genuinely changes with
        # no Windows event (the poll is the only thing that ever notices) —
        # that real change must immediately clear the backoff, not extend it.
        check_key = (999, "WhatsApp Business - Google Chrome")
        rule_engine.poll_unchanged_streak[check_key] = rule_engine.POLL_BACKOFF_STREAK_THRESHOLD
        rule_engine.poll_next_allowed[check_key] = time.time() + rule_engine.POLL_BACKOFF_SECONDS

        with patch.object(rule_engine, "apply_content_correction", return_value=True):
            rule_engine._poll_apply_content_correction(
                12345, 999, "chrome.exe", rule_engine.English_HKL,
                "WhatsApp Business - Google Chrome", check_key)

        self.assertNotIn(check_key, rule_engine.poll_unchanged_streak)
        self.assertNotIn(check_key, rule_engine.poll_next_allowed)


class ManualOverrideDetectionTests(unittest.TestCase):
    """Real bug found live, 2026-09-17 (the "ping-pong" complaint): manual
    override detection lived only inside on_focus_change, which only runs on
    a genuine Windows focus/title event. Switching the language yourself with
    Alt+Shift while staying in the exact same window (no title change) fires
    no such event, so the untrusted poll's very next Tier 3 check had no idea
    an override had just happened and could silently switch it right back —
    the only way to make CKILS notice was to alt-tab away and back, forcing a
    real event. Fixed by extracting detection into
    _detect_and_record_manual_override and calling it from both the event
    path (on_focus_change) and the poll path (_poll_focused_window)."""

    def setUp(self):
        """Clears the override-tracking state dicts so no state leaks in
        from a previous test.
        """
        rule_engine.last_set.clear()
        rule_engine.last_switch_time.clear()
        rule_engine.overridden.clear()
        rule_engine.pending_override.clear()
        rule_engine.matched_this_visit.clear()
        rule_engine.reassert_attempts.clear()

    def tearDown(self):
        """Clears the override-tracking state dicts so no state leaks into
        the next test.
        """
        rule_engine.last_set.clear()
        rule_engine.last_switch_time.clear()
        rule_engine.overridden.clear()
        rule_engine.pending_override.clear()
        rule_engine.matched_this_visit.clear()
        rule_engine.reassert_attempts.clear()

    def test_nothing_to_compare_against_is_not_an_override(self):
        """Nothing to compare against is not an override."""
        result = rule_engine._detect_and_record_manual_override(999, "chrome.exe", "t", rule_engine.Hebrew_HKL)
        self.assertFalse(result)
        self.assertNotIn(999, rule_engine.overridden)

    def test_matching_actual_layout_is_not_an_override(self):
        """Matching actual layout is not an override."""
        rule_engine.last_set[999] = rule_engine.English_HKL
        rule_engine.last_switch_time[999] = time.time() - 10
        result = rule_engine._detect_and_record_manual_override(999, "chrome.exe", "t", rule_engine.English_HKL)
        self.assertFalse(result)
        self.assertNotIn(999, rule_engine.overridden)

    def test_does_not_misfire_right_after_our_own_switch(self):
        """Does not misfire right after our own switch."""
        # Within SWITCH_GRACE of CKILS's own last switch, a mismatch is just
        # the OS not having propagated it yet — not a real manual override.
        rule_engine.last_set[999] = rule_engine.English_HKL
        rule_engine.last_switch_time[999] = time.time()
        result = rule_engine._detect_and_record_manual_override(999, "chrome.exe", "t", rule_engine.Hebrew_HKL)
        self.assertFalse(result)
        self.assertNotIn(999, rule_engine.overridden)

    def test_a_single_mismatch_is_not_yet_trusted(self):
        """A single mismatch is not yet trusted."""
        # Real regression found live, 2026-09-17, right after shipping the
        # fix above: PostMessage(WM_INPUTLANGCHANGEREQUEST) is fire-and-
        # forget, so a single mismatched read shortly after a slow Tier 3
        # correction can just be Windows not having caught up yet — not a
        # real manual override. Confirmed from the real overrides table: the
        # same Code.exe thread falsely "overrode" to Hebrew four times in one
        # session while the user was only typing. A single reading must NOT
        # commit to an override.
        rule_engine.last_set[999] = rule_engine.English_HKL
        rule_engine.last_switch_time[999] = time.time() - 10  # well past the switch grace
        rule_engine.matched_this_visit.add(999)  # a real change is only judged once the layout has matched this visit
        result = rule_engine._detect_and_record_manual_override(999, "chrome.exe", "t", rule_engine.Hebrew_HKL)

        self.assertFalse(result)
        self.assertNotIn(999, rule_engine.overridden)
        self.assertIn(999, rule_engine.pending_override)  # noted, not yet trusted

    def test_a_mismatch_that_resolves_itself_is_never_trusted(self):
        """A mismatch that resolves itself is never trusted."""
        # The propagation-lag case: the first read catches Windows mid-way
        # through applying CKILS's own correction; by the next check it's
        # caught up and matches again. Must never become a committed override.
        rule_engine.last_set[999] = rule_engine.English_HKL
        rule_engine.last_switch_time[999] = time.time() - 10
        rule_engine.matched_this_visit.add(999)
        rule_engine._detect_and_record_manual_override(999, "chrome.exe", "t", rule_engine.Hebrew_HKL)

        result = rule_engine._detect_and_record_manual_override(999, "chrome.exe", "t", rule_engine.English_HKL)

        self.assertFalse(result)
        self.assertNotIn(999, rule_engine.overridden)
        self.assertNotIn(999, rule_engine.pending_override)

    def test_the_same_mismatch_confirmed_twice_is_a_real_override(self):
        """The same mismatch confirmed twice is a real override."""
        rule_engine.last_set[999] = rule_engine.English_HKL
        rule_engine.last_switch_time[999] = time.time() - 10
        rule_engine.matched_this_visit.add(999)
        rule_engine._detect_and_record_manual_override(999, "chrome.exe", "t", rule_engine.Hebrew_HKL)

        with patch.object(rule_engine, "log_override"), \
             patch.object(rule_engine, "save_learned_default"), \
             patch.object(rule_engine, "save_page_learned_default"), \
             patch.object(rule_engine.decision_logger, "log_manual_override"):
            result = rule_engine._detect_and_record_manual_override(999, "chrome.exe", "t", rule_engine.Hebrew_HKL)

        self.assertTrue(result)
        self.assertIn(999, rule_engine.overridden)
        self.assertEqual(rule_engine.last_set[999], rule_engine.Hebrew_HKL)
        self.assertNotIn(999, rule_engine.pending_override)

    def test_poll_loop_detects_a_silent_override_confirmed_over_two_ticks(self):
        """Poll loop detects a silent override confirmed over two ticks."""
        # Reproduces the exact real scenario: the user manually switches with
        # no focus/title event at all, then the SAME reading confirmed on a
        # second poll tick must record it as an override — a single tick
        # must not, and must still allow a normal correction attempt.
        rule_engine.last_set[999] = rule_engine.English_HKL
        rule_engine.last_switch_time[999] = time.time() - 10
        hwnd = 12345
        with patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=hwnd), \
             patch.object(rule_engine.win32gui, "GetWindowText", return_value="Some Title"), \
             patch.object(rule_engine.win32process, "GetWindowThreadProcessId", return_value=(999, 4321)), \
             patch.object(rule_engine.psutil, "Process") as mock_process, \
             patch.object(rule_engine.win32api, "GetKeyboardLayout",
                          side_effect=[rule_engine.English_HKL, rule_engine.Hebrew_HKL, rule_engine.Hebrew_HKL]), \
             patch.object(rule_engine, "log_override"), \
             patch.object(rule_engine, "save_learned_default"), \
             patch.object(rule_engine, "save_page_learned_default"), \
             patch.object(rule_engine.decision_logger, "log_manual_override"), \
             patch.object(rule_engine.threading, "Thread") as mock_thread, \
             patch.object(rule_engine.time, "sleep", side_effect=[None, None, None, StopIteration]):
            mock_process.return_value.name.return_value = "chrome.exe"
            with self.assertRaises(StopIteration):
                rule_engine._poll_focused_window()

        self.assertIn(999, rule_engine.overridden)
        # First tick was a normal (unconfirmed) reading and still queued a Tier 3
        # check; only the second, confirming tick should have skipped one.
        self.assertEqual(mock_thread.call_count, 1)


class CarryOverTests(unittest.TestCase):
    """Real bug found live, 2026-09-19 (and the true cause of the Sep 17 "false
    override"): Windows shares the input language across windows, so arriving
    in window B keeps the language CKILS just set in window A. CKILS compared
    that with its stale memory of B, called the mismatch a manual override,
    stopped correcting, and taught the wrong language into the learned
    defaults - while the user never switched anything by hand. Measured on the
    real log: 38 of 51 recorded "overrides" over three days equalled the
    language CKILS had last set in ANOTHER window. A real manual switch is a
    change that appears in a window whose layout CKILS has already SEEN match
    this visit; a mismatch present since arrival is carry-over.
    """

    def setUp(self):
        """Clears every piece of per-visit state and starts with no recorded posts."""
        for d in (rule_engine.last_set, rule_engine.last_switch_time, rule_engine.pending_override,
                  rule_engine.reassert_attempts, rule_engine.user_pressed_hotkey):
            d.clear()
        rule_engine.visit_started.pop(999, None)
        rule_engine.overridden.clear()
        rule_engine.matched_this_visit.clear()
        self.posts = []
        self.learned = 0
        self.override_rows = 0

    tearDown = setUp

    def _seen(self, hkl, hwnd=12345):
        """Runs one detection with every side effect mocked, tallying posts/learning/override rows."""
        with patch.object(rule_engine.win32api, "PostMessage") as post, \
             patch.object(rule_engine, "log_override") as log_row, \
             patch.object(rule_engine, "save_learned_default") as learn_app, \
             patch.object(rule_engine, "save_page_learned_default") as learn_page, \
             patch.object(rule_engine.decision_logger, "log_manual_override") as log_manual:
            result = rule_engine._detect_and_record_manual_override(999, "Code.exe", "t", hkl, hwnd)
        self.manual_logs = log_manual.call_args_list
        self.posts += post.call_args_list
        self.learned += learn_app.call_count + learn_page.call_count
        self.override_rows += log_row.call_count
        return result

    def _aged(self):
        """Marks CKILS's last post as long ago, so the switch-grace window doesn't hide the mismatch."""
        rule_engine.last_switch_time[999] = time.time() - 10

    def test_a_mismatch_present_since_arrival_is_not_an_override(self):
        """Never having matched this visit, a mismatch is carry-over: no override, no learning."""
        rule_engine.last_set[999] = rule_engine.English_HKL
        self._aged()
        result = self._seen(rule_engine.Hebrew_HKL, hwnd=None)
        self.assertFalse(result)
        self.assertNotIn(999, rule_engine.overridden)
        self.assertEqual((self.learned, self.override_rows), (0, 0))

    def test_the_users_own_press_is_an_override_at_once(self):
        """The user's call, 2026-11-25: the guess below missed a third of real
        switches. A change right after the user's own Alt+Shift is theirs —
        even seconds after arriving, even before the layout ever matched."""
        rule_engine.user_pressed_hotkey.clear()
        rule_engine.last_set[999] = rule_engine.English_HKL
        rule_engine.visit_started[999] = time.time()  # just arrived
        rule_engine.last_switch_time[999] = time.time()  # CKILS itself switched a moment ago
        rule_engine.note_user_hotkey(999)
        self.assertTrue(self._seen(rule_engine.Hebrew_HKL))
        self.assertIn(999, rule_engine.overridden)
        self.assertEqual(self.override_rows, 1)
        self.assertEqual(self.posts, [])  # never switched back
        self.assertNotIn(999, rule_engine.user_pressed_hotkey)  # used once
        self.assertTrue(self.manual_logs[0].kwargs["by_press"])  # the log says it was certain

    def test_an_old_press_is_not_proof(self):
        rule_engine.user_pressed_hotkey.clear()
        rule_engine.last_set[999] = rule_engine.English_HKL
        self._aged()
        rule_engine.user_pressed_hotkey[999] = time.time() - rule_engine.USER_PRESS_SECONDS - 1
        self.assertFalse(self._seen(rule_engine.Hebrew_HKL, hwnd=None))
        self.assertNotIn(999, rule_engine.overridden)

    def test_the_hook_reports_the_users_press(self):
        calls = []
        with patch.object(keyboard_hook, "_manual_switch_callback", calls.append), \
             patch.object(keyboard_hook, "_current_window_identity", return_value=("chrome.exe", "T", 4321)), \
             patch.object(keyboard_hook.win32api, "GetKeyboardLayout", return_value=rule_engine.English_HKL), \
             patch.object(keyboard_hook, "note_manual_switch"), \
             patch.object(keyboard_hook, "_previous_vk", 0xA4), \
             patch.object(keyboard_hook._event_queue, "get",
                          side_effect=[(0xA0, 42, True, False, True, time.monotonic()), StopIteration]):
            with self.assertRaises(StopIteration):
                keyboard_hook._consumer_loop()
        self.assertEqual(calls, [4321])

    def test_repeating_the_same_carry_over_never_becomes_an_override(self):
        """The old two-checks rule was fooled by this; carry-over must stay carry-over however often seen."""
        rule_engine.last_set[999] = rule_engine.English_HKL
        for _ in range(6):
            self._aged()
            self._seen(rule_engine.Hebrew_HKL, hwnd=None)
        self.assertNotIn(999, rule_engine.overridden)
        self.assertEqual((self.learned, self.override_rows), (0, 0))

    def test_reasserts_its_own_decision_when_it_decided_this_visit(self):
        """If CKILS posted a switch this visit, it re-posts that decision instead of backing off."""
        rule_engine.last_set[999] = rule_engine.English_HKL
        self._aged()
        self._seen(rule_engine.Hebrew_HKL)
        self.assertEqual(len(self.posts), 1)
        self.assertEqual(self.posts[0].args[1:],
                         (rule_engine.win32con.WM_INPUTLANGCHANGEREQUEST, 0, rule_engine.English_HKL))
        self.assertEqual(rule_engine.reassert_attempts[999], 1)
        self.assertNotIn(999, rule_engine.overridden)

    def test_gives_up_after_the_limit_and_accepts_the_layout(self):
        """It never fights forever: after MAX_REASSERT_ATTEMPTS it adopts the layout Windows insists on, recording no override."""
        rule_engine.last_set[999] = rule_engine.English_HKL
        for _ in range(rule_engine.MAX_REASSERT_ATTEMPTS + 1):
            self._aged()
            self._seen(rule_engine.Hebrew_HKL)
        self.assertEqual(len(self.posts), rule_engine.MAX_REASSERT_ATTEMPTS)
        self.assertEqual(rule_engine.last_set[999], rule_engine.Hebrew_HKL)
        self.assertIn(999, rule_engine.matched_this_visit)
        self.assertNotIn(999, rule_engine.overridden)
        self.assertEqual((self.learned, self.override_rows), (0, 0))

    def test_a_window_where_ckils_decided_nothing_is_never_pushed_to_a_stale_language(self):
        """With no decision this visit, last_set is stale memory: adopt the real layout, post nothing."""
        rule_engine.last_set[999] = rule_engine.English_HKL  # stale; no last_switch_time this visit
        self._seen(rule_engine.Hebrew_HKL)
        self.assertEqual(self.posts, [])
        self.assertEqual(rule_engine.last_set[999], rule_engine.Hebrew_HKL)
        self.assertNotIn(999, rule_engine.overridden)

    def test_a_change_after_a_match_is_still_a_real_override_and_teaches(self):
        """The genuine case still works: layout seen matching, then changed and confirmed twice."""
        rule_engine.last_set[999] = rule_engine.English_HKL
        self._aged()
        self._seen(rule_engine.English_HKL)   # matches -> this visit is now settled
        self._seen(rule_engine.Hebrew_HKL)    # first sighting of the change
        result = self._seen(rule_engine.Hebrew_HKL)  # confirmed
        self.assertTrue(result)
        self.assertIn(999, rule_engine.overridden)
        self.assertEqual(self.override_rows, 1)
        self.assertGreaterEqual(self.learned, 1)

    def test_after_accepting_the_layout_a_later_change_is_treated_as_real(self):
        """Once the baseline is adopted, a subsequent change (the user's) is judged normally."""
        rule_engine.last_set[999] = rule_engine.English_HKL
        self._seen(rule_engine.Hebrew_HKL)             # undecided window: accepted silently
        self._seen(rule_engine.English_HKL)            # first sighting of a change
        result = self._seen(rule_engine.English_HKL)   # confirmed
        self.assertTrue(result)

    def test_the_real_incident_sequence_produces_no_override(self):
        """Replays 12:52 exactly: VS Code entered with Hebrew carried over; CKILS re-asserts, then Windows follows."""
        rule_engine.last_set[999] = rule_engine.English_HKL
        self._aged()
        self._seen(rule_engine.Hebrew_HKL)  # tick 1: carry-over, re-assert #1
        self._aged()
        self._seen(rule_engine.Hebrew_HKL)  # tick 2: still carried over, re-assert #2
        self._aged()
        result = self._seen(rule_engine.English_HKL)  # tick 3: Windows finally follows
        self.assertFalse(result)
        self.assertNotIn(999, rule_engine.overridden)
        self.assertIn(999, rule_engine.matched_this_visit)
        self.assertEqual((self.learned, self.override_rows), (0, 0))

    def test_leaving_a_window_ends_the_visit(self):
        """_reset_visit_state clears the matched flag, re-assert count, pending mismatch and last post time."""
        rule_engine.matched_this_visit.add(999)
        rule_engine.reassert_attempts[999] = 2
        rule_engine.pending_override[999] = (rule_engine.Hebrew_HKL, time.time())
        rule_engine.last_switch_time[999] = time.time()
        rule_engine._reset_visit_state(999)
        self.assertNotIn(999, rule_engine.matched_this_visit)
        self.assertNotIn(999, rule_engine.reassert_attempts)
        self.assertNotIn(999, rule_engine.pending_override)
        self.assertNotIn(999, rule_engine.last_switch_time)


class SkipLoggerTests(unittest.TestCase):
    """Guards skip_logger.py's design guarantees, each of which exists to
    prevent a specific bug named in the plan: it must never raise, never
    block, never flood, and stay inert until started. Nothing here touches
    the real ckils_skips.db — the writer tests use a temp directory.
    """

    def setUp(self):
        """Resets the module's in-memory state so tests can't affect each other."""
        skip_logger._last_logged.clear()
        skip_logger._recent_stamps.clear()
        while not skip_logger._queue.empty():
            skip_logger._queue.get_nowait()
        skip_logger._disabled_reason = None
        skip_logger._started = False

    def tearDown(self):
        """Leaves the module clean for whatever runs next."""
        self.setUp()

    def test_queues_a_row_with_the_reason(self):
        """A skip becomes exactly one queued row carrying the reason code."""
        skip_logger.log_skip("chrome.exe", "New chat", 7, skip_logger.REASON_EMPTY_FIELD, "ocr")
        self.assertEqual(skip_logger._queue.qsize(), 1)
        row = skip_logger._queue.get_nowait()
        self.assertEqual(row[1:], ("chrome.exe", "New chat", 7, "empty_field", "ocr"))

    def test_same_window_and_reason_is_logged_once(self):
        """Repeats of the same (window, title, reason) inside the dedupe window are dropped."""
        for _ in range(10):
            skip_logger.log_skip("chrome.exe", "New chat", 7, skip_logger.REASON_EMPTY_FIELD)
        self.assertEqual(skip_logger._queue.qsize(), 1)

    def test_gibberish_suspected_is_exempt_from_dedupe(self):
        """User request, 2026-10-11: Phase 1 needs every real Tier 4
        detection counted, so a second real gibberish event in the SAME
        window/tab within the 10-minute dedupe window must not be silently
        dropped, unlike every other (noisier) reason."""
        for _ in range(5):
            skip_logger.log_skip("chrome.exe", "New chat", 7, skip_logger.REASON_GIBBERISH_SUSPECTED, "x")
        self.assertEqual(skip_logger._queue.qsize(), 5)

    def test_other_reasons_are_still_deduped_in_the_same_window(self):
        """The gibberish-suspected exemption must not loosen dedupe for
        every other reason too — only that one, on purpose."""
        skip_logger.log_skip("chrome.exe", "New chat", 7, skip_logger.REASON_GIBBERISH_SUSPECTED, "x")
        skip_logger.log_skip("chrome.exe", "New chat", 7, skip_logger.REASON_EMPTY_FIELD)
        skip_logger.log_skip("chrome.exe", "New chat", 7, skip_logger.REASON_EMPTY_FIELD)
        self.assertEqual(skip_logger._queue.qsize(), 2)  # one gibberish + one deduped empty_field

    def test_a_different_reason_is_still_logged(self):
        """De-duplication is per reason, so a new kind of failure is never hidden."""
        skip_logger.log_skip("chrome.exe", "New chat", 7, skip_logger.REASON_EMPTY_FIELD)
        skip_logger.log_skip("chrome.exe", "New chat", 7, skip_logger.REASON_REJECTED_NOISE)
        self.assertEqual(skip_logger._queue.qsize(), 2)

    def test_hourly_cap_stops_a_flood_of_volatile_titles(self):
        """Titles that change constantly (unread counters) can't produce unbounded rows."""
        with patch.object(skip_logger, "MAX_ROWS_PER_HOUR", 5):
            for i in range(50):
                skip_logger.log_skip("whatsapp.exe", f"({i}) WhatsApp", 7, skip_logger.REASON_EMPTY_FIELD)
        self.assertEqual(skip_logger._queue.qsize(), 5)

    def test_detail_is_truncated_for_privacy(self):
        """Only the first MAX_DETAIL_CHARS characters of rejected text are ever kept."""
        skip_logger.log_skip("a.exe", "t", 1, skip_logger.REASON_REJECTED_NOISE, "x" * 500)
        self.assertEqual(len(skip_logger._queue.get_nowait()[5]), skip_logger.MAX_DETAIL_CHARS)

    def test_a_full_queue_drops_instead_of_blocking_or_raising(self):
        """If the writer falls behind, the correction thread must never wait or fail."""
        with patch.object(skip_logger, "_queue", queue.Queue(maxsize=1)):
            skip_logger.log_skip("a.exe", "t1", 1, skip_logger.REASON_EMPTY_FIELD)
            skip_logger.log_skip("a.exe", "t2", 1, skip_logger.REASON_EMPTY_FIELD)

    def test_never_raises_on_hostile_input(self):
        """Even a detail whose str() explodes must not escape log_skip."""
        class Boom:
            """An object whose string conversion always raises."""
            def __str__(self):
                raise RuntimeError("boom")
        skip_logger.log_skip(None, None, None, skip_logger.REASON_READ_FAILED, Boom())

    def test_disabled_logger_records_nothing(self):
        """Once disabled (circuit breaker or kill switch) log_skip is a no-op."""
        skip_logger._disabled_reason = "test"
        skip_logger.log_skip("a.exe", "t", 1, skip_logger.REASON_EMPTY_FIELD)
        self.assertEqual(skip_logger._queue.qsize(), 0)

    def test_kill_switch_file_prevents_start(self):
        """Creating skip_logging.off next to the exe keeps the writer from ever starting."""
        tmp = tempfile.mkdtemp()
        try:
            switch = os.path.join(tmp, "skip_logging.off")
            open(switch, "w").close()
            with patch.object(skip_logger, "KILL_SWITCH_PATH", switch), \
                 patch.object(skip_logger.threading, "Thread") as mock_thread:
                skip_logger.start()
            mock_thread.assert_not_called()
            self.assertIsNotNone(skip_logger._disabled_reason)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_logging_alone_starts_no_writer(self):
        """Without start(), log_skip only queues in memory: no thread, no file."""
        skip_logger.log_skip("a.exe", "t", 1, skip_logger.REASON_EMPTY_FIELD)
        self.assertFalse(skip_logger._started)

    def test_writer_persists_rows_to_its_own_database(self):
        """End to end: start() -> log_skip() -> a real row in the temp database."""
        tmp = tempfile.mkdtemp()
        db = os.path.join(tmp, "skips.db")
        try:
            with patch.object(skip_logger, "DB_FILE", db), \
                 patch.object(skip_logger, "KILL_SWITCH_PATH", os.path.join(tmp, "absent.off")):
                skip_logger.start()
                skip_logger.log_skip("chrome.exe", "New chat", 7, skip_logger.REASON_EMPTY_FIELD)
                rows = []
                for _ in range(50):
                    time.sleep(0.1)
                    if os.path.exists(db):
                        conn = sqlite3.connect(db)
                        rows = conn.execute("SELECT exe_name, reason FROM skipped_reads").fetchall()
                        conn.close()
                        if rows:
                            break
                skip_logger._queue.put(None)  # stop the writer before the temp dir vanishes
                time.sleep(0.3)
            self.assertEqual(rows, [("chrome.exe", "empty_field")])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_writer_disables_itself_after_repeated_failures(self):
        """The circuit breaker: after WRITER_FAILURE_LIMIT consecutive failures it stops, quietly."""
        tmp = tempfile.mkdtemp()
        real_connect = sqlite3.connect
        calls = {"n": 0}

        def flaky_connect(*args, **kwargs):
            """Succeeds once (for table creation), then always fails."""
            calls["n"] += 1
            if calls["n"] == 1:
                return real_connect(os.path.join(tmp, "skips.db"))
            raise sqlite3.OperationalError("disk full")

        try:
            for i in range(skip_logger.WRITER_FAILURE_LIMIT):
                skip_logger._queue.put(("t", "a.exe", "t", i, "empty_field", None))
            with patch.object(skip_logger.sqlite3, "connect", flaky_connect):
                skip_logger._writer_loop()
            self.assertIn("consecutive write failures", skip_logger._disabled_reason)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class SkipWiringTests(unittest.TestCase):
    """Proves the log_skip() calls added to decide_with_content report the
    right reason WITHOUT changing what it returns — the property that keeps
    this whole feature from altering any language decision.
    """

    def _run(self, control, read_text="", foreground_matches=True, title="Some Page - Google Chrome"):
        """Runs decide_with_content on fakes and returns (result, reasons logged)."""
        rule_engine._last_read.clear()  # each call is a fresh read, not a tab switch
        hwnd = 12345
        fg = hwnd if foreground_matches else 99999
        with patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=fg), \
             patch.object(rule_engine.auto, "GetFocusedControl", return_value=control), \
             patch.object(rule_engine, "read_region", return_value=read_text), \
             patch.object(rule_engine, "log_decision"), \
             patch.object(rule_engine.skip_logger, "log_skip") as mock_log:
            result = rule_engine.decide_with_content(
                hwnd, rule_engine.English_HKL, title, "chrome.exe", 7)
        return result, [c.args[3] for c in mock_log.call_args_list]

    def test_empty_read_logs_empty_field_and_changes_nothing(self):
        """An empty compose box: reason empty_field, and the fallback is returned untouched."""
        control = _FakeControl(rect=_FakeRect(100, 100, 600, 160), name="")
        result, reasons = self._run(control, read_text="")
        self.assertEqual(result, (rule_engine.English_HKL, None))
        self.assertEqual(reasons, ["empty_field"])

    def test_placeholder_logs_rejected_noise_and_changes_nothing(self):
        """A recognised placeholder: reason rejected_noise, fallback returned untouched."""
        control = _FakeControl(rect=_FakeRect(100, 100, 600, 160), name="")
        result, reasons = self._run(control, read_text="Write a message...")
        self.assertEqual(result, (rule_engine.English_HKL, None))
        self.assertEqual(reasons, ["rejected_noise"])

    def test_off_screen_control_logs_off_screen(self):
        """A control rect outside every monitor: reason off_screen, fallback returned."""
        control = _FakeControl(rect=_FakeRect(1076, -13318, 1921, -13292), name="")
        result, reasons = self._run(control)
        self.assertEqual(result, (rule_engine.English_HKL, None))
        self.assertEqual(reasons, ["off_screen"])

    def test_focus_moved_logs_focus_moved(self):
        """Losing focus before the read: reason focus_moved, fallback returned."""
        control = _FakeControl(rect=_FakeRect(100, 100, 600, 160), name="")
        result, reasons = self._run(control, foreground_matches=False)
        self.assertEqual(result, (rule_engine.English_HKL, None))
        self.assertEqual(reasons, ["focus_moved"])

    def test_a_real_read_logs_no_skip(self):
        """A normal confident read is a decision, not a skip: nothing is logged here."""
        control = _FakeControl(rect=_FakeRect(100, 100, 600, 160), name="")
        result, reasons = self._run(control, read_text="This is a normal English sentence about the project")
        self.assertEqual(result[0], rule_engine.English_HKL)
        self.assertEqual(reasons, [])

    def test_address_bar_label_falls_through_to_reading_the_typed_text(self):
        """Rejecting Chrome's address-bar label must not just skip the read —
        it falls through to OCR of the box, where the typed English is."""
        control = _FakeControl(rect=_FakeRect(100, 100, 600, 160), name="שורת חיפוש וכתובות אתרים")
        result, reasons = self._run(control, read_text="This is a normal English sentence about the project")
        self.assertEqual(result[0], rule_engine.English_HKL)
        self.assertEqual(reasons, [])

    def test_excluded_window_title_skips_before_any_read(self):
        """Real bug (2026-10-12): Chrome's own 'מתורגם' ('Translated')
        translation popup was read like any other window — its content is a
        REAL translation, not UI noise, so content-level rejection couldn't
        catch it. Confirmed from the decisions log: classified Hebrew at
        0.91+ confidence and applied, forcing Hebrew onto an entirely
        English page (Microsoft's careers site) the user had actually been
        on. Windows with this exact title (direction marks stripped, since
        Chrome wraps it in RLE/PDF marks — ‫מתורגם‬ — not plain text)
        must be skipped before any control lookup or OCR/accessible-text
        read is even attempted."""
        control = _FakeControl(rect=_FakeRect(100, 100, 600, 160), name="should never be read")
        result, reasons = self._run(control, read_text="should never be read either",
                                     title="‫מתורגם‬")
        self.assertEqual(result, (rule_engine.English_HKL, None))
        self.assertEqual(reasons, ["rejected_noise"])

    def test_a_similarly_spelled_title_is_not_excluded(self):
        """The excluded-title check must be an exact match (after stripping
        direction marks) — a real page that merely MENTIONS the word must
        never be silently skipped."""
        control = _FakeControl(rect=_FakeRect(100, 100, 600, 160), name="")
        result, reasons = self._run(
            control, read_text="This is a normal English sentence about the project",
            title="מתורגם ועוד משהו - Google Chrome")
        self.assertEqual(result[0], rule_engine.English_HKL)
        self.assertEqual(reasons, [])


class GibberishCbawRuleTests(unittest.TestCase):
    """Tier 4 (Phase 1, log-only) piece 1: the CBAW ("can't become a word")
    rule checker. Real rules, not guesses — see gibberish_detector.py's own
    docstring for why this is rule-based rather than a dictionary or a
    trained model. Confirms the user's own two Hebrew examples are caught,
    that real short words/usernames/abbreviations are NOT flagged (the
    exact false-positive risk raised while designing this), and the
    Hebrew final-form rule (the deterministic one) works on more than just
    the one example it was named after.
    """

    def test_final_form_letter_not_at_end_is_impossible(self):
        """The user's own example: final-nun (ן) followed by another letter."""
        self.assertIsNotNone(gibberish_detector.looks_impossible("ןמ", "hebrew"))

    def test_seed_bigram_is_impossible(self):
        """The user's own second example."""
        self.assertIsNotNone(gibberish_detector.looks_impossible("זש", "hebrew"))

    def test_final_form_rule_generalizes_beyond_the_one_example(self):
        """The final-form rule is a real alphabet fact, not curated per-letter —
        confirm it catches a different final form (ך) the same way."""
        self.assertIsNotNone(gibberish_detector.looks_impossible("ךל", "hebrew"))

    def test_real_words_with_removed_seed_pairs_are_never_flagged(self):
        """Real finding, 2026-10-15, measured against the training data: the
        original seed pairs חכ/כח, סט/טס, שז and dg occur in ordinary words.
        Exact words from the data (plus common ones for שז and dg)."""
        for word in ("מחכה", "מחכים", "שכחת", "תשכח", "היסטוריה", "אינסטגרם",
                     "אסטרואידים", "הסטארטאפ", "טס", "שזיף"):
            self.assertIsNone(gibberish_detector.looks_impossible(word, "hebrew"), word)
        for word in ("edge", "judge", "bridge", "ridge", "badge"):
            self.assertIsNone(gibberish_detector.looks_impossible(word, "english"), word)

    def test_english_whole_word_rules(self):
        """2026-10-15, scored on real words first: no vowel (3+ letters),
        ends in v / j / hh — with real-word and abbreviation exceptions."""
        s = gibberish_detector.english_word_end_suspect
        self.assertEqual(s("nkt", 3, False, "kt"), "no vowel")      # מלא
        self.assertEqual(s("nv", 2, False, "nv"), "ends in v")     # מה
        self.assertEqual(s("tuhh", 4, True, "hh"), "ends in hh")   # אויי
        for word in ("tbh", "html", "tv", "env", "prev", "shh", "ahh", "raj", "ctx"):
            self.assertIsNone(s(word, len(word), any(c in "aeiouy" for c in word), word[-2:]), word)
        self.assertIsNone(s("my", 2, True, "my"))
        self.assertIsNone(s(None, 9, True, "ng"))  # a long word with vowels

    def test_regular_form_can_never_end_a_hebrew_word_except_pe(self):
        """The mirror of the final-form rule (2026-10-14): מ נ צ כ never end
        a word. פ is allowed — loanwords like טיפ and אפ end in it."""
        for letter in "מנצכ":
            self.assertTrue(gibberish_detector.hebrew_word_cannot_end_with(letter), letter)
        for letter in "פםןץךאל":
            self.assertFalse(gibberish_detector.hebrew_word_cannot_end_with(letter), letter)

    def test_final_form_at_the_actual_end_is_fine(self):
        """A final form IS legal — at the end of a word, which is its whole purpose."""
        self.assertIsNone(gibberish_detector.looks_impossible("של", "hebrew"))  # ends in ל, not a final form
        self.assertIsNone(gibberish_detector.looks_impossible("שלום"[-2:], "hebrew"))

    def test_a_real_hebrew_word_is_not_flagged(self):
        """A real, ordinary Hebrew word must never be flagged."""
        self.assertIsNone(gibberish_detector.looks_impossible("שלום", "hebrew"))

    def test_doubled_letter_that_never_doubles_is_impossible_in_english(self):
        """J, Q, V never double in real English words."""
        self.assertIsNotNone(gibberish_detector.looks_impossible("vv", "english"))

    def test_q_not_followed_by_u_is_impossible_in_english(self):
        """Q is followed by U in essentially every common English word."""
        self.assertIsNotNone(gibberish_detector.looks_impossible("qk", "english"))

    def test_newly_added_english_bigrams_are_impossible(self):
        """Real finding, 2026-10-11: user's deliberate wrong-layout test
        words (rutv, vcghv, cghv, capv, ...) mostly went uncaught by the
        English rules at the time — vcghv/cghv/capv specifically contain one
        of the 4 bigrams added afterward (rutv itself still isn't caught:
        its only unusual pair, 'tv', was deliberately NOT added — see
        test_real_english_words_containing_rejected_candidate_bigrams_not_flagged).
        vc/cg/hv/pv confirmed absent from common English vocabulary before
        being added — see gibberish_detector.py's own comment for exactly
        which candidate bigrams were checked and rejected for appearing in
        real words instead (nx, ua, ao, ap, jr, ru, ut, gh, ch, he, ea)."""
        self.assertIsNotNone(gibberish_detector.looks_impossible("vcghv", "english"))  # 'vc'
        self.assertIsNotNone(gibberish_detector.looks_impossible("achv", "english"))   # 'hv'
        self.assertIsNotNone(gibberish_detector.looks_impossible("capv", "english"))   # 'pv'

    def test_real_english_words_containing_rejected_candidate_bigrams_not_flagged(self):
        """The bigrams considered but NOT added, because they appear in real
        English words — must never be flagged. Guards against a future
        change accidentally reintroducing one of these false positives."""
        for real_word in ("jinx", "usual", "chaos", "happy", "junior", "rule", "cut", "night", "chat", "eat",
                           "convenient", "environment", "invent", "canvas"):
            self.assertIsNone(gibberish_detector.looks_impossible(real_word, "english"), real_word)

    def test_zv_is_impossible_in_english(self):
        """Real finding, 2026-10-11 (later): user's real typing ('nv zv')
        went uncaught. 'zv' confirmed absent from ordinary English
        vocabulary and added; 'nv' deliberately NOT added — see the
        previous test, 'convenient'/'environment'/'invent'/'canvas' all
        contain it."""
        self.assertIsNotNone(gibberish_detector.looks_impossible("zv", "english"))
        self.assertIsNone(gibberish_detector.looks_impossible("nv", "english"))

    def test_known_q_exceptions_are_not_flagged(self):
        """Real loanwords/proper nouns are explicitly allowed, not guessed at."""
        self.assertIsNone(gibberish_detector.looks_impossible("Qatar", "english"))
        self.assertIsNone(gibberish_detector.looks_impossible("Iraq", "english"))

    def test_code_identifiers_are_not_flagged(self):
        """Real risk raised while designing this: code tokens are not real
        words, but they're not IMPOSSIBLE letter combinations either."""
        for token in ("hkl", "tid", "hwnd", "argc", "df_train"):
            self.assertIsNone(gibberish_detector.looks_impossible(token, "english"), token)

    def test_chat_shorthand_is_not_flagged(self):
        """Real risk raised while designing this: common shorthand must not
        be mistaken for gibberish just because it isn't in a dictionary."""
        for token in ("tbh", "idk", "lol", "brb", "np"):
            self.assertIsNone(gibberish_detector.looks_impossible(token, "english"), token)

    def test_a_username_is_not_flagged(self):
        """Usernames are built from ordinary letters, just not real words."""
        self.assertIsNone(gibberish_detector.looks_impossible("shadow99", "english"))

    def test_too_short_to_judge_is_not_flagged_either_way(self):
        """A single letter isn't enough evidence of anything."""
        self.assertIsNone(gibberish_detector.looks_impossible("a", "english"))
        self.assertIsNone(gibberish_detector.looks_impossible("א", "hebrew"))

    def test_direction_marks_and_digits_are_ignored_not_judged(self):
        """Non-letter characters mixed in (RTL marks, digits) must not
        themselves be treated as evidence of anything — only letters count."""
        self.assertIsNone(gibberish_detector.looks_impossible("‏shalom123‎", "english"))


class IncrementalWordBufferTests(unittest.TestCase):
    """Tier 4 (Phase 1) piece 1b: the per-keystroke buffer that holds only
    the CURRENT in-progress word, capped at MAX_LENGTH characters (the
    user's own design — checking incrementally rather than only at a full
    word boundary, and never evaluating anything longer than that at all,
    which is also what protects long passwords/paths/identifiers
    structurally, without ever needing to recognize them as such). Lowered
    from 12 to 4 on 2026-10-08, at the user's request, to narrow the window
    further.
    """

    def test_accumulates_characters_in_order(self):
        """Pushed characters build up the current word, in order."""
        buf = gibberish_detector.IncrementalWordBuffer()
        for ch in "aku":
            buf.push(ch)
        self.assertEqual(buf.text(), "aku")

    def test_a_boundary_character_resets_the_buffer(self):
        """A space (or other boundary char) clears the buffer — a new word starts fresh."""
        buf = gibberish_detector.IncrementalWordBuffer()
        for ch in "hi you":
            buf.push(ch)
        self.assertEqual(buf.text(), "you")

    def test_caps_at_max_length_and_stops_accumulating(self):
        """Real design requirement: nothing past MAX_LENGTH characters is
        ever evaluated as a whole — the buffer simply stops growing."""
        buf = gibberish_detector.IncrementalWordBuffer()
        long_token = "abcdefghijklmnopqrstuvwxyz"
        for ch in long_token:
            buf.push(ch)
        self.assertEqual(len(buf.text()), gibberish_detector.IncrementalWordBuffer.MAX_LENGTH)
        self.assertTrue(buf.capped)

    def test_push_returns_false_once_capped_or_on_boundary(self):
        """The caller uses this return value to know when to stop checking this word."""
        buf = gibberish_detector.IncrementalWordBuffer()
        self.assertTrue(buf.push("a"))
        self.assertFalse(buf.push(" "))  # boundary
        buf2 = gibberish_detector.IncrementalWordBuffer()
        for _ in range(gibberish_detector.IncrementalWordBuffer.MAX_LENGTH):
            buf2.push("a")
        self.assertFalse(buf2.push("a"))  # already capped

    def test_reset_clears_manually(self):
        """A caller (e.g. focus moving to a different control) can reset explicitly."""
        buf = gibberish_detector.IncrementalWordBuffer()
        buf.push("a")
        buf.push("b")
        buf.reset()
        self.assertEqual(buf.text(), "")
        self.assertFalse(buf.capped)


class LayoutRemapTests(unittest.TestCase):
    """Tier 4 (Phase 1) piece 2: the physical-key-to-other-layout remap.

    Real bug found live, 2026-09-25, and why this is a static table now, not
    a live Windows API call: ToUnicodeEx (the original design) doesn't
    reliably answer questions about a layout other than the CALLING
    THREAD's own currently active one — confirmed directly, live, that it
    fails even when given the exact, correct, installed Hebrew layout ID,
    because a background thread has no real focused input queue for Windows
    to honor that parameter against. Since CKILS only ever needs to tell
    English and Hebrew apart, a fixed lookup table sidesteps that limitation
    entirely, with no OS dependency at all — see layout_remap.py's own
    module docstring for which entries were independently confirmed against
    real typed evidence the same day, versus taken from the published
    SI-1452 standard.
    """

    def test_english_layout_returns_the_plain_letter(self):
        """Under English, every letter key produces itself."""
        self.assertEqual(layout_remap.remap_key_to_other_layout(0x48, 35, rule_engine.English_HKL), "h")

    def test_hebrew_layout_returns_the_mapped_letter(self):
        """Under Hebrew, a letter key produces its mapped Hebrew letter —
        using the four pairs directly confirmed by real typed evidence the
        same day (h->י, e->ק, l->ך, o->ם, from "hello"->"יקךךם")."""
        pairs = {0x48: "י", 0x45: "ק", 0x4C: "ך", 0x4F: "ם"}
        for vk, expected in pairs.items():
            self.assertEqual(layout_remap.remap_key_to_other_layout(vk, 0, rule_engine.Hebrew_HKL), expected)

    def test_the_akuo_and_hkl_capture_letters_match_real_evidence(self):
        """Cross-checks the remaining letters confirmed live the same day:
        k->ל and a->ש, u->ו (from "hkl"->"ילך" and שלום's physical
        keys producing "akuo" on the wrong layout)."""
        self.assertEqual(layout_remap.remap_key_to_other_layout(0x4B, 0, rule_engine.Hebrew_HKL), "ל")
        self.assertEqual(layout_remap.remap_key_to_other_layout(0x41, 0, rule_engine.Hebrew_HKL), "ש")
        self.assertEqual(layout_remap.remap_key_to_other_layout(0x55, 0, rule_engine.Hebrew_HKL), "ו")

    def test_returns_none_for_a_non_letter_key(self):
        """A key outside VK_A..VK_Z (digits, function keys, ...) isn't a
        letter to remap — this module never judges anything but letters."""
        self.assertIsNone(layout_remap.remap_key_to_other_layout(0x31, 0, rule_engine.English_HKL))  # '1' key

    def test_returns_none_for_an_unknown_target_layout(self):
        """A layout that's neither English nor Hebrew is never guessed at."""
        self.assertIsNone(layout_remap.remap_key_to_other_layout(0x48, 0, 0x0C0C0C0C))

    def test_case_and_scan_code_do_not_affect_the_result(self):
        """Case never changes which letter it is, and Hebrew has no case at
        all — shift/caps-lock/scan_code are accepted for interface
        compatibility but don't change the answer."""
        plain = layout_remap.remap_key_to_other_layout(0x48, 35, rule_engine.English_HKL)
        shifted = layout_remap.remap_key_to_other_layout(0x48, 999, rule_engine.English_HKL, shift_pressed=True, caps_lock_on=True)
        self.assertEqual(plain, shifted)

    def test_every_letter_key_has_some_mapping_for_both_layouts(self):
        """No VK_A..VK_Z key silently falls through to None for either
        layout — a real gap here would silently break Tier 4 for whatever
        word happens to contain that letter, the same shape of bug as the
        wrong-thread layout lookup."""
        for vk in range(layout_remap.VK_A, layout_remap.VK_A + 26):
            self.assertIsNotNone(layout_remap.remap_key_to_other_layout(vk, 0, rule_engine.English_HKL))
            self.assertIsNotNone(layout_remap.remap_key_to_other_layout(vk, 0, rule_engine.Hebrew_HKL))


class KeyboardHookAbiTests(unittest.TestCase):
    """Real bug found live, 2026-09-24: neither CallNextHookEx nor the hook
    callback itself had its real Windows return type (LRESULT — pointer-
    sized, 64-bit on a 64-bit machine) declared, so ctypes defaulted to a
    plain 32-bit int for both. WH_KEYBOARD_LL's contract is that ANY nonzero
    return value blocks that keystroke, everywhere, for every app — with
    the upper 32 bits of the real return register left as uninitialized
    garbage instead of correctly zero-extended, the value Windows actually
    read was often nonzero even when the intended answer was always "let it
    through", freezing the keyboard system-wide until CKILS was killed.
    These tests exist to make that exact class of mistake impossible to
    reintroduce silently — not just today's specific fix."""

    def test_call_next_hook_ex_return_type_is_pointer_sized(self):
        """c_long is always 32 bits, even on 64-bit Windows (LLP64) — the
        real LRESULT is pointer-sized. c_ssize_t is correct on every build;
        c_long is exactly the mistake that froze the keyboard."""
        self.assertEqual(keyboard_hook.user32.CallNextHookEx.restype, ctypes.c_ssize_t)
        self.assertNotEqual(keyboard_hook.user32.CallNextHookEx.restype, ctypes.c_long)

    def test_call_next_hook_ex_has_declared_argtypes(self):
        """Undeclared argtypes is the same class of silent-truncation risk
        on the way IN as an undeclared restype is on the way out."""
        self.assertIsNotNone(keyboard_hook.user32.CallNextHookEx.argtypes)

    def test_hook_callback_return_type_is_pointer_sized(self):
        """The actual HOOKPROC callback ctypes builds must declare the same
        pointer-sized return type — this is the type Windows reads back
        directly as the block/pass-through decision for every keystroke."""
        self.assertEqual(keyboard_hook._HOOK_CALLBACK_TYPE._restype_, ctypes.c_ssize_t)
        self.assertNotEqual(keyboard_hook._HOOK_CALLBACK_TYPE._restype_, ctypes.c_long)

    def test_set_windows_hook_ex_return_type_is_pointer_sized(self):
        """HHOOK is a handle — pointer-sized like every other Windows handle
        in this codebase, not a plain 32-bit int."""
        self.assertEqual(keyboard_hook.user32.SetWindowsHookExW.restype, ctypes.c_void_p)

    def test_hook_proc_always_returns_call_next_hook_ex_value_even_on_error(self):
        """Whatever branch _hook_proc takes, it must always return
        CallNextHookEx's own value — never a bare 0/None from a different
        code path, which would itself reintroduce the "wrong value returned
        to Windows" risk this whole class of bug belongs to."""
        with patch.object(keyboard_hook.user32, "CallNextHookEx", return_value=12345) as mock_call:
            result = keyboard_hook._hook_proc(-1, 0, 0)  # n_code < 0: must pass through untouched, per the real API contract
        mock_call.assert_called_once()
        self.assertEqual(result, 12345)


class ConsumerLoopUsesTheFocusedWindowsLayoutTests(unittest.TestCase):
    """Real bug found live, 2026-09-25: _consumer_loop called
    GetKeyboardLayout(0), which asks for THIS THREAD's own layout (the
    background consumer thread itself, which no user ever types into), not
    the layout of whatever window the user is actually focused on — the
    same per-thread fact rule_engine.py is built around everywhere else.
    Confirmed live: even a guaranteed catch (a Hebrew final-form letter not
    at the end of a word) never fired, because every keystroke was silently
    judged against the wrong thread's layout. Fixed by looking up the real
    foreground window's thread first and using THAT thread's layout."""

    def test_queries_the_focused_windows_thread_not_thread_zero(self):
        """The core fix: GetKeyboardLayout must be called with the real
        window's thread_id, never the literal 0 that broke this."""
        keyboard_hook.ENGLISH_HKL_VALUE = rule_engine.English_HKL
        keyboard_hook.HEBREW_HKL_VALUE = rule_engine.Hebrew_HKL
        with patch.object(keyboard_hook, "_current_window_identity",
                          return_value=("chrome.exe", "Some Page", 4242)), \
             patch.object(keyboard_hook.win32api, "GetKeyboardLayout",
                          return_value=rule_engine.Hebrew_HKL & 0xFFFFFFFF) as mock_get_layout, \
             patch.object(keyboard_hook.win32api, "GetAsyncKeyState", return_value=0), \
             patch.object(keyboard_hook.win32api, "GetKeyState", return_value=0), \
             patch.object(keyboard_hook, "_is_password_field_focused", return_value=True), \
             patch.object(keyboard_hook._event_queue, "get", side_effect=[(0x41, 30, False, False, False), StopIteration]):
            with self.assertRaises(StopIteration):
                keyboard_hook._consumer_loop()
        mock_get_layout.assert_called_once_with(4242)  # the real window's thread — never the literal 0 that broke this


class ResetOnFocusChangeTests(unittest.TestCase):
    """Real bug found live, 2026-10-08, from a live diagnostic run: typing a
    4+ letter word capped the buffer in one window, then switching entirely
    to another app by mouse (no keystroke in between) left it capped —
    every real wrong-layout word typed afterward, in any window, returned
    None forever, since nothing compared "is this still the same window as
    last keystroke". _reset_on_focus_change is the fix, factored out of
    _consumer_loop so the comparison itself is directly testable."""

    def test_same_thread_id_does_not_reset(self):
        """No real focus change — whatever word was in progress survives."""
        state = keyboard_hook._PerThreadState()
        state.chars.push("a")
        result = keyboard_hook._reset_on_focus_change(state, 111, 111)
        self.assertEqual(result, 111)
        self.assertEqual(state.chars.text(), "a")

    def test_different_thread_id_resets(self):
        """A real focus change — the previous window's in-progress word
        must not bleed into the new one."""
        state = keyboard_hook._PerThreadState()
        state.chars.push("a")
        state.raw_keys.append((0x41, 30))
        result = keyboard_hook._reset_on_focus_change(state, 222, 111)
        self.assertEqual(result, 222)
        self.assertEqual(state.chars.text(), "")
        self.assertEqual(state.raw_keys, [])

    def test_first_event_ever_resets_against_the_none_sentinel(self):
        """_consumer_loop starts last_thread_id at None — an already-empty
        state must tolerate being reset against that sentinel without error."""
        state = keyboard_hook._PerThreadState()
        result = keyboard_hook._reset_on_focus_change(state, 111, None)
        self.assertEqual(result, 111)
        self.assertEqual(state.chars.text(), "")


class PanicWatcherTests(unittest.TestCase):
    """The user's own request, after the keyboard-freeze incident: a way to
    recover WITHOUT closing CKILS, since only the process dying (or the
    process unhooking itself) can remove a live low-level keyboard hook, and
    a frozen keyboard can't type anything to trigger the second option. This
    watcher checks for one file's existence, on its own thread, independent
    of window focus or anything else CKILS is doing — it does NOT release
    the hook on a focus change, a real misunderstanding raised while
    designing this and worth locking in as a test, not just a clarification.
    """

    def setUp(self):
        """Starts each test with no hook installed, matching a fresh run."""
        self._orig_hook_handle = keyboard_hook._hook_handle
        keyboard_hook._hook_handle = None

    def tearDown(self):
        """Restores whatever hook handle existed before this test."""
        keyboard_hook._hook_handle = self._orig_hook_handle

    def test_no_trigger_file_does_nothing(self):
        """Absent the trigger file, nothing is unhooked and nothing fires —
        confirms this isn't tied to focus changes or any other event, only
        the file's existence."""
        keyboard_hook._hook_handle = 12345
        with patch.object(keyboard_hook.skip_logger.os.path, "exists", return_value=False), \
             patch.object(keyboard_hook.user32, "UnhookWindowsHookEx") as mock_unhook:
            result = keyboard_hook.check_panic_trigger_once()
        self.assertFalse(result)
        mock_unhook.assert_not_called()
        self.assertEqual(keyboard_hook._hook_handle, 12345)  # untouched

    def test_trigger_file_removes_the_hook_and_itself(self):
        """The real mechanism: file appears -> hook removed, handle cleared,
        trigger file deleted so it can't re-fire on the next check."""
        keyboard_hook._hook_handle = 12345
        with patch.object(keyboard_hook.skip_logger.os.path, "exists", return_value=True), \
             patch.object(keyboard_hook.user32, "UnhookWindowsHookEx") as mock_unhook, \
             patch.object(keyboard_hook.skip_logger.os, "remove") as mock_remove:
            result = keyboard_hook.check_panic_trigger_once()
        self.assertTrue(result)
        mock_unhook.assert_called_once_with(12345)
        mock_remove.assert_called_once()
        self.assertIsNone(keyboard_hook._hook_handle)

    def test_trigger_file_with_no_hook_installed_still_cleans_up(self):
        """If Tier 4 never actually got a hook installed (e.g. it failed to
        start), the trigger file is still consumed rather than left behind
        or repeatedly re-checked forever."""
        keyboard_hook._hook_handle = None
        with patch.object(keyboard_hook.skip_logger.os.path, "exists", return_value=True), \
             patch.object(keyboard_hook.user32, "UnhookWindowsHookEx") as mock_unhook, \
             patch.object(keyboard_hook.skip_logger.os, "remove") as mock_remove:
            result = keyboard_hook.check_panic_trigger_once()
        self.assertTrue(result)
        mock_unhook.assert_not_called()  # nothing to unhook
        mock_remove.assert_called_once()

    def test_never_raises_even_if_removal_fails(self):
        """A failure here must not be able to crash the watcher thread that
        calls this in a loop, or the panic switch itself becomes unreliable."""
        keyboard_hook._hook_handle = 12345
        with patch.object(keyboard_hook.skip_logger.os.path, "exists", side_effect=Exception("boom")):
            result = keyboard_hook.check_panic_trigger_once()
        self.assertFalse(result)

    def test_is_unrelated_to_window_focus(self):
        """Real misunderstanding raised and corrected while designing this:
        the check never looks at the foreground window, focus, or any
        per-window state — only the trigger file. Confirmed structurally by
        inspecting the function's own source for any focus-related call."""
        import inspect
        source = inspect.getsource(keyboard_hook.check_panic_trigger_once)
        for forbidden in ("GetForegroundWindow", "GetFocusedControl", "win32gui", "thread_id"):
            self.assertNotIn(forbidden, source)


class KeyboardHookDecisionTests(unittest.TestCase):
    """Tier 4 (Phase 1) piece 3: process_key_event, the pure decision
    function behind the keyboard hook. Uses a fake remap table instead of
    the real Windows API, so this tests only the LOGIC: does it correctly
    identify a wrong-layout word, and does it correctly leave real text,
    shortcuts, and password fields alone.
    """

    def setUp(self):
        """Points the module's HKL constants at the real values so
        current/other-language comparisons in process_key_event work."""
        self._orig_en = keyboard_hook.ENGLISH_HKL_VALUE
        self._orig_he = keyboard_hook.HEBREW_HKL_VALUE
        keyboard_hook.ENGLISH_HKL_VALUE = rule_engine.English_HKL
        keyboard_hook.HEBREW_HKL_VALUE = rule_engine.Hebrew_HKL

    def tearDown(self):
        """Restores the module's HKL constants."""
        keyboard_hook.ENGLISH_HKL_VALUE = self._orig_en
        keyboard_hook.HEBREW_HKL_VALUE = self._orig_he

    @staticmethod
    def _fake_remap(table):
        """Builds a fake remap_key_to_other_layout: table maps (vk, hkl) ->
        the character that layout produces for that key, ignoring scan/
        shift/caps — real per-key mapping is layout_remap.py's own concern,
        already tested separately.
        """
        def remap(vk, scan, hkl, shift_pressed=False, caps_lock_on=False):
            return table.get((vk, hkl))
        return remap

    def test_a_boundary_produced_by_a_letter_key_also_clears_raw_keys(self):
        """Real bug found live, 2026-09-27, from real production data: some
        gibberish_suspected rows showed length up to 36, impossible under the
        documented 12-character cap. Root cause: on Hebrew, the physical Q and
        W keys produce '/' and "'" - real, common Hebrew punctuation (the
        apostrophe especially) that IncrementalWordBuffer correctly treats as
        a word boundary, resetting ITSELF - but that only cleared state.chars,
        not the sibling state.raw_keys, letting raw_keys silently accumulate
        across every word typed since. Reproduces the exact real shape: a
        short word, then a letter key that maps to boundary punctuation (not a
        real letter), then a second word - raw_keys must reflect ONLY the
        second word afterward, not both."""
        state = keyboard_hook._PerThreadState()
        # First word: three ordinary letters.
        table = {
            (0x51, rule_engine.Hebrew_HKL): "ק", (0x51, rule_engine.English_HKL): "q",
            (0x57, rule_engine.Hebrew_HKL): "'",  # the real, common case: W produces an apostrophe on Hebrew
            (0x41, rule_engine.Hebrew_HKL): "ש", (0x41, rule_engine.English_HKL): "a",
        }
        with patch.object(keyboard_hook.layout_remap, "remap_key_to_other_layout", self._fake_remap(table)):
            keyboard_hook.process_key_event(0x51, 0, state, rule_engine.Hebrew_HKL, False, False)
            keyboard_hook.process_key_event(0x51, 0, state, rule_engine.Hebrew_HKL, False, False)
            keyboard_hook.process_key_event(0x51, 0, state, rule_engine.Hebrew_HKL, False, False)
            self.assertEqual(len(state.raw_keys), 3)  # first word accumulated normally

            # The boundary: a letter key (W) whose Hebrew output is punctuation.
            result = keyboard_hook.process_key_event(0x57, 0, state, rule_engine.Hebrew_HKL, False, False)
            self.assertIsNone(result)
            self.assertEqual(state.chars.text(), "")  # chars correctly reset...
            self.assertEqual(state.raw_keys, [])       # ...and raw_keys must now ALSO be empty

            # Second word: must reflect only ITS OWN keys, not the first word's too.
            keyboard_hook.process_key_event(0x41, 0, state, rule_engine.Hebrew_HKL, False, False)
            self.assertEqual(len(state.raw_keys), 1)

    def test_ctrl_held_resets_the_buffer_and_flags_nothing(self):
        """A Ctrl-held keystroke is a shortcut, not text — whatever word
        was in progress is abandoned, not judged."""
        state = keyboard_hook._PerThreadState()
        state.chars.push("a")
        result = keyboard_hook.process_key_event(
            0x41, 30, state, rule_engine.English_HKL, ctrl_held=True, alt_held=False)
        self.assertIsNone(result)
        self.assertEqual(state.chars.text(), "")

    def test_alt_held_resets_the_buffer_and_flags_nothing(self):
        """Same as Ctrl — an Alt combination is a shortcut, not typed text."""
        state = keyboard_hook._PerThreadState()
        state.chars.push("a")
        result = keyboard_hook.process_key_event(
            0x41, 30, state, rule_engine.English_HKL, ctrl_held=False, alt_held=True)
        self.assertIsNone(result)
        self.assertEqual(state.chars.text(), "")

    def test_a_non_letter_key_always_resets_even_when_remap_produces_nothing(self):
        """Real bug found live, 2026-10-08: the non-letter branch used to
        only reset on a boundary if layout_remap's own lookup (which ONLY
        ever maps VK_A..VK_Z) happened to return a character — which Space,
        Enter, Tab and ordinary punctuation/digit keys never do, since
        they're outside that range. A word that reached the cap without
        lucking into a letter-key-produces-punctuation case (Hebrew's Q/W)
        stayed capped forever, across every later window, blind for the
        rest of the session. Fixed: ANY non-letter key resets unconditionally,
        with no remap lookup involved at all."""
        state = keyboard_hook._PerThreadState()
        for _ in range(gibberish_detector.IncrementalWordBuffer.MAX_LENGTH):
            state.chars.push("a")
            state.raw_keys.append((0x41, 30))
        self.assertTrue(state.chars.capped)
        with patch.object(keyboard_hook.layout_remap, "remap_key_to_other_layout", return_value=None):
            result = keyboard_hook.process_key_event(0x20, 57, state, rule_engine.English_HKL, False, False)  # Space
        self.assertIsNone(result)
        self.assertEqual(state.chars.text(), "")
        self.assertEqual(state.raw_keys, [])
        self.assertFalse(state.chars.capped)

    def test_a_normal_english_word_is_never_flagged(self):
        """A real word must never be flagged, at any point while it's being typed."""
        state = keyboard_hook._PerThreadState()
        table = {(0x48, rule_engine.English_HKL): "h", (0x49, rule_engine.English_HKL): "i"}
        with patch.object(keyboard_hook.layout_remap, "remap_key_to_other_layout", self._fake_remap(table)):
            r1 = keyboard_hook.process_key_event(0x48, 30, state, rule_engine.English_HKL, False, False)
            r2 = keyboard_hook.process_key_event(0x49, 31, state, rule_engine.English_HKL, False, False)
        self.assertIsNone(r1)
        self.assertIsNone(r2)

    def test_a_wrong_layout_word_is_flagged_with_language_names_and_a_count_only(self):
        """The core mechanism: physical keys that read as impossible under
        the current layout, but plausible under the other one — exactly
        what a wrong-layout typo looks like. The result must carry ONLY
        language names and a key count, never the characters themselves
        (the privacy guarantee — see test_result_never_carries_raw_text)."""
        state = keyboard_hook._PerThreadState()
        # Physical keys Q then K: "qk" is impossible in English (q not
        # followed by u); the same two keys read as a real-shaped Hebrew
        # pair (ש then ל — neither a final form, not a seed-impossible pair).
        table = {
            (0x51, rule_engine.English_HKL): "q", (0x51, rule_engine.Hebrew_HKL): "ש",
            (0x4B, rule_engine.English_HKL): "k", (0x4B, rule_engine.Hebrew_HKL): "ל",
        }
        with patch.object(keyboard_hook.layout_remap, "remap_key_to_other_layout", self._fake_remap(table)):
            r1 = keyboard_hook.process_key_event(0x51, 16, state, rule_engine.English_HKL, False, False)
            r2 = keyboard_hook.process_key_event(0x4B, 37, state, rule_engine.English_HKL, False, False)
        self.assertIsNone(r1)  # a single letter is never enough evidence
        self.assertIsNotNone(r2)
        self.assertEqual(r2, {"current_language": "english", "other_language": "hebrew", "length": 2})

    def test_result_never_carries_raw_text(self):
        """Privacy guarantee, checked structurally: whatever fields a
        result dict has, none of them may be the actual typed characters."""
        state = keyboard_hook._PerThreadState()
        table = {
            (0x51, rule_engine.English_HKL): "q", (0x51, rule_engine.Hebrew_HKL): "ש",
            (0x4B, rule_engine.English_HKL): "k", (0x4B, rule_engine.Hebrew_HKL): "ל",
        }
        with patch.object(keyboard_hook.layout_remap, "remap_key_to_other_layout", self._fake_remap(table)):
            keyboard_hook.process_key_event(0x51, 16, state, rule_engine.English_HKL, False, False)
            result = keyboard_hook.process_key_event(0x4B, 37, state, rule_engine.English_HKL, False, False)
        self.assertEqual(set(result.keys()), {"current_language", "other_language", "length"})
        for value in result.values():
            self.assertNotIn(value, ("qk", "של", "q", "k", "ש", "ל"))

    def test_an_implausible_reading_in_both_languages_is_not_flagged(self):
        """If the OTHER layout's reading is ALSO implausible, this isn't
        real evidence of a wrong-layout typo — just noise either way."""
        state = keyboard_hook._PerThreadState()
        table = {
            (0x51, rule_engine.English_HKL): "q", (0x51, rule_engine.Hebrew_HKL): "ז",
            (0x4B, rule_engine.English_HKL): "k", (0x4B, rule_engine.Hebrew_HKL): "ש",
        }
        with patch.object(keyboard_hook.layout_remap, "remap_key_to_other_layout", self._fake_remap(table)):
            keyboard_hook.process_key_event(0x51, 16, state, rule_engine.English_HKL, False, False)
            result = keyboard_hook.process_key_event(0x4B, 37, state, rule_engine.English_HKL, False, False)
        self.assertIsNone(result)  # 'זש' is itself a seed-impossible Hebrew pair

    def test_password_field_is_never_buffered(self):
        """_is_password_field_focused reports True for a password control —
        the consumer loop resets and skips entirely on this, before any
        analysis ever runs (see _consumer_loop)."""
        fake_control = type("F", (), {"IsPassword": True})()
        with patch.object(keyboard_hook.auto, "GetFocusedControl", return_value=fake_control):
            self.assertTrue(keyboard_hook._is_password_field_focused())

    def test_a_hung_app_never_holds_up_the_keys(self):
        """Found live 2026-11-14 15:47: an app that stopped answering froze every
        UI Automation call for 74 s. The password question now gets half a
        second; no answer = treated as a password box, at once."""
        import threading as _threading
        release = _threading.Event()
        def hang():
            release.wait(5)
            return type("F", (), {"IsPassword": False})()
        keyboard_hook._password_cache.update(hwnd=None, at=0.0)
        keyboard_hook._password_pending["future"] = None
        try:
            with patch.object(keyboard_hook.auto, "GetFocusedControl", side_effect=hang), \
                 patch.object(keyboard_hook, "_note_stall") as stall:
                start = time.monotonic()
                self.assertTrue(keyboard_hook._is_password_field_focused())
                keyboard_hook._password_cache.update(hwnd=None, at=0.0)
                self.assertTrue(keyboard_hook._is_password_field_focused())  # still hung: no second wait
                self.assertLess(time.monotonic() - start, keyboard_hook.PASSWORD_ANSWER_SECONDS + 0.4)
                stall.assert_called_once()
        finally:
            release.set()
            keyboard_hook._password_pending["future"].result(timeout=5)
            keyboard_hook._password_cache.update(hwnd=None, at=0.0)

    def test_a_key_that_arrives_too_late_is_dropped_not_judged(self):
        """Same finding: keys judged after the freeze were judged against the
        window in front by then. A key over 1.5 s late is dropped."""
        old = time.monotonic() - keyboard_hook.STALE_KEY_SECONDS - 1
        with patch.object(keyboard_hook, "_current_window_identity", return_value=("chrome.exe", "T", 1)), \
             patch.object(keyboard_hook.win32api, "GetKeyboardLayout", return_value=rule_engine.English_HKL), \
             patch.object(keyboard_hook, "_note_stall") as stall, \
             patch.object(keyboard_hook, "process_key_event") as judged, \
             patch.object(keyboard_hook._event_queue, "get", side_effect=[(0x41, 30, False, False, False, old),
                                                                          StopIteration]):
            with self.assertRaises(StopIteration):
                keyboard_hook._consumer_loop()
        judged.assert_not_called()
        self.assertEqual(stall.call_args.args[0], skip_logger.REASON_KEYSTROKE_BACKLOG)
        # the same key on time IS judged
        with patch.object(keyboard_hook, "_current_window_identity", return_value=("chrome.exe", "T", 1)), \
             patch.object(keyboard_hook.win32api, "GetKeyboardLayout", return_value=rule_engine.English_HKL), \
             patch.object(keyboard_hook, "_detection_enabled", return_value=True), \
             patch.object(keyboard_hook, "_is_password_field_focused", return_value=False), \
             patch.object(keyboard_hook, "process_key_event", return_value=None) as judged, \
             patch.object(keyboard_hook._event_queue, "get",
                          side_effect=[(0x41, 30, False, False, False, time.monotonic()), StopIteration]):
            with self.assertRaises(StopIteration):
                keyboard_hook._consumer_loop()
        judged.assert_called_once()

    def test_password_check_failure_fails_closed(self):
        """If UI Automation itself fails, this must not crash the consumer
        loop — and since /code-review 2026-10-21 it fails CLOSED: the key is
        treated as a password key and not analysed (it used to fail open)."""
        keyboard_hook._password_cache.update(hwnd=None, at=0.0)
        with patch.object(keyboard_hook.auto, "GetFocusedControl", side_effect=Exception("boom")):
            self.assertTrue(keyboard_hook._is_password_field_focused())

    def test_fast_path_switch_takes_no_screenshot(self):
        """/code-review 2026-10-21: the fast path used to screenshot the WHOLE
        window (typed text on disk for 60 days). It reads nothing: no shot."""
        import inspect
        source = inspect.getsource(rule_engine.on_focus_change)
        self.assertNotIn("GetWindowRect(hwnd)", source)


class Tier4AutocorrectDecisionTests(unittest.TestCase):
    """Tier 4 Phase 2 (2026-10-14): the pure "should this detection trigger
    a real switch, and to what" decision, and the user's live on/off file.
    The user's own call: act only at CORRECTION_TRIGGER_LENGTH (5) keys —
    never on a 2-4 key detection, the least certain kind."""

    def setUp(self):
        """Points the module's HKL constants at the real values."""
        self._orig = (keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE)
        keyboard_hook.ENGLISH_HKL_VALUE = rule_engine.English_HKL
        keyboard_hook.HEBREW_HKL_VALUE = rule_engine.Hebrew_HKL

    def tearDown(self):
        """Restores the module's HKL constants."""
        keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE = self._orig

    @staticmethod
    def _result(length):
        """A process_key_event-shaped result dict."""
        return {"current_language": "hebrew", "other_language": "english", "length": length}

    def test_trigger_length_is_one_past_the_old_cap_and_reachable(self):
        """The trigger must be reachable: MAX_LENGTH was raised 4->5 for
        exactly this, so a detection can actually report length 5."""
        self.assertEqual(keyboard_hook.CORRECTION_TRIGGER_LENGTH, 5)
        self.assertGreaterEqual(gibberish_detector.IncrementalWordBuffer.MAX_LENGTH,
                                keyboard_hook.CORRECTION_TRIGGER_LENGTH)

    def test_no_detection_never_corrects(self):
        """No result, no switch."""
        self.assertIsNone(keyboard_hook.autocorrect_target(None, rule_engine.Hebrew_HKL))

    def test_detections_below_the_trigger_length_never_correct(self):
        """Lengths 2-4 stay log-only, exactly as Phase 1."""
        for length in (2, 3, 4):
            self.assertIsNone(keyboard_hook.autocorrect_target(self._result(length), rule_engine.Hebrew_HKL), length)

    def test_at_trigger_length_switches_to_the_other_layout(self):
        """At length 5, typing on Hebrew switches to English and vice versa."""
        self.assertEqual(keyboard_hook.autocorrect_target(self._result(5), rule_engine.Hebrew_HKL),
                         rule_engine.English_HKL)
        self.assertEqual(keyboard_hook.autocorrect_target(self._result(5), rule_engine.English_HKL),
                         rule_engine.Hebrew_HKL)

    def test_on_off_switch_follows_the_file_live(self):
        """The user's on/off switch: present = on, absent = off, read at the
        moment of the decision so no restart is needed either way."""
        with patch.object(keyboard_hook.skip_logger.os.path, "exists", return_value=True):
            self.assertTrue(keyboard_hook._autocorrect_enabled())
        with patch.object(keyboard_hook.skip_logger.os.path, "exists", return_value=False):
            self.assertFalse(keyboard_hook._autocorrect_enabled())

    def test_on_off_switch_is_a_different_file_from_phase_1s_opt_in(self):
        """Deleting the Phase 2 file must drop back to log-only, not turn
        Tier 4 off entirely — so the two can never be the same file."""
        self.assertNotEqual(keyboard_hook._AUTOCORRECT_FLAG_FILENAME, keyboard_hook._ENABLE_FLAG_FILENAME)


class Tier4WordEndTests(unittest.TestCase):
    """ends_word — the user's call, 2026-10-14: switch only when the word
    ends (space, Enter, punctuation), never mid-word. Explicit allowlist,
    since Shift/Backspace/arrows are non-letters too."""

    def setUp(self):
        """Real HKL constants."""
        self._orig = (keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE)
        keyboard_hook.ENGLISH_HKL_VALUE = rule_engine.English_HKL
        keyboard_hook.HEBREW_HKL_VALUE = rule_engine.Hebrew_HKL

    def tearDown(self):
        """Restores the module's HKL constants."""
        keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE = self._orig

    def test_space_and_enter_end_a_word_in_either_language(self):
        """The two universal word ends."""
        for target in (rule_engine.English_HKL, rule_engine.Hebrew_HKL):
            self.assertTrue(keyboard_hook.ends_word(0x20, target))
            self.assertTrue(keyboard_hook.ends_word(0x0D, target))

    def test_non_character_keys_never_end_a_word(self):
        """Shift, Caps Lock, Backspace, an arrow: firing on these is exactly
        the mid-word flip the user asked to avoid."""
        for vk in (0x10, 0xA0, 0xA1, 0x14, 0x08, 0x25):
            self.assertFalse(keyboard_hook.ends_word(vk, rule_engine.English_HKL), hex(vk))

    def test_period_ends_an_english_word_but_not_a_hebrew_one(self):
        """On the Hebrew layout '.' types ץ (and ',' ת, ';' ף) — part of a
        Hebrew word, not punctuation after it."""
        for vk in (0xBE, 0xBC, 0xBA):
            self.assertTrue(keyboard_hook.ends_word(vk, rule_engine.English_HKL), hex(vk))
            self.assertFalse(keyboard_hook.ends_word(vk, rule_engine.Hebrew_HKL), hex(vk))

    def test_other_punctuation_ends_a_word_either_way(self):
        """'/' (types '.' on Hebrew) and '-' are punctuation on both layouts."""
        for vk in (0xBF, 0xBD):
            self.assertTrue(keyboard_hook.ends_word(vk, rule_engine.Hebrew_HKL), hex(vk))

    def test_shifted_digit_ends_a_word(self):
        """'!' is Shift+1 — a very common word end in chat."""
        self.assertTrue(keyboard_hook.ends_word(0x31, rule_engine.English_HKL, shift_pressed=True))
        self.assertFalse(keyboard_hook.ends_word(0x31, rule_engine.English_HKL, shift_pressed=False))


class Tier4AutocorrectWiringTests(unittest.TestCase):
    """End-to-end through the real _consumer_loop and the REAL detector:
    'hello' typed on the Hebrew layout comes out as יקךךם (the user's own
    real example). It qualifies at the 5th key but the switch must wait for
    the word to end — and only fire with the on/off file present and focus
    still on that window. What rule_engine receives is identity + layouts +
    a count, never typed characters."""

    HELLO = [0x48, 0x45, 0x4C, 0x4C, 0x4F]

    def setUp(self):
        """Real HKL constants; a recording callback in place of rule_engine's."""
        self._orig = (keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE,
                      keyboard_hook._autocorrect_callback)
        keyboard_hook.ENGLISH_HKL_VALUE = rule_engine.English_HKL
        keyboard_hook.HEBREW_HKL_VALUE = rule_engine.Hebrew_HKL
        self.calls = []
        keyboard_hook._autocorrect_callback = lambda *args: self.calls.append(args)
        self.hello_call = (777, 4242, "chrome.exe", "Page", rule_engine.Hebrew_HKL, rule_engine.English_HKL, 5)

    def tearDown(self):
        """Restores module state."""
        (keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE,
         keyboard_hook._autocorrect_callback) = self._orig

    def _run(self, events, enabled=True, foreground_hwnd=777, layout=None):
        """Feeds events through the real _consumer_loop. Each event is a vk
        code, or a dict {vk, thread, ctrl, shift} for anything unusual."""
        layout = rule_engine.Hebrew_HKL if layout is None else layout
        queue_ = [e if isinstance(e, dict) else {"vk": e} for e in events]
        current = {}

        def get():
            if not queue_:
                raise StopIteration
            current.clear()
            current.update(queue_.pop(0))
            return (current["vk"], 0, bool(current.get("shift")), bool(current.get("ctrl")), False)

        def async_state(vk):
            if vk == keyboard_hook.VK_CONTROL and current.get("ctrl"):
                return 0x8000
            if vk == keyboard_hook.win32con.VK_SHIFT and current.get("shift"):
                return 0x8000
            return 0

        with patch.object(keyboard_hook, "_current_window_identity",
                          side_effect=lambda: ("chrome.exe", "Page", current.get("thread", 4242))), \
             patch.object(keyboard_hook.win32api, "GetKeyboardLayout", return_value=layout & 0xFFFFFFFF), \
             patch.object(keyboard_hook.win32api, "GetAsyncKeyState", side_effect=async_state), \
             patch.object(keyboard_hook.win32api, "GetKeyState", return_value=0), \
             patch.object(keyboard_hook, "_is_password_field_focused", return_value=False), \
             patch.object(keyboard_hook, "_detection_enabled", return_value=True), \
             patch.object(keyboard_hook.skip_logger, "log_skip"), \
             patch.object(keyboard_hook, "_autocorrect_enabled", return_value=enabled), \
             patch.object(keyboard_hook, "_foreground_hwnd_for", return_value=foreground_hwnd), \
             patch.object(keyboard_hook._event_queue, "get", side_effect=get):
            with self.assertRaises(StopIteration):
                keyboard_hook._consumer_loop()

    def test_switches_at_the_space_not_at_the_fifth_key(self):
        """The user's call: no mid-word flip. Five keys alone: nothing yet."""
        self._run(self.HELLO)
        self.assertEqual(self.calls, [])
        self._run(self.HELLO + [0x20])
        self.assertEqual(self.calls, [self.hello_call])

    def test_enter_and_punctuation_also_end_the_word(self):
        """Enter (often ends a chat message) and '.' — for an English target
        '.' is punctuation."""
        self._run(self.HELLO + [0x0D])
        self._run(self.HELLO + [0xBE])
        self.assertEqual(self.calls, [self.hello_call, self.hello_call])

    def test_shift_does_not_cancel_and_shifted_digit_ends_the_word(self):
        """'hello!' — Shift comes between the word and the '!' that ends it."""
        self._run(self.HELLO + [{"vk": 0xA0, "shift": True}, {"vk": 0x31, "shift": True}])
        self.assertEqual(self.calls, [self.hello_call])

    def test_backspace_cancels(self):
        """The user is fixing the word themselves — don't flip under them."""
        self._run(self.HELLO + [0x08, 0x20])
        self.assertEqual(self.calls, [])

    def test_ctrl_shortcut_cancels(self):
        """Ctrl+C after the word is a shortcut, not a word end."""
        self._run(self.HELLO + [{"vk": 0x43, "ctrl": True}, 0x20])
        self.assertEqual(self.calls, [])

    def test_focus_change_cancels(self):
        """The word was typed in another window — never switch this one."""
        self._run(self.HELLO + [{"vk": 0x20, "thread": 9999}])
        self.assertEqual(self.calls, [])

    def test_switch_off_never_corrects(self):
        """File absent: Phase 1 behavior exactly — log only."""
        self._run(self.HELLO + [0x20], enabled=False)
        self.assertEqual(self.calls, [])

    def test_a_four_letter_word_never_corrects(self):
        """'hell' is detected at 4 keys — on its own, still log-only, never a
        switch. (With the letter model on, rule + model agree and it does
        switch — see LetterModelTests.)"""
        with patch.object(keyboard_hook, "_letter_model_disabled", return_value=True):
            self._run(self.HELLO[:4] + [0x20])
        self.assertEqual(self.calls, [])

    def test_focus_moved_at_the_word_end_never_corrects(self):
        """Foreground no longer the judged window: switch nothing."""
        self._run(self.HELLO + [0x20], foreground_hwnd=None)
        self.assertEqual(self.calls, [])

    def test_hebrew_letter_key_does_not_end_an_intended_hebrew_word(self):
        """On the English layout, 'zvush' is impossible English ('zv') but
        reads as Hebrew (זהודי) — target Hebrew. The ',' key that follows is
        ת in Hebrew, part of the word, so only the space fires."""
        keys = [0x5A, 0x56, 0x55, 0x53, 0x48]
        self._run(keys + [0xBC], layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])
        self._run(keys + [0x20], layout=rule_engine.English_HKL)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.Hebrew_HKL)

    def test_tav_mid_word_keeps_a_pending_hebrew_correction(self):
        """/code-review finding 1+2, 2026-10-14: the real sequence the old
        test split into two runs. On English, ',' is ת for someone who meant
        Hebrew — part of the word. It used to end the word and cancel the
        pending switch, so Hebrew words with ת after letter 5 (-ות) were
        never corrected. Only the space fires."""
        keys = [0x5A, 0x56, 0x55, 0x53, 0x48]  # 'zvush' -> זהודי, target Hebrew
        self._run(keys + [0xBC, 0x20], layout=rule_engine.English_HKL)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.Hebrew_HKL)

    def test_apostrophe_inside_an_english_word_does_not_switch_mid_word(self):
        """Finding 3: "couldn't" — the apostrophe is inside the English word.
        Waits for the space instead of switching between "could" and "n't"."""
        self._run(self.HELLO + [0xDE])
        self.assertEqual(self.calls, [])
        self._run(self.HELLO + [0xDE, 0x4E, 0x54, 0x20])
        self.assertEqual(self.calls, [self.hello_call])

    def test_tab_ends_the_word(self):
        """Finding 6: Tab between form fields ends the word — it used to
        cancel the switch instead."""
        self._run(self.HELLO + [0x09])
        self.assertEqual(self.calls, [self.hello_call])

    def test_second_flagged_word_switches_whatever_the_lengths(self):
        """User's call, 2026-10-15: 'and good with' on the Hebrew layout.
        'good' (עםםג) and 'with' ('ןאי) are both flagged but both under 5
        letters; the second one switches at its space."""
        and_ = [0x41, 0x4E, 0x44, 0x20]
        good = [0x47, 0x4F, 0x4F, 0x44, 0x20]
        with_ = [0x57, 0x49, 0x54, 0x48, 0x20]
        # The rule alone: the letter model would catch 'and' (שמג) itself.
        with patch.object(keyboard_hook, "_letter_model_disabled", return_value=True):
            self._run(and_ + good)
            self.assertEqual(self.calls, [])
            self._run(and_ + good + with_)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.English_HKL)

    def test_two_flagged_words_too_far_apart_do_not_switch(self):
        """'good' then two clean words then 'with': not within three words."""
        good = [0x47, 0x4F, 0x4F, 0x44, 0x20]
        and_ = [0x41, 0x4E, 0x44, 0x20]
        with_ = [0x57, 0x49, 0x54, 0x48, 0x20]
        with patch.object(keyboard_hook, "_letter_model_disabled", return_value=True):
            self._run(good + and_ + and_ + with_)
        self.assertEqual(self.calls, [])

    @staticmethod
    def _keys(text):
        """English-layout keys for a string of a-z, space and ','."""
        return [0x20 if c == " " else 0xBC if c == "," else 0x41 + ord(c) - ord("a") for c in text]

    def test_the_users_own_sentence_switches_at_the_first_word(self):
        """Real typing, 2026-10-15: "tuhh tz to tbh t,jhk krauo nkt" is
        אויי אז אם אני אתחיל לרשום מלא on the English layout. Before: nothing
        until word 8. Now tuhh (ends in hh) switches at its own space."""
        self._run(self._keys("tuhh "), layout=rule_engine.English_HKL)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.Hebrew_HKL)

    def test_marks_only_mode_waits_for_a_second_word(self):
        """With ENGLISH_WORD_END_SWITCHES_ALONE off, one hit only marks; two
        marked words within three (t,jhk and nkt) switch at nkt."""
        with patch.object(keyboard_hook, "ENGLISH_WORD_END_SWITCHES_ALONE", False),              patch.object(keyboard_hook, "_letter_model_disabled", return_value=True):
            self._run(self._keys("nkt "), layout=rule_engine.English_HKL)
            self.assertEqual(self.calls, [])
            self._run(self._keys("tuhh tz to tbh t,jhk krauo nkt "), layout=rule_engine.English_HKL)
        self.assertEqual(len(self.calls), 1)

    def test_capitals_skip_the_english_rules(self):
        """Tickers and acronyms are typed in capitals; Hebrew has none."""
        caps = [{"vk": vk, "shift": True} for vk in self._keys("grnt")] + [0x20]
        self._run(caps + caps, layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])

    def test_a_comma_inside_the_word_is_not_an_allowed_word(self):
        """Bug found live, 2026-10-15: "t,v" (אתה) was read as "tv", an
        allowed English word, so the user's whole sentence went unswitched
        until word 8. Real "tv" stays allowed."""
        self._run(self._keys("tv "), layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])
        self._run(self._keys("t,v "), layout=rule_engine.English_HKL)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.Hebrew_HKL)

    def test_comma_between_letters_switches_to_hebrew(self):
        """The comma-inside rule, on a word every other rule passes:
        "kc,ho" is לבתים on the English layout — it has a vowel, no bad
        ending and no bad letter pair. Only the comma between letters gives
        it away (0 of 6,822 real English words had one)."""
        self._run(self._keys("kc,ho "), layout=rule_engine.English_HKL)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.Hebrew_HKL)

    def test_comma_after_a_word_is_ordinary_english(self):
        """English puts the comma after the word: "fine, ok" and "item,"
        never switch."""
        self._run(self._keys("fine, ok item, next "), layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])

    def test_word_end_rule_catches_a_short_english_word(self):
        """The user's rule (2026-10-14): a Hebrew word never ends in a
        regular מ/נ/צ/כ. 'can' typed on the Hebrew layout is בשמ — only 3
        letters, under the 5-letter trigger, but caught and switched at the
        space because the whole word is known by then."""
        self._run([0x43, 0x41, 0x4E, 0x20])
        self.assertEqual(self.calls, [(777, 4242, "chrome.exe", "Page",
                                       rule_engine.Hebrew_HKL, rule_engine.English_HKL, 3)])

    def test_word_end_rule_sees_past_the_five_letter_cap(self):
        """'garden' on Hebrew is עשרגקמ — the giveaway מ is the 6th letter,
        after the buffer stopped growing."""
        self._run([0x47, 0x41, 0x52, 0x44, 0x45, 0x4E, 0x20])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][6], 6)

    def test_word_end_rule_leaves_real_hebrew_alone(self):
        """שלום ends in a final ם; אפ/טיפ-style words end in a regular פ,
        which is allowed on purpose (loanwords)."""
        self._run([0x41, 0x4B, 0x55, 0x4F, 0x20])  # שלום
        self._run([0x55, 0x50, 0x20])              # 'up' -> ופ
        self.assertEqual(self.calls, [])

    def test_word_end_rule_leaves_a_hebrew_typo_alone(self):
        """Measured 2026-11-25: this rule was undone 21-29% of the time — a
        Hebrew word with a regular letter typed at the end (שלומ for שלום,
        המשכ for המשך). The letter model must now agree at every length;
        'can' and 'garden' above still switch. Not every case: גורמ reads
        "durn", English-like enough to still switch (about 2.5% of such typos)."""
        self._run([0x41, 0x4B, 0x55, 0x4E, 0x20])        # שלומ
        self._run([0x56, 0x4E, 0x41, 0x46, 0x20])        # המשכ
        self.assertEqual(self.calls, [])

    def test_word_end_rule_skips_abbreviations(self):
        """מס' — the apostrophe (the W key on Hebrew) ends the abbreviation
        right after a regular ס/מ; it must not count as a wrong-layout word."""
        self._run([0x4E, 0x58, 0x57, 0x20])
        self.assertEqual(self.calls, [])

    def test_word_end_rule_only_applies_on_the_hebrew_layout(self):
        """Typing 'can' on the English layout is just 'can'."""
        self._run([0x43, 0x41, 0x4E, 0x20], layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])

    def test_word_end_rule_ignores_a_single_letter(self):
        """One letter isn't a word to judge."""
        self._run([0x4E, 0x20])
        self.assertEqual(self.calls, [])

    def test_callback_never_receives_typed_characters(self):
        """Privacy, structurally: every argument is an int or the window's
        own exe/title — no string that could be typed content."""
        self._run(self.HELLO + [0x20])
        (hwnd, thread_id, exe, title, from_hkl, to_hkl, length), = self.calls
        for value in (hwnd, thread_id, from_hkl, to_hkl, length):
            self.assertIsInstance(value, int)
        self.assertEqual((exe, title), ("chrome.exe", "Page"))


class SameSiteTitleChangeTests(unittest.TestCase):
    """Real finding, 2026-10-15: Gemini renamed a Hebrew chat and the layout
    flipped to English with no focus change and nothing typed — the new
    title had no page history, so Chrome's app-wide default (English) won.
    Same tab + same site now keeps the current language instead."""

    THREAD, HWND = 8256, 4444
    GEMINI_NEW = "‫Google Gemini - Google Chrome‬"
    GEMINI_NAMED = "‫חוקי סיום מילה בעברית - Google Gemini - Google Chrome‬"

    def setUp(self):
        """Clean per-thread state; Chrome's app-wide default trusted English."""
        self._prev = rule_engine.previous_thread
        for d in (rule_engine.last_title_by_thread, rule_engine.content_decision, rule_engine.last_set):
            d.pop(self.THREAD, None)
        rule_engine.overridden.discard(self.THREAD)
        rule_engine.content_check_in_progress.clear()
        self._patches = [
            patch.dict(rule_engine.learned_defaults, {"chrome.exe": {"history": ["english"] * 5}}),
            patch.dict(rule_engine.page_learned_defaults, {}, clear=True),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        """Restores module state."""
        for p in self._patches:
            p.stop()
        rule_engine.previous_thread = self._prev
        for d in (rule_engine.last_title_by_thread, rule_engine.content_decision, rule_engine.last_set):
            d.pop(self.THREAD, None)
        rule_engine.content_check_in_progress.clear()

    def _title_event(self, title, layout):
        """One real title-change event for the Chrome window; returns the
        layouts the fast path posted."""
        proc = type("P", (), {"name": lambda self: "chrome.exe"})()
        with patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.HWND), \
             patch.object(rule_engine.win32gui, "GetWindowText", return_value=title), \
             patch.object(rule_engine.win32gui, "GetWindowRect", return_value=(0, 0, 1, 1)), \
             patch.object(rule_engine.win32process, "GetWindowThreadProcessId", return_value=(self.THREAD, 1)), \
             patch.object(rule_engine.psutil, "Process", return_value=proc), \
             patch.object(rule_engine.win32api, "GetKeyboardLayout", return_value=layout), \
             patch.object(rule_engine.win32api, "PostMessage") as post, \
             patch.object(rule_engine.decision_logger, "log_auto_change"), \
             patch.object(rule_engine, "_detect_and_record_manual_override", return_value=False), \
             patch.object(rule_engine.threading, "Thread"):
            rule_engine.on_focus_change(None, rule_engine.win32con.EVENT_OBJECT_NAMECHANGE, self.HWND,
                                        rule_engine.win32.lib.win32con.OBJID_WINDOW,
                                        rule_engine.win32.lib.win32con.CHILDID_SELF, self.THREAD, 0)
        return [c.args[3] for c in post.call_args_list]

    def test_site_is_read_from_the_title(self):
        """Same site for a new chat and a named chat; counters and direction
        marks ignored; titles without the shape give None."""
        self.assertEqual(rule_engine._site_of(self.GEMINI_NEW), ("Google Gemini", "Google Chrome"))
        self.assertEqual(rule_engine._site_of(self.GEMINI_NAMED), ("Google Gemini", "Google Chrome"))
        self.assertEqual(rule_engine._site_of("(3) WhatsApp Business - Google Chrome"),
                         rule_engine._site_of("(4) WhatsApp Business - Google Chrome"))
        self.assertIsNone(rule_engine._site_of("Untitled"))

    def test_gemini_renaming_a_hebrew_chat_keeps_hebrew(self):
        """The real sequence: on the new chat in Hebrew, Gemini renames it."""
        rule_engine.previous_thread = self.THREAD
        rule_engine.last_title_by_thread[self.THREAD] = self.GEMINI_NEW
        posted = self._title_event(self.GEMINI_NAMED, rule_engine.Hebrew_HKL)
        self.assertEqual(posted, [rule_engine.Hebrew_HKL])

    def test_switching_to_a_different_site_still_uses_the_app_default(self):
        """A tab with a different site is not a rename — today's behavior."""
        rule_engine.previous_thread = self.THREAD
        rule_engine.last_title_by_thread[self.THREAD] = self.GEMINI_NAMED
        posted = self._title_event("Some video - YouTube - Google Chrome", rule_engine.Hebrew_HKL)
        self.assertEqual(posted, [rule_engine.English_HKL])

    def test_a_trusted_page_history_still_wins(self):
        """The rule only fills the gap when the page has no trusted history."""
        rule_engine.previous_thread = self.THREAD
        rule_engine.last_title_by_thread[self.THREAD] = self.GEMINI_NEW
        key = rule_engine._page_key("chrome.exe", self.GEMINI_NAMED)
        rule_engine.page_learned_defaults[key] = {"history": ["english"] * 5}
        posted = self._title_event(self.GEMINI_NAMED, rule_engine.Hebrew_HKL)
        self.assertEqual(posted, [rule_engine.English_HKL])

    def test_arriving_from_another_window_is_not_a_rename(self):
        """Only a title change inside the same window counts."""
        rule_engine.previous_thread = 1111
        rule_engine.last_title_by_thread[self.THREAD] = self.GEMINI_NEW
        posted = self._title_event(self.GEMINI_NAMED, rule_engine.Hebrew_HKL)
        self.assertEqual(posted, [rule_engine.English_HKL])


class RetrainedModelSwapTests(unittest.TestCase):
    """2026-10-15: Tier 3 now runs a model retrained with 700 hand-labeled
    real texts and a third answer, "noise". The user's condition for the
    swap: the old model is kept and he can switch back any time."""

    def test_both_models_exist_and_only_the_new_one_knows_noise(self):
        """The old file is still there, untouched in shape; the new one adds noise."""
        import predict_language as pl
        import joblib
        old = joblib.load(pl.OLD_MODEL_FILE)["clf"].classes_
        new = joblib.load(pl.MODEL_FILE)["clf"].classes_
        self.assertEqual(sorted(old), ["english", "hebrew"])
        self.assertEqual(sorted(new), ["english", "hebrew", "noise"])

    def test_rollback_file_switches_back_to_the_old_model_live(self):
        """use_old_language_model.on next to the exe -> the old model, read
        on every call so no restart is needed."""
        import predict_language as pl
        with patch.object(pl.os.path, "exists", return_value=True):
            self.assertEqual(pl.active_model_file(), pl.OLD_MODEL_FILE)
        with patch.object(pl.os.path, "exists", return_value=False):
            self.assertEqual(pl.active_model_file(), pl.MODEL_FILE)

    def test_not_real_text_is_never_a_language_decision(self):
        """A "noise" answer keeps the current layout and is logged as noise,
        however confident it is."""
        control = _FakeControl(rect=_FakeRect(100, 100, 600, 160), name="")
        with patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=12345), \
             patch.object(rule_engine.auto, "GetFocusedControl", return_value=control), \
             patch.object(rule_engine, "read_region", return_value="File Edit Selection View"), \
             patch.object(rule_engine, "_rejected_as_ui_noise", return_value=None), \
             patch.object(rule_engine, "predict_language",
                          return_value=("noise", {"noise": 0.97, "english": 0.02, "hebrew": 0.01})), \
             patch.object(rule_engine, "log_decision"), \
             patch.object(rule_engine.skip_logger, "log_skip") as log_skip:
            result = rule_engine.decide_with_content(12345, rule_engine.English_HKL, "Page", "x.exe", 7)
        self.assertEqual(result, (rule_engine.English_HKL, None))
        self.assertEqual(log_skip.call_args.args[3], skip_logger.REASON_REJECTED_NOISE)


class Tier4ReviewFixTests(unittest.TestCase):
    """The remaining /code-review findings on commit 674fdfa, 2026-10-14."""

    def setUp(self):
        """Real HKL constants."""
        self._orig = (keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE,
                      keyboard_hook._autocorrect_callback)
        keyboard_hook.ENGLISH_HKL_VALUE = rule_engine.English_HKL
        keyboard_hook.HEBREW_HKL_VALUE = rule_engine.Hebrew_HKL

    def tearDown(self):
        """Restores module state."""
        (keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE,
         keyboard_hook._autocorrect_callback) = self._orig

    def test_no_correction_when_the_layout_is_already_right(self):
        """Finding 5: the layout changed between the 5th key and the space.
        Switching English to English would log a fake correction."""
        calls = []
        keyboard_hook._autocorrect_callback = lambda *a: calls.append(a)
        with patch.object(keyboard_hook, "_autocorrect_enabled", return_value=True), \
             patch.object(keyboard_hook, "_foreground_hwnd_for", return_value=777):
            keyboard_hook._fire_autocorrect(1, "x.exe", "t", rule_engine.English_HKL, rule_engine.English_HKL, 5)
        self.assertEqual(calls, [])

    def test_modifiers_are_captured_when_the_key_is_pressed(self):
        """Finding 4: Shift is read inside the hook, at press time, and
        queued with the key — not later, after the user may have let go."""
        event = keyboard_hook.LowLevelKeyboardInputEvent(0x31, 2, 0, 0, None)
        shift_only = lambda vk: 0x8000 if vk == keyboard_hook.win32con.VK_SHIFT else 0
        with patch.object(keyboard_hook.win32api, "GetAsyncKeyState", side_effect=shift_only), \
             patch.object(keyboard_hook.user32, "CallNextHookEx", return_value=0), \
             patch.object(keyboard_hook, "_event_queue", queue.Queue()) as q:
            keyboard_hook._hook_proc(0, keyboard_hook.WM_KEYDOWN, ctypes.addressof(event))
            item = q.get_nowait()
            self.assertEqual(item[:5], (0x31, 2, True, False, False))
            self.assertAlmostEqual(item[5], time.monotonic(), delta=5)  # when it was pressed (2026-11-14)

    def test_one_shared_answer_for_letter_keys(self):
        """Finding 7: layout_remap.is_letter_key is the single answer, used by
        both the word buffer and the word-end trigger."""
        for vk in (layout_remap.VK_OEM_1, layout_remap.VK_OEM_COMMA, layout_remap.VK_OEM_PERIOD):
            self.assertTrue(layout_remap.is_letter_key(vk, rule_engine.Hebrew_HKL))
            self.assertFalse(layout_remap.is_letter_key(vk, rule_engine.Hebrew_HKL, shift_pressed=True))
            self.assertFalse(layout_remap.is_letter_key(vk, rule_engine.English_HKL))
        self.assertTrue(layout_remap.is_letter_key(0x51, rule_engine.English_HKL))   # q
        self.assertFalse(layout_remap.is_letter_key(0x51, rule_engine.Hebrew_HKL))   # q -> '/'


class ShiftDoesNotSplitAWordTests(unittest.TestCase):
    """Found 2026-10-14 while building the word-end trigger: Shift and Caps
    Lock were treated as word boundaries, splitting mixed-case words and
    resetting detection mid-word. They type no character themselves."""

    def test_shift_keeps_the_word_in_progress(self):
        """Buffer survives a Shift press between letters."""
        state = keyboard_hook._PerThreadState()
        state.chars.push("a")
        state.raw_keys.append((0x41, 0))
        for vk in (0x10, 0xA0, 0xA1, 0x14):
            self.assertIsNone(keyboard_hook.process_key_event(vk, 0, state, rule_engine.English_HKL, False, False))
        self.assertEqual(state.chars.text(), "a")
        self.assertEqual(len(state.raw_keys), 1)

    def test_reset_cancels_a_pending_correction(self):
        """Every reset path (focus, Ctrl/Alt, password field) cancels it."""
        state = keyboard_hook._PerThreadState()
        state.pending_correction = (rule_engine.English_HKL, 5)
        state.reset()
        self.assertIsNone(state.pending_correction)


class ApplyTier4CorrectionTests(unittest.TestCase):
    """rule_engine.apply_tier4_correction — the three design decisions made
    with the user on 2026-10-14, plus the false-override trap it exists to
    avoid (a switch posted behind rule_engine's back would be recorded as
    the USER's manual override)."""

    HWND, THREAD = 555, 8080

    def setUp(self):
        """Clean per-thread state for the test thread id."""
        for d in (rule_engine.last_set, rule_engine.last_switch_time, rule_engine.content_decision):
            d.pop(self.THREAD, None)
        rule_engine.overridden.discard(self.THREAD)
        rule_engine.tier4_corrected.discard(self.THREAD)

    tearDown = setUp

    def _apply(self, foreground=None):
        """Calls apply_tier4_correction with every OS/disk side effect mocked."""
        fg = self.HWND if foreground is None else foreground
        with patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=fg), \
             patch.object(rule_engine.win32api, "PostMessage") as post, \
             patch.object(rule_engine.decision_logger, "log_auto_change") as log_auto, \
             patch.object(rule_engine, "save_learned_default") as save_app, \
             patch.object(rule_engine, "save_page_learned_default") as save_page, \
             patch.object(rule_engine.skip_logger, "log_skip") as log_skip:
            applied = rule_engine.apply_tier4_correction(
                self.HWND, self.THREAD, "notepad.exe", "Page",
                rule_engine.Hebrew_HKL, rule_engine.English_HKL, 5)
        return applied, post, log_auto, save_app, save_page, log_skip

    def test_switch_goes_through_rule_engines_own_bookkeeping(self):
        """last_set/last_switch_time updated exactly like any CKILS switch,
        so the override detector sees "layout == what CKILS set" and never
        mistakes Tier 4's switch for the user's."""
        applied, post, *_ = self._apply()
        self.assertTrue(applied)
        post.assert_called_once_with(self.HWND, rule_engine.win32con.WM_INPUTLANGCHANGEREQUEST,
                                     0, rule_engine.English_HKL)
        self.assertEqual(rule_engine.last_set[self.THREAD], rule_engine.English_HKL)
        self.assertIn(self.THREAD, rule_engine.last_switch_time)
        self.assertIn(self.THREAD, rule_engine.tier4_corrected)
        self.assertEqual(rule_engine.content_decision[self.THREAD], rule_engine.English_HKL)

    def test_manual_override_wins(self):
        """Design decision 1: the user's own manual override is respected —
        while the layout is still the one the user chose (Hebrew here)."""
        rule_engine.overridden.add(self.THREAD)
        rule_engine.override_hkl[self.THREAD] = rule_engine.Hebrew_HKL
        rule_engine.override_strikes.pop(self.THREAD, None)
        try:
            applied, post, *_ = self._apply()
        finally:
            rule_engine.overridden.discard(self.THREAD)
            rule_engine.override_hkl.pop(self.THREAD, None)
            rule_engine.override_strikes.pop(self.THREAD, None)
        self.assertFalse(applied)
        post.assert_not_called()
        self.assertNotIn(self.THREAD, rule_engine.tier4_corrected)

    def test_two_wrong_layout_words_outvote_a_manual_switch(self):
        """Found live 2026-10-18: a "manual switch" the user never made
        blocked Tier 4 for a whole English message typed on Hebrew. The
        first strong word still respects it; the second outvotes it."""
        rule_engine.overridden.add(self.THREAD)
        rule_engine.override_hkl[self.THREAD] = rule_engine.Hebrew_HKL
        rule_engine.override_strikes.pop(self.THREAD, None)
        try:
            first, post1, *_ = self._apply()
            second, post2, *_ = self._apply()
            still_overridden = self.THREAD in rule_engine.overridden
        finally:
            rule_engine.overridden.discard(self.THREAD)
            rule_engine.override_hkl.pop(self.THREAD, None)
            rule_engine.override_strikes.pop(self.THREAD, None)
        self.assertFalse(first)
        post1.assert_not_called()
        self.assertTrue(second)
        self.assertFalse(still_overridden)

    def test_a_stale_override_does_not_block(self):
        """Found live 2026-10-18: the user chose Hebrew by hand, something
        later set English, and Hebrew typed on English was never fixed.
        The override no longer describes the keyboard: Tier 4 proceeds."""
        rule_engine.overridden.add(self.THREAD)
        rule_engine.override_hkl[self.THREAD] = rule_engine.English_HKL
        try:
            applied, post, *_ = self._apply()
        finally:
            rule_engine.overridden.discard(self.THREAD)
            rule_engine.override_hkl.pop(self.THREAD, None)
        self.assertTrue(applied)

    def test_never_feeds_learned_defaults(self):
        """Design decision 2: kept separate from trust history."""
        _, _, _, save_app, save_page, _ = self._apply()
        save_app.assert_not_called()
        save_page.assert_not_called()

    def test_logged_without_a_screenshot(self):
        """Logged in the decision history, tagged, and with no screenshot
        rect — a screenshot would capture the garbled text just typed."""
        _, _, log_auto, *_ = self._apply()
        reason = log_auto.call_args.args[5]
        self.assertEqual(reason["mechanism"], "tier4_gibberish")
        self.assertNotIn("screenshot_rect", reason)

    def test_focus_moved_switches_nothing(self):
        """Never switches a window that isn't the foreground one anymore."""
        applied, post, *_ = self._apply(foreground=999)
        self.assertFalse(applied)
        post.assert_not_called()

    def test_tier4_correction_clears_with_the_visit(self):
        """Same lifecycle as a manual override: gone once focus leaves."""
        self._apply()
        rule_engine._reset_visit_state(self.THREAD)
        self.assertNotIn(self.THREAD, rule_engine.tier4_corrected)


class Tier3RespectsTier4Tests(unittest.TestCase):
    """Without this, Tier 3's next poll could read English UI chrome,
    disagree with Tier 4's correction, and flip it straight back — a
    ping-pong between OCR and the user's own typing."""

    HWND, THREAD = 556, 8081

    def setUp(self):
        """Clean state for the test thread."""
        rule_engine.overridden.discard(self.THREAD)
        rule_engine.tier4_corrected.discard(self.THREAD)

    tearDown = setUp

    def test_tier3_holds_off_after_a_tier4_correction(self):
        """A confident disagreeing Tier 3 read is NOT applied this visit."""
        rule_engine.tier4_corrected.add(self.THREAD)
        with patch.object(rule_engine.auto, "InitializeUIAutomationInCurrentThread"), \
             patch.object(rule_engine, "decide_with_content", return_value=(rule_engine.English_HKL, {})), \
             patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.HWND), \
             patch.object(rule_engine.win32gui, "GetWindowText", return_value="Page"), \
             patch.object(rule_engine.win32api, "PostMessage") as post, \
             patch.object(rule_engine.skip_logger, "log_skip") as log_skip:
            changed = rule_engine.apply_content_correction(
                self.HWND, self.THREAD, "chrome.exe", rule_engine.Hebrew_HKL, "Page")
        self.assertFalse(changed)
        post.assert_not_called()
        self.assertEqual(log_skip.call_args.args[3], skip_logger.REASON_TIER4_RESPECTED)


class Tier3WaitsWhileTypingTests(unittest.TestCase):
    """Found live 2026-10-17: a Tier 3 poll read claude.ai's "Let's noodle"
    greeting and switched Hebrew typing to English mid-sentence. While the
    user is typing in a window, a screen read never changes its language."""

    HWND, THREAD = 557, 8082

    def setUp(self):
        """Clean state: no override, no Tier 4 correction, no typing."""
        rule_engine.overridden.discard(self.THREAD)
        rule_engine.tier4_corrected.discard(self.THREAD)
        keyboard_hook._last_typed.clear()

    tearDown = setUp

    def _apply(self):
        """A confident Tier 3 read saying English, for a Hebrew window."""
        with patch.object(rule_engine.auto, "InitializeUIAutomationInCurrentThread"), \
             patch.object(rule_engine, "decide_with_content", return_value=(rule_engine.English_HKL, {})), \
             patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.HWND), \
             patch.object(rule_engine.win32gui, "GetWindowText", return_value="Page"), \
             patch.object(rule_engine.win32api, "PostMessage") as post, \
             patch.object(rule_engine.decision_logger, "log_auto_change"), \
             patch.object(rule_engine.skip_logger, "log_skip") as log_skip:
            changed = rule_engine.apply_content_correction(
                self.HWND, self.THREAD, "chrome.exe", rule_engine.Hebrew_HKL, "Page")
        return changed, post, log_skip

    def test_holds_off_while_the_user_is_typing(self):
        """A key typed in this window just now: the read is not applied."""
        keyboard_hook._last_typed[(self.THREAD, "Page")] = time.time()
        changed, post, log_skip = self._apply()
        self.assertFalse(changed)
        post.assert_not_called()
        self.assertEqual(log_skip.call_args.args[3], skip_logger.REASON_TYPING_RESPECTED)

    def test_applies_after_a_real_pause(self):
        """Last key long enough ago: the read applies as before."""
        keyboard_hook._last_typed[(self.THREAD, "Page")] = time.time() - rule_engine.TYPING_HOLD_SECONDS - 1
        changed, post, _ = self._apply()
        self.assertTrue(changed)
        post.assert_called_once()

    def test_typing_in_another_tab_does_not_hold_this_one(self):
        """Browser tabs share a thread: typing is per window title."""
        keyboard_hook._last_typed[(self.THREAD, "Other tab")] = time.time()
        changed, _, _ = self._apply()
        self.assertTrue(changed)

    def test_the_hook_records_a_time_never_the_key(self):
        """Privacy: what's stored per window is a single float timestamp."""
        keyboard_hook._last_typed[(1, "t")] = time.time()
        self.assertTrue(keyboard_hook.typed_recently(1, "t", 10))
        self.assertIsInstance(keyboard_hook._last_typed[(1, "t")], float)


class WeakerReadTests(unittest.TestCase):
    """The user's idea, 2026-10-17: within one visit, a later screen read
    may change the language only if it's at least as confident as the read
    that decided it. claude.ai's "Let's noodle" greeting (0.67) had
    overturned Hebrew sentences read at 0.99."""

    HWND, THREAD = 558, 8083

    def setUp(self):
        """This visit already decided Hebrew from a 0.99 read."""
        rule_engine.overridden.discard(self.THREAD)
        rule_engine.tier4_corrected.discard(self.THREAD)
        keyboard_hook._last_typed.clear()
        keyboard_hook._typed_languages.clear()
        rule_engine.content_decision[self.THREAD] = rule_engine.Hebrew_HKL
        rule_engine.content_confidence[self.THREAD] = 0.99

    def tearDown(self):
        """Clears this visit's decision."""
        rule_engine.content_decision.pop(self.THREAD, None)
        rule_engine.content_confidence.pop(self.THREAD, None)

    def _apply(self, confidence):
        """A Tier 3 read saying English at `confidence`."""
        with patch.object(rule_engine.auto, "InitializeUIAutomationInCurrentThread"), \
             patch.object(rule_engine, "decide_with_content",
                          return_value=(rule_engine.English_HKL, {"confidence": confidence})), \
             patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.HWND), \
             patch.object(rule_engine.win32gui, "GetWindowText", return_value="Page"), \
             patch.object(rule_engine.win32api, "PostMessage") as post, \
             patch.object(rule_engine.decision_logger, "log_auto_change"), \
             patch.object(rule_engine.skip_logger, "log_skip") as log_skip:
            changed = rule_engine.apply_content_correction(
                self.HWND, self.THREAD, "chrome.exe", rule_engine.Hebrew_HKL, "Page")
        return changed, post, log_skip

    def test_a_weaker_read_cannot_overturn_the_visit(self):
        """0.67 against 0.99: not applied, logged as weaker_read."""
        changed, post, log_skip = self._apply(0.67)
        self.assertFalse(changed)
        post.assert_not_called()
        self.assertEqual(log_skip.call_args.args[3], skip_logger.REASON_WEAKER_READ)

    def test_an_equally_or_more_confident_read_still_can(self):
        """A clear read of new content (WhatsApp: same title, new chat)."""
        changed, post, _ = self._apply(0.99)
        self.assertTrue(changed)
        self.assertEqual(rule_engine.content_confidence[self.THREAD], 0.99)

    def test_the_first_read_of_a_visit_has_no_limit(self):
        """Nothing decided yet this visit: any confident read applies."""
        rule_engine.content_decision.pop(self.THREAD)
        rule_engine.content_confidence.pop(self.THREAD)
        changed, _, _ = self._apply(0.67)
        self.assertTrue(changed)


class LoneFinalLetterTests(unittest.TestCase):
    """Found live 2026-10-20: "i have put something" typed on the Hebrew
    layout switched only at word 4. "i" there is ן alone, and a final form
    is never a whole Hebrew word — except as the last letter of an acronym
    after the quote mark (נדל"ן, בע"מ), which must stay Hebrew."""

    setUp = Tier4AutocorrectWiringTests.setUp
    tearDown = Tier4AutocorrectWiringTests.tearDown
    _run = Tier4AutocorrectWiringTests._run

    def test_i_alone_switches_at_the_first_word(self):
        self._run([0x49, 0x20])  # "i" on the Hebrew layout: ן
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.English_HKL)

    def test_acronyms_ending_in_a_final_letter_stay_hebrew(self):
        quote = {"vk": 0xDE, "shift": True}  # " on the Hebrew layout
        nadlan = [0x42, 0x53, 0x4B, quote, 0x49, 0x20]   # נדל"ן
        baam = [0x43, 0x47, quote, 0x4F, 0x20]            # בע"מ
        with patch.object(keyboard_hook, "_letter_model_disabled", return_value=True):
            self._run(nadlan + baam)
        self.assertEqual(self.calls, [])

    def test_a_lone_regular_letter_is_not_judged(self):
        """ו or ה alone are real Hebrew words."""
        self._run([0x55, 0x20, 0x56, 0x20])
        self.assertEqual(self.calls, [])


class LoneFinalLetterAfterEditTests(unittest.TestCase):
    """Found live 2026-10-20 in Gemini: "שאמ", Backspace, "ם" — after the
    edit the ם looked like a one-letter word ("i" on Hebrew) and switched
    mid-Hebrew. The lone-final-letter rule needs a real word start."""

    setUp = Tier4AutocorrectWiringTests.setUp
    tearDown = Tier4AutocorrectWiringTests.tearDown
    _run = Tier4AutocorrectWiringTests._run

    def test_a_final_letter_typed_after_backspace_stays_hebrew(self):
        with patch.object(keyboard_hook, "_letter_model_disabled", return_value=True):
            self._run([0x41, 0x54, 0x4E, 0x08, 0x4F, 0x20])  # ש א מ ⌫ ם
        self.assertEqual(self.calls, [])

    def test_i_after_a_space_still_switches(self):
        self._run([0x41, 0x4B, 0x55, 0x4F, 0x20, 0x49, 0x20])  # שלום ן
        self.assertEqual(len(self.calls), 1)


class ArrivalResyncTests(unittest.TestCase):
    """Confirmed 2026-10-20 (seconds_since_arrival = 1.9): a "manual switch"
    seconds after arriving is Windows re-syncing the previous window's
    language. It's carry-over, not the user — but later it's the user."""

    THREAD = 8090

    def setUp(self):
        for d in (rule_engine.last_set, rule_engine.last_switch_time, rule_engine.pending_override,
                  rule_engine.visit_started, rule_engine.reassert_attempts):
            d.pop(self.THREAD, None)
        rule_engine.overridden.discard(self.THREAD)
        rule_engine.matched_this_visit.discard(self.THREAD)

    tearDown = setUp

    def _mismatch_twice(self, seconds_since_arrival):
        rule_engine.last_set[self.THREAD] = rule_engine.English_HKL
        rule_engine.matched_this_visit.add(self.THREAD)  # it matched once already this visit
        rule_engine.visit_started[self.THREAD] = time.time() - seconds_since_arrival
        with patch.object(rule_engine, "log_override"), \
             patch.object(rule_engine, "save_learned_default"), \
             patch.object(rule_engine, "save_page_learned_default"), \
             patch.object(rule_engine.decision_logger, "log_manual_override") as logged, \
             patch.object(rule_engine.skip_logger, "log_skip"), \
             patch.object(rule_engine.win32api, "PostMessage"):
            for _ in range(2):
                rule_engine._detect_and_record_manual_override(
                    self.THREAD, "Code.exe", "t", rule_engine.Hebrew_HKL, hwnd=55)
        return logged

    def test_a_switch_two_seconds_after_arriving_is_not_the_user(self):
        logged = self._mismatch_twice(2)
        self.assertNotIn(self.THREAD, rule_engine.overridden)
        logged.assert_not_called()

    def test_a_switch_thirty_seconds_after_arriving_is_the_user(self):
        logged = self._mismatch_twice(30)
        self.assertIn(self.THREAD, rule_engine.overridden)
        logged.assert_called_once()


class EnglishMidHebrewTests(unittest.TestCase):
    """The user's habit, 2026-10-20: mid-Hebrew, holding Shift types English
    capitals on the Hebrew layout ("CKILS"). That's English on purpose — no
    switch — logged as english_mid_hebrew (a letter count, never letters)."""

    setUp = Tier4AutocorrectWiringTests.setUp
    tearDown = Tier4AutocorrectWiringTests.tearDown
    _run = Tier4AutocorrectWiringTests._run

    CKILS = [{"vk": vk, "shift": True} for vk in (0x43, 0x4B, 0x49, 0x4C, 0x53)]

    def test_capitals_mid_hebrew_never_switch(self):
        akuo = [0x41, 0x4B, 0x55, 0x4F, 0x20]   # שלום
        self._run(akuo + self.CKILS + [0x20] + akuo + self.CKILS + [0x20])
        self.assertEqual(self.calls, [])

    def test_a_capital_only_at_the_start_is_still_corrected(self):
        """"Hello" typed on the Hebrew layout by mistake."""
        self._run([{"vk": 0x48, "shift": True}, 0x45, 0x4C, 0x4C, 0x4F, 0x20])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.English_HKL)

    def test_it_is_logged_as_english_mid_hebrew_with_a_count_only(self):
        state = keyboard_hook._PerThreadState()
        for vk in (0x43, 0x4B, 0x49, 0x4C, 0x53):
            keyboard_hook.process_key_event(vk, 0, state, rule_engine.Hebrew_HKL, False, False, shift_pressed=True)
        with patch.object(keyboard_hook.skip_logger, "log_skip") as log_skip, \
             patch.object(keyboard_hook, "_fire_autocorrect") as fire:
            keyboard_hook._handle_word_end(state, 0x20, False, rule_engine.Hebrew_HKL, 1, "x.exe", "t")
        fire.assert_not_called()
        self.assertEqual(log_skip.call_args.args[3], skip_logger.REASON_ENGLISH_MID_HEBREW)
        self.assertEqual(log_skip.call_args.args[4], "len=5")

    # Found live 2026-10-22/23 (20:02, 10:53, 14:42): a Hebrew prefix letter
    # typed straight onto the capitals — בSHIFT, לIMAGES, לTRAIN — made the
    # word not "all capitals", so it switched to English mid-Hebrew.
    @staticmethod
    def _word(prefix_keys, capitals):
        return [{"vk": vk, "shift": False} for vk in prefix_keys] + \
               [{"vk": ord(c), "shift": True} for c in capitals]

    def test_a_hebrew_prefix_before_capitals_never_switches(self):
        akuo = [0x41, 0x4B, 0x55, 0x4F, 0x20]   # שלום
        for prefix, word in (([0x43], "SHIFT"), ([0x4B], "IMAGES"), ([0x4B], "TRAIN"),
                             ([0x55, 0x4B], "PROJECT"), ([0x55, 0x46, 0x41], "CNN")):  # ב ל ל ול וכש
            self.calls.clear()
            self._run(akuo + self._word(prefix, word) + [0x20] + akuo)
            self.assertEqual(self.calls, [], (prefix, word))

    def test_it_is_logged_with_the_prefix_counted(self):
        state = keyboard_hook._PerThreadState()
        keyboard_hook.process_key_event(0x4B, 0, state, rule_engine.Hebrew_HKL, False, False, shift_pressed=False)
        for c in "TRAIN":
            keyboard_hook.process_key_event(ord(c), 0, state, rule_engine.Hebrew_HKL, False, False, shift_pressed=True)
        self.assertTrue(keyboard_hook.english_mid_hebrew(state, rule_engine.Hebrew_HKL))

    def test_only_prefix_letters_and_at_most_three(self):
        def on_purpose(prefix_keys, capitals="TEST"):
            state = keyboard_hook._PerThreadState()
            for vk in prefix_keys:
                keyboard_hook.process_key_event(vk, 0, state, rule_engine.Hebrew_HKL, False, False, shift_pressed=False)
            for c in capitals:
                keyboard_hook.process_key_event(ord(c), 0, state, rule_engine.Hebrew_HKL, False, False, shift_pressed=True)
            return keyboard_hook.english_mid_hebrew(state, rule_engine.Hebrew_HKL)
        self.assertTrue(on_purpose([0x55, 0x46, 0x41]))          # וכש — three prefixes
        self.assertFalse(on_purpose([0x55, 0x46, 0x41, 0x56]))   # four letters: not a prefix
        self.assertFalse(on_purpose([0x52]))                     # ר is no prefix
        self.assertFalse(on_purpose([0x4B], ""))                 # ל alone: no capitals at all

    def test_plain_letters_after_the_capitals_are_still_corrected(self):
        """"lHello"-style: once a capital came, every later letter must be one."""
        state = keyboard_hook._PerThreadState()
        keyboard_hook.process_key_event(0x4B, 0, state, rule_engine.Hebrew_HKL, False, False, shift_pressed=False)
        keyboard_hook.process_key_event(0x48, 0, state, rule_engine.Hebrew_HKL, False, False, shift_pressed=True)
        for vk in (0x45, 0x4C, 0x4C, 0x4F):
            keyboard_hook.process_key_event(vk, 0, state, rule_engine.Hebrew_HKL, False, False, shift_pressed=False)
        self.assertFalse(keyboard_hook.english_mid_hebrew(state, rule_engine.Hebrew_HKL))


class TwoLetterWordEndTests(unittest.TestCase):
    """Found live twice (2026-10-16, 2026-10-17): "הצ" — the start of הצד,
    with a space typed too early — ends in a regular צ like "an" (שמ) does,
    and switched to English mid-sentence. For 2 letters the letter model
    must agree it's English."""

    setUp = Tier4AutocorrectWiringTests.setUp
    tearDown = Tier4AutocorrectWiringTests.tearDown
    _run = Tier4AutocorrectWiringTests._run

    def test_a_hebrew_fragment_does_not_switch(self):
        """"הצ" on the Hebrew layout is the V and M keys."""
        self._run([0x56, 0x4D, 0x20])
        self.assertEqual(self.calls, [])

    def test_a_real_two_letter_english_word_still_switches(self):
        """"an" on the Hebrew layout is שמ."""
        self._run([0x41, 0x4E, 0x20])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.English_HKL)


class OverrideBelongsToItsPageTests(unittest.TestCase):
    """Found live 2026-10-18: a manual switch in Chrome's New Tab page kept
    blocking Tier 4 in another tab two minutes later (tabs share a thread).
    A new page ends the override, like leaving the window."""

    def test_a_new_page_in_the_same_thread_ends_the_override(self):
        harness = SameSiteTitleChangeTests("test_site_is_read_from_the_title")
        harness.setUp()
        try:
            rule_engine.previous_thread = harness.THREAD
            rule_engine.last_title_by_thread[harness.THREAD] = "‫כרטיסייה חדשה - Google Chrome‬"
            rule_engine.overridden.add(harness.THREAD)
            harness._title_event("Liran-Martfel/CKILS - GitHub - Google Chrome", rule_engine.Hebrew_HKL)
            self.assertNotIn(harness.THREAD, rule_engine.overridden)
        finally:
            rule_engine.overridden.discard(harness.THREAD)
            harness.tearDown()


class WhatsAppCounterAndPunctuationTests(unittest.TestCase):
    """Found live 2026-10-18 on WhatsApp: "fi tbh husg fcr' ,usv" (כן אני יודע
    כבר, תודה) switched only at word 5. The unread counter in the tab title
    went (8) -> (6) and CKILS took it for a new page (switching to English);
    and "fcr'" — כבר plus the Hebrew comma, the ' key on English — was never
    checked, because only space/Enter/Tab ran the English-layout checks."""

    setUp = Tier4AutocorrectWiringTests.setUp
    tearDown = Tier4AutocorrectWiringTests.tearDown
    _run = Tier4AutocorrectWiringTests._run
    _keys = staticmethod(Tier4AutocorrectWiringTests._keys)

    def test_a_word_ending_in_the_hebrew_comma_is_checked(self):
        """"fcr'" on the English layout: no vowel, switches at the '."""
        self._run(self._keys("fcr") + [0xDE, 0x20], layout=rule_engine.English_HKL)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.Hebrew_HKL)

    def test_english_contractions_and_paths_stay_english(self):
        """The part before an apostrophe or slash is judged like a word."""
        keys = []
        for word in ("don't", "isn't", "wouldn't", "i'm", "let's", "usr/bin", "and/or"):
            keys += [0xDE if c == "'" else 0xBF if c == "/" else 0x41 + ord(c) - ord("a") for c in word] + [0x20]
        self._run(keys, layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])

    def test_a_counter_only_title_change_is_the_same_page(self):
        """(8) -> (6): nothing posted, even though the "(6)" title has a
        trusted English history of its own."""
        harness = SameSiteTitleChangeTests("test_site_is_read_from_the_title")
        harness.setUp()
        try:
            new = "‪(6) WhatsApp Business - Google Chrome‬"
            rule_engine.page_learned_defaults[rule_engine._page_key("chrome.exe", new)] = {"history": ["english"] * 5}
            rule_engine.previous_thread = harness.THREAD
            rule_engine.last_title_by_thread[harness.THREAD] = "‪(8) WhatsApp Business - Google Chrome‬"
            posted = harness._title_event(new, rule_engine.Hebrew_HKL)
            self.assertEqual(rule_engine.last_title_by_thread[harness.THREAD], new)
        finally:
            harness.tearDown()
        self.assertEqual(posted, [])

    def test_the_typed_record_ignores_the_counter(self):
        """Hebrew typed under "(8)" still counts under "(6)"."""
        keyboard_hook._typed_languages.clear()
        try:
            keyboard_hook._typed_languages[(5, keyboard_hook._title_key("(8) WhatsApp Business"))] = \
                collections.deque(["hebrew"] * 3)
            self.assertEqual(keyboard_hook.typed_language(5, "(6) WhatsApp Business"), "hebrew")
        finally:
            keyboard_hook._typed_languages.clear()


class UpdaterTests(unittest.TestCase):
    """The user's call, 2026-10-21: tell the user when a newer CKILS is out.
    The only connection CKILS makes; nothing is downloaded or run by itself."""

    def setUp(self):
        import updater
        self.updater = updater
        self.tmp = tempfile.mkdtemp(prefix="ckils_update_")
        self._dir = patch.object(updater.skip_logger, "_persistent_dir", return_value=self.tmp)
        self._dir.start()

    def tearDown(self):
        self._dir.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _check(self, tag, notes="**New:** faster", now=1000.0):
        shown = []
        with patch.object(self.updater, "fetch_latest", return_value=(tag, notes, {})):
            result = self.updater.check_once(now=now, show=lambda t, s, a: shown.append((t, s)))
        return result, shown

    def test_only_a_newer_release_is_announced(self):
        self.assertEqual(self._check("v99.0.0")[0], "v99.0.0")
        self.assertIsNone(self._check("v1.0.0", now=1000.0 + 2 * 86400)[0])

    def test_at_most_once_a_day(self):
        self._check("v99.0.0", now=1000.0)
        self.assertEqual(self._check("v99.0.0", now=1000.0 + 3600)[1], [])
        self.assertEqual(len(self._check("v99.0.0", now=1000.0 + 86400 + 1)[1]), 1)

    def test_the_off_switch(self):
        open(os.path.join(self.tmp, self.updater.DISABLE_FILENAME), "w").close()
        with patch.object(self.updater, "fetch_latest") as fetch:
            self.assertIsNone(self.updater.check_once(now=1000.0, show=lambda *a: None))
        fetch.assert_not_called()

    def test_only_a_strict_version_tag_is_accepted(self):
        for bad in ("latest", "https://evil.example/x", "v2.1", "v2.1.0; rm -rf", ""):
            self.assertIsNone(self.updater.parse_version(bad), bad)
        self.assertEqual(self.updater.parse_version("v2.1.0"), (2, 1, 0))

    def test_the_download_link_always_points_at_this_repository(self):
        self.assertTrue(self.updater.RELEASE_PAGE.startswith(
            "https://github.com/Liran-Martfel/CKILS_Project_08.2026/releases/tag/"))

    def test_the_summary_is_plain_text(self):
        self.assertEqual(self.updater.summary_of("**Bold** and `code`"), "Bold and code")

    # --- the update itself (2026-10-21): verified download, the old version kept ---
    BASE = "https://github.com/Liran-Martfel/CKILS_Project_08.2026/releases/download/v9.0.0/"

    @staticmethod
    def _keypair():
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives import serialization as s
        key = Ed25519PrivateKey.generate()
        public = key.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)
        return key, base64.b64encode(public).decode()

    def _release(self, exe=b"NEW-CKILS", tamper=False, signer=None):
        """A fake release signed by a test key that the updater trusts for
        the test (signer: a different key, to forge one)."""
        key, public = self._keypair()
        self._trust = patch.object(self.updater, "PUBLIC_KEY", public)
        self._trust.start()
        self.addCleanup(self._trust.stop)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("CKILS/CKILS.exe", exe)
            z.writestr("CKILS/SETUP.txt", "setup")
        blob = buf.getvalue()
        digest = hashlib.sha256(blob + (b"x" if tamper else b"")).hexdigest()
        signature = base64.b64encode((signer or key).sign(blob))
        files = {self.BASE + "CKILS-v9.0.0.zip": blob,
                 self.BASE + "CKILS-v9.0.0.zip.sha256": f"{digest}  CKILS-v9.0.0.zip\n".encode(),
                 self.BASE + "CKILS-v9.0.0.zip.sig": signature + b"\n"}
        assets = {n: self.BASE + n for n in ("CKILS-v9.0.0.zip", "CKILS-v9.0.0.zip.sha256",
                                             "CKILS-v9.0.0.zip.sig")}
        return files, assets

    def test_a_release_signed_by_someone_else_installs_nothing(self):
        # Someone able to change the release could fix up the fingerprint
        # too — but not sign without the developer's private key.
        forger, _ = self._keypair()
        files, assets = self._release(signer=forger)
        with patch.object(self.updater, "_get", side_effect=lambda url, t, l: files[url]):
            with self.assertRaisesRegex(ValueError, "signed"):
                self.updater.download_verified("v9.0.0", assets)

    def test_a_release_without_a_signature_installs_nothing(self):
        files, assets = self._release()
        del assets["CKILS-v9.0.0.zip.sig"]
        with patch.object(self.updater, "_get") as get:
            with self.assertRaises(ValueError):
                self.updater.download_verified("v9.0.0", assets)
        get.assert_not_called()

    def test_the_real_public_key_is_a_valid_ed25519_key(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(base64.b64decode(self.updater.PUBLIC_KEY))
        self.assertFalse(self.updater.signature_ok(b"x", "not base64!"))

    def test_a_failed_check_is_tried_again_soon_not_tomorrow(self):
        with patch.object(self.updater, "fetch_latest", side_effect=OSError("offline")):
            self.assertIsNone(self.updater.check_once(now=1000.0, show=lambda *a: None))
        self.assertEqual(self._check("v99.0.0", now=1000.0 + 3600)[0], "v99.0.0")

    def test_only_this_repositorys_release_files_are_trusted(self):
        self.assertTrue(self.updater.trusted_download_url(self.BASE + "CKILS-v9.0.0.zip"))
        for bad in ("http://github.com/Liran-Martfel/CKILS_Project_08.2026/releases/download/v9/x.zip",
                    "https://evil.example/Liran-Martfel/CKILS_Project_08.2026/releases/download/x.zip",
                    "https://github.com/someone-else/CKILS/releases/download/v9/x.zip",
                    "https://github.com/Liran-Martfel/CKILS_Project_08.2026/releases/download/../../x.zip"):
            self.assertFalse(self.updater.trusted_download_url(bad), bad)

    def test_a_matching_fingerprint_gives_the_new_exe(self):
        files, assets = self._release()
        with patch.object(self.updater, "_get", side_effect=lambda url, t, l: files[url]):
            self.assertEqual(self.updater.download_verified("v9.0.0", assets), b"NEW-CKILS")

    def test_a_wrong_fingerprint_installs_nothing(self):
        files, assets = self._release(tamper=True)
        with patch.object(self.updater, "_get", side_effect=lambda url, t, l: files[url]):
            with self.assertRaises(ValueError):
                self.updater.download_verified("v9.0.0", assets)

    def test_a_file_from_elsewhere_is_refused(self):
        files, assets = self._release()
        assets["CKILS-v9.0.0.zip"] = "https://evil.example/CKILS-v9.0.0.zip"
        with patch.object(self.updater, "_get") as get:
            with self.assertRaises(ValueError):
                self.updater.download_verified("v9.0.0", assets)
        get.assert_not_called()

    def _swap(self, folder, pids=(999999,)):
        """Writes the swap script for an exe in folder and RUNS it (waiting
        on a process id that doesn't exist), with starting the exe replaced
        by writing a marker, so nothing is really launched."""
        os.makedirs(folder, exist_ok=True)
        exe = os.path.join(folder, "CKILS.exe")
        with open(exe, "wb") as f:
            f.write(b"OLD")
        with patch.object(self.updater, "_processes_holding", return_value=list(pids)):
            script = self.updater.install_and_restart(b"NEW", exe_path=exe, launch=False)
        with open(script, encoding="utf-8-sig") as f:
            text = f.read()
        started = os.path.join(folder, "started.txt")
        text = text.replace("[void][System.Diagnostics.Process]::Start($start)",
                            f"Set-Content -LiteralPath {self.updater._ps_literal(started)} -Value $start.FileName -Encoding UTF8")
        with open(script, "w", encoding="utf-8-sig") as f:
            f.write(text)
        import subprocess
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-File", script], capture_output=True, timeout=60)
        return exe, script, started

    def test_the_swap_keeps_the_old_version_and_starts_the_new_one(self):
        exe, script, started = self._swap(os.path.join(self.tmp, "app"))
        with open(exe, "rb") as f:
            self.assertEqual(f.read(), b"NEW")
        keep = os.path.join(self.tmp, "app", "previous_versions", f"CKILS-v{self.updater.VERSION}.exe")
        with open(keep, "rb") as f:
            self.assertEqual(f.read(), b"OLD")
        with open(started, encoding="utf-8-sig") as f:
            self.assertEqual(f.read().strip(), exe)
        self.assertFalse(os.path.exists(script), "the script removes itself")

    def test_the_swap_works_in_a_hebrew_folder_with_quotes_and_brackets(self):
        # /code-review 2026-10-21: the old .cmd swap broke on a Hebrew path.
        exe, _, started = self._swap(os.path.join(self.tmp, "תוכנות [שלי] it's"))
        with open(exe, "rb") as f:
            self.assertEqual(f.read(), b"NEW")
        with open(started, encoding="utf-8-sig") as f:
            self.assertEqual(f.read().strip(), exe)

    def test_a_kept_version_is_never_overwritten(self):
        folder = os.path.join(self.tmp, "app")
        previous = os.path.join(folder, "previous_versions")
        os.makedirs(previous)
        first = os.path.join(previous, f"CKILS-v{self.updater.VERSION}.exe")
        with open(first, "wb") as f:
            f.write(b"KEPT-EARLIER")
        self._swap(folder)
        with open(first, "rb") as f:
            self.assertEqual(f.read(), b"KEPT-EARLIER")
        self.assertEqual(len(os.listdir(previous)), 2)

    def test_if_the_new_exe_cant_be_moved_in_the_old_one_comes_back(self):
        # The new file can't be moved while it's held open (Python opens
        # without delete-sharing): the swap must put the old exe back.
        folder = os.path.join(self.tmp, "app")
        os.makedirs(folder, exist_ok=True)
        exe = os.path.join(folder, "CKILS.exe")
        with open(exe, "wb") as f:
            f.write(b"OLD")
        with patch.object(self.updater, "_processes_holding", return_value=[999999]):
            script = self.updater.install_and_restart(b"NEW", exe_path=exe, launch=False)
        with open(script, encoding="utf-8-sig") as f:
            text = f.read().replace("[void][System.Diagnostics.Process]::Start($start)", "")
        with open(script, "w", encoding="utf-8-sig") as f:
            f.write(text)
        held = open(os.path.join(folder, "CKILS.update.exe"), "rb")
        try:
            import subprocess
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-File", script], capture_output=True, timeout=60)
        finally:
            held.close()
        with open(exe, "rb") as f:
            self.assertEqual(f.read(), b"OLD")
        # It really was moved aside first, then brought back.
        self.assertEqual(os.listdir(os.path.join(folder, "previous_versions")), [])

    def test_make_release_only_packs_a_recorded_committed_build_of_this_version(self):
        import make_release
        exe = os.path.join(self.tmp, "CKILS.exe")
        with open(exe, "wb") as f:
            f.write(b"BUILD")
        digest = hashlib.sha256(b"BUILD").hexdigest()
        good = [{"sha256": digest, "version": "2.1.0", "commit": "abc1234"}]
        self.assertIsNone(make_release.check_build(exe, good, "2.1.0", "abc1234", ""))
        self.assertIn("uncommitted", make_release.check_build(exe, good, "2.1.0", "abc1234", " M x.py"))
        self.assertIn("built as", make_release.check_build(exe, good, "2.2.0", "abc1234", ""))
        self.assertIn("current commit", make_release.check_build(exe, good, "2.1.0", "def5678", ""))
        self.assertIn("isn't in", make_release.check_build(exe, [], "2.1.0", "abc1234", ""))
        dirty_build = [{"sha256": digest, "version": "2.1.0", "commit": "abc1234+uncommitted"}]
        self.assertIn("current commit", make_release.check_build(exe, dirty_build, "2.1.0", "abc1234", ""))


class StartupOrderTests(unittest.TestCase):
    """2026-10-21: CKILS crashed at start (NameError: _history_of) because
    code run while rule_engine loads called a function defined further
    down. Tests import the module only once it has fully loaded, and their
    memory files had no legacy entries, so they never hit that line; this
    reads the code itself instead."""

    def test_code_run_at_import_only_calls_functions_already_defined(self):
        import ast
        for module in (rule_engine, keyboard_hook, decision_logger, skip_logger, interface_text):
            with open(module.__file__, encoding="utf-8") as f:
                tree = ast.parse(f.read())
            functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}

            def called(node):
                return {c.func.id for c in ast.walk(node)
                        if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id in functions}

            defined = set()
            for statement in tree.body:
                if isinstance(statement, ast.FunctionDef):
                    defined.add(statement.name)
                    continue
                if isinstance(statement, (ast.ClassDef, ast.If)):
                    continue  # class bodies run later; `if __name__ == "__main__"` runs after loading
                pending, seen = list(called(statement)), set()
                while pending:
                    name = pending.pop()
                    if name in seen:
                        continue
                    seen.add(name)
                    self.assertIn(name, defined, f"{os.path.basename(module.__file__)} line "
                                  f"{statement.lineno} runs {name}() before it is defined")
                    pending.extend(called(functions[name]))

    def test_a_legacy_page_entry_loads(self):
        tmp = tempfile.mkdtemp(prefix="ckils_legacy_")
        self.addCleanup(shutil.rmtree, tmp, True)
        path = os.path.join(tmp, "page_learned_defaults.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"chrome.exe||Old page": "hebrew"}, f)
        with patch.object(rule_engine, "PAGE_LEARNED_DEFAULTS_FILE", path):
            loaded = rule_engine.load_page_learned_defaults()
        self.assertEqual(loaded["chrome.exe||Old page"]["history"], ["hebrew"])


class TrainingToolTests(unittest.TestCase):
    """/code-review 2026-10-21: a retrain must never overwrite the kept
    rollback model, and must keep the model it replaces."""

    def setUp(self):
        import train_model
        self.tm = train_model
        self.tmp = tempfile.mkdtemp(prefix="ckils_train_")
        self.saved = (train_model.DATA_FILE, train_model.MODEL_FILE)
        rows = ["text,label"] + [f"shalom {i},hebrew" for i in range(10)] + [f"hello {i},english" for i in range(10)]
        train_model.DATA_FILE = os.path.join(self.tmp, "data.csv")
        with open(train_model.DATA_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(rows))

    def tearDown(self):
        self.tm.DATA_FILE, self.tm.MODEL_FILE = self.saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_defaults_point_at_the_model_ckils_runs(self):
        self.assertEqual(self.saved, ("training_data_v2.csv", "language_model_v2.joblib"))

    def test_refuses_to_overwrite_the_rollback_model(self):
        self.tm.MODEL_FILE = os.path.join(self.tmp, "language_model.joblib")
        with self.assertRaises(SystemExit), patch("builtins.print"):
            self.tm.main()
        self.assertFalse(os.path.exists(self.tm.MODEL_FILE))

    def test_keeps_the_model_it_replaces(self):
        self.tm.MODEL_FILE = os.path.join(self.tmp, "m.joblib")
        with open(self.tm.MODEL_FILE, "wb") as f:
            f.write(b"old model")
        with patch("builtins.print"):
            self.tm.main()
        kept = [n for n in os.listdir(self.tmp) if n.startswith("m.joblib.before-")]
        self.assertEqual(len(kept), 1)
        with open(os.path.join(self.tmp, kept[0]), "rb") as f:
            self.assertEqual(f.read(), b"old model")


class RobustnessTests(unittest.TestCase):
    """/code-review of the whole code, 2026-10-21: nothing may stop CKILS
    starting or quietly lose what it learned."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ckils_robust_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_corrupt_memory_file_is_set_aside_not_fatal(self):
        path = os.path.join(self.tmp, "learned_defaults.json")
        open(path, "w", encoding="utf-8").write('{"chrome.exe": {"hist')  # cut short mid-write
        self.assertEqual(rule_engine._load_json_safely(path), {})
        self.assertFalse(os.path.exists(path))
        self.assertTrue(any(n.startswith("learned_defaults.json.corrupt-") for n in os.listdir(self.tmp)))

    def test_writes_are_atomic(self):
        path = os.path.join(self.tmp, "x.json")
        rule_engine._write_json_atomically(path, {"a": 1})
        self.assertEqual(json.load(open(path, encoding="utf-8")), {"a": 1})
        self.assertFalse(os.path.exists(path + ".tmp"))

    def test_pages_unseen_for_a_year_are_dropped(self):
        path = os.path.join(self.tmp, "page_learned_defaults.json")
        old = (datetime.date.today() - datetime.timedelta(days=400)).isoformat()
        json.dump({"a||old": {"history": ["english"], "seen": old},
                   "b||recent": {"history": ["hebrew"], "seen": datetime.date.today().isoformat()},
                   "c||undated": {"history": ["hebrew"]}}, open(path, "w", encoding="utf-8"))
        with patch.object(rule_engine, "PAGE_LEARNED_DEFAULTS_FILE", path):
            kept = rule_engine.load_page_learned_defaults()
        self.assertEqual(sorted(kept), ["b||recent", "c||undated"])
        self.assertIn("seen", kept["c||undated"])

    def test_a_malformed_typed_record_is_skipped(self):
        path = os.path.join(self.tmp, "typed_languages.json")
        for content in ('[1, 2, 3]', '{"windows": [[1, 2], "x", [777, "abc", ["hebrew"]]]}'):
            open(path, "w", encoding="utf-8").write(content)
            keyboard_hook._restored.clear()
            keyboard_hook._restore_typed_languages(path, lambda hwnd: True)  # must not raise
        self.assertIn((777, "abc"), keyboard_hook._restored)
        keyboard_hook._restored.clear()

    def test_a_fresh_screenshot_survives_a_prune(self):
        shots = os.path.join(self.tmp, "screenshots")
        os.makedirs(shots)
        log = os.path.join(self.tmp, "decisions.jsonl")
        open(log, "w").close()
        open(os.path.join(shots, "just_saved.png"), "wb").close()  # its log entry isn't written yet
        with patch.object(decision_logger, "LOG_FILE", log), \
             patch.object(decision_logger, "SCREENSHOTS_DIR", shots):
            decision_logger.prune_old_logs()
        self.assertEqual(os.listdir(shots), ["just_saved.png"])


class TypingAreaTests(unittest.TestCase):
    """The user's call, 2026-10-21: VS Code's code editor and its chat box are
    one window but two places (UI Automation: class native-edit-context vs
    messageInput_*). Each typing area learns its own language from typing."""

    HWND, THREAD = 760, 8095
    CODE, CHAT = "EditControl:native-edit-context", "EditControl:messageInput_cKsPxg"

    class _Control:
        def __init__(self, control_type, class_name):
            self.ControlTypeName, self.ClassName = control_type, class_name

    def setUp(self):
        keyboard_hook._typed_by_area.clear()
        keyboard_hook.focus_area.clear()
        keyboard_hook._last_typed.clear()
        rule_engine.last_area.clear()
        rule_engine.overridden.discard(self.THREAD)
        for d in (rule_engine.last_set, rule_engine.last_switch_time, rule_engine.content_decision):
            d.pop(self.THREAD, None)

    tearDown = setUp

    def _learn(self, area, language, n=4):
        keyboard_hook._typed_by_area[(self.HWND, keyboard_hook._title_key("proj - Visual Studio Code"), area)] = \
            collections.deque([language] * n)

    def _tick(self, class_name, layout):
        with patch.object(rule_engine.win32api, "GetKeyboardLayout", return_value=layout), \
             patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.HWND), \
             patch.object(rule_engine.win32api, "PostMessage") as post, \
             patch.object(rule_engine.decision_logger, "log_auto_change"), \
             patch.object(rule_engine.keyboard_hook, "active", return_value=self.tier4_on), \
             patch.object(rule_engine.keyboard_hook, "_autocorrect_enabled", return_value=True):
            result = rule_engine.check_typing_area(self.HWND, self.THREAD, "Code.exe", "proj - Visual Studio Code",
                                                   self._Control("EditControl", class_name))
        return result, post

    tier4_on = True

    def test_the_panic_switch_stops_area_switching_too(self):
        self._learn(self.CODE, "english")
        self.tier4_on = False
        self.assertIsNone(self._tick("native-edit-context", rule_engine.Hebrew_HKL)[0])

    def test_an_area_learns_per_page_not_per_site(self):
        """Measured 2026-11-08: shared across a site, one claude.ai chat's or
        Wix page's box language switched every other page's box wrongly."""
        keyboard_hook._typed_by_area[(self.HWND, keyboard_hook._title_key("Chat A - Claude - Google Chrome"),
                                      "EditControl:tiptap")] = collections.deque(["english"] * 4)
        self.assertEqual(keyboard_hook.typed_language_in_area(
            self.HWND, "Chat A - Claude - Google Chrome", "EditControl:tiptap"), "english")
        self.assertIsNone(keyboard_hook.typed_language_in_area(
            self.HWND, "Chat B - Claude - Google Chrome", "EditControl:tiptap"))

    def test_boxes_keep_their_full_names(self):
        """Measured 2026-11-08: with the ending dropped, different boxes merged."""
        self.assertEqual(rule_engine.typing_area(self._Control("EditControl", "messageInput_cKsPxg")), self.CHAT)
        self.assertNotEqual(rule_engine.typing_area(self._Control("EditControl", "input_aB12cd")),
                            rule_engine.typing_area(self._Control("EditControl", "input_Zz98yx")))

    def test_coming_back_to_a_window_does_not_reenter_its_area(self):
        """Measured 2026-11-08 in VS Code: re-entering on return fought the
        window's own language three times in a row."""
        import inspect
        self.assertNotIn("last_area.pop", inspect.getsource(rule_engine._area_watch_loop))

    def test_only_text_fields_are_typing_areas(self):
        self.assertEqual(rule_engine.typing_area(self._Control("EditControl", "native-edit-context")), self.CODE)
        self.assertIsNone(rule_engine.typing_area(self._Control("TreeControl", "monaco-list")))

    def test_clicking_into_the_code_switches_to_what_was_typed_there(self):
        self._learn(self.CODE, "english")
        self._learn(self.CHAT, "hebrew")
        result, post = self._tick("native-edit-context", rule_engine.Hebrew_HKL)
        self.assertEqual(result, "english")
        post.assert_called_once()
        self.assertEqual(keyboard_hook.focus_area[self.HWND], self.CODE)
        result, post = self._tick("messageInput_cKsPxg", rule_engine.English_HKL)
        self.assertEqual(result, "hebrew")

    def test_staying_in_the_same_area_does_not_switch_again(self):
        self._learn(self.CODE, "english")
        self._tick("native-edit-context", rule_engine.Hebrew_HKL)
        result, post = self._tick("native-edit-context", rule_engine.Hebrew_HKL)
        self.assertIsNone(result)
        post.assert_not_called()

    def test_never_over_a_manual_switch_or_mid_typing(self):
        self._learn(self.CODE, "english")
        rule_engine.overridden.add(self.THREAD)
        self.assertIsNone(self._tick("native-edit-context", rule_engine.Hebrew_HKL)[0])
        rule_engine.overridden.discard(self.THREAD)
        rule_engine.last_area.clear()
        keyboard_hook._last_typed[(self.THREAD, keyboard_hook._title_key("proj - Visual Studio Code"))] = time.time()
        self.assertIsNone(self._tick("native-edit-context", rule_engine.Hebrew_HKL)[0])

    def test_words_are_counted_for_the_area_they_were_typed_in(self):
        """Through the real consumer loop: with focus in the code area, English
        words typed on English count for that area."""
        keyboard_hook.focus_area[777] = self.CODE
        wiring = Tier4AutocorrectWiringTests("test_switches_at_the_space_not_at_the_fifth_key")
        wiring.setUp()
        try:
            keys = Tier4AutocorrectWiringTests._keys("the code runs ")
            wiring._run(keys, layout=rule_engine.English_HKL)
        finally:
            wiring.tearDown()
        self.assertEqual(keyboard_hook.typed_language_in_area(777, "Page", self.CODE), "english")


class TypedLanguagePersistsTests(unittest.TestCase):
    """2026-10-21: the typed-language record survives a CKILS restart, saved
    as fingerprints only (no readable title, never a word)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ckils_typed_")
        self._orig = (keyboard_hook._TYPED_FILE, dict(keyboard_hook._typed_languages), dict(keyboard_hook._restored))
        keyboard_hook._TYPED_FILE = os.path.join(self.tmp, "typed_languages.json")
        keyboard_hook._typed_languages.clear()
        keyboard_hook._restored.clear()
        keyboard_hook._typed_last.clear()

    def tearDown(self):
        keyboard_hook._TYPED_FILE = self._orig[0]
        keyboard_hook._typed_languages.clear(); keyboard_hook._typed_languages.update(self._orig[1])
        keyboard_hook._restored.clear(); keyboard_hook._restored.update(self._orig[2])
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _save_one(self, hwnd, title, languages):
        keyboard_hook._typed_languages[(hwnd, keyboard_hook._title_key(title))] = collections.deque(languages)
        keyboard_hook._typed_dirty = True
        keyboard_hook._save_typed_languages(force=True)
        keyboard_hook._typed_languages.clear()  # "CKILS restarts"
        keyboard_hook._typed_last.clear()

    def test_a_restart_keeps_what_was_typed_in_a_window(self):
        self._save_one(777, "רשימת קניות - Google Docs", ["hebrew"] * 4)
        keyboard_hook._restore_typed_languages(keyboard_hook._TYPED_FILE, lambda hwnd: True)
        self.assertEqual(keyboard_hook.typed_language(777, "רשימת קניות - Google Docs"), "hebrew")

    def test_only_fingerprints_reach_the_disk(self):
        self._save_one(777, "רשימת קניות - Google Docs", ["hebrew"] * 4)
        with open(keyboard_hook._TYPED_FILE, encoding="utf-8") as f:
            saved = f.read()
        for secret in ("רשימת", "Google", "Docs"):
            self.assertNotIn(secret, saved)

    def test_a_window_closed_meanwhile_is_not_restored(self):
        self._save_one(777, "Page", ["english"] * 4)
        keyboard_hook._restore_typed_languages(keyboard_hook._TYPED_FILE, lambda hwnd: False)
        self.assertIsNone(keyboard_hook.typed_language(777, "Page"))


class MeasureCorrectionsTests(unittest.TestCase):
    """measure_corrections.py sorts each recorded manual override by its
    most likely cause, so real corrections can be counted cleanly."""

    T0 = datetime.datetime(2026, 10, 16, 12, 0, 0)

    def _at(self, seconds):
        return self.T0 + datetime.timedelta(seconds=seconds)

    def _classify(self, when, thread, language, autos, tests=()):
        import measure_corrections
        return measure_corrections.classify(self._at(when), thread, language, autos, list(tests))

    def test_right_after_ckils_own_switch_is_lag(self):
        autos = [(self._at(0), 1, "hebrew")]
        self.assertEqual(self._classify(3, 1, "english", autos), "CKILS lag")

    def test_switching_back_a_recent_ckils_decision_is_undid(self):
        autos = [(self._at(0), 1, "hebrew")]
        self.assertEqual(self._classify(60, 1, "english", autos), "real: undid CKILS")

    def test_no_ckils_switch_nearby_is_on_your_own(self):
        autos = [(self._at(0), 1, "hebrew")]
        self.assertEqual(self._classify(600, 1, "english", autos), "real: on your own")

    def test_what_ckils_just_set_elsewhere_is_carried_over(self):
        autos = [(self._at(0), 2, "english")]
        self.assertEqual(self._classify(6, 1, "english", autos), "carried over")

    def test_inside_a_test_session_is_a_test(self):
        autos = [(self._at(0), 1, "hebrew")]
        tests = [(self._at(-10), self._at(100))]
        self.assertEqual(self._classify(60, 1, "english", autos, tests), "test session")


class InterfaceTextTests(unittest.TestCase):
    """Future idea "learn where the real text is", built 2026-10-18: text read
    on PAGES_TO_LEARN other pages of the same app is its interface, not the
    user's content. Replayed on the log, all 26 texts it would block were
    interface text (address bar, player label, input placeholders...)."""

    def setUp(self):
        interface_text._data.clear()

    tearDown = setUp

    def _read_on(self, text, *titles, exe="chrome.exe"):
        for title in titles:
            interface_text.record(exe, title, text)

    def test_text_on_three_other_pages_is_interface(self):
        pages = [f"Video {i} - YouTube - Google Chrome" for i in range(3)]
        self._read_on("נגן הסרטונים של YouTube", *pages)
        self.assertTrue(interface_text.is_interface_text(
            "chrome.exe", "Video 9 - YouTube - Google Chrome", "נגן הסרטונים של YouTube"))

    def test_the_same_page_again_does_not_count(self):
        """Re-reading one page (or a WhatsApp chat under one title) many
        times is still one page."""
        self._read_on("Hello there", *["(3) WhatsApp Business - Google Chrome"] * 5)
        self.assertEqual(interface_text.pages_seen(
            "chrome.exe", "Other - WhatsApp Business - Google Chrome", "Hello there"), 0)

    def test_other_sites_and_other_text_are_separate(self):
        """Interface text belongs to one site; real content differs."""
        pages = [f"Chat {i} - Claude - Google Chrome" for i in range(3)]
        self._read_on("Let's noodle", *pages)
        self.assertFalse(interface_text.is_interface_text(
            "chrome.exe", "Chat 1 - Google Gemini - Google Chrome", "Let's noodle"))
        self.assertFalse(interface_text.is_interface_text(
            "chrome.exe", "Chat 9 - Claude - Google Chrome", "something I actually wrote"))

    def test_only_fingerprints_reach_the_disk(self):
        """No readable text, title or site name is ever saved."""
        self._read_on("כאן אפשר לשאול מה שרוצים", "Search - Google - Google Chrome")
        interface_text.save_if_due(force=True)
        with open(interface_text.FILE, encoding="utf-8") as f:
            saved = f.read()
        for secret in ("כאן", "Google", "Search", "chrome"):
            self.assertNotIn(secret, saved)

    def test_tier3_never_decides_on_interface_text(self):
        """Through decide_with_content: learned interface text is rejected
        as noise and the current language is kept."""
        pages = [f"Chat {i} - Claude - Google Chrome" for i in range(3)]
        self._read_on("Let's noodle", *pages)
        control = _FakeControl(rect=_FakeRect(100, 100, 600, 160), name="")
        result, reasons = SkipWiringTests._run(self, control, read_text="Let's noodle",
                                               title="Chat 7 - Claude - Google Chrome")
        self.assertEqual(result, (rule_engine.English_HKL, None))
        self.assertEqual(reasons, ["rejected_noise"])


class RetentionTests(unittest.TestCase):
    """The user's call, 2026-10-18: text is kept 365 days, screenshots 60.
    The reads database, which had no retention at all, gets the same 365."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ckils_retention_")
        self.shots = os.path.join(self.tmp, "screenshots")
        os.makedirs(self.shots)
        self.log = os.path.join(self.tmp, "decisions.jsonl")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _entry(self, days_ago, shot):
        when = (datetime.datetime.now() - datetime.timedelta(days=days_ago)).isoformat()
        path = os.path.join(self.shots, shot)
        open(path, "wb").close()
        stamp = time.time() - days_ago * 86400  # the screenshot is as old as its entry
        os.utime(path, (stamp, stamp))
        return json.dumps({"timestamp": when, "event_type": "auto", "text": f"read {days_ago}",
                           "screenshot": os.path.join(self.shots, shot)}) + "\n"

    def test_text_stays_a_year_screenshots_sixty_days(self):
        with open(self.log, "w", encoding="utf-8") as f:
            f.write(self._entry(10, "new.png") + self._entry(100, "mid.png") + self._entry(400, "old.png"))
        with patch.object(decision_logger, "LOG_FILE", self.log),              patch.object(decision_logger, "SCREENSHOTS_DIR", self.shots):
            decision_logger.prune_old_logs()
        entries = [json.loads(l) for l in open(self.log, encoding="utf-8")]
        self.assertEqual([e["text"] for e in entries], ["read 10", "read 100"])
        self.assertIsNotNone(entries[0]["screenshot"])
        self.assertIsNone(entries[1]["screenshot"])
        self.assertEqual(sorted(os.listdir(self.shots)), ["new.png"])

    def test_the_reads_database_is_pruned_after_a_year(self):
        db = os.path.join(self.tmp, "ckils_decisions.db")
        old = (datetime.datetime.now() - datetime.timedelta(days=400)).isoformat()
        new = datetime.datetime.now().isoformat()
        with patch.object(rule_engine, "DECISIONS_DB_FILE", db):
            rule_engine.init_decisions_db()
            conn = sqlite3.connect(db)
            for when in (old, new):
                conn.execute("INSERT INTO decisions (timestamp, exe_name, title, thread_id, source, text, "
                             "predicted_label, confidence, applied) VALUES (?, 'x', 't', 1, 'ocr', 'hi', "
                             "'english', 0.9, 1)", (when,))
                conn.execute("INSERT INTO overrides (timestamp, exe_name, title, thread_id, overridden_to_hkl) "
                             "VALUES (?, 'x', 't', 1, 1)", (when,))
            conn.commit()
            conn.close()
            rule_engine.prune_decisions_db()
            conn = sqlite3.connect(db)
            left = [conn.execute(f"SELECT timestamp FROM {t}").fetchall() for t in ("decisions", "overrides")]
            conn.close()
        self.assertEqual(left, [[(new,)], [(new,)]])


class BrowserUiHotkeyTests(unittest.TestCase):
    """Found live 2026-10-19: in Chrome's address bar a posted switch reached
    Windows at once but the text field caught up late, so a Hebrew search
    typed fast kept coming out in English. In Chrome and Edge, Tier 4 presses
    the user's own language hotkey instead — only when that is safe."""

    HWND, THREAD = 559, 8084

    def setUp(self):
        for d in (rule_engine.last_set, rule_engine.last_switch_time, rule_engine.content_decision,
                  rule_engine._hotkey_pressed):
            d.pop(self.THREAD, None)
        rule_engine.overridden.discard(self.THREAD)
        rule_engine.tier4_corrected.discard(self.THREAD)

    tearDown = setUp

    def _apply(self, exe="chrome.exe", layouts=2, modifier=rule_engine.win32con.VK_MENU):
        with patch.object(rule_engine.win32api, "GetKeyboardLayoutList", return_value=list(range(layouts))), \
             patch.object(rule_engine, "_language_hotkey_modifier", return_value=modifier), \
             patch.object(rule_engine.win32api, "keybd_event") as keys, \
             patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.HWND), \
             patch.object(rule_engine.win32api, "PostMessage") as post, \
             patch.object(rule_engine.decision_logger, "log_auto_change") as log_auto, \
             patch.object(rule_engine.skip_logger, "log_skip"):
            applied = rule_engine.apply_tier4_correction(
                self.HWND, self.THREAD, exe, "New Tab - Google Chrome",
                rule_engine.English_HKL, rule_engine.Hebrew_HKL, 6)
        return applied, keys, post, log_auto

    def test_chrome_switches_by_pressing_the_hotkey(self):
        applied, keys, post, log_auto = self._apply()
        self.assertTrue(applied)
        post.assert_not_called()
        con = rule_engine.win32con
        self.assertEqual([c.args[:3] for c in keys.call_args_list],
                         [(con.VK_MENU, 0, 0), (con.VK_SHIFT, 0, 0),
                          (con.VK_SHIFT, 0, con.KEYEVENTF_KEYUP), (con.VK_MENU, 0, con.KEYEVENTF_KEYUP)])
        self.assertEqual(rule_engine.last_set[self.THREAD], rule_engine.Hebrew_HKL)
        self.assertEqual(log_auto.call_args.args[5]["switched_by"], "hotkey")

    def test_other_apps_still_get_the_message(self):
        _, keys, post, _ = self._apply(exe="Code.exe")
        keys.assert_not_called()
        post.assert_called_once()

    def test_three_layouts_or_no_usable_hotkey_fall_back_to_the_message(self):
        """The hotkey cycles: with a third layout it could land on it."""
        for kwargs in ({"layouts": 3}, {"modifier": None}):
            self.setUp()  # a fresh window each time (the double-switch guard)
            _, keys, post, _ = self._apply(**kwargs)
            keys.assert_not_called()
            post.assert_called_once()

    def test_never_toggles_twice(self):
        """/code-review 2026-10-21: Alt+Shift is a TOGGLE. Two fast words
        firing before the layout showed the first switch flipped it back.
        Already there, or just switched there: no second press."""
        applied, keys, post, _ = self._apply()
        self.assertTrue(applied)
        again, keys2, post2, _ = self._apply()
        self.assertFalse(again)
        keys2.assert_not_called()
        self.setUp()
        with patch.object(rule_engine.win32api, "GetKeyboardLayout", return_value=rule_engine.Hebrew_HKL):
            already, keys3, _, _ = self._apply()
        self.assertFalse(already)
        keys3.assert_not_called()

    def test_deleting_the_opt_in_file_stops_tier4_at_once(self):
        tmp = tempfile.mkdtemp(prefix="ckils_optin_")
        try:
            flag = os.path.join(tmp, keyboard_hook._ENABLE_FLAG_FILENAME)
            open(flag, "w").close()
            with patch.object(keyboard_hook.skip_logger, "_persistent_dir", return_value=tmp):
                keyboard_hook._detection_checked["at"] = 0.0
                self.assertTrue(keyboard_hook._detection_enabled())
                os.remove(flag)
                keyboard_hook._detection_checked["at"] = 0.0
                self.assertFalse(keyboard_hook._detection_enabled())
        finally:
            keyboard_hook._detection_checked.update(at=0.0, on=True)
            shutil.rmtree(tmp, ignore_errors=True)

    def test_chrome_and_edge_only(self):
        self.assertTrue(rule_engine._is_chromium_browser("msedge.exe"))
        self.assertFalse(rule_engine._is_chromium_browser("WhatsApp.exe"))

    def test_no_saved_setting_means_windows_default_alt_shift(self):
        import winreg
        with patch.object(winreg, "OpenKey", side_effect=OSError):
            self.assertEqual(rule_engine._language_hotkey_modifier(), rule_engine.win32con.VK_MENU)


class TypedLanguageTests(unittest.TestCase):
    """The user's idea, 2026-10-17: remember which language was actually
    typed in each window, and use it when they come back. Kept across focus
    changes; forgotten only when the window is closed. Language names only,
    never a word."""

    HWND, TITLE = 777, "Page"

    def setUp(self):
        """Clean record; real HKL constants for the hook."""
        keyboard_hook._typed_languages.clear()
        keyboard_hook._typed_last.clear()
        self._orig = (keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE)
        keyboard_hook.ENGLISH_HKL_VALUE = rule_engine.English_HKL
        keyboard_hook.HEBREW_HKL_VALUE = rule_engine.Hebrew_HKL

    def tearDown(self):
        """Restores module state."""
        keyboard_hook._typed_languages.clear()
        keyboard_hook._typed_last.clear()
        keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE = self._orig

    def _record(self, *languages, hwnd=HWND, title=TITLE):
        keyboard_hook._typed_languages[(hwnd, title)] = collections.deque(
            languages, maxlen=keyboard_hook.TYPED_WORDS_KEPT)

    def test_needs_enough_words_and_a_clear_leader(self):
        """Under 3 words: nothing. 2 of 3: a leader. Even split: nothing."""
        self._record("hebrew", "hebrew")
        self.assertIsNone(keyboard_hook.typed_language(self.HWND, self.TITLE))
        self._record("hebrew", "hebrew", "english")
        self.assertEqual(keyboard_hook.typed_language(self.HWND, self.TITLE), "hebrew")
        self._record("hebrew", "english", "hebrew", "english")
        self.assertIsNone(keyboard_hook.typed_language(self.HWND, self.TITLE))

    def test_typing_records_the_language_meant(self):
        """Through the real consumer loop: Hebrew words on the Hebrew layout
        count as Hebrew; "hello" on Hebrew (it switched) counts as English;
        a 1-letter word counts as nothing."""
        akuo = [0x41, 0x4B, 0x55, 0x4F, 0x20]   # שלום
        hello = [0x48, 0x45, 0x4C, 0x4C, 0x4F, 0x20]
        Tier4AutocorrectWiringTests._run(self, akuo + akuo + [0x41, 0x20] + hello)
        self.assertEqual(list(keyboard_hook._typed_languages[(777, "Page")]),
                         ["hebrew", "hebrew", "english"])

    def test_focus_moving_away_keeps_it_closing_the_window_drops_it(self):
        """Only a closed window is forgotten — the user's rule."""
        self._record("english", "english", "english")
        self._record("hebrew", "hebrew", "hebrew", hwnd=888)
        keyboard_hook._reset_on_focus_change(keyboard_hook._PerThreadState(), 2, 1)
        self.assertEqual(len(keyboard_hook._typed_languages), 2)
        keyboard_hook.forget_closed_windows(lambda hwnd: hwnd == self.HWND)
        self.assertEqual(list(keyboard_hook._typed_languages), [(self.HWND, self.TITLE)])

    def test_returning_to_a_window_uses_what_was_typed_there(self):
        """It beats the app's learned default (English here) on arrival."""
        harness = SameSiteTitleChangeTests("test_site_is_read_from_the_title")
        harness.setUp()
        try:
            self._record("hebrew", "hebrew", "hebrew", hwnd=harness.HWND, title="Chat - Google Chrome")
            posted = harness._title_event("Chat - Google Chrome", rule_engine.English_HKL)
        finally:
            harness.tearDown()
        self.assertEqual(posted, [rule_engine.Hebrew_HKL])

    def test_a_screen_read_cannot_contradict_it(self):
        """Mostly Hebrew typed here; Tier 3 reads English: held off."""
        self._record("hebrew", "hebrew", "hebrew", hwnd=557)
        tests = Tier3WaitsWhileTypingTests("test_applies_after_a_real_pause")
        tests.setUp()
        try:
            changed, post, log_skip = tests._apply()
        finally:
            tests.tearDown()
        self.assertFalse(changed)
        post.assert_not_called()
        self.assertEqual(log_skip.call_args.args[3], skip_logger.REASON_TYPED_RESPECTED)


class ExplorerFileNamesTests(unittest.TestCase):
    """Found live 2026-10-23 07:46-07:50: in File Explorer the screen read
    took Explorer's own Hebrew column headers ("תאריך שינוי", "גודל") as
    content and decided Hebrew in a folder of English files. Explorer is now
    judged by the names of the files it shows; no names, no decision."""

    HWND = 4321
    TITLE = "Project Vision - CNN - סייר הקבצים"

    def _decide(self, names):
        header = _FakeControl(rect=_FakeRect(0, 243, 1620, 280), name="")
        with patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.HWND), \
             patch.object(rule_engine.auto, "GetFocusedControl", return_value=header), \
             patch.object(rule_engine, "_is_file_explorer", return_value=True), \
             patch.object(rule_engine, "_explorer_file_names", return_value=names), \
             patch.object(rule_engine, "read_region") as ocr, \
             patch.object(rule_engine.interface_text, "is_interface_text", return_value=False):
            result = rule_engine.decide_with_content(self.HWND, None, self.TITLE, "explorer.exe", thread_id=55)
        return result, ocr

    def test_english_file_names_decide_english(self):
        (hkl, reason), ocr = self._decide("train_images\ntest_images\nmodel weights\nconfusion matrix\nreport")
        self.assertEqual(hkl, rule_engine.English_HKL)
        self.assertEqual(reason["source"], "explorer_file_names")
        ocr.assert_not_called()

    def test_no_file_names_means_no_decision_and_no_header_read(self):
        (hkl, reason), ocr = self._decide("")
        self.assertIsNone(hkl)
        self.assertIsNone(reason)
        ocr.assert_not_called()

    def test_names_are_read_from_the_file_list_without_extensions(self):
        class Item:
            def __init__(self, name, kind="ListItemControl"):
                self.Name, self.ControlTypeName = name, kind
        items_view = unittest.mock.MagicMock()
        items_view.Exists.return_value = True
        items_view.GetChildren.return_value = [Item("train.zip"), Item("notes.txt"), Item("Header", "HeaderControl"),
                                               Item("סיכום.docx")]
        window = unittest.mock.MagicMock()
        window.ListControl.return_value = items_view
        with patch.object(rule_engine.auto, "ControlFromHandle", return_value=window):
            self.assertEqual(rule_engine._explorer_file_names(self.HWND), "train\nnotes\nסיכום")
        window.ListControl.assert_called_once()
        self.assertEqual(window.ListControl.call_args.kwargs.get("ClassName"), "UIItemsView")


class StoreAppTests(unittest.TestCase):
    """Found live 2026-10-22/23 in Sticky Notes: a Store app's typing thread
    isn't the frame window's thread. CKILS must read and switch the app's
    own thread, and switch by the language hotkey there (a request posted to
    the frame never reaches the app). Fake windows only — nothing is pressed."""

    FRAME, CHILD_OWN, CHILD_APP = 100, 101, 102
    THREADS = {100: (10, 1000), 101: (10, 1000), 102: (77, 2000)}  # hwnd -> (thread, pid)

    def _patched(self, frame_class="ApplicationFrameWindow"):
        import input_window
        return (patch.object(input_window.win32gui, "GetClassName",
                             side_effect=lambda h: frame_class if h == self.FRAME else "Child"),
                patch.object(input_window.win32gui, "EnumChildWindows",
                             side_effect=lambda h, cb, extra: [cb(c, extra) for c in (self.CHILD_OWN, self.CHILD_APP)]),
                patch.object(input_window.win32process, "GetWindowThreadProcessId",
                             side_effect=lambda h: self.THREADS[h]))

    def test_a_store_frame_gives_the_hosted_apps_thread_and_the_frames_pid(self):
        import input_window
        a, b, c = self._patched()
        with a, b, c:
            self.assertEqual(input_window.thread_and_pid(self.FRAME), (77, 1000))

    def test_an_ordinary_window_is_unchanged(self):
        import input_window
        a, b, c = self._patched(frame_class="Chrome_WidgetWin_1")
        with a, b, c:
            self.assertEqual(input_window.thread_and_pid(self.FRAME), (10, 1000))

    def test_the_hook_judges_keys_against_the_apps_own_thread(self):
        import input_window
        with patch("win32gui.GetForegroundWindow", return_value=self.FRAME), \
             patch("win32gui.GetWindowText", return_value="פתקים נדבקים"), \
             patch.object(input_window, "thread_and_pid", return_value=(77, 1000)), \
             patch("psutil.Process") as proc:
            proc.return_value.name.return_value = "ApplicationFrameHost.exe"
            keyboard_hook._exe_by_pid.pop(1000, None)
            self.assertEqual(keyboard_hook._current_window_identity()[2], 77)
            self.assertEqual(keyboard_hook._foreground_hwnd_for(77), self.FRAME)

    def test_a_store_app_is_switched_by_the_hotkey_only_when_needed(self):
        with patch.object(rule_engine.input_window, "is_store_frame", return_value=True), \
             patch.object(rule_engine, "_language_hotkey_modifier", return_value=0x12), \
             patch.object(rule_engine.win32api, "GetKeyboardLayoutList", return_value=[1, 2]), \
             patch.object(rule_engine, "_press_language_hotkey") as press, \
             patch.object(rule_engine.win32api, "PostMessage") as post:
            rule_engine._hotkey_pressed.clear()
            with patch.object(rule_engine.win32api, "GetKeyboardLayout", return_value=rule_engine.English_HKL):
                self.assertEqual(rule_engine._post_switch(self.FRAME, 77, rule_engine.Hebrew_HKL), "hotkey")
                # the layout hasn't shown the switch yet: never press twice for it
                self.assertEqual(rule_engine._post_switch(self.FRAME, 77, rule_engine.Hebrew_HKL), "none")
            with patch.object(rule_engine.win32api, "GetKeyboardLayout", return_value=rule_engine.Hebrew_HKL):
                self.assertEqual(rule_engine._post_switch(self.FRAME, 77, rule_engine.Hebrew_HKL), "none")
            self.assertEqual(press.call_count, 1)
            post.assert_not_called()

    def test_no_second_press_while_the_first_is_settling(self):
        """Found live 2026-10-26 12:46 in Sticky Notes: arriving pressed
        Alt+Shift, and 0.3 s later the typing-area watcher — still seeing
        the old layout — pressed it again. Two toggles cancel out."""
        rule_engine._hotkey_pressed.clear()
        # pressed toward Hebrew a moment ago; the layout still shows English
        rule_engine._hotkey_pressed[77] = (time.time(), rule_engine.Hebrew_HKL)
        with patch.object(rule_engine.input_window, "is_store_frame", return_value=True), \
             patch.object(rule_engine.win32api, "GetKeyboardLayout", return_value=rule_engine.English_HKL), \
             patch.object(rule_engine, "_press_language_hotkey") as press, \
             patch.object(rule_engine.win32api, "PostMessage") as post:
            self.assertEqual(rule_engine._post_switch(self.FRAME, 77, rule_engine.Hebrew_HKL), "none")
        press.assert_not_called()
        post.assert_not_called()
        self.assertTrue(rule_engine._hotkey_pending(77, layout=rule_engine.English_HKL))
        self.assertFalse(rule_engine._hotkey_pending(77, layout=rule_engine.Hebrew_HKL))  # it shows now
        rule_engine._hotkey_pressed[77] = (time.time() - rule_engine.HOTKEY_SETTLE_SECONDS - 0.1,
                                           rule_engine.Hebrew_HKL)
        self.assertFalse(rule_engine._hotkey_pending(77, layout=rule_engine.English_HKL))

    def test_every_press_is_recorded_for_its_window(self):
        rule_engine._hotkey_pressed.clear()
        with patch.object(rule_engine.input_window, "is_store_frame", return_value=True), \
             patch.object(rule_engine, "_language_hotkey_modifier", return_value=0x12), \
             patch.object(rule_engine.win32api, "GetKeyboardLayoutList", return_value=[1, 2]), \
             patch.object(rule_engine, "_press_language_hotkey"):
            rule_engine._switch_by_hotkey("ApplicationFrameHost.exe", self.FRAME, thread_id=77,
                                          target_hkl=rule_engine.Hebrew_HKL)
        self.assertEqual(rule_engine._hotkey_pressed[77][1], rule_engine.Hebrew_HKL)
        self.assertTrue(rule_engine._hotkey_pending(77, layout=rule_engine.English_HKL))

    def test_the_area_watcher_waits_while_a_press_settles(self):
        rule_engine._hotkey_pressed.clear()
        rule_engine._hotkey_pressed[77] = (time.time(), rule_engine.Hebrew_HKL)
        rule_engine.last_area.clear()
        control = unittest.mock.MagicMock(ControlTypeName="EditControl", ClassName="RichEditBox")
        with patch.object(keyboard_hook, "active", return_value=True), \
             patch.object(keyboard_hook, "_autocorrect_enabled", return_value=True), \
             patch.object(keyboard_hook, "typed_language_in_area", return_value="hebrew"), \
             patch.object(rule_engine.win32api, "GetKeyboardLayout", return_value=rule_engine.English_HKL), \
             patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.FRAME), \
             patch.object(keyboard_hook, "typed_recently", return_value=False), \
             patch.object(rule_engine.decision_logger, "log_auto_change"), \
             patch.object(rule_engine, "_switch_by_hotkey", return_value=True) as hotkey, \
             patch.object(rule_engine.win32api, "PostMessage") as post:
            rule_engine.overridden.discard(77)
            rule_engine.last_area[self.FRAME] = "EditControl:Other"
            self.assertIsNone(rule_engine.check_typing_area(self.FRAME, 77, "ApplicationFrameHost.exe", "t", control))
        hotkey.assert_not_called()
        post.assert_not_called()

    def test_an_ordinary_window_still_gets_the_message(self):
        with patch.object(rule_engine.input_window, "is_store_frame", return_value=False), \
             patch.object(rule_engine, "_press_language_hotkey") as press, \
             patch.object(rule_engine.win32api, "PostMessage") as post:
            self.assertEqual(rule_engine._post_switch(5, 6, rule_engine.Hebrew_HKL), "message")
        press.assert_not_called()
        post.assert_called_once()

    def test_tier4_and_areas_use_the_hotkey_in_a_store_app(self):
        with patch.object(rule_engine.input_window, "is_store_frame", return_value=True), \
             patch.object(rule_engine, "_language_hotkey_modifier", return_value=0x12), \
             patch.object(rule_engine.win32api, "GetKeyboardLayoutList", return_value=[1, 2]), \
             patch.object(rule_engine, "_press_language_hotkey"):
            self.assertTrue(rule_engine._switch_by_hotkey("ApplicationFrameHost.exe", self.FRAME))
        self.assertFalse(rule_engine._switch_by_hotkey("notepad.exe", None))


class RecentTypingTests(unittest.TestCase):
    """Found live 2026-10-23 08:24 on YouTube: Tier 4 switched to English,
    the user looked at another window for 4 s, and coming back CKILS switched
    to Hebrew — the window's long-run majority — over what had been typed
    seconds before. What was typed in the last TYPED_RECENT_SECONDS wins."""

    HWND, TITLE = 777, "YouTube - Google Chrome"

    def setUp(self):
        for record in (keyboard_hook._typed_languages, keyboard_hook._typed_last,
                       keyboard_hook._recent_typed_words, keyboard_hook._last_enter,
                       keyboard_hook._seen_title):
            record.clear()

    tearDown = setUp

    def test_the_last_word_typed_moments_ago_beats_the_majority(self):
        keyboard_hook._typed_languages[(self.HWND, self.TITLE)] = collections.deque(
            ["hebrew"] * 8 + ["english"], maxlen=keyboard_hook.TYPED_WORDS_KEPT)
        keyboard_hook._typed_last[(self.HWND, self.TITLE)] = (1000.0, "english")
        self.assertEqual(keyboard_hook.typed_language(self.HWND, self.TITLE, now=1008.0), "english")
        later = 1000.0 + keyboard_hook.TYPED_RECENT_SECONDS + 1
        self.assertEqual(keyboard_hook.typed_language(self.HWND, self.TITLE, now=later), "hebrew")

    def test_typing_records_when_and_what(self):
        state = keyboard_hook._PerThreadState()
        state.letter_count = 4
        with patch.object(keyboard_hook, "_foreground_hwnd_for", return_value=self.HWND), \
             patch.object(keyboard_hook, "_save_typed_languages"), \
             patch.object(keyboard_hook.time, "time", return_value=500.0):
            keyboard_hook._note_typed_word(state, 1, self.TITLE, rule_engine.Hebrew_HKL, fired=True)
        self.assertEqual(keyboard_hook._typed_last[(self.HWND, self.TITLE)], (500.0, "english"))


class PageOpenedByTypingTests(unittest.TestCase):
    """Found live 2026-10-23 07:25: a Hebrew Google search typed in a new tab
    opened the results page — a new title, so CKILS knew nothing about it and
    left English from another tab. Words typed just before Enter now carry
    over to the page that Enter opened (only if that page has no record)."""

    HWND = 777
    NEW_TAB, RESULTS = "כרטיסייה חדשה - Google Chrome", "אילו עוד פקודות - חיפוש ב-Google - Google Chrome"

    setUp = RecentTypingTests.setUp
    tearDown = RecentTypingTests.setUp

    def _type_query(self, enter_at=105.0):
        keyboard_hook.note_title(self.HWND, self.NEW_TAB, now=99.0)
        for i in range(5):
            keyboard_hook._recent_typed_words.setdefault(self.HWND, collections.deque(maxlen=30)).append(
                (100.0 + i, keyboard_hook._title_key(self.NEW_TAB), "hebrew"))
        if enter_at is not None:
            keyboard_hook.note_enter(self.HWND, now=enter_at)

    def test_the_page_opened_by_enter_inherits_the_typed_language(self):
        self._type_query()
        keyboard_hook.note_title(self.HWND, self.RESULTS, now=106.0)
        self.assertEqual(keyboard_hook.typed_language(self.HWND, self.RESULTS, now=5000.0), "hebrew")

    def test_without_enter_nothing_carries(self):
        """A tab switched by mouse or Ctrl+Tab isn't a page your typing opened."""
        self._type_query(enter_at=None)
        keyboard_hook.note_title(self.HWND, self.RESULTS, now=106.0)
        self.assertIsNone(keyboard_hook.typed_language(self.HWND, self.RESULTS, now=5000.0))

    def test_too_long_after_enter_nothing_carries(self):
        self._type_query()
        keyboard_hook.note_title(self.HWND, self.RESULTS,
                                 now=105.0 + keyboard_hook.PAGE_OPENED_BY_TYPING_SECONDS + 1)
        self.assertIsNone(keyboard_hook.typed_language(self.HWND, self.RESULTS, now=5000.0))

    def test_a_page_with_its_own_record_keeps_it(self):
        key = (self.HWND, keyboard_hook._title_key(self.RESULTS))
        keyboard_hook._typed_languages[key] = collections.deque(["english"] * 3, maxlen=20)
        self._type_query()
        keyboard_hook.note_title(self.HWND, self.RESULTS, now=106.0)
        self.assertEqual(list(keyboard_hook._typed_languages[key]), ["english"] * 3)

    def test_it_carries_once(self):
        self._type_query()
        keyboard_hook.note_title(self.HWND, self.RESULTS, now=106.0)
        keyboard_hook.note_title(self.HWND, "Other - Google Chrome", now=107.0)
        self.assertIsNone(keyboard_hook.typed_language(self.HWND, "Other - Google Chrome", now=5000.0))


class HotkeyCorrectionAfterSettleTests(unittest.TestCase):
    """Found live 2026-11-01 22:06 (Google's answer box): a typo made Tier 4
    switch to English by mistake; 1.3 s later "מילואים" typed on English was
    a clear switch back, but the 1.5 s settle guard blocked it, so a second
    word came out wrong. The guard now only waits while the layout hasn't
    shown the last press yet — once it has, a new press is a real correction."""

    HWND, THREAD = 777, 4243

    def setUp(self):
        for d in (rule_engine.last_set, rule_engine.last_switch_time, rule_engine.content_decision,
                  rule_engine._hotkey_pressed):
            d.pop(self.THREAD, None)
        rule_engine.overridden.discard(self.THREAD)
        rule_engine.tier4_corrected.discard(self.THREAD)

    tearDown = setUp

    def _correct(self, layout_now):
        rule_engine._hotkey_pressed[self.THREAD] = (time.time() - 1.3, rule_engine.English_HKL)
        with patch.object(rule_engine.win32api, "GetKeyboardLayoutList", return_value=[1, 2]),              patch.object(rule_engine, "_language_hotkey_modifier", return_value=rule_engine.win32con.VK_MENU),              patch.object(rule_engine.win32api, "GetKeyboardLayout", return_value=layout_now),              patch.object(rule_engine, "_press_language_hotkey") as press,              patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.HWND),              patch.object(rule_engine.win32api, "PostMessage"),              patch.object(rule_engine.decision_logger, "log_auto_change"),              patch.object(rule_engine.skip_logger, "log_skip"):
            applied = rule_engine.apply_tier4_correction(self.HWND, self.THREAD, "chrome.exe", "Page",
                                                         rule_engine.English_HKL, rule_engine.Hebrew_HKL, 7)
        return applied, press

    def test_once_the_layout_shows_the_press_a_correction_goes_through(self):
        applied, press = self._correct(layout_now=rule_engine.English_HKL)
        self.assertTrue(applied)
        press.assert_called_once()

    def test_while_the_layout_hasnt_shown_the_press_it_waits(self):
        applied, press = self._correct(layout_now=rule_engine.Hebrew_HKL - 1)  # still the old, a third value
        self.assertFalse(applied)
        press.assert_not_called()


class PreviousTabReadTests(unittest.TestCase):
    """Found live 2026-10-29 16:22 and 16:24: right after a tab switch, the
    read caught the PREVIOUS tab's screen before Chrome repainted — LinkedIn
    got drushim's Hebrew text word for word, AllJobs got LinkedIn's. A read
    identical to the last read of another tab in the same window, within
    STALE_READ_SECONDS, is thrown away."""

    HWND = 2468
    TEXT = "משרת טכנאי ציוד בחיפה, משרה מלאה, ניסיון של שנתיים לפחות"

    def setUp(self):
        rule_engine._last_read.clear()

    tearDown = setUp

    def _read(self, title, text, now, exe="chrome.exe", picture=True):
        # A screen picture (OCR) by default — the only kind that can lag behind
        control = _FakeControl(rect=_FakeRect(100, 100, 900, 700), name="" if picture else text)
        with patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.HWND), \
             patch.object(rule_engine.auto, "GetFocusedControl", return_value=control), \
             patch.object(rule_engine, "_is_file_explorer", return_value=False), \
             patch.object(rule_engine, "read_region", return_value=text), \
             patch.object(rule_engine.interface_text, "is_interface_text", return_value=False), \
             patch.object(rule_engine.interface_text, "record"), \
             patch.object(rule_engine.time, "time", return_value=now), \
             patch.object(rule_engine.skip_logger, "log_skip") as skip:
            hkl, reason = rule_engine.decide_with_content(self.HWND, None, title, exe, thread_id=1)
        return hkl, reason, skip

    def test_only_a_browser_screen_picture_can_be_the_previous_tabs(self):
        """2026-11-02: the rule also threw away good reads in PyCharm, Zoom and
        WhatsApp, where the same text under two titles is simply true."""
        self._read("OOP – rectangle.py", self.TEXT, 1000.0, exe="pycharm64.exe")
        self.assertEqual(self._read("OOP – square.py", self.TEXT, 1005.0, exe="pycharm64.exe")[0],
                         rule_engine.Hebrew_HKL)
        rule_engine._last_read.clear()
        self._read("משרות | דרושים - Google Chrome", self.TEXT, 1000.0, picture=False)
        self.assertEqual(self._read("Technician | LinkedIn - Google Chrome", self.TEXT, 1005.0, picture=False)[0],
                         rule_engine.Hebrew_HKL)

    def test_the_previous_tabs_text_on_a_new_tab_is_thrown_away(self):
        self.assertEqual(self._read("משרות | דרושים - Google Chrome", self.TEXT, 1000.0)[0], rule_engine.Hebrew_HKL)
        hkl, reason, skip = self._read("Technician | LinkedIn - Google Chrome", self.TEXT, 1008.6)
        self.assertIsNone(hkl)
        self.assertIsNone(reason)
        self.assertEqual(skip.call_args.args[3], skip_logger.REASON_STALE_DISCARDED)
        # still the old picture a moment later: still thrown away
        self.assertIsNone(self._read("Technician | LinkedIn - Google Chrome", self.TEXT, 1010.0)[0])

    def test_the_new_tabs_own_text_is_used(self):
        self._read("משרות | דרושים - Google Chrome", self.TEXT, 1000.0)
        hkl, _, _ = self._read("Technician | LinkedIn - Google Chrome",
                               "Semiconductor Equipment Technician, full time role in Haifa", 1010.0)
        self.assertEqual(hkl, rule_engine.English_HKL)

    def test_the_same_text_long_after_or_on_the_same_tab_is_fine(self):
        self._read("משרות | דרושים - Google Chrome", self.TEXT, 1000.0)
        self.assertEqual(self._read("Other | דרושים - Google Chrome", self.TEXT,
                                    1000.0 + rule_engine.STALE_READ_SECONDS + 1)[0], rule_engine.Hebrew_HKL)
        self.assertEqual(self._read("Other | דרושים - Google Chrome", self.TEXT, 1100.0)[0], rule_engine.Hebrew_HKL)

    def test_an_unread_counter_change_is_the_same_tab(self):
        self._read("(2) WhatsApp Business - Google Chrome", self.TEXT, 1000.0)
        self.assertEqual(self._read("(1) WhatsApp Business - Google Chrome", self.TEXT, 1005.0)[0],
                         rule_engine.Hebrew_HKL)


class BoxOverPictureTests(unittest.TestCase):
    """Found live 2026-11-02 07:43 on Intel's English job form: a screen
    picture caught Chrome's translate bubble (Hebrew, 0.98), and the English
    fields read after it closed ("School or University", 0.82) were blocked
    as weaker reads. A read of the box itself at 0.8+ beats an earlier
    picture; it still can't beat an earlier read of a box."""

    HWND, THREAD, TITLE = 889, 8889, "Software Development student - Google Chrome"

    def setUp(self):
        for d in (rule_engine.last_set, rule_engine.content_decision, rule_engine.content_confidence,
                  rule_engine.content_source, rule_engine.last_switch_time):
            d.pop(self.THREAD, None)
        rule_engine.overridden.discard(self.THREAD)
        rule_engine.tier4_corrected.discard(self.THREAD)

    tearDown = setUp

    def _apply(self, earlier_source, confidence):
        rule_engine.content_decision[self.THREAD] = rule_engine.Hebrew_HKL
        rule_engine.content_confidence[self.THREAD] = 0.98
        rule_engine.content_source[self.THREAD] = earlier_source
        reason = {"source": "accessible_text", "confidence": confidence, "text": "School or University"}
        with patch.object(rule_engine, "decide_with_content", return_value=(rule_engine.English_HKL, reason)), \
             patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.HWND), \
             patch.object(rule_engine.win32gui, "GetWindowText", return_value=self.TITLE), \
             patch.object(keyboard_hook, "typed_language", return_value=None), \
             patch.object(keyboard_hook, "typed_recently", return_value=False), \
             patch.object(rule_engine, "_post_switch") as post, \
             patch.object(rule_engine.decision_logger, "log_auto_change"), \
             patch.object(rule_engine, "save_learned_default"), \
             patch.object(rule_engine, "save_page_learned_default"), \
             patch.object(rule_engine.skip_logger, "log_skip") as skip:
            applied = rule_engine.apply_content_correction(
                self.HWND, self.THREAD, "chrome.exe", rule_engine.Hebrew_HKL, self.TITLE)
        return applied, post, skip

    def test_a_confident_box_read_beats_an_earlier_picture(self):
        applied, post, _ = self._apply("ocr", 0.82)
        self.assertTrue(applied)
        post.assert_called_once()
        self.assertEqual(rule_engine.content_source[self.THREAD], "accessible_text")
        self.assertEqual(rule_engine.content_confidence[self.THREAD], 0.82)

    def test_a_weak_box_read_or_an_earlier_box_read_still_holds(self):
        for earlier, confidence in (("ocr", 0.65), ("accessible_text", 0.82)):
            self.setUp()
            applied, _, skip = self._apply(earlier, confidence)
            self.assertFalse(applied, (earlier, confidence))
            self.assertEqual(skip.call_args.args[3], skip_logger.REASON_WEAKER_READ)


class TranslateBubbleTests(unittest.TestCase):
    """Found live 2026-11-02 07:43: Chrome's translate popup ("מתורגם") was
    switched to Hebrew by the fast path, and its Hebrew preview ("תרגום הדף
    המלא") was read as the page's content."""

    def test_the_bubbles_text_is_chrome_interface(self):
        self.assertEqual(rule_engine._rejected_as_ui_noise(
            "כעת או היית מועסק בעבר באופן\nעם חברת בת של אינטל\n\nתרגום הדף המלא"), "app UI chrome")

    def test_the_popup_switches_nothing_and_keeps_the_page_visit(self):
        thread = 7071
        rule_engine.content_decision[thread] = rule_engine.English_HKL
        try:
            with patch.object(rule_engine.win32gui, "GetWindowText", return_value="‫מתורגם‬"), \
                 patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=70), \
                 patch.object(rule_engine, "_post_switch") as post, \
                 patch.object(rule_engine.threading, "Thread") as thread_cls:
                rule_engine.on_focus_change(None, rule_engine.win32con.EVENT_SYSTEM_FOREGROUND, 70, 0, 0, thread, 0)
            post.assert_not_called()
            thread_cls.assert_not_called()
            self.assertEqual(rule_engine.content_decision[thread], rule_engine.English_HKL)
        finally:
            rule_engine.content_decision.pop(thread, None)


class LeaveAloneTests(unittest.TestCase):
    """Measured 2026-11-08 to 11-13: on the desktop, its icon labels ("Visual
    Studio Code") were read as English and the user switched straight back to
    Hebrew 4 times; in file Open/Save dialogs, decisions were undone 4 times
    out of 6. CKILS now leaves those windows alone: no read, no switch."""

    def _classes(self, top, file_view=True):
        children = {77: "DUIViewWndClassName"} if file_view else {78: "Button"}
        def enum(hwnd, callback, extra):
            for child in children:
                callback(child, extra)
        return (patch.object(rule_engine.win32gui, "GetClassName", side_effect=lambda h: children.get(h, top)),
                patch.object(rule_engine.win32gui, "EnumChildWindows", side_effect=enum))

    def test_desktop_and_file_dialogs_are_left_alone_other_windows_not(self):
        for top, file_view, expected in (("Progman", False, "the desktop"), ("WorkerW", False, "the desktop"),
                                         ("#32770", True, "a file dialog"), ("#32770", False, None),
                                         ("Chrome_WidgetWin_1", True, None)):
            cls, child = self._classes(top, file_view)
            with cls, child:
                self.assertEqual(rule_engine._leave_alone(5, "Open"), expected, (top, file_view))
        self.assertEqual(rule_engine._leave_alone(5, "‫מתורגם‬"), "excluded window title")

    def test_a_file_dialog_is_not_read(self):
        cls, child = self._classes("#32770")
        with cls, child, \
             patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=5), \
             patch.object(rule_engine.auto, "GetFocusedControl") as focused, \
             patch.object(rule_engine, "read_region") as ocr, \
             patch.object(rule_engine.skip_logger, "log_skip") as skip:
            self.assertEqual(rule_engine.decide_with_content(5, None, "Open", "chrome.exe", thread_id=6), (None, None))
        focused.assert_not_called()
        ocr.assert_not_called()
        self.assertEqual(skip.call_args.args[4], "a file dialog")

    def test_arriving_on_the_desktop_switches_nothing(self):
        thread = 7072
        rule_engine.content_decision[thread] = rule_engine.Hebrew_HKL
        cls, child = self._classes("Progman", False)
        try:
            with cls, child, \
                 patch.object(rule_engine.win32gui, "GetWindowText", return_value="Program Manager"), \
                 patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=71), \
                 patch.object(rule_engine, "_post_switch") as post, \
                 patch.object(rule_engine.threading, "Thread") as thread_cls:
                rule_engine.on_focus_change(None, rule_engine.win32con.EVENT_SYSTEM_FOREGROUND, 71, 0, 0, thread, 0)
            post.assert_not_called()
            thread_cls.assert_not_called()
        finally:
            rule_engine.content_decision.pop(thread, None)

    def test_tech_terms_are_english_but_hebrew_words_are_still_caught(self):
        for word in ("gpt", "sns", "tcp", "jsx"):
            self.assertIsNone(gibberish_detector.english_word_end_suspect(word, len(word), False, word[-2:]), word)
        for word in ("sdk", "dns", "rss"):  # דגל, גמד, רדד typed on English
            self.assertEqual(gibberish_detector.english_word_end_suspect(word, len(word), False, word[-2:]),
                             "no vowel", word)


class ManualSwitchCounterTests(unittest.TestCase):
    """The user's question, 2026-11-02: "I switch by hand a lot more than
    before." Every Alt+Shift the user presses is counted per day and app —
    a number only, nothing typed."""

    def setUp(self):
        self._saved = (dict(keyboard_hook._manual_switches), keyboard_hook._manual_switch_file)
        keyboard_hook._manual_switches.clear()

    def tearDown(self):
        keyboard_hook._manual_switches.clear()
        keyboard_hook._manual_switches.update(self._saved[0])
        keyboard_hook._manual_switch_file = self._saved[1]

    def test_alt_then_shift_or_shift_then_alt_is_the_hotkey(self):
        hot = keyboard_hook.is_language_hotkey
        self.assertTrue(hot(0xA0, True, True, 0xA4))    # Shift pressed while Alt held
        self.assertTrue(hot(0xA4, True, True, 0xA0))    # Alt pressed while Shift held
        self.assertFalse(hot(0xA0, True, True, 0xA0))   # Shift held down, repeating
        self.assertFalse(hot(0xA0, True, False, None))  # Shift alone (a capital letter)
        self.assertFalse(hot(0x41, True, True, 0xA4))   # Alt+Shift+A

    def test_counts_per_hour_and_app_and_saves_only_numbers(self):
        tmp = tempfile.mkdtemp()
        try:
            keyboard_hook._manual_switch_file = os.path.join(tmp, "manual_switches.json")
            for _ in range(3):
                keyboard_hook.note_manual_switch("chrome.exe", hour="2026-11-02 09")
            keyboard_hook.note_manual_switch("Code.exe", hour="2026-11-02 09")
            keyboard_hook.note_manual_switch("Code.exe", hour="2026-11-02 10")
            with open(keyboard_hook._manual_switch_file, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"2026-11-02 09": {"chrome.exe": 3, "Code.exe": 1},
                                                "2026-11-02 10": {"Code.exe": 1}})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_keeps_only_the_last_60_days(self):
        keyboard_hook._manual_switch_file = None
        with patch.object(keyboard_hook, "MANUAL_SWITCH_HOURS_KEPT", 5):
            for n in range(8):
                keyboard_hook.note_manual_switch("chrome.exe", hour=f"2026-11-02 {n:02d}")
        self.assertEqual(sorted(keyboard_hook._manual_switches), [f"2026-11-02 {n:02d}" for n in range(3, 8)])
        self.assertEqual(keyboard_hook.MANUAL_SWITCH_HOURS_KEPT, 60 * 24)


class FocusedBoxBeatsOldTypingTests(unittest.TestCase):
    """Found live 2026-10-29 16:10 in WhatsApp: the message box the user
    clicked was read as English at 0.94, but the window's older typing
    (mostly Hebrew) blocked it, and the user had to switch by hand. A
    confident read (0.9+) of the box itself now wins — unless the user
    typed the other language there in the last 2 minutes."""

    HWND, THREAD, TITLE = 888, 8888, "WhatsApp Business - Google Chrome"

    def setUp(self):
        for d in (rule_engine.last_set, rule_engine.content_decision, rule_engine.content_confidence,
                  rule_engine.last_switch_time):
            d.pop(self.THREAD, None)
        rule_engine.overridden.discard(self.THREAD)
        rule_engine.tier4_corrected.discard(self.THREAD)

    tearDown = setUp

    def _apply(self, source, confidence, typed_recent=False):
        reason = {"source": source, "confidence": confidence, "text": "Hi, sir. I would like to raise a concern"}
        with patch.object(rule_engine, "decide_with_content", return_value=(rule_engine.English_HKL, reason)), \
             patch.object(rule_engine.win32gui, "GetForegroundWindow", return_value=self.HWND), \
             patch.object(rule_engine.win32gui, "GetWindowText", return_value=self.TITLE), \
             patch.object(keyboard_hook, "typed_language", return_value="hebrew"), \
             patch.object(keyboard_hook, "typed_language_is_recent", return_value=typed_recent), \
             patch.object(keyboard_hook, "typed_recently", return_value=False), \
             patch.object(rule_engine.win32api, "PostMessage") as post, \
             patch.object(rule_engine.decision_logger, "log_auto_change"), \
             patch.object(rule_engine.skip_logger, "log_skip") as skip:
            applied = rule_engine.apply_content_correction(
                self.HWND, self.THREAD, "chrome.exe", rule_engine.Hebrew_HKL, self.TITLE)
        return applied, post, skip

    def test_a_confident_read_of_the_box_beats_older_typing(self):
        applied, post, _ = self._apply("accessible_text", 0.94)
        self.assertTrue(applied)
        post.assert_called_once()

    def test_a_weaker_or_screen_read_still_respects_the_typing(self):
        for source, confidence in (("accessible_text", 0.85), ("ocr", 0.97)):
            self.setUp()
            applied, post, skip = self._apply(source, confidence)
            self.assertFalse(applied, (source, confidence))
            self.assertEqual(skip.call_args.args[3], skip_logger.REASON_TYPED_RESPECTED)

    def test_typing_in_the_last_two_minutes_still_wins(self):
        applied, _, skip = self._apply("accessible_text", 0.94, typed_recent=True)
        self.assertFalse(applied)
        self.assertEqual(skip.call_args.args[3], skip_logger.REASON_TYPED_RESPECTED)

    def test_recent_means_the_last_word_was_typed_in_the_last_two_minutes(self):
        keyboard_hook._typed_last[(1, "T")] = (1000.0, "hebrew")
        try:
            self.assertTrue(keyboard_hook.typed_language_is_recent(1, "T", now=1060.0))
            self.assertFalse(keyboard_hook.typed_language_is_recent(1, "T", now=1000.0 + 121))
            self.assertFalse(keyboard_hook.typed_language_is_recent(2, "T", now=1001.0))
        finally:
            keyboard_hook._typed_last.pop((1, "T"), None)


class ShortWordLetterModelTests(unittest.TestCase):
    """Found live 2026-10-26 12:42 (VS Code) and 2026-10-29 14:32 (PyCharm):
    the letter model switched to Hebrew by itself on a 3-letter code word,
    and switched back a moment later. A 3-letter word now only marks; a
    second suspicious word (the second-word rule) is needed to switch."""

    def _check(self, keys):
        orig = (keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE)
        keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE = rule_engine.English_HKL, rule_engine.Hebrew_HKL
        try:
            state = keyboard_hook._PerThreadState()
            for vk in keys:
                keyboard_hook.process_key_event(vk, 0, state, rule_engine.English_HKL, False, False)
            with patch.object(keyboard_hook.letter_model, "other_reading_margin", return_value=5.0), \
                 patch.object(keyboard_hook, "_letter_model_disabled", return_value=False):
                return keyboard_hook.letter_model_check(state, rule_engine.English_HKL)
        finally:
            keyboard_hook.ENGLISH_HKL_VALUE, keyboard_hook.HEBREW_HKL_VALUE = orig

    def test_a_three_letter_word_only_marks(self):
        result = self._check([0x50, 0x4E, 0x54])        # "pnt"
        self.assertIsNotNone(result)
        self.assertFalse(result["switch"])

    def test_a_four_letter_word_can_still_switch_alone(self):
        self.assertTrue(self._check([0x50, 0x4E, 0x54, 0x4B])["switch"])


class LetterModelTests(unittest.TestCase):
    """The letter model (2026-10-15): compares how typical the English and
    Hebrew readings of the same keys are. Built from public word lists only.
    Runs through the real _consumer_loop, with the wiring tests' harness."""

    setUp = Tier4AutocorrectWiringTests.setUp
    tearDown = Tier4AutocorrectWiringTests.tearDown
    _run = Tier4AutocorrectWiringTests._run
    _keys = staticmethod(Tier4AutocorrectWiringTests._keys)

    def test_model_file_loads_and_prefers_the_real_reading(self):
        """juac/חושב leans Hebrew; hello/יקךךם leans English."""
        import letter_model
        self.assertIsNotNone(letter_model.models())
        self.assertGreater(letter_model.other_reading_margin("juac", "חושב", "english"),
                           letter_model.MARK_THRESHOLD)
        self.assertLess(letter_model.other_reading_margin("hello", "יקךךם", "english"), 0)

    def test_a_strong_word_switches_on_its_own(self):
        """"akuo" is שלום on the English layout — no rule catches it."""
        self._run(self._keys("akuo "), layout=rule_engine.English_HKL)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.Hebrew_HKL)

    def test_two_weaker_words_switch_at_the_second(self):
        """The user's own words, found live: juac (חושב) alone only marks;
        aha (שיש) after it switches."""
        self._run(self._keys("juac "), layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])
        self._run(self._keys("juac aha "), layout=rule_engine.English_HKL)
        self.assertEqual(len(self.calls), 1)

    def test_english_typed_on_hebrew_switches_back(self):
        """"think" typed on the Hebrew layout reads איןמל."""
        self._run([0x54, 0x48, 0x49, 0x4E, 0x4B, 0x20])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.English_HKL)

    def test_ordinary_english_never_switches(self):
        """A normal English sentence, with a comma after a word."""
        self._run(self._keys("the quick brown fox jumps over the lazy dog, while people watch "),
                  layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])

    def test_ordinary_hebrew_never_switches(self):
        """שלום אני רוצה לעבוד עכשיו typed on the Hebrew layout."""
        self._run(self._keys("akuo tbh rumv kgcus gfahu "))
        self.assertEqual(self.calls, [])

    def test_off_switch_file_turns_only_the_model_off(self):
        """disable_letter_model.on: the model neither switches nor marks."""
        with patch.object(keyboard_hook, "_letter_model_disabled", return_value=True):
            self._run(self._keys("akuo juac aha "), layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])

    def test_missing_model_file_means_rules_only(self):
        """No letter_model.json: never fires, never crashes."""
        import letter_model
        with patch.object(letter_model, "_models", {}):
            self._run(self._keys("akuo "), layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])

    def test_capitals_and_allowed_words_skip_the_model(self):
        """Tickers are typed in capitals; "csv" is an allowed word."""
        caps = [{"vk": vk, "shift": True} for vk in self._keys("akuo")] + [0x20]
        self._run(caps + self._keys("csv "), layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])

    def test_a_missing_space_after_a_comma_stays_english(self):
        """/code-review, 2026-10-15: "yes,but" and "sure,thanks" switched
        to Hebrew under the comma-inside rule. The letter model now checks
        that the Hebrew reading beats the English pieces."""
        self._run(self._keys("yes,but sure,thanks ok,thanks "), layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])

    def test_terminal_and_chat_words_stay_english(self):
        """npx scored 1.96 — over the switch line — and zsh/url/afk marked."""
        self._run(self._keys("npx zsh url afk cnn "), layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])

    def test_a_short_english_word_before_a_comma_stays_english(self):
        """"np," — the comma isn't ת here, so "np" is too short to judge."""
        self._run(self._keys("np, db, "), layout=rule_engine.English_HKL)
        self.assertEqual(self.calls, [])

    def test_a_word_ending_in_w_on_the_hebrew_layout_is_judged_whole(self):
        """"few" on Hebrew is כק plus an apostrophe — the W key is a letter
        in the English reading and must stay in it. Since 2026-10-31 a 3-letter
        word only marks; the next English word ("you") then switches."""
        self._run([0x46, 0x45, 0x57, 0x20, 0x59, 0x4F, 0x55, 0x20])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.English_HKL)

    def test_a_hebrew_word_ending_in_tav_keeps_it(self):
        """"nfuhb," is מכונית: the comma is its last letter, ת."""
        self._run(self._keys("nfuhb, "), layout=rule_engine.English_HKL)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.Hebrew_HKL)

    def test_one_reading_shared_by_every_check(self):
        """The English reading keeps the comma inside ("t,v", not "tv") and
        the allowed-word form drops dots (b.t.w is btw)."""
        keys = [(vk, 0) for vk in self._keys("t,v")]
        english, hebrew = keyboard_hook._readings(keys)
        self.assertEqual((english, hebrew), ("t,v", "אתה"))
        self.assertEqual(keyboard_hook._english_word("b.t.w."), "btw")
        self.assertTrue(keyboard_hook._comma_between_letters(keys))
        self.assertFalse(keyboard_hook._comma_between_letters([(vk, 0) for vk in self._keys("tv,")]))

    def test_rule_and_model_agreeing_switch_at_once(self):
        """Found live, 2026-10-15: "ok," on the Hebrew layout is םלת. The
        rules flag the final ם mid-word and the model prefers "ok" — two
        signals, so it switches at the first word, not the fifth."""
        self._run([0x4F, 0x4B, 0xBC, 0x20])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.English_HKL)

    def test_an_apostrophe_keeps_the_word_flag(self):
        """"don't" on the Hebrew layout: the apostrophe splits the buffer's
        word, but the flag on "don" (final ם mid-word) must reach the word's
        end and count for the second-word rule. With the model off, "don't"
        then "good" (flagged) switches at "good"."""
        dont = [0x44, 0x4F, 0x4E, 0xDE, 0x54, 0x20]
        good = [0x47, 0x4F, 0x4F, 0x44, 0x20]
        with patch.object(keyboard_hook, "_letter_model_disabled", return_value=True):
            self._run(dont + good)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][5], rule_engine.English_HKL)

    def test_keeps_only_the_current_word(self):
        """Privacy: the whole-word keys are cleared at every word end."""
        state = keyboard_hook._PerThreadState()
        for vk in self._keys("juac"):
            keyboard_hook.process_key_event(vk, 0, state, rule_engine.English_HKL, False, False)
        self.assertEqual(len(state.word_keys), 4)
        keyboard_hook.process_key_event(0x20, 0, state, rule_engine.English_HKL, False, False)
        self.assertEqual(state.word_keys, [])


if __name__ == "__main__":
    unittest.main()
