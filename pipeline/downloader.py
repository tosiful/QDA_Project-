"""
pipeline/downloader.py
Downloads project files and classifies failures using professor's enum values.
Student: 23135689
"""

import os
import time
import requests
from requests.exceptions import ConnectionError, Timeout, TooManyRedirects, RequestException

# Files larger than 500 MB are skipped as FAILED_TOO_LARGE
MAX_FILE_SIZE_BYTES = 500 * 1024 * 1024

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; QDArchive-Seeder/1.0; "
        "FAU-Student-23135689; +https://oss.cs.fau.de)"
    )
}


def download_file(url, dest_path, session=None, retries=2, delay=3):
    """
    Download a file from url and save to dest_path.

    Returns a dict:
        {
            "status":    one of the DOWNLOAD_RESULT enum values,
            "file_name": basename of dest_path,
            "file_type": lowercase extension without the dot,
            "size":      bytes written (0 on failure),
        }
    """
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    file_name = os.path.basename(dest_path)
    file_type = os.path.splitext(file_name)[1].lstrip(".").lower() or "bin"

    http = session or requests.Session()

    for attempt in range(retries + 1):
        try:
            # HEAD request first to check size and auth
            head = http.head(url, headers=HEADERS, timeout=15, allow_redirects=True)

            content_length = int(head.headers.get("Content-Length", 0))
            if content_length > MAX_FILE_SIZE_BYTES:
                return {"status": "FAILED_TOO_LARGE",    "file_name": file_name, "file_type": file_type, "size": 0}

            if head.status_code in (401, 403):
                return {"status": "FAILED_LOGIN_REQUIRED",      "file_name": file_name, "file_type": file_type, "size": 0}

            if head.status_code in (404, 410) or head.status_code >= 500:
                return {"status": "FAILED_SERVER_UNRESPONSIVE", "file_name": file_name, "file_type": file_type, "size": 0}

            # Stream the actual download
            resp = http.get(url, headers=HEADERS, timeout=60, stream=True)
            resp.raise_for_status()

            total = 0
            with open(dest_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=65536):
                    if chunk:
                        f.write(chunk)
                        total += len(chunk)
                        if total > MAX_FILE_SIZE_BYTES:
                            f.close()
                            os.remove(dest_path)
                            return {"status": "FAILED_TOO_LARGE", "file_name": file_name, "file_type": file_type, "size": 0}

            return {"status": "SUCCEEDED", "file_name": file_name, "file_type": file_type, "size": total}

        except (ConnectionError, Timeout, TooManyRedirects):
            if attempt < retries:
                time.sleep(delay * (attempt + 1))
                continue
            return {"status": "FAILED_SERVER_UNRESPONSIVE", "file_name": file_name, "file_type": file_type, "size": 0}

        except RequestException as exc:
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            if status_code in (401, 403):
                return {"status": "FAILED_LOGIN_REQUIRED",      "file_name": file_name, "file_type": file_type, "size": 0}
            return {"status": "FAILED_SERVER_UNRESPONSIVE", "file_name": file_name, "file_type": file_type, "size": 0}

    return {"status": "FAILED_SERVER_UNRESPONSIVE", "file_name": file_name, "file_type": file_type, "size": 0}
