import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from openai import OpenAI

INSTRUCTIONS = """Research the public market or economic context requested in the question.
Search for public geography, dates and indicators only. Do not search for any private sales figures,
company records, customer names or identifiers in the question. Prefer primary official releases
for quantitative claims. Report the observation period, unit, and the publication date when relevant.
Do not infer causes for internal sales. Cite each material finding. Reply in the question's language."""


@dataclass
class WebResearch:
    text: str
    sources: tuple[str, ...]

    def link_references(self, text: str) -> str:
        def link(match: re.Match) -> str:
            number = int(match[1])
            if 1 <= number <= len(self.sources):
                return f"{match[0]}(<{self.sources[number - 1]}>)"
            return match[0]

        return re.sub(r"\[([1-9][0-9]{0,2})\](?!\()", link, text)


def _valid_url(url: str) -> bool:
    if not url or any(char.isspace() or char in "<>" for char in url):
        return False
    try:
        parsed = urlsplit(url)
        return parsed.scheme in {"https", "http"} and bool(parsed.hostname) and not parsed.username
    except ValueError:
        return False


def search_public_context(client: OpenAI, model: str, question: str) -> WebResearch | None:
    response = client.with_options(timeout=60).responses.create(
        model=model,
        reasoning={"effort": "low"},
        instructions=INSTRUCTIONS,
        input=question,
        tools=[{"type": "web_search", "search_context_size": "medium"}],
        tool_choice="required",
        max_tool_calls=3,
        max_output_tokens=4000,
        store=False,
    )
    if not any(
        item.type == "web_search_call" and item.status == "completed" for item in response.output
    ):
        return None

    sources: dict[str, int] = {}
    plain = []
    for item in response.output:
        if item.type != "message":
            continue
        for content in item.content:
            if content.type != "output_text":
                continue
            marks = {}
            for annotation in content.annotations:
                if annotation.type != "url_citation" or not _valid_url(annotation.url):
                    continue
                if not 0 <= annotation.start_index < annotation.end_index <= len(content.text):
                    continue
                number = sources.setdefault(annotation.url, len(sources) + 1)
                marks.setdefault(annotation.end_index, set()).add(number)
            plain.append(_insert_references(content.text, marks))

    if not sources:
        return None
    return WebResearch("\n\n".join(plain), tuple(sources))


def _insert_references(text: str, marks: dict[int, set[int]]) -> str:
    for end, numbers in sorted(marks.items(), reverse=True):
        refs = " ".join(f"[{number}]" for number in sorted(numbers))
        text = f"{text[:end]} {refs}{text[end:]}"
    return text
