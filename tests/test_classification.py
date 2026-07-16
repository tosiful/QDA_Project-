"""
tests/test_classification.py
Student: 23135689

Tests for the Part 2 rules that the grade actually depends on: the ISIC Rev. 5
taxonomy, the PROJECT_TYPE cascade, the deduplication identity, and the
classifier behaviours that were wrong in the first version and had to be fixed.

Run with:
    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from classification import filetypes, lexicon
from classification.classifier import classify, classify_project
from classification.isic import DIVISIONS, SECTIONS
from classification.merge import doi_family, normalise_doi
from classification.project_type import derive_project_type
from classification.tags import normalise_tag, split_compound, tags_for_project


class TestIsicTaxonomy(unittest.TestCase):
    """The taxonomy must be ISIC Rev. 5, not Rev. 4."""

    def test_shape_is_rev5(self):
        # Rev. 5 = 22 sections / 87 divisions. Rev. 4 = 21 / 88.
        self.assertEqual(len(SECTIONS), 22)
        self.assertEqual(len(DIVISIONS), 87)

    def test_rev5_specific_sections_exist(self):
        # Section V only exists from Rev. 5 onwards.
        self.assertIn("V", SECTIONS)
        self.assertEqual(DIVISIONS["99"].section, "V")

    def test_unused_division_codes_absent(self):
        # UNSD leaves these codes unused in Rev. 5.
        for code in ("04", "34", "40", "44", "45", "48", "54", "57", "67", "76", "83", "89"):
            self.assertNotIn(code, DIVISIONS, f"{code} should not be a Rev.5 division")

    def test_full_name_is_code_plus_title(self):
        self.assertEqual(DIVISIONS["85"].full_name, "85 Education")
        self.assertEqual(DIVISIONS["85"].section, "Q")


class TestLexicon(unittest.TestCase):

    def test_every_lexicon_code_is_a_real_division(self):
        self.assertEqual(set(lexicon.LEXICON) - set(DIVISIONS), set())

    def test_all_divisions_are_reachable(self):
        """No division may be unclassifiable by construction."""
        self.assertEqual(set(DIVISIONS) - set(lexicon.LEXICON), set())

    def test_stopterms_are_not_scorable(self):
        """Corpus-wide words must not be able to vote for a division."""
        for term, _code, _w in lexicon.all_terms():
            self.assertNotIn(term, lexicon.STOPTERMS)


class TestProjectTypeCascade(unittest.TestCase):
    """The professor's slide 23 rule, applied strictly in order."""

    def test_qda_extension_wins(self):
        self.assertEqual(derive_project_type(["qdpx"]), "QDA_PROJECT")
        self.assertEqual(derive_project_type(["pdf", "sav", "nvp"]), "QDA_PROJECT")

    def test_primary_data_makes_qd_project(self):
        self.assertEqual(derive_project_type(["pdf"]), "QD_PROJECT")
        self.assertEqual(derive_project_type(["sav", "docx"]), "QD_PROJECT")
        self.assertEqual(derive_project_type(["mp3"]), "QD_PROJECT")

    def test_other_valid_data_makes_other_project(self):
        self.assertEqual(derive_project_type(["sav", "xml", "json"]), "OTHER_PROJECT")
        self.assertEqual(derive_project_type(["zip"]), "OTHER_PROJECT")

    def test_nothing_derivable_is_not_a_project(self):
        self.assertEqual(derive_project_type([]), "NOT_A_PROJECT")
        self.assertEqual(derive_project_type(["unknown"]), "NOT_A_PROJECT")
        # This is the real Sikt case: a login-walled placeholder row.
        self.assertEqual(derive_project_type(["unknown", "unknown"]), "NOT_A_PROJECT")

    def test_cascade_is_ordered_not_a_vote(self):
        """One QDA file beats any number of primary/other files."""
        self.assertEqual(
            derive_project_type(["pdf"] * 50 + ["sav"] * 50 + ["mx24"]),
            "QDA_PROJECT")


class TestFileTypeRegistry(unittest.TestCase):

    def test_refi_standard_is_qda(self):
        self.assertTrue(filetypes.is_qda("qdpx"))
        self.assertTrue(filetypes.is_qda(".QDPX"))   # normalisation

    def test_categories(self):
        self.assertEqual(filetypes.category("nvp"), "QDA")
        self.assertEqual(filetypes.category("pdf"), "PRIMARY")
        self.assertEqual(filetypes.category("sav"), "OTHER")
        self.assertEqual(filetypes.category("unknown"), "UNKNOWN")
        self.assertEqual(filetypes.category(None), "UNKNOWN")

    def test_qda_and_primary_sets_do_not_overlap(self):
        self.assertEqual(filetypes.QDA_EXTENSIONS & filetypes.PRIMARY_EXTENSIONS, set())
        self.assertEqual(filetypes.QDA_EXTENSIONS & filetypes.OTHER_DATA_EXTENSIONS, set())


class TestDeduplicationIdentity(unittest.TestCase):
    """
    Regression tests for the dedup rule.

    Deduplicating by title would have destroyed 86 real IHSN projects that share
    a generic title but are separate per-country studies. Identity is the DOI
    version family instead.
    """

    def test_normalise_doi_strips_resolver(self):
        self.assertEqual(normalise_doi("https://doi.org/10.18712/NSD-NSD3314-V1"),
                         "10.18712/nsd-nsd3314-v1")

    def test_version_family_groups_versions_of_one_study(self):
        f1, v1 = doi_family("https://doi.org/10.18712/nsd-nsd3314-v1")
        f2, v2 = doi_family("https://doi.org/10.18712/nsd-nsd3314-v2")
        self.assertEqual(f1, f2)          # same study
        self.assertEqual((v1, v2), (1, 2))  # different versions

    def test_substudies_are_not_the_same_family(self):
        """NSD0639-1 and NSD0639-7 are different studies, not duplicates."""
        f1, _ = doi_family("https://doi.org/10.18712/nsd-nsd0639-1-v2")
        f7, _ = doi_family("https://doi.org/10.18712/nsd-nsd0639-7-v2")
        self.assertNotEqual(f1, f7)

    def test_doi_without_version(self):
        self.assertEqual(doi_family("10.1234/abc"), ("10.1234/abc", 0))


class TestClassifier(unittest.TestCase):

    def test_title_drives_an_obvious_case(self):
        c = classify_project("School Conditions Survey 2016",
                             "Classroom quality, teachers and pupil enrolment.",
                             ["education"], [], "")
        self.assertEqual(c.primary, "85")
        self.assertGreater(c.confidence, 0.5)

    def test_plural_forms_match(self):
        """
        Regression: the lexicon says "financial service" but the corpus says
        "Access to Financial Services". Strict boundaries missed it entirely.
        """
        c = classify({"title": "Access to Financial Services 2016"})
        self.assertEqual(c.primary, "64")

    def test_longest_term_wins(self):
        """
        Regression: "health insurance" must score Insurance (65), not also
        Human health (86) via the "health" substring.
        """
        c = classify({"title": "Health insurance coverage"})
        self.assertEqual(c.primary, "65")

    def test_field_normalisation_stops_long_text_outvoting_title(self):
        """
        Regression, the important one. A water-sector project whose
        questionnaire contains a long education module must stay classified as
        water, not education.

        Before per-field normalisation this returned Education, because raw term
        counts let the PDF outvote the title.
        """
        education_module = ("school pupil teacher classroom curriculum enrolment "
                            "literacy schooling " * 60)
        c = classify_project("Water Sector 2013",
                             "", [], [], education_module)
        self.assertEqual(c.primary, "36", f"got {c.primary_name}")

    def test_stopterms_do_not_decide(self):
        """A document of pure corpus boilerplate must not get a class."""
        c = classify({"title": "Survey data report study questionnaire household"})
        self.assertIsNone(c.primary)

    def test_funder_names_do_not_classify_as_extraterritorial(self):
        """
        Regression: the funder is not the topic.

        A UNHCR-funded survey about distributing shelter materials to refugees
        is social work (88), not "activities of extraterritorial organizations"
        (99). Scoring organisation names made 99 the 3rd most common IHSN class
        with 42 projects, every one of them wrong.
        """
        c = classify_project(
            "Post-Distribution Monitoring of Shelter Materials 2022",
            "UNHCR and World Bank monitoring of humanitarian assistance and "
            "food aid distributed to refugee households.",
            [], [], "")
        self.assertNotEqual(c.primary, "99")
        self.assertEqual(c.primary, "88")

    def test_organisation_names_are_stripped_entirely(self):
        """A document naming only funders must not be classifiable at all."""
        c = classify({"title": "World Bank UNICEF United Nations UNHCR OECD"})
        self.assertIsNone(c.primary)

    def test_empty_input_is_unclassified_not_guessed(self):
        c = classify({"title": "", "file_text": ""})
        self.assertIsNone(c.primary)
        self.assertEqual(c.confidence, 0.0)

    def test_secondary_class_recorded_when_second_theme_is_strong(self):
        c = classify_project(
            "Education and Health Facility Survey",
            "Schools and clinics: pupils, teachers, patients, nurses, immunization.",
            [], [], "")
        self.assertIn(c.primary, ("85", "86"))
        self.assertIn(c.secondary, ("85", "86"))
        self.assertNotEqual(c.primary, c.secondary)

    def test_basis_records_whether_files_were_used(self):
        self.assertEqual(classify_project("x", "", [], [], "").basis, "METADATA")
        self.assertEqual(
            classify_project("x", "", [], [], "some file text").basis,
            "METADATA+FILES")


class TestTags(unittest.TestCase):

    def test_compound_keyword_is_split(self):
        """
        Part 1 stored keywords verbatim, leaving compound strings in one row.
        Part 2 is where they get split.
        """
        self.assertEqual(
            split_compound("interlanguage pragmatics, EFL learners, scoping review"),
            ["interlanguage pragmatics", "EFL learners", "scoping review"])

    def test_normalise_tag(self):
        self.assertEqual(normalise_tag("  Focus Group!! "), "focus-group")
        self.assertEqual(normalise_tag("the"), "")      # stop tag
        self.assertEqual(normalise_tag(""), "")

    def test_tags_include_isic_and_method_and_filetype(self):
        pairs = tags_for_project(
            "Qualitative interview study of teachers",
            "Focus group discussions in schools.",
            ["education, teaching"], ["pdf", "unknown"], "85")
        tags = dict(pairs)
        self.assertIn("isic-85", tags)
        # Tags are a lowercase search vocabulary, so the ISIC section letter is
        # lowercased too: "Q" -> "isic-section-q".
        self.assertIn("isic-section-q", tags)
        self.assertIn("qualitative", tags)
        self.assertIn("focus-group", tags)
        self.assertIn("filetype-pdf", tags)
        self.assertNotIn("filetype-unknown", tags)
        # compound keyword split
        self.assertIn("education", tags)
        self.assertIn("teaching", tags)

    def test_tags_are_deduplicated(self):
        pairs = tags_for_project("Education", "education", ["education"], [], "85")
        tags = [t for t, _ in pairs]
        self.assertEqual(len(tags), len(set(tags)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
