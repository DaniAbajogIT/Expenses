import csv
import sys
from pathlib import Path

from showConceptRules import conceptWithoutReference, normalizeConcept


def loadCategoryReference(path=None, connection=None):
    if connection is not None and path is None:
        return connection.execute(
            "SELECT category, description FROM concept_categories "
            "WHERE category != '' "
            "ORDER BY lower(category), lower(description)").fetchall()
    if path is None:
        raise ValueError("Select a ConceptsCategory file or database.")
    path = path or (
        Path(getattr(
            sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
        / "lib" / "data" / "categoryReference.tsv")
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file, delimiter="\t"))
    if not rows or rows[0] != ["Category", "Concept"]:
        raise ValueError("The category reference has an invalid header.")
    if any(len(row) != 2 or not normalizeConcept(row[0]) or not normalizeConcept(row[1]) for row in rows[1:]):
        raise ValueError("The category reference contains an invalid row.")
    return [(row[0].strip(), row[1].strip()) for row in rows[1:]]


def referenceIndex(rows):
    index = {}
    for category, concept in rows:
        index.setdefault(normalizeConcept(concept), set()).add(category)
    return index


def referenceMatches(description, index):
    texts = {
        normalizeConcept(description),
        normalizeConcept(conceptWithoutReference(description)),
    }
    exact = set().union(*(
        index[text] for text in texts if text in index), set())
    if exact: return exact
    matches = [
        (len(concept), categories)
        for concept, categories in index.items()
        for text in texts
        if len(concept) >= 4 and f" {concept} " in f" {text} "]
    if not matches: return set()
    longest = max(length for length, _ in matches)
    return set().union(*(categories for length, categories in matches if length == longest))


