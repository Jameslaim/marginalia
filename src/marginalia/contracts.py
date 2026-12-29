"""Every structure that crosses a module boundary.

One place, so that a boundary is a thing you can read rather than infer. If a
type is defined where it is produced, then `flow/` importing `brain/` to name a
verdict and `brain/` importing `providers/` to name a search result is how a
layered package quietly becomes a knot — each import individually reasonable,
the graph as a whole cyclic.

Everything here is data. Behaviour lives with the module that owns it, and the
methods that did come along are the ones that read a structure rather than act
on one: `Brief.intent` picks a line out of text it already holds,
`VideoRow.from_sqlite` and `note_is_current` read a row.

**Protocols and exception types stay where they are.** `TranscriptProvider`,
`SearchProvider`, `PermanentError` and `TransientError` remain in
`providers/base.py`, which imports its data types from here. A Protocol is the
shape of an implementation, not a structure in flight, and it belongs beside the
implementations it constrains.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field, fields
from pathlib import Path

__all__ = [
    # asset state
    "STATUS_SEEN",
    "STATUS_PENDING",
    "STATUS_HAS_TRANSCRIPT",
    "STATUS_NEEDS_ASR",
    "STATUS_FAILED",
    "STATUS_DUPLICATE",
    "VIDEO_STATUSES",
    # judgement evidence
    "EVIDENCE_CLEAR",
    "EVIDENCE_DEGRADED",
    # query provenance
    "ORIGIN_BRIEF",
    "ORIGIN_TERRITORY",
    "ORIGIN_PLANNER",
    "ORIGIN_THREAD",
    "ORIGIN_PLAN",
    "SOURCE_MAP",
    "SOURCE_PLAN",
    "SEARCH_SOURCES",
    # search filters
    "FILTER_PUBLISHED_AFTER",
    "FILTER_ORDER",
    "FILTER_RELEVANCE_LANGUAGE",
    "FILTER_VIDEO_DURATION",
    "FILTER_FIELDS",
    "HARD_FILTERS",
    "ORDER_VALUES",
    "VIDEO_DURATION_VALUES",
    "SearchFilters",
    # territory
    "Recency",
    "PlannedQuery",
    "AimedQuery",
    "FILTER_FIELD_QUERY",
    "FILTER_FIELD_RECENCY_WAIVER",
    "NoteSummary",
    "Selection",
    "SELECTION_ALL",
    "SELECTION_SELECTED",
    "SELECTION_FALLBACK",
    "RECENCY_DERIVED_WHY",
    "FilterRejection",
    "MapSnapshot",
    "TerritoryRevision",
    "TerritoryMap",
    "PlanLanguage",
    "PlanItem",
    "SearchPlan",
    # planning
    "RECOMMEND_CONTINUE",
    "RECOMMEND_STOP",
    "REVISE_ADD",
    "REVISE_REMOVE",
    "REVISE_CONCEPT",
    "REVISE_VOCABULARY",
    "JudgedVideo",
    "CoverageItem",
    "LibraryCoverage",
    "RoundPlan",
    "PendingBrief",
    "BriefApproval",
    "BriefStatus",
    # verdict vocabulary
    "VERDICT_YES",
    "VERDICT_NO",
    "VERDICT_MAYBE",
    # what a candidate would add to the coverage
    "ITEM_MISSING",
    "ITEM_PARTLY",
    "ITEM_HELD",
    "ITEM_UNTAGGED",
    "ITEM_STATES",
    "UNJUDGED_CALL_FAILED",
    "UNJUDGED_TOO_LARGE",
    "UNJUDGED_TRUNCATED",
    "UNJUDGED_NO_VERDICT",
    "UNJUDGED_REASONS",
    "OUTCOME_JUDGED",
    "OUTCOME_CALL_FAILED",
    "OUTCOME_TOO_LARGE",
    "OUTCOME_TRUNCATED",
    "OUTCOME_NO_VERDICT",
    "DECISION_OUTCOMES",
    # acquisition
    "ACQUIRED",
    "ACQUIRE_NO_CAPTIONS",
    "ACQUIRE_TRANSLATED_ONLY",
    "ACQUIRE_FAILED_PERMANENT",
    "ACQUIRE_FAILED_TRANSIENT",
    "Acquisition",
    # transcripts and search
    "TranscriptLine",
    "TranscriptResult",
    "SearchResult",
    # judgement
    "Brief",
    "MetadataVerdict",
    "FullVerdict",
    "RELEVANT_UNAVAILABLE",
    "RELEVANT_NONE",
    # ledger rows
    "VideoRow",
    # discovery runs
    "RoundReport",
    "ExpandedQueries",
    "UnreadCandidate",
    "GapTally",
    "DiscoverRun",
    # search runs
    "NEW",
    "KNOWN",
    "REJECTED",
    "STORED_THIS_RUN",
    "Candidate",
    "SearchRun",
    # note runs
    "NOTED",
    "SKIPPED",
    "FAILED",
    "STOP_DONE",
    "STOP_MAX_COST",
    "STOP_LIMIT",
    "STOP_REPEATED_FAILURES",
    "STOP_REFUSED",
    "RECOVERED",
    "STILL_FAILING",
    "NO_CAPTIONS",
    "TRANSLATED_ONLY",
    "GONE",
    "STOP_THROTTLED",
    "RefetchResult",
    "RefetchRun",
    "REPAIR_REPLACED",
    "REPAIR_LANGUAGE_CLEANED",
    "REPAIR_ACCEPTED",
    "REPAIR_SKIPPED",
    "REPAIR_FAILED",
    "RepairResult",
    "RepairRun",
    "WEB_CONTEXT_OFF",
    "RECENCY_SAMPLED",
    "RECENCY_DECIDED",
    "RECENCY_OWNER",
    "BASELINE_FRESH",
    "BASELINE_REUSED",
    "WEB_CONTEXT_SUPPLIED",
    "WEB_CONTEXT_EMPTY",
    "WEB_CONTEXT_FAILED",
    "WebResult",
    "WebLookup",
    "ContextLine",
    "WebContext",
    "NoteResult",
    "NoteRun",
    # answers
    "AnswerCitation",
    "CitationScan",
    "IdEdit",
    "MarkerSettle",
    "LoadedNote",
    "Opened",
    "Answer",
    "Grounding",
    # timestamp snapping
    "TranscriptIndex",
    "NoteCitation",
    "Change",
    "SnapResult",
    # model calls
    "Usage",
    # run exports
    "ExportedRun",
    # doctor: one check, one counter
    "CHECK_UNTRACKED_DIR",
    "CHECK_TRANSCRIPT_MISSING",
    "CHECK_NOTE_MISSING",
    "CHECK_NOTE_UNRECORDED",
    "CHECK_NOTE_INVALID",
    "CHECK_TRANSCRIPT_MODIFIED",
    "CHECK_TRANSCRIPT_UNRECORDED",
    "CHECK_RUN_UNFINISHED",
    "DOCTOR_CHECKS",
    "DOCTOR_PROBLEMS",
    "DoctorFinding",
    "DoctorReport",
]


# -- asset state ------------------------------------------------------------

# What we *have*, and nothing else. Relevance is not a status: a video rejected
# for prompt caching is still a perfectly good video about Redis, and one field
# carrying both meanings is why it used to be labelled `rejected` globally. What
# was decided, and for which topic, lives in `decisions`.
STATUS_SEEN = "seen"
STATUS_PENDING = "pending"
STATUS_HAS_TRANSCRIPT = "has_transcript"
STATUS_NEEDS_ASR = "needs_asr"
STATUS_FAILED = "failed"
STATUS_DUPLICATE = "duplicate"

# `seen` and `pending` stay distinct, and the distinction is the whole payoff of
# the write-before-fetch rule. `pending` means *something was interrupted* —
# a row written before a network call that never came back. Collapsing it into
# `seen` would turn every candidate we merely looked at into a phantom crash,
# and the one signal that says "a fetch died here" would be gone.
VIDEO_STATUSES = frozenset(
    {
        STATUS_SEEN,
        STATUS_PENDING,
        STATUS_HAS_TRANSCRIPT,
        STATUS_NEEDS_ASR,
        STATUS_FAILED,
        STATUS_DUPLICATE,
    }
)


# -- judgement evidence -------------------------------------------------------

# How good the evidence behind a verdict was. B3 writes these; the column exists
# now so that no later migration is needed, and nothing reads it yet.
#
# The reason it is worth a column at all: a NO decided from a full transcript and
# a NO decided from a truncated description are not the same claim, and today
# they are indistinguishable in the log. Gate 2 treats every past NO as final,
# so a DEGRADED one is a video permanently excluded on evidence nobody can see.
EVIDENCE_CLEAR = "CLEAR"
EVIDENCE_DEGRADED = "DEGRADED"

# What stage 2 says about *where* the value is. Two different absences, kept
# apart on purpose: NONE means there is nothing worth pointing at, UNAVAILABLE
# means there is and the timestamps cannot be trusted. Collapsing them would
# make a video with unusable captions look like a video with nothing in it.
RELEVANT_NONE = "NONE"
RELEVANT_UNAVAILABLE = "UNAVAILABLE"


# -- query provenance ---------------------------------------------------------

# Where a search query came from. B4 and B5 write these; nothing reads them yet.
# This is the column that makes "why did it search for *that*?" answerable at
# all — without it a run's queries are a list with no causal story.
ORIGIN_BRIEF = "brief"
ORIGIN_TERRITORY = "territory"
ORIGIN_PLANNER = "planner"
ORIGIN_THREAD = "thread"
# Round one's planned queries when they come from the search plan rather than
# the territory map, so "which source found it?" stays a query on the ledger.
ORIGIN_PLAN = "plan"

# Which of the two wrote round one's planned queries (`[discover]
# search_source`). Both produce a `TerritoryMap`, so every reader of the run's
# territory — recency, round one, the judges, the planner, the report — reads
# whichever one ran, and `TerritoryMap.source` says which.
SOURCE_MAP = "map"
SOURCE_PLAN = "plan"
SEARCH_SOURCES = (SOURCE_PLAN, SOURCE_MAP)


# -- search filters -----------------------------------------------------------

# The four search parameters a territory map may propose, named exactly as the
# model writes them and the validator reads them. Shared vocabulary, so rule 10
# puts them here rather than in `brain/` or `providers/`.
#
# **They are not equivalent, and the difference is the whole reason this is a
# validated structure rather than a dict.** Two of them exclude and two do not:
#
# ============================  ==========================================
# `publishedAfter`              hard — removes everything older, silently
# `videoDuration`               hard — removes everything outside the band
# `order`                       sorts only; a different slice, never a
#                               smaller universe
# `relevanceLanguage`           soft — ranks; a highly relevant result in
#                               another language still comes back
# ============================  ==========================================
#
# A hard filter applied without a reason excludes content permanently and
# invisibly, which is the same failure shape as a false-negative verdict: you
# never find out what it removed. `videoDuration` is the trap of the four — a
# rule that drops Shorts is the duration bias the stage-1 prompt spends four
# paragraphs forbidding, moved into the search layer where nobody would see it.
FILTER_PUBLISHED_AFTER = "publishedAfter"
FILTER_ORDER = "order"
FILTER_RELEVANCE_LANGUAGE = "relevanceLanguage"
FILTER_VIDEO_DURATION = "videoDuration"

FILTER_FIELDS = frozenset(
    {
        FILTER_PUBLISHED_AFTER,
        FILTER_ORDER,
        FILTER_RELEVANCE_LANGUAGE,
        FILTER_VIDEO_DURATION,
    }
)

# The two that exclude. Named as a set because the rules that matter are the
# ones about these two, and a reader should not have to remember which is which.
HARD_FILTERS = frozenset({FILTER_PUBLISHED_AFTER, FILTER_VIDEO_DURATION})

ORDER_VALUES = frozenset({"relevance", "date", "viewCount", "rating", "title"})
VIDEO_DURATION_VALUES = frozenset({"any", "short", "medium", "long"})

# `relevanceLanguage` deliberately has no value set. It takes an ISO 639-1 code
# and any list written here would go stale; more to the point it is the one soft
# parameter, so a wrong value costs ranking rather than content. Its shape is
# checked instead — see `brain/territory.py`.


@dataclass(frozen=True)
class SearchFilters:
    """What was asked of the search provider beyond the query string.

    Every field optional and unset by default, because the default search — no
    filters at all — is the widest one, and width is what discovery is short of.
    A filter is something a reason had to justify.
    """

    published_after: str | None = None
    order: str | None = None
    relevance_language: str | None = None
    video_duration: str | None = None

    def __bool__(self) -> bool:
        return bool(self.as_dict())

    def as_dict(self) -> dict[str, str]:
        """Only what is set, keyed by the wire name. Empty when nothing is."""
        pairs = (
            (FILTER_PUBLISHED_AFTER, self.published_after),
            (FILTER_ORDER, self.order),
            (FILTER_RELEVANCE_LANGUAGE, self.relevance_language),
            (FILTER_VIDEO_DURATION, self.video_duration),
        )
        return {name: value for name, value in pairs if value is not None}

    def without(self, name: str) -> SearchFilters:
        """The same filters with one field cleared. How a rejection is applied.

        A rejected filter never drops the query — it drops the *filter*, which
        widens the search. Rejecting toward width is the same asymmetry the
        judge follows: an unjustified exclusion is invisible and permanent, and
        one extra unfiltered query is neither.
        """
        attribute = _FILTER_ATTRIBUTES.get(name)
        if attribute is None:
            return self
        return SearchFilters(
            **{
                current.name: (None if current.name == attribute else getattr(self, current.name))
                for current in fields(self)
            }
        )

    def with_(self, name: str, value: str) -> SearchFilters:
        """The same filters with one field set. How a derived filter is applied.

        The mirror of :meth:`without`, and used in exactly one place: the recency
        window the map reasoned about, turned into a date by the code rather than
        by the model. This one *narrows*, which is why it exists only for the one
        filter the validator has already decided is justified.
        """
        attribute = _FILTER_ATTRIBUTES.get(name)
        if attribute is None:
            return self
        return SearchFilters(
            **{
                current.name: (value if current.name == attribute else getattr(self, current.name))
                for current in fields(self)
            }
        )


_FILTER_ATTRIBUTES = {
    FILTER_PUBLISHED_AFTER: "published_after",
    FILTER_ORDER: "order",
    FILTER_RELEVANCE_LANGUAGE: "relevance_language",
    FILTER_VIDEO_DURATION: "video_duration",
}


# -- territory ----------------------------------------------------------------


@dataclass(frozen=True)
class Recency:
    """How far back this subject is worth searching, and why.

    ``months`` of ``None`` means *any time*, which is the default and the wider
    answer. The reason is stored with the decision because a recency call you
    cannot inspect is one you cannot correct — "SQLite WAL mode" and "prompt
    caching pricing" want opposite answers and no rule produces both.
    """

    months: int | None = None
    reason: str = ""
    # Every window the call returned this run, in the order sampled, including
    # the one that won. The judgement is sampled three times and the widest is
    # taken — see `widest_recency` — so a stored map has to say whether its
    # window was a consensus or a coin flip. Rule 23: the conclusion is the
    # half you cannot correct from. Empty on a map built from one sample.
    samples: tuple[int | None, ...] = ()
    # Where the window came from. `sampled`: this run's own samples, as before
    # recency belonged to the brief. `decided`: the widest of the samples the
    # first run on this brief version made, stored with the version and reused.
    # `owner`: set by the owner for the version. Empty on a map built in a test
    # or before this existed. `stored_from` names the run that decided it.
    source: str = ""
    stored_from: str = ""

    @property
    def limited(self) -> bool:
        return self.months is not None

    @property
    def agreed(self) -> bool:
        """Did every sample return the same window? False when they disagreed."""
        return len(set(self.samples)) <= 1

    @property
    def samples_label(self) -> str:
        """``24/18/12 months`` — the samples as a reader would say them."""
        return "/".join("any time" if m is None else str(m) for m in self.samples)

    @property
    def label(self) -> str:
        return f"last {self.months} months" if self.months else "any time"


# The `field` a duplicate-query rejection carries. A sentinel, so the producer
# in `brain/territory.py` and every consumer that counts agree on one string
# rather than each spelling it out — rule 10 applied to a two-outcome type.
FILTER_FIELD_QUERY = "query"

# The `field` a recency *waiver* carries. A third outcome in `FilterRejection`,
# and it stays tellable apart from the other two for rule 14's reason: a refused
# filter means a search ran wider than the model asked, a skipped duplicate
# means a search did not run at all, and a waiver means a search ran wider than
# the *code* would have made it — the model asking, for one query, that the
# reasoned date window not be applied. Summed into the refusals it would read as
# the validator refusing something, which is the opposite of what happened.
FILTER_FIELD_RECENCY_WAIVER = "recency-waiver"

# The `why` a derived `publishedAfter` carries into `filters_json`. A constant
# rather than a phrase spelled out at both ends, because reading the ledger back
# turns on it: whether a cutoff was the model's proposal or the window's
# arithmetic is the difference between a judgement and a calculation.
RECENCY_DERIVED_WHY = "derived from the reasoned recency window"

# Where a run's recency window came from (`Recency.source`).
RECENCY_SAMPLED = "sampled"
RECENCY_DECIDED = "decided"
RECENCY_OWNER = "owner"

# Whether a run's baseline was made by it or reused (`LibraryCoverage.reuse`).
BASELINE_FRESH = "fresh"
BASELINE_REUSED = "reused"


@dataclass(frozen=True)
class FilterRejection:
    """A filter the code refused to execute. Counted, logged, never silent.

    Same discipline as the unparsed counters: something the model proposed was
    dropped, and a drop nobody counts is indistinguishable from a proposal that
    was never made.

    Three different outcomes travel in this one type, and they must stay
    tellable apart. A refused *filter* means the search ran wider than the model
    asked. A skipped *duplicate query* means a search did not run at all because
    an identical one already had. A *recency waiver* means the model asked, on
    one query, that the reasoned date window not be applied — a search wider
    than the code would otherwise have made it. Reporting any two of them as one
    number is rule 14's failure, and it has already happened once: a round
    announced "8 filters rejected" when all eight were duplicate-query skips and
    no filter had been refused.
    """

    query: str
    field: str
    value: str
    reason: str

    @property
    def is_duplicate_query(self) -> bool:
        return self.field == FILTER_FIELD_QUERY

    @property
    def is_recency_waiver(self) -> bool:
        return self.field == FILTER_FIELD_RECENCY_WAIVER


class ExpandedQueries(list):
    """The expansion's queries, with what its reply could not give.

    ``placeholders``: lines that were the format's own words (``query``,
    ``aim``, ``<…>``), never run. ``refused``: no usable query was left, so the
    round runs without the expansion. ``short``: fewer than half the queries
    asked for, run as they are. Counted on the round (rule 14).
    """

    def __init__(self, queries=(), *, placeholders: int = 0, refused: bool = False,
                 short: bool = False) -> None:
        super().__init__(queries)
        self.placeholders = placeholders
        self.refused = refused
        self.short = short


class AimedQuery(str):
    """An expansion query, and what its writer said it aims at.

    A ``str``, so every caller that reads expansion queries as strings still
    does. ``aim`` is the part, the missing thing or the thread the reply named
    beside the query, or "" when it named none — which is counted, since a
    query nobody can trace to a gap is the one a coverage-aware expansion is
    meant to stop writing.
    """

    aim: str

    def __new__(cls, text: str, aim: str = "") -> "AimedQuery":
        made = super().__new__(cls, text)
        made.aim = aim
        return made


@dataclass(frozen=True)
class PlannedQuery:
    """One search to run, where it came from, and what was asked alongside it.

    ``origin_detail`` is the half of provenance that ``origin`` cannot carry: a
    territory query is only interesting if you can see *which* map term produced
    it, which is exactly the question asked when a round finds something the
    topic words never would have.
    """

    text: str
    origin: str
    origin_detail: str = ""
    filters: SearchFilters = SearchFilters()
    # Set when this query exists only to *add* a slice another query excludes —
    # the one circumstance in which `videoDuration` is allowed at all.
    variant_of: str = ""
    # Per filter, in the model's words. Kept beside the value in `filters_json`
    # so that reading the ledger answers "why this filter?" without a rerun.
    reasons: dict[str, str] = field(default_factory=dict)
    # Why this query asked to escape the derived date window, or "" when it did
    # not. **State on the query, never a filter.** A reply writes the waiver as
    # `publishedAfter=any (reason)`; `validate()` moves it here on the pass that
    # reads it, because `any` is not a value the search provider accepts and
    # `filters` is exactly what is sent. It used to be dropped instead, so the
    # second `validate()` every query meets — once where it was proposed, once
    # before its round runs — saw an ordinary query and derived the window
    # onto it: measured on 3 of 12 maps, on exactly the queries the map had
    # exempted because their material is older than the window.
    waiver: str = ""

    @property
    def key(self) -> tuple[str, tuple[tuple[str, str], ...]]:
        """Identity for duplicate detection: the text *and* the filters.

        Not the text alone. The same query ordered by `relevance` and by `date`
        returns different slices of the same result set — free width, and the
        reason `order` is worth proposing — so collapsing them as duplicates
        would throw away the thing that makes the parameter useful.
        """
        return (
            " ".join(self.text.lower().split()),
            tuple(sorted(self.filters.as_dict().items())),
        )

    def filters_json(self, applied: SearchFilters | None = None) -> str:
        """``{"order": {"value": "date", "why": "..."}}`` — value and reason together.

        ``applied`` is what the provider actually ran, which is not always what
        was asked for: the overflow provider takes no parameters at all. The
        `queries` row stores what ran, because B5's planner reads that history
        to decide what to try next and a row claiming an experiment that never
        happened is worse than no row.
        """
        source = self.filters if applied is None else applied
        recorded = {
            name: {"value": value, "why": self.reasons.get(name, "")}
            for name, value in source.as_dict().items()
        }
        if self.waiver:
            # Not a filter that ran — a waiver is the *absence* of one — so it
            # sits under its own key rather than as `publishedAfter`, and a
            # reader of the row still sees that the window was kept off this
            # query, and why.
            recorded[FILTER_FIELD_RECENCY_WAIVER] = {"value": "any", "why": self.waiver}
        return json.dumps(recorded, ensure_ascii=False, sort_keys=True)


# What a revision does, and to which half of the map. Shared vocabulary: the
# planner writes these, the code validating them reads them, and the report
# prints them.
REVISE_ADD = "add"
REVISE_REMOVE = "remove"
REVISE_CONCEPT = "concept"
REVISE_VOCABULARY = "vocabulary"


@dataclass(frozen=True)
class TerritoryRevision:
    """One change to the map, and the evidence for it.

    **Additions and removals are not symmetric, and the type carries that.**
    An addition widens the search: a concept the map missed, a tool name that
    turned up in kept videos. It costs one query and shows up in the results.

    A removal *narrows* it, which is the excluding direction, and this project
    treats exclusion as the error nobody can see: a term removed in round two
    is a set of videos that will never be searched for again, and nothing later
    can notice. So a removal has to name the specific queries that carried the
    term and what came back — ``evidence`` is required for one and optional for
    the other, and the code enforces that rather than the prompt asking nicely.
    """

    action: str  # add | remove
    kind: str  # concept | vocabulary
    term: str
    reason: str
    # For a removal: which queries carried the term, and what they returned.
    evidence: str = ""

    @property
    def removes(self) -> bool:
        return self.action == REVISE_REMOVE

    def line(self) -> str:
        """One printable line, for the report and the log."""
        sign = "+" if self.action == REVISE_ADD else "-"
        return f"{sign} {self.kind}: {self.term} — {self.reason}"


@dataclass(frozen=True)
class MapSnapshot:
    """A map revision's term lists, kept after the revision that replaced it.

    Stored so that "both versions stay on the run" is literally true rather
    than reconstructible-in-principle. A revision you cannot see the before of
    is a change you cannot judge — which is the same argument that put the map
    on the run in the first place.
    """

    revision: int
    concepts: list[str]
    vocabulary: list[str]


@dataclass(frozen=True)
class PlanLanguage:
    """A language the brief names, and how titles in that market are written.

    ``script`` is ``native``, ``romanised`` or ``mixed``. It is the field the
    queries are checked against: measured on one topic, every native-script
    query in one language returned nothing, while every keeper in it was found
    by romanised or English queries, because its creators title in a romanised
    mix.
    """

    name: str
    code: str = ""
    script: str = ""
    how: str = ""

    def as_dict(self) -> dict:
        return {"name": self.name, "code": self.code, "script": self.script, "how": self.how}


@dataclass(frozen=True)
class PlanItem:
    """One coverage item of the brief, and how round one searches for it.

    ``item`` is the tag its queries carry (`aim: <item>`): a PART's name, or
    the name and one thing it lists. It is matched against coverage lines with
    the same matcher as expansion aims and stage-1 tags (rule 37).
    """

    part: int
    item: str
    intent: str = ""
    titled: tuple[str, ...] = ()
    queries: tuple[str, ...] = ()
    languages: tuple[str, ...] = ()
    # The coverage line the item serves, as the reply named it (COVERS), and
    # the state the matcher resolved it to against the run's coverage:
    # `missing`, `partly`, `held`, or `untagged` when no line matched. With no
    # coverage — a fresh topic — every item is `missing`.
    covers: str = ""
    state: str = ""
    # The allocation tier (`TIER_*`): a missing PART line, a partly held PART
    # line, an ALSO WANTED gap, untagged, or held. `line` is the coverage line
    # the item resolved to, which is what a gap is counted once by.
    tier: str = ""
    line: str = ""

    def as_dict(self) -> dict:
        return {
            "part": self.part,
            "item": self.item,
            "intent": self.intent,
            "titled": list(self.titled),
            "queries": list(self.queries),
            "languages": list(self.languages),
            "covers": self.covers,
            "state": self.state,
            "tier": self.tier,
            "line": self.line,
        }


@dataclass(frozen=True)
class SearchPlan:
    """The search plan's own account, kept beside the queries it produced.

    Everything here is what the plan line, the export and ``--json`` show, and
    each problem has its own counter (rule 14): an item the brief does not
    have, a listed thing no PART lists, a query written in the script its
    language's titles do not use, and the brief's PARTS no query reaches.
    """

    items: tuple[PlanItem, ...] = ()
    languages: tuple[PlanLanguage, ...] = ()
    # The parts of the brief, by name, that no kept query aims at.
    parts_without_query: tuple[str, ...] = ()
    # ITEM lines naming no PART of the brief; their queries were not run.
    unknown_items: tuple[str, ...] = ()
    queries_dropped: int = 0
    # A listed thing no PART of the brief lists; the item kept its PART's tag.
    things_unmatched: int = 0
    # A query whose script is not the one its language's titles use.
    script_mismatches: int = 0
    # Languages the plan declared with no query carrying their code.
    languages_without_query: tuple[str, ...] = ()
    # Step 4's slot. "absent" until something supplies current context; when
    # it does, the lines are untrusted data and only their count is kept here.
    context: str = "absent"
    context_lines: int = 0
    context_dropped: int = 0
    # The sha256 of the CURRENT CONTEXT block the plan was shown (rule 23), and
    # the plan's title phrases withheld from the judges' word list because
    # they repeat a context line: web text never reaches stage 1 or stage 2.
    context_sha256: str = ""
    context_terms_withheld: int = 0
    # Recency is the brief's alone: with a context, only samples that never saw
    # it vote. `context_recency` is what the sample shown the context said, and
    # `recency_overridden` is 1 when that differed from the window used.
    context_recency: str = ""
    recency_overridden: int = 0
    # Queries naming a case or a creators' term from a context line tagged to
    # the same gap: each with its kind and source line. Refused by reason;
    # `named_cap` is the most a plan may run.
    named_queries: tuple = ()
    named_refused: dict = field(default_factory=dict)
    named_cap: int = 0
    # What the plan was told the library holds. `coverage` is `baseline` (the
    # run's baseline was used), `fresh` (nothing is held: an empty library or a
    # dry run) or `unusable` (the baseline failed or was degraded, so the plan
    # proceeded as on a fresh topic); `coverage_note` says which and why.
    coverage: str = "fresh"
    coverage_note: str = ""
    coverage_lines: int = 0
    # Queries per item state and per language, after the budget (rule 14).
    queries_by_state: dict = field(default_factory=dict)
    queries_by_language: dict = field(default_factory=dict)
    # Coverage lines MISSING or PARTLY that no item serves while queries went
    # to held items; queries cut because the reply wrote more than the budget,
    # lowest state first; items whose COVERS matched no coverage line.
    unserved_gaps: tuple[str, ...] = ()
    held_while_gaps: int = 0
    over_budget: int = 0
    coverage_unmatched: int = 0
    # Queries per allocation tier, in tier order. Gaps the reply skipped
    # because they can only be searched through what EXCLUDED names, each with
    # its reason. Queries not run because their gap — the same missing thing,
    # under whichever coverage line — already had one, and the number of
    # distinct gaps the coverage lines name.
    queries_by_tier: dict = field(default_factory=dict)
    excluded_gaps: tuple[str, ...] = ()
    duplicates_avoided: int = 0
    distinct_gaps: int = 0
    # Second queries for a gap that ran (they rank above every held line), and
    # held queries that ran while some gap had only one query: the reply spent
    # on held parts what could have gone to a gap (rule 14).
    second_gap_queries: int = 0
    held_while_thin: int = 0
    # Budget slots the reply left empty while the coverage named gaps: accepted
    # and counted, not asked for again (the cost of asking is a call; a gap the
    # plan gave no query is the planner's from round two, and each extra query
    # on a gap that finds nothing is search quota spent on repeats).
    unfilled: int = 0
    # Languages: the topic's main language, the brief's own language or market
    # items and its broadest item, as the reply named them; and the queries in
    # another language aimed at neither.
    main_language: str = ""
    language_items: tuple[int, ...] = ()
    broad_item: int = 0
    language_misaimed: int = 0

    def as_dict(self) -> dict:
        return {
            "items": [item.as_dict() for item in self.items],
            "languages": [language.as_dict() for language in self.languages],
            "parts_without_query": list(self.parts_without_query),
            "unknown_items": list(self.unknown_items),
            "queries_dropped": self.queries_dropped,
            "things_unmatched": self.things_unmatched,
            "script_mismatches": self.script_mismatches,
            "languages_without_query": list(self.languages_without_query),
            "context": self.context,
            "context_lines": self.context_lines,
            "context_dropped": self.context_dropped,
            "context_sha256": self.context_sha256,
            "context_terms_withheld": self.context_terms_withheld,
            "context_recency": self.context_recency,
            "recency_overridden": self.recency_overridden,
            "named_queries": [dict(q) for q in self.named_queries],
            "named_refused": dict(self.named_refused),
            "named_cap": self.named_cap,
            "coverage": self.coverage,
            "coverage_note": self.coverage_note,
            "coverage_lines": self.coverage_lines,
            "queries_by_state": dict(self.queries_by_state),
            "queries_by_language": dict(self.queries_by_language),
            "unserved_gaps": list(self.unserved_gaps),
            "held_while_gaps": self.held_while_gaps,
            "over_budget": self.over_budget,
            "coverage_unmatched": self.coverage_unmatched,
            "queries_by_tier": dict(self.queries_by_tier),
            "excluded_gaps": list(self.excluded_gaps),
            "duplicates_avoided": self.duplicates_avoided,
            "distinct_gaps": self.distinct_gaps,
            "second_gap_queries": self.second_gap_queries,
            "held_while_thin": self.held_while_thin,
            "unfilled": self.unfilled,
            "main_language": self.main_language,
            "language_items": list(self.language_items),
            "broad_item": self.broad_item,
            "language_misaimed": self.language_misaimed,
        }


@dataclass(frozen=True)
class TerritoryMap:
    """What a subject actually covers, worked out before anything is searched.

    The problem it exists for: search "AI agent memory" and you get videos with
    those words in the title. The video called "Building ReAct loops with tool
    calling" is exactly what was wanted and never says "agent" — and no amount
    of careful judging finds a video the search never returned.

    ``concepts`` and ``vocabulary`` are separate on purpose. A concept is
    something that falls *under* the brief; a vocabulary term is only a word the
    subject uses. The distinction is load-bearing at judging time, where the map
    is shown as **the words this subject uses and nothing more** — B3 measured
    this judge confabulating from suggestive context, and a territory map is a
    list of suggestive context.
    """

    topic: str
    version: str
    concepts: list[str] = field(default_factory=list)
    vocabulary: list[str] = field(default_factory=list)
    recency: Recency = Recency()
    queries: list[PlannedQuery] = field(default_factory=list)
    # Filters the validator refused, in the order they were caught.
    rejected: list[FilterRejection] = field(default_factory=list)
    parsed: bool = True
    problem: str = ""
    # What the mapping call cost. One call per run, so the report can name it
    # exactly rather than folding it into a total.
    input_tokens: int = 0
    output_tokens: int = 0
    latency_s: float = 0.0
    # B5. The map may be revised between rounds — a wrong map inherited by every
    # round is worse than no map. `revision` counts from 1, `revisions` holds
    # every change applied to reach this one, and `history` keeps the term lists
    # each earlier revision had.
    revision: int = 1
    revisions: list[TerritoryRevision] = field(default_factory=list)
    history: list[MapSnapshot] = field(default_factory=list)
    # False when the reply's RECENCY line could not be read. Such a sample casts
    # no vote in the widest-of-three — an unreadable line must not vote `ANY`
    # and win — while its concepts, vocabulary and queries are still used.
    recency_readable: bool = True
    # Which source wrote it (`SOURCE_MAP` or `SOURCE_PLAN`). A search plan is
    # carried in this same shape — its title phrasing as the vocabulary, its
    # queries as the queries — so no reader of the run's territory needs a
    # second path, and `plan` holds what only a plan has. `fallback` says why a
    # run asked for a plan and ran the map instead.
    source: str = SOURCE_MAP
    plan: SearchPlan | None = None
    fallback: str = ""

    def __bool__(self) -> bool:
        """Is there anything usable in it? Separate from `parsed`, which means
        the reply had no problems: one bad line costs that line, not the map."""
        return bool(self.concepts or self.vocabulary or self.queries)

    @property
    def label(self) -> str:
        """``1/v2`` — the prompt that wrote it, and how many times it changed."""
        return f"{self.version}/v{self.revision}"

    def snapshot(self) -> MapSnapshot:
        return MapSnapshot(
            revision=self.revision,
            concepts=list(self.concepts),
            vocabulary=list(self.vocabulary),
        )

    @property
    def terms(self) -> list[str]:
        """Concepts and vocabulary together, deduplicated, in order.

        What the judge is shown. It is deliberately *not* the queries or the
        filters: those are instructions to a search engine, and showing them to
        a judge would be handing it the reasoning it is supposed to check.
        """
        seen: set[str] = set()
        terms: list[str] = []
        for term in [*self.concepts, *self.vocabulary]:
            key = " ".join(term.lower().split())
            if key and key not in seen:
                seen.add(key)
                terms.append(term)
        return terms

    def as_json(self) -> str:
        """What goes in ``runs.territory_map``.

        Stored whole, for the same reason the brief is: when results look wrong
        the first question is *what did it think this topic covered?*, and that
        is unanswerable from a list of queries.
        """
        return json.dumps(
            {
                "topic": self.topic,
                "version": self.version,
                "concepts": self.concepts,
                "vocabulary": self.vocabulary,
                "recency": {
                    "months": self.recency.months,
                    "reason": self.recency.reason,
                    "samples": list(self.recency.samples),
                    "source": self.recency.source,
                    "stored_from": self.recency.stored_from,
                },
                "queries": [
                    {
                        "text": query.text,
                        "origin_detail": query.origin_detail,
                        "filters": query.filters.as_dict(),
                        "reasons": query.reasons,
                        "variant_of": query.variant_of,
                        "waiver": query.waiver,
                    }
                    for query in self.queries
                ],
                "rejected": [
                    {
                        "query": rejection.query,
                        "field": rejection.field,
                        "value": rejection.value,
                        "reason": rejection.reason,
                    }
                    for rejection in self.rejected
                ],
                "parsed": self.parsed,
                "problem": self.problem,
                # B5, and additive on purpose: a reader written against the
                # shape B4 stored still finds every key it knew about. An
                # unrevised map carries `revision: 1` and two empty lists,
                # which is the honest description of a map nothing changed.
                "revision": self.revision,
                "revisions": [
                    {
                        "action": revision.action,
                        "kind": revision.kind,
                        "term": revision.term,
                        "reason": revision.reason,
                        "evidence": revision.evidence,
                    }
                    for revision in self.revisions
                ],
                "history": [
                    {
                        "revision": snapshot.revision,
                        "concepts": snapshot.concepts,
                        "vocabulary": snapshot.vocabulary,
                    }
                    for snapshot in self.history
                ],
                # Additive again: a map stored before the search plan existed
                # reads as `source: map` by its absence.
                "source": self.source,
                "fallback": self.fallback,
                "plan": self.plan.as_dict() if self.plan is not None else None,
            },
            ensure_ascii=False,
            indent=2,
        )


# -- planning -----------------------------------------------------------------

# What the planner recommends the loop do next. Two words, because a third
# would be a hedge and the loop has to act on one of them.
RECOMMEND_CONTINUE = "continue"
RECOMMEND_STOP = "stop"


@dataclass(frozen=True)
class JudgedVideo:
    """One video the round decided about, as the planner is shown it.

    Deliberately thin: an id, a title, which stage decided, and the reason the
    judge gave. **No transcript, no description, no note** — the planner is
    reasoning about coverage, not re-judging, and a structure that could carry
    transcript text is one that eventually will.

    ``reason`` is the load-bearing field and also the dangerous one. It is the
    judge's account of its own decision, which makes it evidence about the
    judge and not about YouTube. The prompt says so in as many words, because
    the failure it prevents has happened here: when the judge had a duration
    bias, 12 of 25 rejections cited runtime, and a planner reading that pattern
    would have concluded that short videos were not worth searching for.
    """

    video_id: str
    title: str
    stage: str  # metadata | full
    verdict: str
    reason: str
    # How good the evidence behind that verdict was. `CLEAR` for anything stage
    # 1 decided — it never claims to have read a transcript — and whatever
    # stage 2 graded otherwise.
    #
    # This field is what stops a `DEGRADED` keeper counting toward coverage. A
    # degraded video was kept and stored, and the one thing known about it is
    # that nobody could read it: it gets no note, so `/ask` will never answer
    # from it. A planner shown it in the ordinary KEPT list would conclude a
    # part of the brief was satisfied by evidence that does not exist, and stop
    # searching for the video that would actually have satisfied it.
    evidence: str = EVIDENCE_CLEAR
    # Stored, readable, and past the note worker's ceiling — so it will never be
    # noted, and `/ask` can never answer from it. Different cause from
    # `unreadable`, identical consequence, and it needs its own flag for exactly
    # the reason rule 14 gives: a video nobody could read and a video nobody
    # will summarise are two findings, and one field holding both would report a
    # ceiling as a caption failure.
    too_long: bool = False
    # Any other reason the note worker will refuse this video, in its own words
    # — a transcript under the length floor, or a stage-2 DEGRADED recorded for
    # another topic (the transcript is the same for every topic). Empty when a
    # note can be written. These were invisible here, so the planner counted as
    # coverage videos `marg note` would never note (R1 F3).
    unnoteable: str = ""
    # False when stage 2 produced no verdict (`FullVerdict.judged`). Kept and
    # stored, and a note may still be written — but nothing has read it against
    # the brief, so it is not evidence that any part of the brief is covered.
    # Rule 8's stage-2 paragraph: the error that hides here is a wrong YES.
    judged: bool = True

    @property
    def unreadable(self) -> bool:
        return self.evidence == EVIDENCE_DEGRADED

    @property
    def answerable(self) -> bool:
        """Will a note ever exist for this video?

        The question coverage actually turns on. A kept video that produces no
        note satisfies no part of the brief however good it looked.
        """
        return not self.unreadable and not self.too_long and not self.unnoteable

    @property
    def covers(self) -> bool:
        """May the planner count this video as coverage?

        Answerable, judged *and* a YES: a note must be able to exist, stage 2
        must actually have read the video against the brief, and it must have
        said the brief is served. A MAYBE is kept (rule 8) and is not coverage —
        it used to be resolved to YES here, which is the wrong YES rule 8's
        stage-2 paragraph names: the planner counted an unsure reading as a
        satisfied part of the brief and could stop on it.
        """
        return self.answerable and self.judged and self.verdict == VERDICT_YES


@dataclass(frozen=True)
class CoverageItem:
    """One part of the brief, and whether anything found this round satisfies it.

    ``satisfied`` is a claim the planner makes and the report prints. ``detail``
    is what makes it checkable — for a satisfied item, which videos cover it;
    for a gap, what is missing. "More depth needed" is not a gap; "nothing
    found on cache expiry and TTL" is.

    **Itemised, because a part is a list.** A brief writes a part as several
    things, and a yes-or-no per part could only call a half-held part covered
    (the wrong YES) or a gap (re-searching what is held). ``partly`` is a part
    with some of its listed things held and others not; ``held`` and
    ``missing`` name them, and ``missing`` is the part's gap. ``satisfied`` is
    true only for a part held whole, so nothing partly held ever reads as
    covered or lets a run stop.
    """

    part: str
    satisfied: bool
    detail: str = ""
    partly: bool = False
    held: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()

    @property
    def mark(self) -> str:
        """``yes``, ``partly`` or ``no``: the line's verdict as written."""
        return "yes" if self.satisfied else "partly" if self.partly else "no"

    def as_dict(self) -> dict:
        return {
            "part": self.part,
            "satisfied": self.satisfied,
            "partly": self.partly,
            "held": list(self.held),
            "missing": list(self.missing),
            "detail": self.detail,
        }


@dataclass(frozen=True)
class LibraryCoverage:
    """What the library already satisfied before this run searched for anything.

    The planner is otherwise blind to the library. Gate 1 drops videos that have
    notes before they can become candidates, and the fetch-step disk check skips
    stored-but-unnoted ones — so neither reaches ``RoundReport.kept``, and the
    planner's *"no kept video covers X"* means *"no video this run newly fetched
    covers X"*. Meanwhile `/ask` reads every note. Measured: a run declared
    retrieval-scoring a gap while `lgCzmVkk1W4`, noted the previous day, gave the
    same three-signal recipe the gap asked for.

    Computed once, before round one, from the notes on disk. An empty library
    yields an empty assessment, which is the honest answer for a fresh topic and
    costs nothing because the call is skipped.
    """

    items: list[CoverageItem] = field(default_factory=list)
    notes_read: int = 0
    parsed: bool = True
    problem: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    latency_s: float = 0.0
    # What the assessment was shown, and whether it was cut to fit (rule 14).
    # `evidence_mode` is `full`, `claims cut` or `index lines`; the last two are
    # degraded, and `notes_cut` counts the notes whose claims did not all fit.
    evidence_mode: str = ""
    evidence_tokens: int = 0
    claims_chars: int = 0
    notes_cut: int = 0
    # Whether this coverage was made by this run or reused from a stored one on
    # the same state, and why a fresh one was made (rule 14). `reuse` is
    # `fresh`, `reused` or empty (nothing assessed); `reused_from` names the
    # run that made it; `calls` counts the model calls this run spent on it,
    # and `flips` the disagreements between them that were resolved.
    reuse: str = ""
    reused_from: str = ""
    fresh_reason: str = ""
    key_sha256: str = ""
    calls: int = 0
    flips: tuple = ()
    # The notes the evidence left out, by kind: `no`, `maybe` (this topic's
    # latest stage-2 verdict), and `unjudged` (no stage-2 verdict for this
    # topic: another topic's notes, a manual ingest). Coverage rests only on
    # this topic's stage-2 YES (rule 42).
    notes_left_out: dict = field(default_factory=dict)

    @property
    def flips_resolved(self) -> int:
        return len(self.flips)

    @property
    def satisfied(self) -> list[CoverageItem]:
        return [item for item in self.items if item.satisfied]

    @property
    def degraded(self) -> bool:
        return self.evidence_mode not in ("", "full")

    def as_dict(self) -> dict:
        return {
            "evidence_mode": self.evidence_mode,
            "evidence_tokens": self.evidence_tokens,
            "claims_chars": self.claims_chars,
            "notes_cut": self.notes_cut,
            "notes_read": self.notes_read,
            "items": [item.as_dict() for item in self.items],
            "parsed": self.parsed,
            "problem": self.problem,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "seconds": round(self.latency_s, 2),
            "reuse": self.reuse,
            "reused_from": self.reused_from,
            "fresh_reason": self.fresh_reason,
            "key_sha256": self.key_sha256,
            "calls": self.calls,
            "flips_resolved": self.flips_resolved,
            "flips": [dict(flip) for flip in self.flips],
            "notes_left_out": dict(self.notes_left_out),
        }

    def as_json(self) -> str:
        return json.dumps(self.as_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, body: dict) -> "LibraryCoverage":
        """A stored ``as_dict()`` read back: the items and how they were made."""
        return cls(
            items=[
                CoverageItem(
                    part=item.get("part", ""), satisfied=bool(item.get("satisfied")),
                    detail=item.get("detail", ""), partly=bool(item.get("partly")),
                    held=tuple(item.get("held") or ()), missing=tuple(item.get("missing") or ()),
                )
                for item in body.get("items") or []
            ],
            notes_read=int(body.get("notes_read") or 0),
            parsed=bool(body.get("parsed", True)),
            problem=body.get("problem") or "",
            evidence_mode=body.get("evidence_mode") or "",
            evidence_tokens=int(body.get("evidence_tokens") or 0),
            claims_chars=int(body.get("claims_chars") or 0),
            notes_cut=int(body.get("notes_cut") or 0),
            calls=int(body.get("calls") or 0),
            flips=tuple(body.get("flips") or ()),
            notes_left_out=dict(body.get("notes_left_out") or {}),
        )


@dataclass(frozen=True)
class RoundPlan:
    """What the planner concluded at the end of one round.

    The loop reads three things from this: the queries to run next, the map
    revisions to apply, and whether to keep going. Everything else is for the
    report and the ledger — but "everything else" is where the coverage
    assessment lives, and a coverage claim nobody can read is a claim nobody
    can check.

    ``recommendation`` is advisory. The planner is not the sole authority on
    stopping: every budget ceiling still applies, and a planner declaring
    satisfaction in round one is a real failure mode rather than a hypothetical
    one. What it *does* get is its own stop reason, so `coverage_satisfied` is
    never confused with running out of money.
    """

    round_number: int
    coverage: list[CoverageItem] = field(default_factory=list)
    queries: list[PlannedQuery] = field(default_factory=list)
    revisions: list[TerritoryRevision] = field(default_factory=list)
    recommendation: str = RECOMMEND_CONTINUE
    reason: str = ""
    # Revisions and filters the code refused. Counted for the same reason every
    # other refusal here is: a drop nobody counts is indistinguishable from a
    # proposal that was never made.
    rejected_filters: list[FilterRejection] = field(default_factory=list)
    refused_revisions: list[tuple[TerritoryRevision, str]] = field(default_factory=list)
    parsed: bool = True
    problem: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    latency_s: float = 0.0

    @property
    def gaps(self) -> list[CoverageItem]:
        return [item for item in self.coverage if not item.satisfied]

    @property
    def satisfied(self) -> list[CoverageItem]:
        return [item for item in self.coverage if item.satisfied]

    @property
    def wants_to_stop(self) -> bool:
        """A STOP the run may act on: from a plan that parsed, with a coverage
        assessment behind it.

        The recommendation alone used to be enough, so a reply that broke the
        format everywhere except its last line — "garbage, then RECOMMENDATION:
        STOP" — ended the run as `coverage_satisfied` with no assessment at all.
        That records a library as covered that nothing checked, which is rule
        8's invisible error and rule 20's confusion at once. An unreadable plan
        continues, as an unreadable verdict keeps.
        """
        return self.recommendation == RECOMMEND_STOP and self.parsed and bool(self.coverage)

    def as_dict(self) -> dict:
        """What `--json` carries and what the report reads."""
        return {
            "round": self.round_number,
            "recommendation": self.recommendation,
            "reason": self.reason,
            "coverage": [item.as_dict() for item in self.coverage],
            "queries": [
                {
                    "text": query.text,
                    "origin": query.origin,
                    "origin_detail": query.origin_detail,
                    "filters": query.filters.as_dict(),
                }
                for query in self.queries
            ],
            "revisions": [
                {
                    "action": revision.action,
                    "kind": revision.kind,
                    "term": revision.term,
                    "reason": revision.reason,
                    "evidence": revision.evidence,
                }
                for revision in self.revisions
            ],
            "refused_revisions": [
                {"term": revision.term, "action": revision.action, "why": why}
                for revision, why in self.refused_revisions
            ],
            "rejected_filters": [
                {
                    "query": rejection.query,
                    "field": rejection.field,
                    "value": rejection.value,
                    "reason": rejection.reason,
                }
                for rejection in self.rejected_filters
            ],
            "parsed": self.parsed,
            "problem": self.problem,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "seconds": round(self.latency_s, 2),
        }


# -- verdicts ---------------------------------------------------------------

# Three-way on purpose: forcing yes/no on thin evidence makes the judge guess.
#
# Here rather than in `core/ledger.py` because these three strings are the
# vocabulary brain, flow and core all speak. Importing them from the ledger
# pulled sqlite3 into every process that imported the judge — a reasoning
# module reaching a database module to learn the word "maybe".
VERDICT_YES = "yes"
VERDICT_NO = "no"
VERDICT_MAYBE = "maybe"

# The state of the coverage item a stage-1 candidate says it would serve, as
# the round's coverage lines put it: a listed thing nothing holds, a part held
# only in part (named without one of its things), a thing or part already
# held, or no item — none named, or one named that matches no line. Fetching
# reads them in this order (`flow/discover.fetch_order`).
ITEM_MISSING = "missing"
ITEM_PARTLY = "partly"
ITEM_HELD = "held"
ITEM_UNTAGGED = "untagged"
ITEM_STATES = (ITEM_MISSING, ITEM_PARTLY, ITEM_HELD, ITEM_UNTAGGED)

# The reasons stage 2 records when it produced no verdict at all — a call that
# failed, a transcript over the model's window, a reply cut off before its
# verdict. Named here because two sides read them: the judge writes them, and
# discovery recognises them in `decisions` rows written before such a call was
# recorded as MAYBE, when it was an ordinary-looking YES.
UNJUDGED_CALL_FAILED = "stage-2 judge failed, kept"
UNJUDGED_TOO_LARGE = "transcript too large for the model's context window, kept unread"
UNJUDGED_TRUNCATED = "reply hit the token ceiling before finishing, kept"
UNJUDGED_NO_VERDICT = "the reply carried no readable verdict, kept"
UNJUDGED_REASONS = frozenset(
    {UNJUDGED_CALL_FAILED, UNJUDGED_TOO_LARGE, UNJUDGED_TRUNCATED, UNJUDGED_NO_VERDICT}
)

# Did a judge stage actually decide anything? Stored on every judgement row as
# `decisions.outcome`, so the answer is read rather than reconstructed.
#
# It used to be reconstructed — from `verdict == "maybe"` or from an exact match
# of `reason` against the strings above — and both halves were wrong somewhere:
# `maybe` also means "the judge read it and was unsure", and a reason string is
# prose that has changed four times in this file's history. Three historical
# shapes were never in the set at all, so those videos read as "already judged
# for this topic" forever. The reason stays human-readable; it no longer
# carries state.
#
# Only `judged` is a judgement. The other four are a stage that ran and decided
# nothing, and each is its own word because each has its own retry policy: a
# call that failed or was cut off is tried again next run, and a transcript too
# large for the model waits for a different model.
OUTCOME_JUDGED = "judged"
OUTCOME_CALL_FAILED = "call_failed"
OUTCOME_TOO_LARGE = "too_large"
OUTCOME_TRUNCATED = "truncated"
OUTCOME_NO_VERDICT = "no_verdict"
DECISION_OUTCOMES = frozenset(
    {
        OUTCOME_JUDGED,
        OUTCOME_CALL_FAILED,
        OUTCOME_TOO_LARGE,
        OUTCOME_TRUNCATED,
        OUTCOME_NO_VERDICT,
    }
)


# -- acquisition ------------------------------------------------------------

# What one attempt to acquire a transcript came to. Four outcomes, four words,
# because each leaves a different ledger state and a different next step:
# stored, routed to ASR, condemned, or retried later. A captionless video used
# to be counted as a fetch *failure* by discovery while ingest and refetch called
# it a route — one fact, two counters, depending on which command found it.
ACQUIRED = "acquired"
ACQUIRE_NO_CAPTIONS = "no_captions"
# Caption tracks exist, but none is in the language the video is spoken in:
# only machine or human translations of it. Not stored, and routed where a
# video with no captions goes (ASR of the original audio is the one way to a
# true transcript), but counted apart from it (rule 14). Measured: 17 of 177
# stored transcripts were auto-translations of English speech into Arabic.
ACQUIRE_TRANSLATED_ONLY = "translated_only"
ACQUIRE_FAILED_PERMANENT = "failed_permanent"
ACQUIRE_FAILED_TRANSIENT = "failed_transient"


# -- transcripts ------------------------------------------------------------


@dataclass
class TranscriptLine:
    start_ms: int
    end_ms: int
    text: str


@dataclass
class TranscriptResult:
    lines: list[TranscriptLine]
    language: str
    source: str  # "captions"
    title: str
    channel: str
    duration_s: int
    upload_date: str | None
    chapters: list[dict] = field(default_factory=list)  # [{"start_ms": int, "title": str}]
    # Which caption track was used: "manual" (author-written) or "auto"
    # (machine-generated). Recorded because manual captions are materially
    # better and a later upgrade pass needs to know which it has.
    caption_kind: str = "manual"
    # The uploader's stable YouTube ID, as opposed to `channel`, which is the
    # display name and can be changed at any time. Nothing reads it yet; it is
    # carried because it arrives free with the fetch, and backfilling it later
    # would mean one network call per video already in the library.
    channel_id: str = ""
    # The caption track as the provider named it — `en-orig`, `en-eEY6OEpapPo`
    # — kept beside `language`, which is only ever a clean language code. A
    # track id stored as the language counted as a language of its own.
    caption_track: str = ""
    # The audio's labelled language when it disagreed with the original-speech
    # track used; empty when they agreed or the label was not read (rule 40).
    audio_label: str = ""


@dataclass(frozen=True)
class Acquisition:
    """One attempt to get a transcript, across the configured provider chain.

    ``provider`` is the provider that **answered** — the one whose transcript
    this is, or whose refusal condemned the video — not the first one
    configured. Provenance recorded from the configuration rather than from
    what happened is a claim nobody made.

    ``detail`` is the provider's classification of a failure, bounded and
    already safe to print (the providers build it from error *shapes*, never
    from a page or a transcript). Empty on success.

    When ``outcome`` is ``ACQUIRED`` the ledger row is still ``pending``: the
    caller stores the transcript, and storing is what moves it on. Every other
    outcome has already been written to the ledger by the time this is returned.
    """

    outcome: str
    result: TranscriptResult | None = None
    provider: str | None = None
    detail: str = ""

    @property
    def acquired(self) -> bool:
        return self.outcome == ACQUIRED


# -- search -----------------------------------------------------------------


@dataclass
class SearchResult:
    """One candidate video, as a search provider described it.

    Everything here is cheap metadata — the material stage 1 of relevance
    judging reads (M2b). No transcript text ever passes through this type.

    ``duration_s``, ``published_at`` and ``view_count`` are optional because
    providers differ in what they return: YouTube's ``search.list`` omits all
    three, and yt-dlp's flat extraction omits some.
    """

    video_id: str
    title: str
    channel: str
    description: str
    duration_s: int | None
    published_at: str | None
    view_count: int | None
    # Which provider produced this result. Set by the provider itself; the
    # report names it, and a mixed-provider result set must stay attributable.
    provider: str = ""
    # B2. A table of contents parsed out of the description, in the same shape
    # as `TranscriptResult.chapters` — so stage 1 and stage 2 read chapters
    # identically and neither learns which produced them. Empty when the
    # description has none, or has something the parser would not vouch for.
    chapters: list[dict] = field(default_factory=list)
    # B2. Does YouTube know of a caption track? **Tri-state, and the third
    # state is the point.** `None` means nobody asked — yt-dlp search does not
    # report it, and the API omits it when quota ran out before `videos.list`.
    # Only an explicit `False` may skip a fetch; `None` must behave exactly as
    # it did before this field existed, or a provider that cannot answer would
    # silently route every video to ASR.
    #
    # A hint, never a verdict: it reflects the tracks YouTube admits to, and
    # yt-dlp finds auto-captions where the API reports none. And it is a
    # caption fact, never a content fact — it must never reject a video.
    has_captions: bool | None = None


# -- judgement --------------------------------------------------------------


@dataclass(frozen=True)
class PendingBrief:
    """A brief written for a topic and saved for its owner to edit and approve.

    ``parts`` are the PARTS TO COVER and the things each lists, for the
    command to print; ``path`` is where the editable file is.
    """

    topic: str
    path: str
    text: str
    version: str
    parts: list[tuple[str, list[str]]] = field(default_factory=list)
    draft_problems: tuple[str, ...] = ()
    review_problem: str = ""


@dataclass(frozen=True)
class BriefApproval:
    """What `marg brief --approve` did.

    ``problem`` is the check the edited text failed — then nothing is stored
    and the pending file is kept. ``unchanged`` means the text is the latest
    approved version already, so no new version was made.
    """

    topic: str
    path: str
    version: int | None = None
    sha256: str = ""
    approved_path: str = ""
    problem: str = ""
    unchanged: bool = False


@dataclass(frozen=True)
class BriefStatus:
    """A topic's briefs: whether a pending file exists and differs from the
    latest approval, and every approved version."""

    topic: str
    pending_path: str
    pending: bool
    pending_differs: bool
    versions: list[tuple[int, str, str]] = field(default_factory=list)  # version, sha256, approved_at


@dataclass(frozen=True)
class Brief:
    """The explicit statement of what is wanted, and the prompts behind it."""

    topic: str
    text: str
    version: str
    # How the brief was made, so a run that went ahead on a weakened one says
    # so on the run rather than in one log line (rule 14). `draft_attempts` is
    # 1 when the first draft was usable; each unusable draft's problem — cut
    # off at the token ceiling, empty, no brief sections — is kept in order.
    # `review_problem` is set when the review was unusable and the draft became
    # the brief unreviewed.
    draft_attempts: int = 1
    draft_problems: tuple[str, ...] = ()
    review_problem: str = ""
    # Which brief the run used: the topic's approved version, reused with no
    # write or review, or a fresh one (`None`). `sha256` is of the text either
    # way, so two runs can be checked against one target (rule 23).
    approved_version: int | None = None
    sha256: str = ""

    @property
    def source(self) -> str:
        """``approved`` when an approved version was reused, else ``fresh``."""
        return "approved" if self.approved_version is not None else "fresh"

    @property
    def final_is(self) -> str:
        """``review`` normally; ``draft`` when the review could not be used."""
        return "draft" if self.review_problem else "review"

    @property
    def outcome(self) -> dict[str, object]:
        """What `runs.brief_outcome` stores and the run report prints."""
        return {
            "draft_attempts": self.draft_attempts,
            "draft_problems": list(self.draft_problems),
            "review_problem": self.review_problem,
            "final_is": self.final_is,
            "source": self.source,
            "approved_version": self.approved_version,
            "sha256": self.sha256,
        }

    @property
    def intent(self) -> str:
        """The INTENT section on one line, for the report."""
        lines = self.text.splitlines()
        for index, line in enumerate(lines):
            if line.strip().upper().startswith("INTENT"):
                body = line.partition(":")[2].strip()
                if body:
                    return " ".join(body.split())
                for follower in lines[index + 1 :]:
                    if follower.strip():
                        return " ".join(follower.split())
        first = next((line for line in lines if line.strip()), "")
        return " ".join(first.split())


@dataclass(frozen=True)
class MetadataVerdict:
    video_id: str
    verdict: str
    reason: str
    parsed: bool = True
    # `judged` unless the batch call failed or this position was missing from
    # the reply. Either way the verdict is MAYBE (rule 8); this says why.
    outcome: str = OUTCOME_JUDGED
    # The judge's own verdict word, when the stored one resolves it. Set only
    # for a NO whose reason was a guess — "likely a setup tutorial" — which is
    # kept as MAYBE (rule 8) and remembered here as `no`, as stage 2 keeps
    # its own word in `FullVerdict.said`.
    said: str | None = None
    # Why the NO was resolved to MAYBE, when it was: `guess` (a hedge — "likely
    # a setup tutorial") or `unshown` (absence of evidence — "59-second short,
    # no mechanism evidence in metadata"). Two grounds, two counters (rule 14).
    resolved: str = ""
    # The coverage item the judge said this video would add to, as written
    # (empty for none), and what it matched in the coverage lines the judge
    # was shown: the line and its state. A tag that matches no line is
    # untagged, with `serves` kept and `unmatched` set, so it is counted.
    # Bookkeeping for the fetch order only; the verdict never depends on it.
    serves: str = ""
    item: str = ""
    item_state: str = ITEM_UNTAGGED
    unmatched: bool = False


@dataclass(frozen=True)
class FullVerdict:
    """Stage 2's answer, having read the whole transcript.

    Replaced the opening verdict (B3), which was named for evidence stage 2
    no longer uses. Reading only the opening could not tell a video that delivers from one
    that opens well and never arrives — the two are identical for a thousand
    words — so the name had to go with the evidence.

    ``evidence`` is the field that earns its place. A NO decided from a full
    clean transcript and a NO decided from garbled captions are different
    claims, and Gate 2 treats every past NO as final. `DEGRADED` also suppresses
    the note: a note written from unreadable text is worse than no note, because
    `/ask` cannot tell that it was.

    ``relevant`` is where the value is, as timestamp ranges. Empty means the
    model said NONE; `UNAVAILABLE` means there is value but the timestamps
    cannot be trusted, which is a different claim and must not read as absence.
    """

    video_id: str
    verdict: str
    evidence: str = EVIDENCE_CLEAR
    reason: str = ""
    relevant: list[str] = field(default_factory=list)
    concepts: list[str] = field(default_factory=list)
    parsed: bool = True
    # Anything but `judged` when stage 2 produced no verdict: the call failed,
    # the transcript was over the model's window, the reply was cut off, or it
    # carried no verdict word. The video is kept — rule 8 — but kept is not
    # judged relevant, and the verdict is then MAYBE. Narrower than ``parsed``,
    # which is also False for a well-formed verdict with a stray line beside it.
    outcome: str = OUTCOME_JUDGED
    # The verdict word the judge actually wrote, before any resolution. Differs
    # from ``verdict`` only where the parser refused to take the judge at its
    # word — a NO resting on a transcript the judge called unreadable is stored
    # as MAYBE, because nobody read the content it would reject — and the
    # ledger keeps both so it never claims the judge said something it did not.
    # `None` when the reply carried no verdict word at all.
    said: str | None = None
    # Set when a consistency rule fired, for the log line. The verdict is still
    # usable — a violation resolves toward keeping — but it was not the reply
    # the contract asked for, and silently accepting it is how a broken output
    # format survives for months.
    problem: str = ""
    # The reason made a claim about an API being out of date without carrying
    # the `[outside knowledge: ...]` marker the prompt asks for. **Not** a parse
    # failure and not a reason to change the verdict: the five lines were well
    # formed and the judgement may be perfectly right. What it fails is
    # auditability — era is the one axis a transcript cannot speak on, so an
    # unmarked currency claim is outside knowledge that cannot be counted as
    # such, and counting it is the entire reason the marker exists.
    unmarked_currency: bool = False
    # What the RELEVANT line said, reduced to what the parser read: the ranges
    # joined with `; `, or the `NONE` / `UNAVAILABLE` sentinel. `None` when there
    # was no usable line — missing, blank, unreadable, or no reply at all — so a
    # stored NONE always means the judge said NONE. Only matched timestamps and
    # the two sentinel words can reach it, never the model's own text.
    #
    # **Instrumentation, nothing more.** Stored on the stage-2 `decisions` row so
    # a range can be checked against the transcript it claims to point at. Nothing
    # reads it to decide anything; `relevant` above stays the working value.
    relevant_text: str | None = None

    @property
    def timestamps_unavailable(self) -> bool:
        return self.relevant == [RELEVANT_UNAVAILABLE]

    @property
    def judged(self) -> bool:
        """Did stage 2 produce a verdict at all? Read from ``outcome``."""
        return self.outcome == OUTCOME_JUDGED


# -- ledger rows ------------------------------------------------------------


@dataclass(frozen=True)
class VideoRow:
    video_id: str
    status: str
    source: str | None
    caption_kind: str | None
    transcribed_at: str | None
    content_hash: str | None
    duplicate_of: str | None
    first_seen: str
    last_updated: str
    last_accessed: str | None
    attempts: int
    fail_kind: str | None
    provider: str | None
    note_version: str | None = None
    note_model: str | None = None
    # When the note on disk *now* was written. Regeneration moves it, which is
    # what makes it useful for "how old is this note?" and useless for "when
    # did this video become answerable?".
    noted_at: str | None = None
    # The second question, and the reason both exist. Set on the first note a
    # video ever gets and never rewritten, so a drain cannot erase the
    # distinction between new coverage and a regenerated note. NULL on every
    # row written before the column, and deliberately not backfilled from
    # `noted_at`: for a regenerated note that value is the regeneration date,
    # and a first-note date invented from it would be the fabricated
    # provenance the column exists to prevent.
    first_noted_at: str | None = None
    # B1. Deliberately not backfilled: 64 existing rows would have meant 64
    # network calls for a column no current feature reads. New videos populate
    # it, and NULL is the honest answer for a video seen before it existed.
    channel_id: str | None = None
    # Note attempts that failed since the last note was written, and when the
    # latest one did. A failed attempt used to leave no trace, so the queue —
    # ordered by `first_seen` — met the same three deterministically failing
    # videos first on every run and stopped on them, forever. Cleared by a
    # successful note; never written for a provider refusal (rule 24).
    note_failures: int | None = 0
    note_failed_at: str | None = None

    @classmethod
    def from_sqlite(cls, row: sqlite3.Row) -> VideoRow:
        # A read-only ledger is never migrated, so a column added after it was
        # written is absent rather than NULL. NULL is what it would have held.
        present = set(row.keys())
        return cls(**{f.name: row[f.name] if f.name in present else None for f in fields(cls)})

    def note_is_current(self, version: str) -> bool:
        """Does this video carry a note written by the current prompt?

        Both halves matter. ``noted_at`` alone says a note was written once;
        ``note_version`` says which prompt wrote it, and that is what turns
        "which notes are stale?" into a query rather than a list somebody
        maintains by hand.
        """
        return self.noted_at is not None and self.note_version == version


# -- discovery runs ---------------------------------------------------------


@dataclass(frozen=True)
class UnreadCandidate:
    """A candidate stage 1 judged worth reading that no fetch has reached yet.

    Carries what a later round needs to fetch and judge it — the search result
    and its stage-1 verdict — and where it came from, so a report can say which
    queries' finds were left waiting and the planner can see which parts of the
    brief already have candidates queued.
    """

    result: SearchResult
    verdict: MetadataVerdict
    query: str
    found_in_round: int
    # The query's origin (brief, territory, planner, thread), so fetches can
    # alternate between the ways a round searched rather than exhaust one.
    origin: str = ""
    # The coverage item it would serve and that item's state, matched again
    # each round against that round's coverage from the judge's own tag, so a
    # candidate queued for a gap a later round filled waits as held.
    item: str = ""
    item_state: str = ITEM_UNTAGGED

    @property
    def video_id(self) -> str:
        return self.result.video_id


@dataclass
class RoundReport:
    """What one round did, with every outcome on its own counter.

    B3 separated three meanings that had been sharing two buckets. The
    principle is already written into `cli.py`, after a real run where
    thirteen transient fetch failures left no trace in the report at all: a
    round that says nothing about an outcome is indistinguishable from a round
    where it did not happen. B5's planner reads these numbers to decide what
    to do next, and three causes summed into one integer cannot be planned on.
    """

    number: int
    queries: list[str]
    candidates: int = 0
    # Gate 1: already in the library, so never a candidate at all.
    known: int = 0
    # Gate 1, run-scoped: stored by an earlier round of *this* run, so it has
    # no note yet and `in_library` cannot see it. Its own counter rather than
    # part of `known`, because it measures something only this run can fix —
    # every one of these used to be a candidate judged for the second time.
    known_this_run: int = 0
    # Gate 2: carries a NO for this exact topic from an earlier run.
    rejected_before: int = 0
    # Gate 2, but the NO was written by an earlier round of *this* run. It used
    # to be counted as `rejected_before`, so the planner read "carried a NO from
    # an earlier run" about a video it had itself turned down an hour before
    # (§12.4, R1 F11). All the Gate counters count videos, not search hits: one
    # video returned by three queries is one candidate.
    rejected_this_run: int = 0
    verdict_no: int = 0
    verdict_maybe: int = 0
    verdict_yes: int = 0
    # Of `verdict_maybe`, the candidates stage 1 reached no verdict on: the
    # call failed, or its reply gave none. Kept by rule 8, judged by nobody.
    unscreened: int = 0
    # Stage 2 rejected a candidate stage 1 had called MAYBE — the routine flip,
    # and what stage 2 was built to do.
    flipped_to_no: int = 0
    # Stage 2 rejected a candidate stage 1 had called **YES**. Kept apart from
    # `flipped_to_no` deliberately: a confident metadata verdict overturned by
    # the transcript is the number that says whether stage 1 can be trusted on
    # its own, and summing it into the routine flips would hide exactly that.
    overturned: int = 0
    stored: int = 0
    # A fetch was attempted and did not produce a transcript. **Only** that —
    # it used to absorb the two below, which meant a round where nothing went
    # wrong could report failures.
    failed: int = 0
    # The transcript was already on disk from an earlier topic. Not a failure
    # and not a Gate 1 hit: the video *is* a candidate, it just costs nothing.
    already_held: int = 0
    # The provider said there is no caption track, so no fetch was attempted.
    # Nothing failed; the video was routed to ASR without being tried.
    no_captions: int = 0
    # Caption tracks existed, but only in languages the video is not spoken in.
    translated_only: int = 0
    # Stored from an original-speech track whose language the audio's label
    # did not match. Not a failure; a disagreement worth seeing (rule 40).
    audio_label_disagreed: int = 0
    # Kept, and past the note ceiling, so it will never be noted. Counted apart
    # from `degraded`: the transcript was fine and the length was not.
    too_long_to_note: int = 0
    # Of `already_held`, the transcripts stage 2 read from disk because nothing
    # had judged them for this topic. Their own counter: no fetch happened,
    # and a verdict did.
    judged_from_disk: int = 0
    # Of `judged_from_disk`, the transcripts whose store had been interrupted
    # between the file and the ledger row, and whose row this run repaired.
    reconciled: int = 0
    # Kept with no stage-2 verdict: the call failed, the transcript was over the
    # model's window, or the reply was cut off or carried no verdict. A subset
    # of `unparsed`, and the part of it that is not coverage.
    unjudged: int = 0
    # Kept on a stage-2 MAYBE on a readable transcript: the judge read it and
    # would not say YES. Not coverage, not a rejection, not re-judged. Its own
    # counter because "nothing decided" and "decided it was unsure" are two
    # findings, and a MAYBE used to be counted as a YES under neither.
    uncertain: int = 0
    # Candidates the ledger already records as permanently unavailable, skipped
    # before stage 1. Not a fetch failure — no fetch was made.
    unavailable: int = 0
    # Kept, but the note worker will refuse it on a ground other than the length
    # ceiling (which has `too_long_to_note`): under the floor, or a transcript a
    # stage 2 called degraded for another topic. Not coverage.
    not_noteable: int = 0
    # Of this round's keepers, those stored off the video budget because no
    # note will ever be written from them (degraded, too long, or refused by
    # the note rule). Kept and listed for the planner as not answerable.
    stored_unreadable: int = 0
    # Kept, but stage 2 could not read the transcript well enough to be sure.
    # Not a rejection and not a clean keep — and it suppresses the note, which
    # is a consequence nobody should have to infer from a silent counter.
    degraded: int = 0
    # Stage-2 replies that broke the five-line contract. Counted rather than
    # swallowed, the way citation parsing counts what it drops.
    unparsed: int = 0
    # Stage-2 reasons that judged an API out of date without marking the claim
    # as outside knowledge. Its own counter, not part of `unparsed`: those
    # replies were well formed, and folding the two together would report a
    # convention nobody followed as a format nobody could parse. Measured at 3
    # of 4 currency claims unmarked on the second `langchain` run, which is what
    # a rule living only in a prompt is worth.
    unmarked_currency: int = 0
    # Stage-1 NOs whose reason was a guess about content the metadata does not
    # show ("likely", "probably"), resolved to MAYBE. Also counted in
    # `verdict_maybe`, which is the verdict they now have; not `unparsed`,
    # because the reply was well formed and the judge did say NO. Checkpoint 3
    # measured 5 of 40 topic-1 NOs in this shape, under a prompt that already
    # said uncertainty is MAYBE.
    guessed_no: int = 0
    # Stage-1 NOs that rested on what the metadata did not show — "no evidence
    # of a mechanism", "too short to explain" — rather than on anything it
    # did show, resolved to MAYBE (rule 8). Checkpoint 4 measured about 10 of
    # 51 in this shape, mostly on short clips; of the short clips stage 2 then
    # read, 2 of 7 were kept. Also counted in `verdict_maybe`.
    unshown_no: int = 0
    # How many keepers this round was allowed to store: the run's remaining
    # `max_videos` spread over the rounds left, so round 1 cannot spend the
    # whole run's budget and leave the planner no round to act in.
    allowance: int = 0
    # Stage-1 YES and MAYBE this round judged worth reading and did not fetch,
    # because the allowance ran out first. Carried to the next round's queue,
    # where queries with nothing read yet go first; never silently dropped. Two
    # counters, because a YES left unread and a MAYBE left unread are different
    # amounts of likely coverage.
    unread_yes: int = 0
    unread_maybe: int = 0
    # Candidates a later search returned again while they were already queued
    # from an earlier round: not screened a second time.
    already_waiting: int = 0
    # Of this round's fetches, how many were candidates an earlier round found
    # and left unread.
    read_from_earlier: int = 0
    # B4. Filters the validator refused before any search ran. Its own counter,
    # like everything else here: a rejected filter is neither a failure nor a
    # rejection nor a parse problem, and a round that reported it as any of
    # those would be reporting three causes in one number.
    #
    # **Filters only.** A duplicate query the validator skipped travels in the
    # same list and is counted below instead. They were one number until a round
    # reported "8 filters rejected" where every one was a duplicate skip and no
    # filter had been refused — rule 14's failure, third occurrence, in the
    # counter the planner reads.
    filters_rejected: int = 0
    # Queries dropped because an identical text-and-filters pair had already run
    # this round. A search that did not happen because it would have repeated
    # one — not a filter refusal, and the opposite direction: a refused filter
    # widens what a search sees, a skipped duplicate removes a search entirely.
    duplicates_skipped: int = 0
    # Queries that asked, in the reply, for the reasoned date window not to be
    # applied to them. Neither of the two above: no filter was refused and no
    # search was skipped — one search ran wider than the code would have made
    # it. Its own counter because it is the only way a model can now widen past
    # a derived hard filter, and a widening nobody counts is how a window that
    # silently stopped applying looks exactly like a window that is applying.
    recency_waived: int = 0
    concepts: list[str] = field(default_factory=list)
    from_threads: bool = False
    # The expansion's own counters (rule 14). `expansion_unaimed`: queries whose
    # reply named nothing they aim at. `expansion_capped`: queries dropped
    # because more than `_PER_AIM` aimed at one thing — a round spending three
    # queries on one sub-topic is what a coverage-aware expansion stops.
    expansion_unaimed: int = 0
    expansion_capped: int = 0
    # Aims that name nothing in the coverage the expansion was given: counted,
    # never dropped. A string check — it cannot see a query that names a real
    # gap as its aim and searches for something else.
    expansion_unmatched: int = 0
    # The expansion's reply, refused (no usable query: the round ran without
    # it), short (fewer than half asked for), and its placeholder lines.
    expansion_refused: int = 0
    expansion_short: int = 0
    expansion_placeholders: int = 0
    # Expansion queries the reply named no aim for, given one from the coverage
    # lines (`brain.gaps.infer_aim`); the rest are `expansion_unaimed`.
    expansion_aims_inferred: int = 0
    # Gap-first fetching, each outcome on its own counter. `tagged`: this
    # round's stage-1 verdicts by the state of the item each was tagged with
    # (`ITEM_STATES`), NO included. `tags_unmatched`: of the untagged, those
    # whose tag named something no coverage line matched. `fetched_by_state`:
    # fetches this round made, by the state the candidate had when it was
    # fetched. `held_cap`: how many of the round's keepers candidates on held
    # or no item could take (0: no cap, because the round had no coverage).
    # `held_capped`: such candidates left unread because the cap was reached,
    # carried forward. `released`: such keepers stored past the cap because no
    # later round could spend the slots (the safeguard).
    tagged: dict[str, int] = field(default_factory=dict)
    tags_unmatched: int = 0
    fetched_by_state: dict[str, int] = field(default_factory=dict)
    held_cap: int = 0
    held_capped: int = 0
    released: int = 0
    # B4. The queries as planned, with their origins and filters. `queries`
    # above stays a list of strings: it is what the report prints and what
    # `--json` has always carried, and a reader of either should not have to
    # learn a structure to see what was searched for.
    planned: list[PlannedQuery] = field(default_factory=list)
    # video_id -> the origins whose queries returned it. *Every* origin, not the
    # first: "would the old brief expansion have found this?" is a question
    # about all the queries that surfaced a video, and recording only the first
    # would answer it with whichever set happened to run earlier.
    surfaced_by: dict[str, set[str]] = field(default_factory=dict)
    # video_id -> the first query this round that returned it as new. The unit
    # fetches are spread across: discovery order used to spend the whole budget
    # on the first few queries (checkpoint 4: queries 0-4 of 17 supplied all 40
    # fetches, and 74 candidates from queries 5-16 were never read).
    found_by: dict[str, str] = field(default_factory=dict)
    # What this round left unread, in the order it would have been read.
    unread: list[UnreadCandidate] = field(default_factory=list)
    # B5. What the round actually decided about, with the judge's own reasons.
    # The counters above say how many; these say which, and the planner cannot
    # reason about coverage from an integer.
    #
    # Kept and rejected are both here, and both are shown to the planner. A
    # planner given only failures only ever learns what to avoid — it would
    # have no way to say "this part of the brief is already covered", which is
    # half of what it is for.
    kept: list[JudgedVideo] = field(default_factory=list)
    rejected: list[JudgedVideo] = field(default_factory=list)
    # The plan this round ended with, if one was made. `None` on the final
    # round, on a dry run, and whenever the budget stopped the loop first —
    # planning a round that cannot happen is a request spent on nothing.
    plan: RoundPlan | None = None
    # Every query source follows the coverage tiers while a gap is open, each
    # outcome on its own counter, per source (`origin`). `held_while_gaps`:
    # queries on a held part or a held thread concept, not run. `exhausted_skipped`:
    # queries on a gap already exhausted, not run. `threads_held_back`: thread
    # queries on a concept only keepers on no gap gave, not run. (A query text
    # another source had already put in the round is a duplicate, in
    # `duplicates_skipped`.) `held_concepts`: this round's concepts from keepers
    # on no gap while one was open, which the next round's threads are checked
    # against.
    held_while_gaps: dict[str, int] = field(default_factory=dict)
    exhausted_skipped: dict[str, int] = field(default_factory=dict)
    threads_held_back: dict[str, int] = field(default_factory=dict)
    held_concepts: list[str] = field(default_factory=list)
    # Held candidates the last round left unread because the release is off
    # (`release_held_last_round`): the run stores fewer, and says how many.
    held_back_last: int = 0
    # The query texts whose candidates hit a transient fetch failure this round,
    # and how many of the round's queries were left out of the gap tallies for
    # it, or because the round stopped on a block (rule 43).
    failed_queries: set[str] = field(default_factory=set)
    exhaustion_excluded: int = 0
    # The gaps that became exhausted at the end of this round, as dicts of
    # `GapTally.as_dict()`.
    exhausted: list[dict] = field(default_factory=list)

    @property
    def fetched(self) -> int:
        """Transcripts this round fetched: the sum of `fetched_by_state`."""
        return sum(self.fetched_by_state.values())

    @property
    def judged_here(self) -> int:
        """Candidates this round actually reached a stage-2 verdict on.

        Every stored video is now one of them. Stage 1 decides whether to
        *fetch*; nothing enters the library without stage 2 having read the
        transcript, so this is `stored` plus both kinds of rejection rather
        than the MAYBE branch alone.
        """
        return self.stored + self.flipped_to_no + self.overturned

    def only_from(self, origin: str) -> list[str]:
        """Videos no other origin's queries returned. The phase's value, counted.

        A territory query that surfaces a video the brief's own expansion also
        surfaced has proved nothing. This is the set that would not have been
        seen at all — and since a video the search never returns is invisible to
        every stage after it, that set is the entire difference the map makes.
        """
        return [
            video_id
            for video_id, origins in self.surfaced_by.items()
            if origins == {origin}
        ]


@dataclass
class GapTally:
    """One gap's account across a run: what was spent on it and what it gave.

    ``key`` is the gap's identity — the brief item it belongs to (``item 3``),
    or its own words when there is no brief item to place it on — so a gap the
    planner words differently in a later round is still the same gap. ``line``
    names it. ``rounds`` is ``(round, queries, keepers)`` for each round that
    aimed a query at it or kept something on it. ``carried`` marks a gap an
    earlier run on the same brief version recorded as exhausted: it starts as a
    round 0 one query short of the threshold, so it gets one probe this run,
    and a keeper clears it.
    """

    key: str
    line: str
    rounds: tuple[tuple[int, int, int], ...] = ()
    carried: bool = False
    exhausted_in: int = 0

    @property
    def queries(self) -> int:
        return sum(queries for _, queries, _ in self.rounds)

    @property
    def keepers(self) -> int:
        return sum(keepers for _, _, keepers in self.rounds)

    def as_dict(self) -> dict:
        return {
            "key": self.key, "line": self.line, "queries": self.queries,
            "keepers": self.keepers, "rounds": [list(r) for r in self.rounds],
            "carried": self.carried, "exhausted_in": self.exhausted_in,
        }


@dataclass
class DiscoverRun:
    run_id: str
    topic: str
    brief: Brief
    model: str
    rounds: list[RoundReport] = field(default_factory=list)
    stored_ids: list[str] = field(default_factory=list)
    # Kept by stage 2 and stored, but never noteable — degraded evidence, past
    # the note ceiling, or refused by the note rule — so nothing ask or the
    # baseline reads. Kept and counted (rules 8 and 14) but outside
    # `stored_ids`, so they do not spend `max_videos` or a round's share,
    # within the bound in discovery (`_judge_round`). Passed to Gate 1 beside
    # `stored_ids`, so none is fetched twice.
    kept_unreadable: list[str] = field(default_factory=list)
    # Held transcripts this run judged from disk. Not stored by it, so not in
    # `stored_ids` (or `max_videos`); passed to Gate 1 beside it so a later
    # round does not screen, or judge, the same video again.
    read_from_disk: list[str] = field(default_factory=list)
    # Stage-1 YES and MAYBE no round has fetched yet. In the next round's
    # queue beside its new finds, and spent by the remaining budget if the run stops
    # for want of anything new, so a narrow topic's budget does not vanish.
    backlog: list[UnreadCandidate] = field(default_factory=list)
    # Fetches spent on each query's finds so far this run. A query with
    # nothing read yet goes before one that has had a read, in any round.
    fetched_by_query: dict[str, int] = field(default_factory=dict)
    # Consecutive stage-2 requests refused as too large for the context window,
    # across rounds, reset by any stage-2 call that fitted. See discovery.
    overflow_streak: int = 0
    stopped_because: str = ""
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    dry_run: bool = False

    cost_usd: float = 0.0

    # B4. What this run understood the subject to cover, and every filter the
    # validator refused across all rounds. An empty map is a legitimate state:
    # a mapping call that failed leaves discovery narrower, not broken.
    territory: TerritoryMap = field(default_factory=lambda: TerritoryMap(topic="", version=""))
    rejected_filters: list[FilterRejection] = field(default_factory=list)
    # What the library already satisfied before round one. Empty is a real
    # state: a fresh library, or a dry run, or an assessment that failed — and
    # empty means "assume nothing is covered", which is where the planner stood
    # before this existed.
    baseline: LibraryCoverage = field(default_factory=LibraryCoverage)
    # Step 4. The start-of-run web lookup that filled the plan's CURRENT
    # CONTEXT, or why it did not. Read by the plan call and by the report,
    # never by a judge, a note or `ask`.
    web_context: "WebContext" = field(default_factory=lambda: WebContext())
    # Per gap the coverage named: the queries aimed at it, the rounds they ran
    # in, and the keepers on it. A gap is exhausted when enough queries over at
    # least two rounds brought no keeper (`brain.gaps.exhausted`). Seeded from
    # the gaps an earlier run on the same brief version recorded.
    gaps: list["GapTally"] = field(default_factory=list)
    # Why the run stopped, in words, where the stop reason alone does not say:
    # the gaps named on `gaps_exhausted`, the block on `throttled`.
    stop_detail: str = ""
    # Transient fetch failures in a row, across rounds, and where the streak
    # began; reset by any fetch that got an answer. `fetch_block` is the block
    # that stopped the run: the first blocked id, its time, the failures in the
    # streak and their classes. Empty when no block stopped it.
    fetch_streak: list[tuple[str, str, str]] = field(default_factory=list)
    fetch_block: dict = field(default_factory=dict)

    @property
    def fetched(self) -> int:
        """Transcripts this run fetched, summed over its rounds."""
        return sum(report.fetched for report in self.rounds)

    @property
    def candidates_seen(self) -> int:
        return sum(report.candidates for report in self.rounds)

    @property
    def judged(self) -> int:
        return sum(
            report.verdict_no + report.verdict_maybe + report.verdict_yes
            for report in self.rounds
        )


# -- search runs -------------------------------------------------------------

# What the report prints in its first column, and what `--json` carries.
NEW = "new"
KNOWN = "known"
REJECTED = "rejected"
# Stored by *this run*, in an earlier round. Its own word rather than `KNOWN`,
# because it is a different question with a different answer: Gate 1 asks
# whether a video is in the library, and a video stored ten seconds ago is not
# — its note has not been written yet and may never be. Folding the two
# together would make "already in the library" a claim the ledger contradicts.
STORED_THIS_RUN = "stored_this_run"


@dataclass(frozen=True)
class Candidate:
    result: SearchResult
    verdict: str  # new | known | rejected | stored_this_run
    reason: str  # short, printable, stable — a skill reads it

    @property
    def video_id(self) -> str:
        return self.result.video_id


@dataclass(frozen=True)
class SearchRun:
    query: str
    topic: str
    provider: str | None
    candidates: list[Candidate]
    # (provider, why) for each provider that was tried and fell through, in
    # order. The report names these: a silent fallback looks like a quota that
    # never runs out.
    fallbacks: list[tuple[str, str]] = field(default_factory=list)
    # What was asked alongside the query string, and what the answer cost in
    # the provider's own units. Both go into the `queries` row: "why did it
    # search for that?" is only half the question, and "what did that buy?" is
    # the other half.
    filters: SearchFilters = SearchFilters()
    # What the provider actually applied, which is not always what it was given:
    # the overflow provider takes no parameters at all. Recorded separately
    # because the `queries` row stores this one, and a row saying a filter ran
    # when the search was plain is a false record of an experiment.
    filters_applied: SearchFilters = SearchFilters()
    quota_units: int = 0

    def of(self, verdict: str) -> list[Candidate]:
        return [candidate for candidate in self.candidates if candidate.verdict == verdict]

    @property
    def counts(self) -> dict[str, int]:
        return {
            "found": len(self.candidates),
            KNOWN: len(self.of(KNOWN)),
            REJECTED: len(self.of(REJECTED)),
            STORED_THIS_RUN: len(self.of(STORED_THIS_RUN)),
            NEW: len(self.of(NEW)),
        }


# -- note runs ---------------------------------------------------------------

NOTED = "noted"
SKIPPED = "skipped"
FAILED = "failed"

# Why a drain stopped early. Same vocabulary as discovery's, same purpose: a
# run that stops for an unknown reason cannot be tuned.
STOP_DONE = "done"
STOP_MAX_COST = "max_cost"
STOP_LIMIT = "limit"
STOP_REPEATED_FAILURES = "repeated_failures"
# The provider refused in a way no retry addresses — no balance, a rejected key.
# Its own reason rather than `repeated_failures`, which is what it looked like
# the first time: three videos failed in a row and the run reported a streak,
# when what had happened was one refusal repeated. A streak says the work is
# going wrong; this says the work cannot start. Nothing is written about the
# video, because a billing error is not evidence about a transcript.
STOP_REFUSED = "provider_refused"


@dataclass(frozen=True)
class MarkerSettle:
    """What became of the `[note: ...]` markers that cut a quotation.

    ``straddles`` counts each marker boundary found inside a quoted unit;
    each one is resolved as ``kept_inside`` (the marker grew to hold the whole
    unit), ``put_outside`` (the marker shrank to leave it out, because the
    transcript holds it at the line's own moment) or ``refused`` (the marker
    held nothing but that unit, and was dropped). ``single_quoted_unhandled``
    counts units in straight single quotes, which are never paired: an
    apostrophe is the same character. See `enrich/markers.py`.
    """

    straddles: int = 0
    kept_inside: int = 0
    put_outside: int = 0
    refused: int = 0
    single_quoted_unhandled: int = 0
    # Lines holding both a marker and a quoted unit: the denominator.
    lines_checked: int = 0

    def __add__(self, other: "MarkerSettle") -> "MarkerSettle":
        return MarkerSettle(
            straddles=self.straddles + other.straddles,
            kept_inside=self.kept_inside + other.kept_inside,
            put_outside=self.put_outside + other.put_outside,
            refused=self.refused + other.refused,
            single_quoted_unhandled=max(
                self.single_quoted_unhandled, other.single_quoted_unhandled
            ),
            lines_checked=max(self.lines_checked, other.lines_checked),
        )


@dataclass(frozen=True)
class TimestampCheck:
    """Can a note's clock readings be placed inside its video at all?

    A reading the snapper leaves alone is usually a citation it could not
    *improve*. This asks the earlier question: whether the reading names a moment
    the video has. One note wrote every moment as seconds:hundredths, which reads
    as minutes:seconds, so all of them fell past the end of a five-minute video,
    and the snapper placed none and said nothing (rule 14).

    ``total`` counts every clock-shaped reading. ``unplaceable`` is a reading
    that is malformed (a field of 60 or more) or later than the video's end plus
    the tolerance; ``malformed`` is the part of it that could not be read as a
    clock at all. ``in_tolerance`` is placeable but past the listed duration —
    caption end times, not errors, counted apart so they stay visible as such.
    ``checked`` is False when neither a duration nor a cue gives an end to check
    against; nothing is then called unplaceable.
    """

    total: int = 0
    unplaceable: int = 0
    malformed: int = 0
    in_tolerance: int = 0
    checked: bool = True

    @property
    def placeable(self) -> int:
        return self.total - self.unplaceable


@dataclass(frozen=True)
class NoteResult:
    video_id: str
    outcome: str
    detail: str
    tokens: int = 0
    version: str | None = None
    # What the worker corrected or flagged in a note it wrote, before writing
    # it: timestamps moved onto the cue they cite, and `## Verbatim` quotes
    # checked against the transcript, with how many it could not find.
    snapped: int = 0
    verbatim_checked: int = 0
    verbatim_unfound: int = 0
    # The marking pass (`mark_note`): whether it ran, how many unmarked
    # statements of the writer's own it wrapped in markers, how many spans it
    # listed that could not be applied (not found exactly once, or inside a
    # marker or Verbatim), and why it failed if it did — in which case the
    # note stands exactly as first written; and how many listed spans fell
    # past the span cap and stayed unmarked. Rule 14: each its own field.
    mark_ran: bool = False
    marked: int = 0
    mark_rejected: int = 0
    mark_problem: str = ""
    mark_capped: int = 0
    # Whether the note's timestamps name moments the video has (rule 14), and
    # whether a note that mostly did not was drawn a second time (rule 30).
    timestamps: TimestampCheck = field(default_factory=TimestampCheck)
    redrawn: bool = False
    # Marker boundaries that cut a quotation, and which way each was resolved.
    markers: MarkerSettle = field(default_factory=MarkerSettle)
    # Verbatim lines quoting in another script than the transcript, not found
    # in it, with no translation marker: a translation offered as speech.
    verbatim_untranslated: int = 0
    # Quoted strings outside Verbatim and outside markers, per section, as
    # (found in the transcript, not found). Counted only.
    quotes_outside: dict[str, tuple[int, int]] = field(default_factory=dict)
    # The same quotes by script against the transcript's: "same script" and
    # "other script", each (found, not found). Counted only.
    quotes_outside_script: dict[str, tuple[int, int]] = field(default_factory=dict)
    # Time differences stated inside markers on lines with two or more
    # timestamps: (checked, contradicted by every pair of the line's times).
    # Counted, never rewritten.
    marker_times: tuple[int, int] = (0, 0)


@dataclass
class NoteRun:
    version: str
    model: str
    results: list[NoteResult] = field(default_factory=list)
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    elapsed_s: float = 0.0
    stopped_because: str = STOP_DONE
    # Videos the no-ids queue left out because no topic's stage 2 kept them, by
    # reason (`ledger.note_keeper`); and named videos noted as asked although
    # stage 2 said NO for every topic.
    not_keepers: dict = field(default_factory=dict)
    named_not_keepers: list = field(default_factory=list)

    def count(self, outcome: str) -> int:
        return sum(1 for result in self.results if result.outcome == outcome)


# -- refetch -----------------------------------------------------------------
#
# What a retry of a transient failure did. `RECOVERED` is the point; the other
# three are what the run has to be able to tell apart, because "it failed again"
# and "it turns out to have no captions" and "it is gone" are three different
# findings and only one of them means try again tomorrow.
RECOVERED = "recovered"
STILL_FAILING = "still_failing"
NO_CAPTIONS = "no_captions"
TRANSLATED_ONLY = "translated_only"
GONE = "gone"

# Why a refetch run stopped. `throttled` is its own reason and not a failure
# streak: YouTube refusing a burst is the provider being authoritative, which is
# rule 24 one layer down from the model provider, and a run that keeps asking
# through it is how the 108-video backlog was created in the first place.
STOP_THROTTLED = "throttled"


@dataclass(frozen=True)
class RefetchResult:
    video_id: str
    outcome: str
    detail: str = ""
    # How many times this video has now been tried, ever. Reported, never acted
    # on: no threshold flips `transient` to permanent, because a video written
    # off is rule 8's invisible error with extra steps. Some of these are
    # genuinely gone and some are unlucky, and the count cannot tell them apart
    # — a person reading it can.
    attempts: int = 0
    wanted: bool = False


@dataclass
class RefetchRun:
    results: list[RefetchResult] = field(default_factory=list)
    considered: int = 0
    dry_run: bool = False
    elapsed_s: float = 0.0
    stopped_because: str = STOP_DONE

    def count(self, outcome: str) -> int:
        return sum(1 for result in self.results if result.outcome == outcome)



# -- the start-of-run web lookup (step 4) -------------------------------------

# What the lookup put in the plan's CURRENT CONTEXT slot. `off` when the switch
# is off or the source is the map; `supplied` when lines went in; `empty` when
# it ran and nothing survived; `failed` when the provider or the digest could
# not be used. Never a reason to stop a run.
WEB_CONTEXT_OFF = "off"
WEB_CONTEXT_SUPPLIED = "supplied"
WEB_CONTEXT_EMPTY = "empty"
WEB_CONTEXT_FAILED = "failed"


@dataclass(frozen=True)
class WebResult:
    """One web search result, as a provider returned it. Untrusted text."""

    title: str
    url: str
    domain: str
    summary: str = ""
    date: str | None = None
    score: float | None = None


@dataclass(frozen=True)
class WebLookup:
    """One lookup query, what it aimed at, and what came back."""

    query: str
    aim: str
    results: tuple[WebResult, ...] = ()
    error: str = ""


@dataclass(frozen=True)
class ContextLine:
    """One digested line of evidence: what it informs, where it came from."""

    aim: str
    domain: str
    text: str

    def render(self) -> str:
        return f"[{self.aim}] ({self.domain}) {self.text}"


@dataclass
class WebContext:
    """The lookup's whole account (rule 14), and the lines the plan was shown.

    ``dropped`` counts digest lines refused, by reason: read as instructions,
    no known aim, a domain no result came from, too long. ``sha256`` is of the
    rendered block, so a later reader can tell exactly what the plan saw
    (rule 23).
    """

    status: str = WEB_CONTEXT_OFF
    reason: str = ""
    provider: str = ""
    lookups: list[WebLookup] = field(default_factory=list)
    lines: list[ContextLine] = field(default_factory=list)
    dropped: dict = field(default_factory=dict)
    queries_refused: dict = field(default_factory=dict)
    searches_billed: int = 0
    search_cost_usd: float = 0.0
    model_requests: int = 0
    sha256: str = ""

    @property
    def results(self) -> int:
        return sum(len(lookup.results) for lookup in self.lookups)

    @property
    def domains(self) -> list[str]:
        return sorted({line.domain for line in self.lines})

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "reason": self.reason,
            "provider": self.provider,
            "lookups": [
                {"query": l.query, "aim": l.aim, "error": l.error,
                 "results": [{"title": r.title, "url": r.url, "domain": r.domain} for r in l.results]}
                for l in self.lookups
            ],
            "lines": [{"aim": l.aim, "domain": l.domain, "text": l.text} for l in self.lines],
            "dropped": dict(self.dropped),
            "queries_refused": dict(self.queries_refused),
            "results": self.results,
            "domains": self.domains,
            "searches_billed": self.searches_billed,
            "search_cost_usd": round(self.search_cost_usd, 6),
            "model_requests": self.model_requests,
            "sha256": self.sha256,
        }


# -- rule 3's one exception: `marg refetch --replace-translated` -------------

# What the repair did with each stored video. Accepted is the common case and
# touches nothing; skipped carries its reason; failed is the fetch's.
REPAIR_REPLACED = "replaced"
REPAIR_LANGUAGE_CLEANED = "language_cleaned"
REPAIR_ACCEPTED = "accepted"
REPAIR_SKIPPED = "skipped"
REPAIR_FAILED = "failed"


@dataclass(frozen=True)
class RepairResult:
    video_id: str
    action: str
    detail: str = ""
    old_language: str = ""
    new_language: str = ""
    new_track: str = ""


@dataclass
class RepairRun:
    results: list[RepairResult] = field(default_factory=list)
    considered: int = 0
    dry_run: bool = False
    elapsed_s: float = 0.0
    stopped_because: str = STOP_DONE

    def count(self, action: str) -> int:
        return sum(1 for result in self.results if result.action == action)


# -- answers -----------------------------------------------------------------


@dataclass(frozen=True)
class AnswerCitation:
    """A citation inside an *answer*: which video, and how far in.

    Not to be confused with :class:`NoteCitation`, which is a timestamp token
    inside a note. Both were called `Citation` until one file defined each and
    nothing could tell you which one a function returned.
    """

    video_id: str
    seconds: int
    raw: str


@dataclass(frozen=True)
class IdEdit:
    """A video ID the model mistyped, repaired against the library by edit distance.

    ``written`` is the token as the answer wrote it, ``video_id`` the library's
    own spelling it resolved to (rule 5: never normalised), ``distance`` its edit
    distance, and ``next_nearest`` the distance to the next-closest library ID —
    the margin that made the repair safe. ``case_folded`` says both distances
    were counted with case folded — a typo that also changed a letter's case —
    under that pass's own bounds; ``video_id`` is the library's spelling either way.
    """

    written: str
    video_id: str
    distance: int
    next_nearest: int
    case_folded: bool = False


@dataclass(frozen=True)
class CitationScan:
    """What the parser found, and what it could not read.

    ``unparsed`` is the whole point. Three times in this project something was
    dropped silently and looked like success — a hardcoded temperature, an
    ASCII-only word class, and this parser. A count that says "104 shaped, 2
    unparsed" turns the fourth occurrence into a visible line instead of an
    absence nobody thinks to look for.
    """

    citations: list[AnswerCitation]
    unparsed: list[str]
    # Citations whose video ID was mis-cased by the model and resolved against
    # the library's own spelling. Counted rather than silently fixed, for the
    # reason `unparsed` exists: a repair is a thing that happened to an answer,
    # and a repair nobody counts is how you stop noticing the model needs one.
    repaired: list[str] = field(default_factory=list)
    # Citations whose ID was one or two edits from exactly one library ID and
    # far from every other. Counted apart from the case and prefix repairs: it
    # is a different rule, with its own margin (see `ask._find_id`).
    edited: list[IdEdit] = field(default_factory=list)

    @property
    def shaped(self) -> int:
        return len(self.citations) + len(self.unparsed)


@dataclass(frozen=True)
class LoadedNote:
    video_id: str
    title: str
    text: str


@dataclass(frozen=True)
class NoteSummary:
    """One line about one note, for the selector to choose from.

    **Built from a note and never shown to a human.** Hard rule 1 does not stop
    at whole notes: `gist` is note text, so these lines go to the model and to
    nowhere else — not stdout, not `logs/`, not an answer file. The counts
    derived from them are what gets reported.

    Deliberately thin. The selector's job is to say *which notes to read*, and
    it does that from a title, a date and a sentence — 309 of these are about
    23k tokens against the 875k the notes themselves cost.
    """

    video_id: str
    title: str
    published: str
    gist: str

    @property
    def line(self) -> str:
        published = self.published or "undated"
        return f"{self.video_id} | {published} | {self.title} | {self.gist}"


# What the selector decided, and why. `reason` exists for rule 23: the queries
# are the conclusion and the reasoning is the half you cannot correct from, and
# "did it not know, or did it not look?" is the first question asked of a thin
# answer.
SELECTION_ALL = "all"
SELECTION_SELECTED = "selected"
SELECTION_FALLBACK = "fallback"


@dataclass(frozen=True)
class Selection:
    """Which notes to load, how that was decided, and what it left out.

    **`mode` is the field that must never be silently wrong.** `all` means the
    library fit and every note was loaded; `selected` means the model chose;
    `fallback` means the selector failed and the budget was filled anyway. The
    third is not an error state to hide — rule 8 says an unusable signal
    resolves toward including, and a fallback that looked like a selection
    would be a narrow answer wearing a confident one's clothes.
    """

    video_ids: list[str] = field(default_factory=list)
    mode: str = SELECTION_ALL
    reason: str = ""
    considered: int = 0
    # Notes the model asked for that were dropped because the budget ran out.
    # Counted, never silent: this is the one place selection can lose something
    # the model actually wanted.
    overflowed: int = 0
    # How many drops the reply named, against how many the quota allowed, and
    # how many the code therefore refused. **Three fields rather than one**,
    # because they were briefly sharing `overflowed` and that hid the number
    # that matters: a reply naming 409 drops against a quota of 159 is a model
    # thresholding rather than ranking, and it reads identically to a reply
    # naming 160 unless the request is recorded next to the allowance.
    requested_drops: int = 0
    allowed_drops: int = 0
    refused_drops: int = 0
    parsed: bool = True
    problem: str = ""
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def selected(self) -> bool:
        return self.mode == SELECTION_SELECTED


@dataclass(frozen=True)
class Opened:
    """A transcript read for one question, and why it was read.

    ``total_chars`` is the stored transcript's length; when it is larger than
    ``text`` the transcript was cut, and both the model and the record are told
    so. A cut used to be silent, mid-line, and invisible to both — so the model
    could say "he never says X" about the half it was not given.
    """

    video_id: str
    why: str
    text: str
    total_chars: int = 0

    @property
    def cut(self) -> bool:
        return self.total_chars > len(self.text)


@dataclass(frozen=True)
class UnverifiedQuote:
    """A quoted span the note it cites does not contain, and how badly.

    **Per claim rather than per answer.** A counter saying "5 unverified" tells
    a reader to distrust the whole answer; naming which five tells them to
    distrust five sentences and read the rest normally.

    `loose` separates the two measured failures, which one marker would
    conflate. Of 42 sentence-length cases, 5 were quotes drawn from the cited
    note's ``## Verbatim`` section and rendered imprecisely — substantively
    right, loosely copied — while 24 had no source anywhere in the note. Marking
    those identically overstates the first group by a lot.

    **`loose` is a statement about closeness, never about content.** It says a
    near passage exists; it does not carry it, name it, or locate it. Hard rule
    1 draws the line at what the note held, and closeness is on the safe side of
    it — the same line the availability measurement was run under.
    """

    text: str
    # The ids cited near the quote, joined — the check passed if *any* of them
    # held the string, so naming one would misreport what was tested.
    video_ids: str
    loose: bool = False
    # For a quote the note holds and the transcript does not: whether the note
    # held it inside `## Verbatim`. That section is meant to be speech, so this
    # is the note-writer's quotation failing, not the answer promoting prose —
    # two failures with two different fixes (rule 14).
    in_verbatim: bool = False

    def render(self) -> str:
        return f"{self.video_ids}: {self.text}"


@dataclass(frozen=True)
class Grounding:
    """What an answer's quotes and cited ids were checked against, and what failed.

    **Checked against the transcript, which is the record.** The note is one
    model's reading of it, and its `## Verbatim` section is that model's choice
    of quotes — measured on the archived library, 571 of 5,733 Verbatim quotes
    (10%) have no close match in their own transcript. A check that trusted
    Verbatim as speech passed those, and marked as `[not spoken]` quotes the
    transcript holds word for word: 62 of 102 in the stored answers that could
    be re-scored.

    The note's Verbatim is used only when no cited video has a transcript on
    disk, and those quotes are counted in ``quotes_unchecked`` so the weaker
    instrument never passes for the stronger one.

    The denominators exist because a failure count alone cannot be read: "3
    unverified" means one thing out of 4 quotes and another out of 60.
    """

    unresolved_ids: tuple[str, ...] = ()
    unverified_speech: tuple[UnverifiedQuote, ...] = ()
    unverified_phrases: tuple[UnverifiedQuote, ...] = ()
    unspoken_quotes: tuple[UnverifiedQuote, ...] = ()
    # A quote that is a cited note's own translation of a Verbatim quote — the
    # content of a `[note: translation: ...]` marker on a Verbatim line. The
    # speaker said it, in another language: never "not spoken", never
    # "unverified".
    translated_quotes: tuple[UnverifiedQuote, ...] = ()
    uncited_quotes: tuple[str, ...] = ()
    # Cited quotes long enough to check, how many of those a cited transcript
    # holds exactly, and how many could only be held against a note because no
    # cited video had a transcript on disk.
    quotes_checked: int = 0
    quotes_verified: int = 0
    quotes_unchecked: int = 0


@dataclass
class Answer:
    question: str
    text: str = ""
    version: str = ""
    model: str = ""
    notes_loaded: int = 0
    # M7. Notes the library held, against `notes_loaded`, which is how many the
    # answering call actually read. Equal until selection runs; the gap is the
    # number that says an answer was written from part of the library.
    notes_considered: int = 0
    # The approved topic that scoped the notes (`marg ask --topic`), or "" for
    # the whole library; and the library's notes the scope left out, by kind:
    # `no`, `maybe`, `unjudged` (no stage-2 verdict for the topic).
    scope_topic: str = ""
    notes_left_out: dict = field(default_factory=dict)
    # How that gap came about, including the selector's own account of it.
    # Rule 23: without it, "did it not know, or did it not look?" — the first
    # question asked of a thin answer — is unanswerable from disk.
    selection: Selection = field(default_factory=Selection)
    # What was about to be sent, estimated before sending it. Reported on every
    # answer, because the whole-library approach is only safe while it fits, and
    # an approach that is visible every time is one nobody has to remember to
    # check. `headroom` is None when no ceiling is configured — the honest
    # answer, since a context limit is a provider's number and this project
    # does not guess one.
    estimated_input_tokens: int = 0
    headroom: float | None = None
    opened: list[tuple[str, str]] = field(default_factory=list)  # video_id, why
    # `--deep` ids whose notes selection had left out. Their transcripts were
    # opened anyway, because they were asked for by name: a direct request
    # outranks the selector's ranking.
    deep_unselected: list[str] = field(default_factory=list)
    # `--deep` ids that could not be honoured, each with the reason. Printed and
    # saved: a request silently dropped reads as one that was carried out.
    deep_skipped: list[tuple[str, str]] = field(default_factory=list)
    # Transcripts the model asked for and did not get, each with the reason —
    # not in the library, no transcript on disk, over the limit, or no room
    # under the context ceiling. The record used to say "the notes were enough"
    # when the model had asked and been refused.
    escalations_refused: list[tuple[str, str]] = field(default_factory=list)
    # Opened transcripts that were cut: (video_id, characters given, characters
    # stored). The model is told in the transcript's own header; this is the
    # same fact for the reader of the record.
    transcripts_cut: list[tuple[str, int, int]] = field(default_factory=list)
    # The estimated tokens of the opened transcripts, on top of the notes'
    # `estimated_input_tokens`. The size guard used to see the notes only, so a
    # second call carrying transcripts could pass 100% of the ceiling after the
    # first call had already been paid for.
    transcript_tokens: int = 0
    citations: list[AnswerCitation] = field(default_factory=list)
    # Citation-shaped strings the parser could not read. Reported rather than
    # discarded: a parser that drops most of its input must say so.
    unparsed: list[str] = field(default_factory=list)
    # Citations that resolved only after their video ID's casing was repaired
    # against the library. Surfaced for the same reason as `unparsed`: this is
    # the model getting an ID wrong, and a repair nobody counts is a defect
    # nobody sees.
    repaired: list[str] = field(default_factory=list)
    # Mistyped ids repaired by edit distance against the library, each with
    # its distance and the margin to the next-nearest id (`ask._find_id`).
    edited: list[IdEdit] = field(default_factory=list)
    # Citations whose time is later than the end of the video they cite, plus
    # the caption tolerance: a link to a moment the video does not have. The
    # citation as the answer wrote it, never a source's text. Rule 25: the
    # note worker counts the same thing in notes, whose timestamps answers copy.
    past_end: list[str] = field(default_factory=list)
    titles: dict[str, str] = field(default_factory=dict)
    # video_id -> a short digest of the note text this answer actually read.
    #
    # A note is overwritten in place, so "which notes did this answer read?"
    # decays into "which notes exist now?" the moment one is regenerated.
    # Measured: 43 of 55 stored answers cannot be re-scored, and for the August
    # ones **646 of 646 notes on disk were written after the answer was**. The
    # ids alone did not save them, because the text behind an id changed.
    #
    # A digest makes a later re-score able to say "all 252 unchanged, this score
    # is valid" or "14 rewritten, treat it with suspicion" instead of scoring
    # against text that did not exist at the time and reporting a number.
    # Cheap now and impossible retroactively, which is the whole argument.
    #
    # **A digest, not the text.** Hard rule 1 does not stop at the answer file.
    note_digests: dict[str, str] = field(default_factory=dict)
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    elapsed_s: float = 0.0
    # The reply stopped on the token ceiling (`finish_reason == "length"`), so
    # what was printed is a fragment. This used to be set from an *empty* text
    # and named for truncation, which a reply cut off mid-sentence never was.
    truncated: bool = False
    # The model call failed and `text` is the failure, not an answer. Set so
    # the CLI can exit non-zero: a skill reading exit 0 would otherwise report
    # an error message to the user as though it were the library's answer.
    failed: bool = False
    # What the answer asserts that its own sources do not support, checked
    # against the transcript of each cited video (see `Grounding`). Separate
    # outcomes, separate lists, per rule 14: an id naming no video, a quote its
    # cited transcript does not hold, a quote the note holds and the transcript
    # does not, and a quote attributed to nothing are different failures with
    # different fixes.
    #
    # **Reported, never used to suppress.** The answer is written whether or
    # not a quote verifies — same discipline as `unparsed` and
    # `unmarked_currency`. These will carry false positives, because a
    # paraphrase inside quote marks flags, and that is the price of a check
    # simple enough to be trustworthy.
    # `unverified_quotes` was split in two rather than narrowed: a sentence
    # attributed to a video whose note lacks it, and a phrase in the same
    # position, are different claims and one number over-reported fabrication
    # by roughly 3x. Never summed. See `ask._SPEECH_CHARS` for the boundary.
    unresolved_ids: list[str] = field(default_factory=list)
    unverified_speech: list[UnverifiedQuote] = field(default_factory=list)
    unverified_phrases: list[UnverifiedQuote] = field(default_factory=list)
    # Quotes the cited note contains and the cited transcript does not: the
    # note's words presented as a speaker's. Measured against the transcript
    # since the grounding check started reading it; before that "outside
    # `## Verbatim`" stood in for "not said", and 62 of 102 quotes it marked
    # this way were in the transcript word for word. `in_verbatim` on each
    # says whether the note held it in its own Verbatim section.
    unspoken_quotes: list[UnverifiedQuote] = field(default_factory=list)
    translated_quotes: list[UnverifiedQuote] = field(default_factory=list)
    uncited_quotes: list[str] = field(default_factory=list)
    # The denominators for everything above. See `Grounding`.
    quotes_checked: int = 0
    quotes_verified: int = 0
    quotes_unchecked: int = 0

    @property
    def escalated(self) -> bool:
        return bool(self.opened)


# -- timestamp snapping ------------------------------------------------------


@dataclass(frozen=True)
class TranscriptIndex:
    """Transcript words in order, each with the start of the cue it came from.

    ``freq`` is what makes matching safe: it is per-transcript, so "cache" is a
    common word in a caching video and a rare one in a SQLite video, and the
    anchors adapt without anyone maintaining a stop-word list.
    """

    words: tuple[str, ...]
    times_ms: tuple[int, ...]
    freq: dict[str, int]
    positions: dict[str, tuple[int, ...]]

    def __bool__(self) -> bool:
        return bool(self.words)


@dataclass(frozen=True)
class NoteCitation:
    """One timestamp token in a note, and where it sits in the text.

    A note's citation, as opposed to :class:`AnswerCitation`, which is an
    answer's. This one carries character offsets because it gets rewritten in
    place; that one carries a video ID because it gets turned into a link.
    """

    start: int
    end: int
    raw: str
    ms: int
    parts: int
    has_millis: bool


@dataclass(frozen=True)
class Change:
    section: str
    before: str
    after: str
    delta_ms: int
    preview: str
    # Which line of the note moved. Only used to recognise the same citation
    # across passes, so a two-step move is reported as one net correction.
    line: int = -1


@dataclass
class SnapResult:
    video_id: str
    changed: bool = False
    snapped: list[Change] = field(default_factory=list)
    left: list[tuple[str, str, str]] = field(default_factory=list)  # section, raw, reason
    error: str | None = None
    # Whether each reading names a moment the video has; see TimestampCheck.
    timestamps: TimestampCheck = field(default_factory=TimestampCheck)

    @property
    def total(self) -> int:
        return len(self.snapped) + len(self.left)


# -- model calls -------------------------------------------------------------


@dataclass
class Usage:
    """What a run cost. Requests are the scarce resource here, not dollars.

    Here rather than in `llm.py` because four modules outside it read these
    fields off `client.usage` and `reply.usage` to fill in their own reports.
    Nobody outside constructs one, but reading a structure across a boundary is
    still crossing it.
    """

    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, other: Usage) -> None:
        self.requests += other.requests
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens


# -- run exports -------------------------------------------------------------


@dataclass(frozen=True)
class ExportedRun:
    """What ``marg run export`` wrote, and how much of the run it found.

    The counts are here so the command can report what it rendered rather than
    only where it put it. A run that exports with zero queries and zero
    decisions is a real and readable answer — it usually means the run died
    before it judged anything — and an export that said only "written to
    exports/abc123" would hide it behind a success message.
    """

    run_id: str
    directory: Path
    files: list[Path]
    rounds: int
    queries: int
    decisions: int


# -- doctor -----------------------------------------------------------------
#
# `marg doctor` compares the library on disk against the ledger. Rule 2 cannot
# be enforced from inside a program — only the OS could stop another process
# writing into the folder, and it does not — so what the rule gets instead is
# detection after the fact. These are the eight disagreements it looks for, and
# every one is its own counter (rule 14): a directory nobody recorded and a
# note nobody recorded are both "something wrote without the CLI", and summing
# them would hide which surface it came through.

CHECK_UNTRACKED_DIR = "untracked_dir"  # videos/<id>/ exists, no `videos` row
CHECK_TRANSCRIPT_MISSING = "transcript_missing"  # status claims one, disk has none
CHECK_NOTE_MISSING = "note_missing"  # noted_at set, note.md gone
CHECK_NOTE_UNRECORDED = "note_unrecorded"  # note.md present, noted_at NULL
CHECK_NOTE_INVALID = "note_invalid"  # stored note fails validate_note
CHECK_TRANSCRIPT_MODIFIED = "transcript_modified"  # content_hash disagrees: rule 3
# transcript.txt on disk, row not `has_transcript`: an interrupted store
CHECK_TRANSCRIPT_UNRECORDED = "transcript_unrecorded"
CHECK_RUN_UNFINISHED = "run_unfinished"  # a run with no finished_at: rule 6's signal

DOCTOR_CHECKS: tuple[str, ...] = (
    CHECK_UNTRACKED_DIR,
    CHECK_TRANSCRIPT_MISSING,
    CHECK_NOTE_MISSING,
    CHECK_NOTE_UNRECORDED,
    CHECK_NOTE_INVALID,
    CHECK_TRANSCRIPT_MODIFIED,
    CHECK_TRANSCRIPT_UNRECORDED,
    CHECK_RUN_UNFINISHED,
)

# The checks that make the library *wrong*. An unfinished run is deliberately
# not among them: it is the signal rule 6 writes the ledger row early in order
# to leave, and a run that is still going looks exactly the same. Reported,
# never an error, never a reason for a non-zero exit.
DOCTOR_PROBLEMS: frozenset[str] = frozenset(DOCTOR_CHECKS) - {CHECK_RUN_UNFINISHED}


@dataclass(frozen=True)
class DoctorFinding:
    """One disagreement between disk and ledger.

    ``subject`` is a video id or a run id. ``detail`` is a short label — a
    status, a section name, a byte count — and never content: rule 1 applies to
    a diagnostic exactly as it applies to an answer, and a doctor that printed
    "the offending section" would be the leak the rule exists to stop.
    """

    check: str
    subject: str
    detail: str | None = None


@dataclass(frozen=True)
class DoctorReport:
    """Everything ``marg doctor`` found, and how much it looked at.

    ``hashes_unrecorded`` is its own number rather than folded into
    ``hashes_verified``: a row with no ``content_hash`` to compare against is
    neither verified nor a mismatch, and reporting it as either would be a
    counter measuring something narrower than its name.
    """

    findings: tuple[DoctorFinding, ...]
    videos_checked: int
    dirs_checked: int
    runs_checked: int
    hashes_verified: int
    hashes_unrecorded: int

    def count(self, check: str) -> int:
        return sum(1 for finding in self.findings if finding.check == check)

    @property
    def problems(self) -> int:
        return sum(1 for finding in self.findings if finding.check in DOCTOR_PROBLEMS)

    @property
    def clean(self) -> bool:
        return self.problems == 0
