# AI Job Search & Auto-Apply

**Author:** Rahul Singh
**Version:** 0.5.0
**Python:** >= 3.10

AI-powered cold email outreach and job application automation platform.
Crafts personalized recruiter emails using static templates, validates
quality before dispatch, attaches your PDF resume, tracks outreach
history to prevent duplicate sends, and scrapes recruiter emails from
LinkedIn by scrolling your browser automatically.

---

## Table of Contents

1. [Prerequisites](#-prerequisites)
2. [Run the App](#-run-the-app)
3. [First-Time Setup Walkthrough](#-first-time-setup-walkthrough)
4. [Dashboard Tabs Guide](#-dashboard-tabs-guide)
5. [LinkedIn Scraper — Full Flow](#-linkedin-scraper--full-flow)
6. [System Architecture](#-system-architecture)
7. [Project Structure](#-project-structure)
8. [Configuration Files](#-configuration-files)
9. [Dependencies](#-dependencies)
10. [Reliability & Safety](#-reliability--safety)

---

## ✅ Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | >= 3.10 | [python.org/downloads](https://www.python.org/downloads/) |
| Git Bash / WSL | any | Required to run `.sh` launcher on Windows |
| Any browser | any | Edge, Chrome, Firefox, or Brave — for LinkedIn scraper |
| Gmail App Password | 16 chars | Required for SMTP sending |

> The LinkedIn scraper works with **any browser** — Edge, Chrome,
> Firefox, or Brave. It detects whichever browser is currently open.
> If none is open, it launches your system default browser.

---

## 🚀 Run the App

### Option A — Shell Launcher (Recommended)

```bash
cd /path/to/AI-Job-Search-Auto-Apply
bash run/main_runner.sh
```

The launcher auto-detects Python, installs dependencies, and starts
Streamlit. Open your browser at `http://localhost:8501`.

Press `Ctrl+C` to stop. The launcher runs cleanup automatically.

---

### Option B — Manual Python

```bash
pip install .
python -m streamlit run app.py
```

---

### Option C — CLI Batch Mode (headless, no UI)

```bash
python bin/main.py
```

---

### Run Tests

```bash
pytest tests/test_all_requirements.py -v
```

---

## 🗺️ First-Time Setup Walkthrough

### 1. Get a Gmail App Password

The app sends emails via Gmail SMTP using a 16-character App Password.

1. Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
2. Select app: **Mail** → device: **Windows Computer**
3. Click **Generate** — copy the 16-character password
4. Paste it into the **Gmail App Password** field in the sidebar

> Your password is never stored to disk. It lives only in the Streamlit
> session for the duration of the app run.

---

### 2. Upload Your Resume

1. Open **Tab 1 — Chat & Auto-Email**
2. Click **Upload Resume** → select your PDF, DOCX, or TXT resume
3. The app extracts your candidate profile automatically via regex
   (name, role, skills, projects, education)
4. Review in **View Profile Details** tab
5. Edit anything incorrect in **Edit Profile Details** and click
   **Save Profile Changes**

---

### 3. Load Your Recipient Database

Supported formats: `.json`, `.csv`, `.xlsx`, `.txt`

- **Paste emails** — paste any text with email addresses into the
  **Add Email(s) / Paste Job Description Script** box and click
  **Extract & Add to Database**
- **Load a file** — click **Browse File** or type the path and click
  **Load Location**
- **Default** — `Email_Storage.json` in the project root is loaded
  automatically on startup if it exists

---

### 4. Choose an Email Template

- Use the **body_template** dropdown in the sidebar (`template1`–`template5`)
- Or click the template buttons above the body text area in Tab 1
- The body is auto-filled with your candidate profile details
- Edit the body text directly to customize further

---

### 5. Send Emails

1. Enter **Gmail Address** and **App Password** in the sidebar
2. Set the **Look-back** period (e.g. `1 month`) — recipients contacted
   within this window are automatically skipped
3. Click **🚀 Send Automatic Email**
4. Watch the live streaming progress — each email shows its status
5. `Email_Storage.json` is updated immediately after each successful send

---

### 6. Use the LinkedIn Scraper (Tab 5)

See the full flow in the [LinkedIn Scraper section](#-linkedin-scraper--full-flow) below.

---

## 🖥️ Dashboard Tabs Guide

### 💬 Tab 1 — Chat & Auto-Email

| Feature | Description |
|---|---|
| Resume Upload | PDF/DOCX/TXT → auto-extracts candidate profile via regex |
| Profile Editor | View and edit name, role, skills, projects |
| Database Loader | Browse, load, or paste recipient emails |
| Export | Download database as CSV, Excel, TXT, or JSON |
| Template Switcher | 5 templates, dynamically filled with profile data |
| Send Button | Template-based sending with live streaming progress |

### 🔍 Tab 2 — Subject, Body & Email Inspector

| Feature | Description |
|---|---|
| Subject Validator | Checks length and quality of subject line |
| Body Validator | Checks greeting, closing, and candidate signature |
| Sender & Receiver | View configured sender and loaded recipient list |

### 🗄️ Tab 3 — Database Manager

| Feature | Description |
|---|---|
| Modify Contact | Change email address or last-contacted date |
| Delete Contacts | Single, multi-select deletion with confirmation |
| Database Table | Full paginated view of all contacts |

### 🌐 Tab 4 — Domain-Wise Email Viewer

| Feature | Description |
|---|---|
| Metrics | Total emails, domains, contacted, pending counts |
| Search | Filter by full email, username, or domain name |
| Domain Export | Download any domain's contacts as CSV |
| Bulk Delete | Delete all contacts under a domain (with confirmation) |

### 🔗 Tab 5 — LinkedIn Scraper

| Feature | Description |
|---|---|
| Job Search | Open LinkedIn job search in your browser for specific titles |
| Scraper Settings | Configure scroll speed, delay, streak limit, OCR language |
| Resource Settings | CPU/RAM thresholds and worker limits |
| Launch & Stop | Start/stop infinite scroll scraping with one click |
| Auto-Send | Sends every 10 emails found automatically via template |
| Live Log | Real-time metrics (Found / Sent / Failed) + scrolling log |

---

## 🔗 LinkedIn Scraper — Full Flow

### Phase 1 — Setup (manual)

```
Open Tab 5 → LinkedIn Scraper
    ↓
Fill in:
  - LinkedIn Feed URL (or job titles for job search)
  - Gmail address + App Password (sidebar)
  - Scraper settings (scroll speed, delay, etc.)
    ↓
[Optional] Enter job title(s) → click "🔍 Open Job Search in Browser"
    → tries Edge → Chrome → Firefox → Brave → OS default browser
    → LinkedIn job search URL opens in browser
    ↓
Log into LinkedIn manually in that browser
    ↓
Click "🚀 Launch Browser & Start Scraping"
```

---

### Phase 2 — Browser Detection & Launch

```
app.py detects which browser is open (pygetwindow)
    → matches window title against:
       edge / chrome / firefox / brave / opera
    ↓
If browser found → bring to foreground (window.activate())
If not found     → launch browser with LinkedIn URL
    ↓
OCR engine warms up in background (easyocr)
    ↓
One persistent SMTP session opened for entire scrape run
```

---

### Phase 3 — Infinite Scroll Loop (background thread)

```
while stop_event not set:
    ↓
    get_browser_window_region()
        → finds browser window position on screen
        → crops out browser chrome (top 80px)
    ↓
    capture_and_check(region)
        → mss takes screenshot of browser content area
        → quick pre-check: resize to 320x240, check contrast
        → if no text-like contrast → skip (no OCR needed)
    ↓
    If @ symbol potential detected:
        extract_emails_from_image(image)
            → easyocr reads all text in screenshot
            → regex finds email patterns
    ↓
    For each new email found:
        → add to pending_batch
        → put {event: found} in queue
    ↓
    If len(pending_batch) >= 10:
        → put {event: send_batch, emails: [...]} in queue
        → pending_batch reset to []
    ↓
    pyautogui.scroll(-scroll_amount)
        → physically scrolls browser on Windows desktop
    ↓
    time.sleep(scroll_delay_seconds)
```

---

### Phase 4 — Auto-Send on Every 10 Emails

```
send_batch event received in app.py:
    ↓
    Scraping pauses (thread still running, queue drains)
    ↓
    get_template_sequence(count=10)
        → picks template 1–5 randomly, no consecutive repeat
    ↓
    For each email in batch:
        infer_recipient_name(email)
        fill_template(template_index, profile)
        send_email(session=persistent_smtp, skip_lookback=True)
        ↓
        if sent → sync_database_update() → Email_Storage.json
    ↓
    Scraping resumes automatically
```

---

### Phase 5 — Stop & Cleanup

```
User clicks "🛑 Stop Scraping"
    ↓
stop_event.set() → loop exits after current scroll
    ↓
Remaining emails in pending_batch (< 10) are flushed and sent
    ↓
SMTP session closed
    ↓
All found emails saved to Email_Storage.json (with backup)
    ↓
Session summary shown: Found X | Sent Y | Failed Z
```

---

### What you see simultaneously

| On your Windows desktop | In the Streamlit app |
|---|---|
| Browser opens with LinkedIn URL | "Launching browser..." spinner |
| LinkedIn loads | "✅ Browser is ready. Starting scan..." |
| Browser scrolls down continuously | 🔍 Found / ✅ Sent / ❌ Failed metrics |
| Every ~10 emails, scrolling briefly pauses | "📤 Sending batch of 10 emails..." |
| Scrolling resumes automatically | "🔍 Resuming scrape..." |
| User clicks Stop → scrolling stops | "🏁 Stopped — saving to DB..." |

---

## 🏗️ System Architecture

```
User Interfaces
    ├── Streamlit Dashboard  (bin/app.py)   — 5 tabs
    └── CLI Script           (bin/main.py)

Configuration Layer  (data/config/)
    ├── candidate_profile.json
    ├── email_config.json
    ├── model_config.json
    ├── smtp_config.json
    ├── generic_email_names.json
    └── scraper_config.json

src/ Core Modules
    ├── config_loader.py              lru_cache JSON accessors
    ├── email_db_helper.py            contact DB read/write/backup
    ├── resource_manager.py           CPU/RAM adaptive workers
    ├── linkedin_scraper/
    │   ├── window_manager.py         any-browser detect/launch/focus
    │   ├── screenshot.py             mss screen capture (thread-safe)
    │   ├── ocr_extractor.py          easyocr email extraction
    │   └── scroller.py               infinite scroll + batch events
    ├── ai_email_writer/
    │   ├── generator.py              template orchestration
    │   ├── templates.py              template loader + substitution
    │   ├── resume_parser.py          PDF/DOCX/TXT → profile (regex)
    │   ├── validator.py              subject/body quality checks
    │   ├── formatter.py              final email formatting
    │   ├── profile.py                CandidateProfile dataclass
    │   └── recipient.py              Recipient dataclass
    └── email_sender/
        ├── batch.py                  parallel batch orchestrator
        ├── sender.py                 single-email send logic
        ├── smtp.py                   SMTP connection management
        ├── builder.py                MIMEMultipart message builder
        ├── attachments.py            PDF attachment handler
        ├── storage.py                email history persistence
        └── date_utils.py             lookback date calculations
```

---

## 📂 Project Structure

```
AI-Job-Search-Auto-Apply/
├── app.py                        # Root Streamlit launcher
├── pyproject.toml                # All dependencies (Python >=3.10)
├── README.md
│
├── bin/
│   ├── app.py                    # Streamlit dashboard (5 tabs)
│   └── main.py                   # CLI batch execution
│
├── run/
│   ├── main_runner.sh            # ← Main launcher (run this)
│   ├── colors_and_utils.sh       # ANSI colors + print helpers
│   ├── banner_and_cleanup.sh     # Project banner + cleanup
│   ├── python_env.sh             # Python interpreter detection
│   ├── deps_installer.sh         # pip dependency install
│   ├── ollama_setup.sh           # Ollama detect/install/model select
│   ├── config_updater.sh         # model_config.json update
│   └── streamlit_launcher.sh     # Streamlit app launch
│
├── data/
│   ├── config/
│   │   ├── candidate_profile.json
│   │   ├── email_config.json
│   │   ├── model_config.json
│   │   ├── smtp_config.json
│   │   ├── generic_email_names.json
│   │   └── scraper_config.json
│   └── template/
│       └── template1.txt … template5.txt
│
├── tests/
│   └── test_all_requirements.py
│
└── src/
    ├── config_loader.py
    ├── email_db_helper.py
    ├── resource_manager.py
    ├── linkedin_scraper/
    │   ├── __init__.py
    │   ├── window_manager.py
    │   ├── screenshot.py
    │   ├── ocr_extractor.py
    │   └── scroller.py
    ├── ai_email_writer/
    │   ├── __init__.py
    │   ├── generator.py
    │   ├── templates.py
    │   ├── resume_parser.py
    │   ├── validator.py
    │   ├── formatter.py
    │   ├── profile.py
    │   ├── recipient.py
    │   ├── model.py
    │   ├── prompts.py
    │   └── schemas.py
    └── email_sender/
        ├── __init__.py
        ├── batch.py
        ├── sender.py
        ├── smtp.py
        ├── builder.py
        ├── attachments.py
        ├── storage.py
        └── date_utils.py
```

---

## 🔧 Configuration Files

### `data/config/email_config.json`

```json
{
    "sender_email": "you@gmail.com",
    "subject": "AI Engineer | Data Scientist | 3+ Years Experience",
    "look_back": 1,
    "look_back_format": "months",
    "resume_filename": "YOUR_RESUME.pdf"
}
```

### `data/config/scraper_config.json`

All values are editable from the Tab 5 settings UI and saved automatically.

```json
{
    "linkedin": {
        "feed_url": "https://www.linkedin.com/feed/",
        "empty_streak_limit": 10,
        "scroll_amount": 3,
        "scroll_delay_seconds": 0.8,
        "post_load_wait_seconds": 1.0
    },
    "ocr": {
        "languages": ["en"],
        "use_gpu": false,
        "warm_up_on_start": true
    },
    "resource": {
        "max_worker_cap": 5,
        "cpu_overload_threshold": 80,
        "ram_per_worker_gb": 2.0,
        "min_workers": 2
    },
    "template": {
        "mode": "random",
        "fixed_template_index": null,
        "no_consecutive_repeat": true
    }
}
```

### `data/config/candidate_profile.json`

Auto-populated when you upload a resume. Also editable via Tab 1.

```json
{
    "name": "Rahul Singh",
    "current_role": "Data Scientist",
    "experience_summary": "3+ years in Data Science and AI",
    "technical_skills": ["Python", "SQL", "Machine Learning"],
    "projects": ["Project A", "Project B"],
    "education": "B.Tech Computer Science"
}
```

### `data/config/model_config.json`

```json
{
    "model_name": "deepseek-r1:1.5b",
    "llm_enabled": false,
    "temperature": 0.1
}
```

Set `"llm_enabled": false` (default) to use static templates only.

---

## 📦 Dependencies

Install all at once:

```bash
pip install .
```

| Package | Version | Purpose |
|---|---|---|
| streamlit | >=1.30.0 | Web dashboard UI (5 tabs) |
| pydantic | >=2.7.0 | Structured data validation |
| pandas | >=2.0.0 | Contact database manipulation |
| numpy | >=1.24.0 | Numerical utilities |
| openpyxl | >=3.1.0 | Excel (.xlsx) database support |
| pypdf | >=4.0.0 | PDF resume text extraction |
| python-docx | >=1.1.0 | DOCX resume text extraction |
| psutil | >=5.9.0 | CPU/RAM monitoring for adaptive workers |
| watchdog | >=3.0.0 | File system monitoring |
| mss | >=9.0.0 | Fast cross-platform screen capture |
| Pillow | >=10.0.0 | Image processing for screenshots |
| easyocr | >=1.7.0 | OCR engine for LinkedIn scraper |
| opencv-python-headless | >=4.8.0 | Image pre-processing for OCR |
| pyautogui | >=0.9.54 | Browser scroll simulation |
| pygetwindow | >=0.0.9 | Browser window detection (Windows) |
| torch | >=2.0.0 | Deep learning backend for EasyOCR |
| torchvision | >=0.15.0 | Vision utilities for EasyOCR |

**Dev only:**

| Package | Version | Purpose |
|---|---|---|
| pytest | >=7.0.0 | Unit and integration testing |
| ipykernel | >=6.29 | Jupyter notebook support |

---

## 🛡️ Reliability & Safety

- **No credential storage** — Gmail App Password lives only in the
  Streamlit session, never written to disk
- **RFC-compliant email validation** — invalid addresses rejected
  before sending
- **Versioned timestamped backups** — backup created before every
  database mutation
- **Lookback deduplication** — recipients contacted within the
  configured window are automatically skipped
- **Two-step deletion** — confirmation dialogs prevent accidental
  contact removal
- **Adaptive workers** — CPU/RAM-aware thread count prevents overload
  during parallel sending
- **Browser-agnostic scraper** — works with Edge, Chrome, Firefox,
  Brave, or any OS default browser; no Edge dependency
- **Smart scroll pre-check** — screenshots without `@` symbol contrast
  are skipped before running full OCR (10x faster)
- **Thread-safe screenshot** — fresh `mss` instance per capture call
  prevents cross-thread crashes on Windows
- **Atomic config writes** — all JSON saves use `.tmp` → `os.replace()`
  to prevent partial-write corruption
- **Persistent SMTP session** — one connection reused for entire
  LinkedIn scrape run (no reconnect overhead per email)

---

## 🔗 Links

- **Gmail App Passwords:** [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
- **Ollama Models:** [ollama.com/library](https://ollama.com/library)
- **Ollama Download:** [ollama.com/download](https://ollama.com/download)
