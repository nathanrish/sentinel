"""The daily files of the CVE List and EPSS, kept on disk once downloaded."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from sentinel.ingestion.adapters import cve_list, epss
from sentinel.ingestion.domain import FetchError
from sentinel.ingestion.new_cves import MISSING, read_changes
from sentinel.intelligence.new_cves import DAY

_DOWNLOADS_AT_ONCE = 4


class Archives:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def records_path(self, day: date) -> Path:
        return self._directory / f"cve-changes-{day}.zip"

    def scores_path(self, day: date) -> Path:
        return self._directory / f"epss-{day}.csv.gz"

    def download(self, first: date, last: date, fetch: Callable[[str], bytes]) -> list[str]:
        """Get the files of these days that are not on disk. Return the URLs that do not exist."""
        self._directory.mkdir(parents=True, exist_ok=True)
        days = [first + number * DAY for number in range((last - first).days + 1)]
        wanted = [(self.records_path(day), cve_list.changes_url(day)) for day in days]
        wanted += [(self.scores_path(day), epss.file_url(day)) for day in days]

        def get(item: tuple[Path, str]) -> str | None:
            path, url = item
            try:
                content = fetch(url)
            except FetchError as error:
                if error.status in MISSING:
                    return url
                raise
            # A file under its final name is always complete.
            partial = path.with_suffix(".partial")
            partial.write_bytes(content)
            partial.rename(path)
            return None

        with ThreadPoolExecutor(_DOWNLOADS_AT_ONCE) as pool:
            missing = pool.map(get, (item for item in wanted if not item[0].exists()))
            return [url for url in missing if url]

    def records(self, day: date) -> dict[str, bytes] | None:
        """The records that changed on this day, as they were at its end. None if there is no archive."""
        path = self.records_path(day)
        return read_changes(path.read_bytes()) if path.exists() else None

    def scores(self, day: date) -> epss.ScoreFile | None:
        path = self.scores_path(day)
        return epss.parse_file(path.read_bytes()) if path.exists() else None
