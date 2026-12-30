"""A `[note: ...]` marker that cites a moment is still one marker.

`[note: the remark at [00:24], "chill the dough", undercuts it]` was read up to
the citation's own bracket, and the rest of the writer's words as the video's:
a correct timestamp moved onto them, a true Verbatim line was marked as not
found, a second marker opened inside the first, and the coverage baseline took
them for a claim. Transcripts and notes here are invented.
"""

from __future__ import annotations

import pytest

from marginalia.contracts import LoadedNote
from marginalia.enrich.note import apply_marks, check_verbatim, quotes_outside_verbatim
from marginalia.enrich.timestamps import anchor_text, build_index, snap_text
from marginalia.flow.discover import _note_evidence

TRANSCRIPT = """\
[00:00:05.000 --> 00:00:11.000] welcome everyone to this short baking lesson
[00:00:12.000 --> 00:00:23.000] la masa reposa una hora sobre la mesa
[00:00:24.000 --> 00:00:34.000] some bakers prefer overnight chilling instead
"""


def test_a_quote_inside_the_marker_does_not_move_the_citation() -> None:
    note = (
        "## Key moments\n- [00:12] the resting time [note: the remark at [00:24], "
        '"some bakers prefer overnight chilling", undercuts it]\n'
    )

    text, changes, _left = snap_text(note, build_index(TRANSCRIPT))

    assert (text, changes) == (note, [])


def test_a_translation_that_cites_a_moment_is_not_checked_as_speech() -> None:
    body = (
        '## Verbatim\n- "la masa reposa una hora" [00:12] [note: translation, said '
        'again at [00:24]: "the dough rests for one hour"]\n'
    )

    assert check_verbatim(body, TRANSCRIPT) == (body, 1, 0)


def test_a_misquote_after_such_a_marker_is_still_found() -> None:
    body = '## Verbatim\n- [note: compare [00:24]] "la masa hierve toda la noche" [00:12]\n'

    marked, checked, unfound = check_verbatim(body, TRANSCRIPT)

    assert (checked, unfound) == (1, 1)
    assert marked.count("not found in the transcript as worded") == 1


def test_the_writer_s_quote_is_not_counted_as_the_video_s() -> None:
    body = '## Claims\n- It rests [00:12]. [note: unlike [00:24], "never rest the dough"]\n'

    assert quotes_outside_verbatim(body, TRANSCRIPT) == {}


def test_no_mark_opens_inside_a_marker() -> None:
    body = "- Never says how warm. [note: compare [00:12], since yeast slows down when cold]\n"

    assert apply_marks(body, ["since yeast slows down when cold"]) == (body, 0, 1)


def test_the_baseline_reads_no_inference_as_a_claim() -> None:
    class Decisions:
        def decisions_for(self, _video_id):
            return []

    note = LoadedNote(
        "aaaaaaaaaaa", "Bread",
        "## Claims\n- The dough rests one hour [00:12]. [note: at [00:24] he seems to "
        "prefer chilling, which suits a cold kitchen] Then it is shaped.\n",
    )

    evidence = _note_evidence(note, "", Decisions(), "bread")

    assert evidence.claims == ["The dough rests one hour [00:12]. Then it is shaped."]


@pytest.mark.parametrize(
    "line, left",
    [
        ("one [note: plain] two", "one two"),
        ("one [note: at [00:12] and [00:24], a guess] two", "one two"),
        # Two markers stay two, and the record between them stays record.
        ("[note: guess [00:12] again] one [note: guess] two", "one two"),
        # Not balanced on its line: up to the first bracket, as before.
        ("[note: guess [00:12] one", "one"),
        ("[note: guess [00:12] one\n- two]", "one two"),
        ("one [note: a guess\nover two lines] two", "one two"),
        # Never closed: to the end, as before.
        ("one [note: guess", "one"),
    ],
)
def test_what_is_left_of_a_line_without_its_markers(line, left) -> None:
    assert " ".join(anchor_text(line)[0].split()) == left
