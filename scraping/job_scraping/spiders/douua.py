import json
import re
from typing import Sequence
from urllib.parse import quote, urlencode
import time

import scrapy
from scrapy import Selector, signals
from scrapy.http import Response

from config import (
    DOU_UA_BASE_URL,
    RawJobColumns,
    MAX_ITEMS_TO_SCRAPE,
    Scraper,
    PROGRESS_BAR_WIDTH,
    PROGRESS_LOG_STEPS,
)
from logger import logger


class DouUaSpider(scrapy.Spider):
    name = "dou_ua"
    allowed_domains = ["dou.ua", "jobs.dou.ua"]
    limit = MAX_ITEMS_TO_SCRAPE[Scraper.DOU_UA]

    def __init__(self, category="Python", *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.seen_urls = set()
        self.scraped_count = 0
        self.expected_total = None
        self.bad_statuses = set()
        self.start_time = time.time()
        self.category = category
        self.query_string = urlencode({"category": category}, quote_via=quote)
        self.start_url = f"{DOU_UA_BASE_URL}?{self.query_string}"
        self.start_urls = [self.start_url]

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        crawler.signals.connect(
            spider.log_bad_status, signal=signals.response_received
        )
        return spider

    def log_bad_status(self, response: Response) -> None:
        # Scrapy drops non-2xx responses silently, so log them here
        if response.status == 200:
            return
        self.bad_statuses.add(response.status)
        logger.warning(f"⚠️ {response.status} {response.url}")

    def get_error_names(self) -> list[str]:
        # Failures with no response (timeout, connection lost, DNS):
        # Scrapy counts them in its stats, e.g. "TimeoutError"
        crawler = getattr(self, "crawler", None)
        if crawler is None:
            return []
        prefix = "downloader/exception_type_count/"
        return sorted(
            key.removeprefix(prefix).rsplit(".", 1)[-1]
            for key in crawler.stats.get_stats()
            if key.startswith(prefix)
        )

    @staticmethod
    def get_jobs_data(response: Response) -> Sequence[Selector]:
        try:
            data = json.loads(response.text)
            html = data.get("html", "")

            sel = Selector(text=html)
            return sel.css("li.l-vacancy")
        except json.JSONDecodeError:
            return response.css("li.l-vacancy")

    @staticmethod
    def clean_text(text: str | None) -> str:
        if not text:
            return ""
        # Normalize NBSP symbols, spaces
        return re.sub(r"[\s\xa0]+", " ", text).strip()

    @staticmethod
    def get_total_jobs(response: Response) -> int | None:
        # Header example: "153 jobs  in the Python category"
        header = response.css("div.b-vacancies-head h1::text").get()
        match = re.search(r"\d[\d\s\xa0]*", header or "")
        if not match:
            return None
        # Remove spaces inside big numbers: "1 234" -> 1234
        return int(re.sub(r"\D", "", match.group()))

    def set_expected_total(self, response: Response) -> None:
        total = self.get_total_jobs(response)
        if total is None:
            logger.warning(
                "⚠️ Total DOU jobs not found, ETA uses jobs found so far"
            )
            return
        self.expected_total = min(total, self.limit)
        logger.info(f"Expected DOU jobs: ~{self.expected_total}")

    def log_progress(self) -> None:
        # Best guess of all jobs to scrape: header count or jobs found so far
        estimated_total = self.expected_total or len(self.seen_urls)
        log_every = max(estimated_total // PROGRESS_LOG_STEPS, 1)
        if self.scraped_count % log_every != 0:
            return
        percent = min(self.scraped_count * 100 // max(estimated_total, 1), 100)
        filled = percent * PROGRESS_BAR_WIDTH // 100
        bar = "#" * filled + "-" * (PROGRESS_BAR_WIDTH - filled)
        avg_per_job = (time.time() - self.start_time) / self.scraped_count
        jobs_left = max(estimated_total - self.scraped_count, 0)
        time_left = jobs_left * avg_per_job
        logger.info(
            f"📊 Scraped {self.scraped_count}/{estimated_total} jobs "
            f"[{bar}] {percent}%, "
            f"{avg_per_job:.2f}s/job, ~{time_left:.0f}s left"
        )

    def parse(self, response):
        try:
            # Only the first page has the header with the total
            if not response.meta.get("csrf_token"):
                self.set_expected_total(response)

            jobs = self.get_jobs_data(response)
            for job in jobs:
                if len(self.seen_urls) >= self.limit:
                    return
                job_url = job.css("a.vt::attr(href)").get()
                title = job.css("a.vt::text").get()
                company_name = job.css("a.company::text").get()

                if job_url in self.seen_urls:
                    continue
                self.seen_urls.add(job_url)

                yield response.follow(
                    job_url,
                    callback=self.parse_job_details,
                    meta={"title": title, "company_name": company_name},
                )

            # simulate clicking button through a request
            csrf_token = response.meta.get("csrf_token")

            # if the first request, get the csrf token from the response
            if not csrf_token:
                payload = response.text
                match = re.search(
                    r'window\.CSRF_TOKEN\s*=\s*["\']([^"\']+)["\'];', payload
                )
                if match:
                    csrf_token = match.group(1)

            if csrf_token and len(self.seen_urls) < self.limit:
                formdata = {
                    "csrfmiddlewaretoken": csrf_token,
                    "count": str(len(self.seen_urls)),
                }

                if self.category:
                    formdata["category"] = self.category

                yield scrapy.FormRequest(
                    url=(
                        "https://jobs.dou.ua/vacancies/xhr-load/"
                        f"?{self.query_string}"
                    ),
                    formdata=formdata,
                    headers={
                        "X-Requested-With": "XMLHttpRequest",
                        "Referer": self.start_url,
                    },
                    meta={"csrf_token": csrf_token},
                    callback=self.parse,
                )

        except Exception as e:
            logger.error(f"Error extracting job: {e}")

    def parse_job_details(self, response):
        title = response.meta.get("title", "No title")
        company_name = response.meta.get("company_name", "No company")

        description = response.css(
            "div.b-typo.vacancy-section p::text"
        ).getall()
        ul_items = response.css(
            "div.b-typo.vacancy-section ul li::text"
        ).getall()

        raw_description = " ".join(description + ul_items)
        location = response.css("span.place.bi.bi-geo-alt-fill::text").get()
        date_posted = response.css("div.date::text").get()

        self.scraped_count += 1
        self.log_progress()

        yield {
            RawJobColumns.TITLE: self.clean_text(title),
            RawJobColumns.COMPANY_NAME: self.clean_text(company_name),
            RawJobColumns.DESCRIPTION: self.clean_text(raw_description),
            RawJobColumns.LOCATION: self.clean_text(location),
            RawJobColumns.DATE_POSTED: self.clean_text(date_posted),
            RawJobColumns.URL: response.url,
        }

    def closed(self, reason):
        logger.info(f"Total DOU jobs scraped: {self.scraped_count}")
        if self.scraped_count == 0:
            causes = [str(code) for code in sorted(self.bad_statuses)]
            causes += self.get_error_names()
            if causes:
                cause = f"got {', '.join(causes)}"
            else:
                cause = "no bad responses, the page layout may have changed"
            logger.error(f"{self.category}: 0 jobs scraped ({cause})")
        total_time = time.time() - self.start_time
        avg_per_job = (
            total_time / self.scraped_count if self.scraped_count else 0
        )
        logger.info(f"Total Time    : {total_time:.2f}s")
        logger.info(f"Avg/Job Time  : {avg_per_job:.2f}s")
