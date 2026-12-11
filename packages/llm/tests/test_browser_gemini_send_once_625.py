"""Browser Gemini sends a prompt once and never aborts its own reply (#625). No browser, no network.

The fake page behaves like gemini.google.com: after a send, the Send button turns into Stop
(same element, ``aria-label`` changes), and a click on Stop or an Enter while generating aborts
the reply ("You stopped this response").
"""

from __future__ import annotations

import pytest

pytest.importorskip("playwright")

from llm.gemini import browser_policy_analysis as bpa

STOP_SELECTOR = 'button[aria-label*="Stop" i]'


class FakeGemini:
    def __init__(self, *, send_visible: bool = True, starts: bool = True, generating: bool = False,
                 replies_on_start: bool = False) -> None:  # fmt: skip
        self.send_visible = send_visible
        self.starts = starts  # False: a click is swallowed and generation never begins
        self.generating = generating
        self.replies_on_start = (
            replies_on_start  # start shows as a new model reply, not Stop
        )
        self.model_replies = 0
        self.clicks = 0
        self.enters = 0
        self.aborted = False
        self.keyboard = self
        self.url = "https://gemini.google.com/app"

    # page.locator(...) / locator.locator(...) both land here
    def locator(self, selector: str) -> FakeLocator:
        return FakeLocator(self, selector)

    def press(self, key: str) -> None:
        assert key == "Enter"
        self.enters += 1
        self._submit()

    def _submit(self) -> None:
        if self.generating:
            self.aborted = True  # "You stopped this response"
            self.generating = False
            return
        if not self.starts:
            return
        if self.replies_on_start:
            self.model_replies += 1
        else:
            self.generating = True


class FakeLocator:
    def __init__(self, page: FakeGemini, selector: str) -> None:
        self.page = page
        self.selector = selector

    @property
    def first(self) -> FakeLocator:
        return self

    def locator(self, selector: str) -> FakeLocator:
        return FakeLocator(self.page, selector)

    def count(self) -> int:
        if self.selector in bpa.CHAT_ROOT_SELECTORS:
            return 1
        if self.selector == '[data-message-author-role="model"]':
            return self.page.model_replies
        return 0

    def is_visible(self, timeout: int | None = None) -> bool:
        if self.selector in bpa.CHAT_ROOT_SELECTORS:
            return True
        if self.selector in bpa.SEND_BUTTON_SELECTORS:
            return self.page.send_visible
        if self.selector == STOP_SELECTOR:
            return self.page.generating
        return False

    def get_attribute(self, name: str) -> str:
        assert name == "aria-label"
        return "Stop response" if self.page.generating else "Send message"

    def click(self) -> None:
        self.page.clicks += 1
        self.page._submit()


def _submit(page: FakeGemini) -> None:
    bpa._submit_prompt_once(
        page, bpa._model_response_count(page), start_timeout_s=0.05, poll_s=0.01
    )


def test_send_is_clicked_once_when_generation_starts():
    page = FakeGemini()
    _submit(page)
    assert (page.clicks, page.enters) == (1, 0)
    assert page.generating and not page.aborted


def test_a_new_model_reply_counts_as_started_so_send_is_not_repeated():
    page = FakeGemini(replies_on_start=True)
    _submit(page)
    assert (page.clicks, page.enters) == (1, 0)
    assert not page.aborted


def test_send_is_retried_once_only_when_generation_never_starts():
    page = FakeGemini(starts=False)
    _submit(page)
    assert (page.clicks, page.enters) == (2, 0)


def test_nothing_is_clicked_or_pressed_while_stop_is_visible():
    page = FakeGemini(generating=True)
    assert bpa._click_send_if_present(page) is False
    assert (page.clicks, page.enters) == (0, 0)
    assert not page.aborted


def test_a_send_selector_that_matches_the_stop_button_is_not_clicked(monkeypatch):
    # button.send-button still matches after Gemini swaps it to Stop; the label check catches it
    # even if the chat-panel Stop lookup misses.
    page = FakeGemini(generating=True)
    monkeypatch.setattr(bpa, "_stop_control_visible", lambda _page: False)
    assert bpa._click_send_if_present(page) is False
    assert (page.clicks, page.enters) == (0, 0)
    assert not page.aborted


def test_enter_is_pressed_only_when_no_send_button_and_nothing_is_generating():
    page = FakeGemini(send_visible=False)
    assert bpa._click_send_if_present(page) is True
    assert (page.clicks, page.enters) == (0, 1)

    busy = FakeGemini(send_visible=False, generating=True)
    assert bpa._click_send_if_present(busy) is False
    assert busy.enters == 0 and not busy.aborted


def test_a_leftover_thinking_block_does_not_block_the_next_send(monkeypatch):
    # Part 2 runs in the same chat; a "thinking" element from part 1 matches GENERATING_SELECTORS
    # but is not a Stop control, so the part 2 send still goes out.
    page = FakeGemini()
    monkeypatch.setattr(bpa, "_is_generating", lambda _page: True)
    assert bpa._click_send_if_present(page) is True
    assert page.clicks == 1


def test_send_prompt_on_page_no_longer_double_sends(monkeypatch):
    page = FakeGemini()
    calls = []
    monkeypatch.setattr(
        bpa, "_submit_prompt_once", lambda p, baseline: calls.append(baseline)
    )
    monkeypatch.setattr(
        bpa,
        "_click_send_if_present",
        lambda p: pytest.fail("send must go through _submit_prompt_once"),
    )

    class Input:
        def click(self):
            pass

        def fill(self, text, timeout=None):
            pass

    monkeypatch.setattr(bpa, "_first_visible_locator", lambda p, sels: Input())
    monkeypatch.setattr(bpa, "_detect_gemini_model", lambda p, cli_override=None: None)
    monkeypatch.setattr(
        bpa, "_scrape_latest_response", lambda p, **kw: '{"meeting": {}}'
    )
    monkeypatch.setattr(bpa.time, "sleep", lambda s: None)
    capture = bpa._send_prompt_on_page(
        page, "MEDIA CONTEXT (required for this analysis)"
    )
    assert calls == [0]
    assert capture.response_text == '{"meeting": {}}'
