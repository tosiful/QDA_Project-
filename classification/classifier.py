"""
classification/classifier.py
Part 2 Step 2: the ISIC Rev. 5 classifier.
Student: 23135689

    "Develop a classifier for the available data
       - Uses both the base data (the files) and the metadata
     Use the ISIC Rev. 5 standard for a hierarchical classification taxonomy
       - Go down two levels, i.e. divisions (not just sections)"

APPROACH
--------
A weighted-lexicon scorer. Every ISIC Rev. 5 division carries a set of
diagnostic terms (lexicon.py). A document is split into fields (title,
keywords, description, file names, file text); each field votes for divisions,
and the fields are combined with field weights. The division with the highest
combined score is the primary class; the runner-up becomes the secondary class
when it is strong enough to be worth recording.

Why rule-based rather than an LLM: the result is deterministic, reproducible by
anyone who clones the repo, needs no API key, and - most importantly for a
graded artifact - every decision is explainable. Each row stores the matched
terms in its `evidence` column, so any classification can be audited back to the
words that caused it.

FIELD WEIGHTS
-------------
Metadata is trusted more than base data. A title is a deliberate topical
summary; a term buried on page 9 of a questionnaire PDF is weak evidence:

    title 5 > keywords 4 > description 3 > file names 2 > file text 1

PER-FIELD NORMALISATION - why raw scores do not work
----------------------------------------------------
The first version of this scorer summed term_weight x field_weight x
occurrences across all fields. It classified "Water Sector 2013" as Education
and "Informal Cross Border Trade Survey" as Education, both at ~0.18
confidence. The cause is structural, not a tuning accident:

  * A household survey questionnaire contains a module on education, health and
    employment for every respondent no matter what the survey is actually
    about. Those modules are long.
  * A title is a handful of words.

So the file text won on sheer volume: hundreds of weak "school"/"pupil" hits
buried a five-word title, and the field weights never got a chance to matter.

The fix is to normalise each field's score vector to sum to 1 BEFORE applying
the field weight. Each field then contributes a *distribution* ("this field is
80% about education") rather than a *magnitude* ("this field said education 200
times"). A 300-page PDF and a 5-word title now carry exactly the weight the
table above assigns them, which is the whole point of having field weights.

OCCURRENCE_CAP still limits any single repeated term within its own field.
"""

import re
from collections import defaultdict

from . import lexicon
from .isic import DIVISIONS

FIELD_WEIGHTS = {
    "title": 5.0,
    "keywords": 4.0,
    "description": 3.0,
    "file_names": 2.0,
    "file_text": 1.0,
}

OCCURRENCE_CAP = 5

# A secondary class is only recorded when it reaches this share of the primary
# score. Below that it is noise rather than a genuine second theme.
SECONDARY_MIN_RATIO = 0.25

# Below this score the evidence is too thin to name a class at all; the project
# is left unclassified rather than given a misleading label. Scores are on the
# normalised scale, where a field that votes unanimously for one division
# contributes exactly its field weight (so the theoretical maximum is the sum
# of all field weights, 15.0).
#
# Kept deliberately low. Under normalisation a project whose only signal is
# diffuse file text spreads its single point of weight across many divisions,
# so a genuine winner can legitimately score ~0.2. A stricter threshold was
# tried at 0.30 and threw away real classifications ("Vulnerability and Shocks
# Survey", clearly agricultural from its file text, scored 0.29). Uncertainty is
# better expressed by the `confidence` column, which the report carries, than by
# refusing to answer.
MIN_PRIMARY_SCORE = 0.10


def _build_matcher():
    """
    Build ONE master regex over the whole lexicon, plus a term -> divisions index.

    Two reasons this is a single alternation rather than ~700 separate patterns:

    * Speed. One pass over the text instead of one pass per term. Scanning 700
      patterns across a 60k-character PDF took ~6.7s per project, i.e. ~55min
      for the full archive; a single pass is roughly an order of magnitude
      cheaper.

    * Correctness. Alternation is ordered, so listing the longest terms first
      makes the longest match win at each position. "health insurance" then
      scores division 65 (Insurance) only, instead of also scoring division 86
      (Human health) for the "health" substring hiding inside it.

    Matching tolerates a regular plural on the final word - the lexicon says
    "financial service" but the corpus says "Access to Financial Services", and
    a strict boundary match silently missed it.
    """
    index = {}
    for term, code, weight in lexicon.all_terms():
        index.setdefault(term.lower(), []).append((code, weight))

    # longest first => longest match wins
    terms = sorted(index, key=len, reverse=True)
    master = re.compile(
        r"(?<!\w)(" + "|".join(re.escape(t) for t in terms) + r")(?:e?s)?(?!\w)",
        re.I)
    return master, index


_MASTER, _TERM_INDEX = _build_matcher()

_stop_re = re.compile(
    r"(?<!\w)(" + "|".join(re.escape(s) for s in sorted(lexicon.STOPTERMS, key=len, reverse=True)) + r")(?!\w)",
    re.I)


def _strip_stopterms(text):
    return _stop_re.sub(" ", text or "")


class Classification:
    """Result of classifying one document."""

    __slots__ = ("primary", "primary_score", "secondary", "secondary_score",
                 "confidence", "evidence", "scores", "basis")

    def __init__(self, primary=None, primary_score=0.0, secondary=None,
                 secondary_score=0.0, confidence=0.0, evidence="", scores=None,
                 basis="METADATA"):
        self.primary = primary
        self.primary_score = primary_score
        self.secondary = secondary
        self.secondary_score = secondary_score
        self.confidence = confidence
        self.evidence = evidence
        self.scores = scores or {}
        self.basis = basis

    @property
    def primary_name(self):
        d = DIVISIONS.get(self.primary)
        return d.full_name if d else None

    @property
    def secondary_name(self):
        d = DIVISIONS.get(self.secondary)
        return d.full_name if d else None

    @property
    def primary_section(self):
        d = DIVISIONS.get(self.primary)
        return d.section if d else None

    @property
    def primary_section_name(self):
        d = DIVISIONS.get(self.primary)
        return d.section_title if d else None

    @property
    def secondary_section(self):
        d = DIVISIONS.get(self.secondary)
        return d.section if d else None

    def __repr__(self):
        return (f"<Classification {self.primary} score={self.primary_score:.1f} "
                f"conf={self.confidence:.2f}>")


def classify(fields, basis="METADATA"):
    """
    Classify a document given a dict of {field_name: text}.

    Field names should be keys of FIELD_WEIGHTS; unknown fields get weight 1.
    Returns a Classification.
    """
    scores = defaultdict(float)
    hits = defaultdict(lambda: defaultdict(float))

    for field, text in fields.items():
        if not text:
            continue
        fw = FIELD_WEIGHTS.get(field, 1.0)
        clean = _strip_stopterms(text)

        # Count every lexicon term in this field in a single pass.
        counts = defaultdict(int)
        for m in _MASTER.finditer(clean):
            counts[m.group(1).lower()] += 1

        # Score this field on its own first.
        field_scores = defaultdict(float)
        field_hits = defaultdict(lambda: defaultdict(float))
        for term, n in counts.items():
            for code, tw in _TERM_INDEX[term]:
                contribution = tw * min(n, OCCURRENCE_CAP)
                field_scores[code] += contribution
                field_hits[code][term] += contribution

        # Normalise the field to a distribution, then apply its weight. This is
        # what stops a long PDF from outvoting the title - see module docstring.
        total = sum(field_scores.values())
        if not total:
            continue
        for code, raw in field_scores.items():
            scores[code] += fw * (raw / total)
            for term, thits in field_hits[code].items():
                hits[code][term] += fw * (thits / total)

    if not scores:
        return Classification(basis=basis)

    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    primary, primary_score = ranked[0]

    if primary_score < MIN_PRIMARY_SCORE:
        return Classification(scores=dict(scores), basis=basis)

    secondary = secondary_score = None
    if len(ranked) > 1 and ranked[1][1] >= primary_score * SECONDARY_MIN_RATIO:
        secondary, secondary_score = ranked[1]

    total = sum(scores.values())
    confidence = primary_score / total if total else 0.0

    top_terms = sorted(hits[primary].items(), key=lambda kv: -kv[1])[:6]
    evidence = ", ".join(f"{t}({v:.2f})" for t, v in top_terms)

    return Classification(
        primary=primary,
        primary_score=primary_score,
        secondary=secondary,
        secondary_score=secondary_score or 0.0,
        confidence=confidence,
        evidence=evidence,
        scores=dict(scores),
        basis=basis,
    )


def classify_project(title, description, keywords, file_names, file_text):
    """Classify a project as the sum of its metadata and its files."""
    basis = "METADATA+FILES" if file_text else "METADATA"
    return classify({
        "title": title,
        "keywords": " ".join(keywords or []),
        "description": description,
        "file_names": " ".join(file_names or []),
        "file_text": file_text,
    }, basis=basis)


def classify_file(file_name, file_text, project_title=""):
    """
    Classify a single primary data file.

    The file's own content dominates. The project title is included at a
    reduced weight as context: a transcript that never names its domain still
    belongs to its project's subject.
    """
    return classify({
        "file_names": file_name,
        "file_text": file_text,
        "description": project_title,
    }, basis="METADATA+FILES" if file_text else "METADATA")
