"""EasyOCR singleton and parallel email extraction from images."""

import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
from PIL import Image

# easyocr is imported lazily — only when OCR is actually
# called. This prevents a crash at app startup when the
# package is not yet installed.
_easyocr = None
_READER = None
_LOCK = threading.Lock()

EMAIL_REGEX = re.compile(
    r"[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+"
    r"@[a-zA-Z0-9]"
    r"(?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9]"
    r"(?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+",
    re.IGNORECASE,
)


def _get_easyocr():
    """Lazy import of easyocr with a clear error message."""
    global _easyocr
    if _easyocr is None:
        try:
            import easyocr as _lib
            _easyocr = _lib
        except ImportError as exc:
            raise ImportError(
                "easyocr is not installed. "
                "Run: pip install easyocr"
            ) from exc
    return _easyocr


def _is_valid_email(email: str) -> bool:
    """Validate email has proper TLD (2+ alpha chars)."""
    tld = email.split(".")[-1]
    return len(tld) >= 2 and tld.isalpha()


def get_ocr_reader(ocr_cfg: dict):
    """
    Return singleton EasyOCR reader.
    Thread-safe. Loaded once, reused for all posts.
    """
    global _READER
    with _LOCK:
        if _READER is None:
            easyocr = _get_easyocr()
            languages = ocr_cfg.get("languages", ["en"])
            use_gpu = ocr_cfg.get("use_gpu", False)
            _READER = easyocr.Reader(
                languages,
                gpu=use_gpu,
                verbose=False,
            )
    return _READER


def warm_up_ocr(ocr_cfg: dict) -> None:
    """
    Pre-load EasyOCR model at app startup in background.
    Eliminates first-call delay during scraping.
    Silently skips if easyocr is not installed.
    """
    def _load():
        try:
            get_ocr_reader(ocr_cfg)
        except ImportError:
            pass

    thread = threading.Thread(target=_load, daemon=True)
    thread.start()


def extract_emails_from_image(
    image: Image.Image,
    ocr_cfg: dict,
) -> list:
    """
    Run EasyOCR on image and extract valid email addresses.
    Returns list of unique valid emails found.
    """
    reader = get_ocr_reader(ocr_cfg)
    img_array = np.array(image.convert("RGB"))

    results = reader.readtext(
        img_array,
        detail=0,
        paragraph=False,
    )

    full_text = " ".join(results)
    found = EMAIL_REGEX.findall(full_text)

    unique_emails: list = []
    seen: set = set()

    for email in found:
        clean = email.strip().lower()
        if clean not in seen and _is_valid_email(clean):
            seen.add(clean)
            unique_emails.append(clean)

    return unique_emails


def extract_emails_parallel(
    images: list,
    ocr_cfg: dict,
    workers: int = 2,
) -> list:
    """
    Run OCR on multiple screenshots simultaneously.
    Returns list of email lists, one per image.
    """
    results: list = [[] for _ in images]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        future_to_index = {
            pool.submit(
                extract_emails_from_image,
                image,
                ocr_cfg,
            ): index
            for index, image in enumerate(images)
        }

        for future in as_completed(future_to_index):
            index = future_to_index[future]
            try:
                results[index] = future.result()
            except Exception:
                results[index] = []

    return results
