
import asyncio
import logging
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from tavily import TavilyClient

from backend.config import settings

logger = logging.getLogger(__name__)


OFFICIAL_MANUFACTURER_DOMAINS = {
    "atlascopco.com",
    "elgi.com",
    "ingersollrand.com",
    "kaeser.com",
    "sullair.com",
    "gardnerdenver.com",
    "hitachiglobalairpower.com",
    "daikin.com",
    "mitsubishielectric.com",
    "lg.com",
    "carrier.com",
    "trane.com",
    "johnsoncontrols.com",
    "york.com",
    "daikinapplied.com",
    "bluestarindia.com",
    "voltas.com",
    "dunham-bush.com",
    "smardt.com",
}


IRRELEVANT_TERMS = {
    "ecfr",
    "noise emission standards",
    "government regulation",
}


class SearchError(Exception):
    """Raised when the web search service fails."""


def classify_source(url: str) -> str:
    """Identify domains in the known manufacturer list."""

    try:
        hostname = urlparse(url).hostname

        if not hostname:
            return "third_party"

        hostname = hostname.lower().removeprefix("www.")

        for domain in OFFICIAL_MANUFACTURER_DOMAINS:
            if hostname == domain or hostname.endswith("." + domain):
                return "known_manufacturer_domain"

        return "third_party"

    except Exception:
        return "third_party"


def assess_relevance(
    result: Dict[str, Any],
    error_code: Optional[str],
    equipment_type: str,
    equipment_model: Optional[str] = None,
) -> str:
    """Assign a preliminary relevance label without deleting results."""

    title = result.get("title", "").lower()
    content = result.get("content", "").lower()
    url = result.get("url", "").lower()

    combined_text = f"{title} {content} {url}"

    if any(term in combined_text for term in IRRELEVANT_TERMS):
        return "irrelevant"

    normalized_text = re.sub(r"[^a-z0-9]+", " ", combined_text)

    has_error_code = False
    if error_code:
        normalized_code = re.sub(
            r"[^a-z0-9]+", " ", error_code.lower()
        ).strip()
        has_error_code = normalized_code in normalized_text

    equipment_words = [
        word.lower()
        for word in re.findall(r"[a-zA-Z]+", equipment_type)
        if len(word) > 2
    ]

    has_equipment_context = any(
        word in normalized_text for word in equipment_words
    )

    has_manual_context = any(
        term in normalized_text
        for term in (
            "manual",
            "technical documentation",
            "troubleshooting",
            "fault code",
            "error code",
            "alarm code",
            "compressor",
            "chiller",
            "service guide",
        )
    )

    if has_error_code and has_equipment_context:
        return "relevant"

    if has_error_code or has_equipment_context or has_manual_context:
        return "possibly_relevant"

    return "irrelevant"


def assess_model_match(
    result: Dict[str, Any],
    equipment_model: Optional[str],
) -> str:
    """Check whether a search result mentions the specific equipment model.

    Returns one of:
        'exact_match'  -- the model string appears in the content
        'series_match' -- a series prefix (letters before digits) matches
        'no_match'     -- model not mentioned
        'unknown'      -- no model was provided
    """

    if not equipment_model:
        return "unknown"

    title = result.get("title", "").lower()
    content = result.get("content", "").lower()
    raw_content = result.get("raw_content", "")
    if raw_content:
        content = f"{content} {raw_content.lower()}"
    url = result.get("url", "").lower()

    combined = f"{title} {content} {url}"
    model_lower = equipment_model.strip().lower()

    # Exact model match
    if model_lower in combined:
        return "exact_match"

    # Series match: extract the alphabetic prefix + first digit group
    series_match_pattern = re.match(
        r"([a-zA-Z]+)\s*(\d+)", equipment_model
    )
    if series_match_pattern:
        series_prefix = series_match_pattern.group(1).lower()
        # Check if the series prefix appears near digits in the text
        series_pattern = re.compile(
            rf"\b{re.escape(series_prefix)}\s*\d", re.IGNORECASE
        )
        if series_pattern.search(combined):
            return "series_match"

    return "no_match"


def classify_content_type(result: Dict[str, Any]) -> str:
    """Heuristic classification of a search result's content type."""

    title = result.get("title", "").lower()
    url = result.get("url", "").lower()
    content = result.get("content", "").lower()
    combined = f"{title} {url} {content}"

    if any(
        term in combined
        for term in (
            "service manual",
            "technical manual",
            "installation manual",
            "operator manual",
            "maintenance manual",
            ".pdf",
            "service guide",
            "user guide",
        )
    ):
        return "service_manual"

    if any(
        term in combined
        for term in (
            "troubleshooting guide",
            "fault code",
            "error code list",
            "diagnostic",
            "alarm code",
        )
    ):
        return "troubleshooting_guide"

    if any(
        term in combined
        for term in ("forum", "community", "reddit", "quora", "discussion")
    ):
        return "forum_post"

    if any(
        term in combined
        for term in ("product", "brochure", "feature", "buy", "price")
    ):
        return "marketing"

    return "general"


def should_trigger_search(
    error_code: Optional[str],
    symptoms: List[str],
    equipment_model: Optional[str],
) -> bool:
    """Determine if enough diagnostic information has been collected
    to justify a web search.

    Rules (from approved plan):
    - Search when an error code is available.
    - Search when at least two meaningful symptoms are collected.
    - Search when one detailed symptom + equipment model is known.
    - Do NOT search when only equipment type is known.
    """

    if error_code:
        return True

    meaningful_symptoms = [
        s for s in symptoms if len(s.strip()) > 5
    ]

    if len(meaningful_symptoms) >= 2:
        return True

    if equipment_model and len(meaningful_symptoms) >= 1:
        return True

    return False


def build_search_key(
    equipment_type: str,
    equipment_model: Optional[str],
    error_code: Optional[str],
    symptoms: List[str],
) -> str:
    """Build a deduplication key for search queries.

    Includes a hash of sorted symptoms so the same combination
    is not re-searched within the same session.
    """

    symptoms_part = "|".join(
        sorted(s.strip().lower() for s in symptoms if s.strip())
    )

    return (
        f"{equipment_type.lower()}|"
        f"{(equipment_model or 'unknown').strip().lower()}|"
        f"{(error_code or 'none').strip().lower()}|"
        f"{symptoms_part}"
    )


class TavilySearchClient:

    def __init__(self):
        self.api_key = settings.TAVILY_API_KEY
        self.client = None

        if self.api_key:
            self.client = TavilyClient(api_key=self.api_key)

    async def search_error_code(
        self,
        equipment_type: str,
        equipment_model: Optional[str],
        error_code: str,
    ) -> List[Dict[str, Any]]:

        if not self.client:
            raise SearchError("Tavily API key is not configured.")

        if equipment_model:
            query = (
                f'"{error_code}" "{equipment_model}" '
                f'"{equipment_type}" error code manual'
            )
        else:
            query = (
                f'"{error_code}" "{equipment_type}" '
                "error code manufacturer manual"
            )

        return await self._execute_search(
            query=query,
            error_code=error_code,
            equipment_type=equipment_type,
            equipment_model=equipment_model,
        )

    async def search_symptoms(
        self,
        equipment_type: str,
        equipment_model: Optional[str],
        symptoms: List[str],
    ) -> List[Dict[str, Any]]:
        """Search for technical sources based on reported symptoms."""

        if not self.client:
            raise SearchError("Tavily API key is not configured.")

        # Use the top 2-3 symptoms for the query
        symptom_terms = " ".join(
            f'"{s.strip()}"' for s in symptoms[:3] if s.strip()
        )

        if equipment_model:
            query = (
                f'{symptom_terms} "{equipment_model}" '
                f'"{equipment_type}" troubleshooting'
            )
        else:
            query = (
                f'{symptom_terms} "{equipment_type}" '
                "troubleshooting causes"
            )

        return await self._execute_search(
            query=query,
            error_code=None,
            equipment_type=equipment_type,
            equipment_model=equipment_model,
        )

    async def extract_content(
        self,
        urls: List[str],
    ) -> Dict[str, str]:
        """Retrieve full page content from selected URLs using
        Tavily extract. Falls back gracefully if extract is unavailable.

        Returns a dict mapping URL -> extracted content text.
        """

        if not self.client or not urls:
            return {}

        try:
            response = await asyncio.to_thread(
                self.client.extract,
                urls=urls[:3],
            )

            extracted = {}

            for result in response.get("results", []):
                url = result.get("url", "")
                raw = result.get("raw_content", "")

                if url and raw:
                    # Limit content length to avoid excessive token usage
                    extracted[url] = raw[:8000]

            logger.info(
                "Tavily extract completed: %d/%d URLs returned content.",
                len(extracted),
                len(urls),
            )

            return extracted

        except Exception as exc:
            logger.warning(
                "Tavily extract failed (%s). "
                "Continuing with search snippets only.",
                type(exc).__name__,
            )

            return {}

    async def _execute_search(
        self,
        query: str,
        error_code: Optional[str],
        equipment_type: str,
        equipment_model: Optional[str],
    ) -> List[Dict[str, Any]]:
        """Run a Tavily search query with include_raw_content as fallback."""

        try:
            response = await asyncio.to_thread(
                self.client.search,
                query=query,
                search_depth="advanced",
                max_results=10,
                include_answer=False,
                include_raw_content=True,
            )

            results = []

            for result in response.get("results", []):
                url = result.get("url", "")

                entry = {
                    "title": result.get("title", ""),
                    "url": url,
                    "content": result.get("content", ""),
                    "raw_content": result.get("raw_content", ""),
                    "source_classification": classify_source(url),
                    "relevance": assess_relevance(
                        result,
                        error_code,
                        equipment_type,
                        equipment_model,
                    ),
                    "model_match": assess_model_match(
                        result,
                        equipment_model,
                    ),
                    "content_type": classify_content_type(result),
                    "verified_official": False,
                }

                results.append(entry)

            # Order results by preliminary relevance.
            relevance_order = {
                "relevant": 0,
                "possibly_relevant": 1,
                "irrelevant": 2,
            }

            model_match_order = {
                "exact_match": 0,
                "series_match": 1,
                "unknown": 2,
                "no_match": 3,
            }

            results.sort(
                key=lambda item: (
                    relevance_order.get(item["relevance"], 2),
                    model_match_order.get(item["model_match"], 3),
                    item["source_classification"]
                    != "known_manufacturer_domain",
                )
            )

            logger.info(
                "Tavily search completed: %d results received. "
                "Relevant: %d, possibly relevant: %d, irrelevant: %d.",
                len(results),
                sum(r["relevance"] == "relevant" for r in results),
                sum(r["relevance"] == "possibly_relevant" for r in results),
                sum(r["relevance"] == "irrelevant" for r in results),
            )

            return results

        except Exception as exc:
            logger.error(
                "Tavily search failed: %s",
                type(exc).__name__,
            )

            raise SearchError(
                "Unable to retrieve technical search results."
            ) from exc
