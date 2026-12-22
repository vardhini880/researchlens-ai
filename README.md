# ResearchLens AI

**ResearchLens AI** is a beginner-friendly web application built with **HTML, CSS, JavaScript, Python Flask, PyMuPDF, and the Google Gemini API** to turn multiple research paper PDFs into structured summaries, comparison tables, research gap insights, and downloadable reports.

---

## Features

- **Multi-PDF Upload & Text Extraction:** Drag & drop multiple `.pdf` papers and extract text + metadata using **PyMuPDF (`fitz`)**.
- **AI Paper Summarization:** Generates concise summaries, key contributions, methodology, datasets, results, limitations, and keywords via **Google Gemini API**.
- **Clearly Labeled Demo Mode:** Works right out of the box **with zero API key required**! Ships with 4 sample research papers and 5 cross-paper research gaps, and still extracts real text with PyMuPDF for any PDF you upload.
- **Comparison Table Page:** Search, filter by category/year, sort, toggle visible columns, and export to **CSV**.
- **Research Gaps Page:** Displays prioritized cross-paper research gaps with confidence scores, suggested directions, evidence notes, and clickable references to supporting papers.
- **Downloadable Reports:** Export your complete analysis as **PDF**, **HTML**, **Markdown (`.md`)**, or **CSV**.
- **Modern Responsive UI:** Dark navy sidebar, clean white cards, purple/blue accents, inline SVG icons, and mobile-ready layout.

---

## Windows Setup & Run Instructions (Beginner-Friendly)

### 1. Prerequisites
- **Python 3.10 or newer** installed from [python.org](https://www.python.org/downloads/)  
  *(Make sure to check **"Add Python to PATH"** during installation.)*

### 2. Open PowerShell in the Project Folder
Open the project directory (`ResearchLens AI`), right-click inside the folder, and select **Open in Terminal** (or `cd` into it):

```powershell
cd C:\Users\ASUS\madhav
```

### 3. Create & Activate a Virtual Environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

> **Tip:** If PowerShell shows an execution policy error, run:
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```
> Then run `.venv\Scripts\Activate.ps1` again.  
> *(Or if using Command Prompt `cmd.exe`, run `.venv\Scripts\activate.bat`.)*

### 4. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 5. (Optional) Configure Your Gemini API Key

ResearchLens AI runs immediately in **Demo Mode** without any API key.  
To enable **Live Gemini AI** analysis:

1. Get a free API key from **Google AI Studio**: [https://aistudio.google.com/apikey](https://aistudio.google.com/apikey)
2. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Open `.env` in Notepad or VS Code and replace `your_gemini_api_key_here` with your real key:
   ```env
   GEMINI_API_KEY=AIza...your_actual_key...
   GEMINI_MODEL=gemini-2.5-flash
   ```

> **Security Note:** Never commit your `.env` file to GitHub. It is already listed in `.gitignore`.

### 6. Run the Application Locally

```powershell
python app.py
```

Open your browser and go to:

```
http://127.0.0.1:5000
```

### 7. (Optional) Use a Custom Local URL (`http://researchlens-ai.local:5000`)

Browsers cannot use spaces in URLs (typing `researchlens ai` runs a web search). To open your local app using a friendly name on this PC:

1. Open **PowerShell as Administrator**.
2. Run:
   ```powershell
   Add-Content -Path C:\Windows\System32\drivers\etc\hosts -Value "`n127.0.0.1 researchlens-ai.local"
   ```
3. Run `ipconfig /flushdns`.
4. Open **`http://researchlens-ai.local:5000`** in your browser.

> To make **ResearchLens AI** appear when anyone searches Google, deploy the app publicly (e.g., Render, Railway, or Google Cloud Run) and connect a custom domain.

---

## Project Structure

```text
├── app.py                   # Main Flask app (page routes, API endpoints, exports)
├── config.py                # Environment configuration & Demo Mode detection
├── services/
│   ├── pdf_extractor.py     # PyMuPDF PDF text & metadata extraction
│   ├── ai_analyzer.py       # Gemini API integration + local heuristic fallback
│   ├── demo_data.py         # Sample dataset for Demo Mode
│   ├── storage.py           # Simple JSON workspace persistence (no DB needed)
│   └── report_generator.py  # PDF, HTML, Markdown, and CSV report generators
├── templates/               # Jinja2 HTML templates (Dashboard, Upload, Comparison, Gaps, Detail)
├── static/
│   ├── css/styles.css       # Modern dark-navy sidebar & white card design system
│   └── js/app.js            # Uploader, filtering, modals, toasts, API calls
├── uploads/                 # Uploaded PDFs (ignored by Git)
├── data/                    # Saved workspace JSON (ignored by Git)
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Troubleshooting

- **Port 5000 already in use:** Change `PORT=5050` in `.env` and restart `python app.py`.
- **Scanned image PDF shows little text:** PyMuPDF extracts selectable text. Scanned image-only PDFs require OCR before uploading.
- **Want to reset back to sample data?** Click **Load Sample** on the Dashboard or **Load Sample Papers** on the Upload page.
