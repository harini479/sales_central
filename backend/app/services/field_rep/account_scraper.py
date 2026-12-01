import asyncio
import logging
import re
from typing import Tuple, List, Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import httpx

try:
    import trafilatura
except ImportError:
    trafilatura = None

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

SPECIALTY_PATTERNS = {
    "OB-GYN & Maternity": re.compile(
        r"\b(obgyn|ob-gyn|obstetrics|gynecology|gynaecology|maternity|pcos)\b", re.I
    ),
    "Fertility & IVF": re.compile(
        r"\b(ivf|iui|fertility|infertility|embryology|reproductive)\b", re.I
    ),
    "Endocrinology": re.compile(
        r"\b(endocrinology|hormone|thyroid|diabetes)\b", re.I
    ),
    "Diagnostics & Pathology": re.compile(
        r"\b(diagnostic|pathology|ultrasound|sonography|blood test)\b", re.I
    ),
}

class PoliteAccountScraper:
    """
    Component 2: Polite public web scraper respecting robots.txt, rate-limit floor, and 5s timeout.
    """
    USER_AGENT = "SalesCentral-B2B-Enricher/1.0 (+https://salescentral.internal/bot)"

    def __init__(self, rate_limit_seconds: float = 2.0):
        self.rate_limit_seconds = rate_limit_seconds

    async def extract_specialties(self, website_url: Optional[str]) -> Tuple[List[str], bool]:
        if not website_url:
            return [], False

        parsed = urlparse(website_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return [], False

        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        rp = RobotFileParser()
        try:
            async with httpx.AsyncClient(timeout=2.5, headers={"User-Agent": self.USER_AGENT}) as client:
                r_resp = await client.get(robots_url)
                if r_resp.status_code == 200:
                    rp.parse(r_resp.text.splitlines())
                    if not rp.can_fetch(self.USER_AGENT, website_url):
                        logger.info("Blocked by robots.txt for %s", website_url)
                        return [], False

                if self.rate_limit_seconds > 0:
                    await asyncio.sleep(self.rate_limit_seconds)

                page_resp = await client.get(website_url, timeout=5.0, follow_redirects=True)
                if page_resp.status_code != 200:
                    return [], False

                clean_text = ""
                if trafilatura is not None:
                    clean_text = trafilatura.extract(page_resp.text) or ""
                if not clean_text:
                    soup = BeautifulSoup(page_resp.text, "html.parser")
                    clean_text = soup.get_text(" ", strip=True)

                matched = [
                    label for label, pattern in SPECIALTY_PATTERNS.items()
                    if pattern.search(clean_text)
                ]
                return matched, True
        except Exception as exc:
            logger.warning("Scraper graceful fallback for %s: %s", website_url, exc)
            return [], False
