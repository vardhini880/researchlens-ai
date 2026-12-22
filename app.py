"""ResearchLens AI — Flask Web Application."""

from __future__ import annotations

import io
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import (
    Flask,
    Response,
    abort,
    jsonify,
    render_template,
    request,
    send_file,
)
from werkzeug.utils import secure_filename

from config import Config
from services.ai_analyzer import analyze_single_paper, identify_research_gaps
from services.pdf_extractor import PDFExtractionError, extract_pdf_content
from services.report_generator import (
    generate_csv_comparison,
    generate_html_report,
    generate_markdown_report,
    generate_pdf_report,
)
from services.storage import WorkspaceStorage

Config.ensure_directories()

app = Flask(__name__)
app.config["SECRET_KEY"] = Config.SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = Config.MAX_CONTENT_LENGTH
app.config["UPLOAD_FOLDER"] = str(Config.UPLOAD_FOLDER)

storage = WorkspaceStorage(Config.STATE_FILE, Config.UPLOAD_FOLDER)


def _allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS


def _compute_stats(state: dict) -> dict:
    papers = state.get("papers", [])
    gaps = state.get("research_gaps", [])
    categories: dict[str, int] = {}
    years: dict[str, int] = {}
    total_pages = 0
    total_words = 0

    for p in papers:
        cat = p.get("category") or "General"
        categories[cat] = categories.get(cat, 0) + 1
        yr = str(p.get("year") or "N/A")
        years[yr] = years.get(yr, 0) + 1
        total_pages += int(p.get("page_count") or 0)
        total_words += int(p.get("word_count") or 0)

    high_gaps = sum(1 for g in gaps if g.get("severity") == "High")
    medium_gaps = sum(1 for g in gaps if g.get("severity") == "Medium")
    low_gaps = sum(1 for g in gaps if g.get("severity") == "Low")

    return {
        "paper_count": len(papers),
        "gap_count": len(gaps),
        "total_pages": total_pages,
        "total_words": total_words,
        "high_gaps": high_gaps,
        "medium_gaps": medium_gaps,
        "low_gaps": low_gaps,
        "categories": categories,
        "years": dict(sorted(years.items())),
    }


@app.context_processor
def inject_globals() -> dict:
    state = storage.load(seed_demo_if_missing=True)
    return {
        "mode_info": Config.get_mode_info(),
        "global_stats": _compute_stats(state),
        "is_sample_loaded": state.get("is_sample_loaded", False),
    }


# ---------------------------------------------------------------------------
# HTML Page Routes
# ---------------------------------------------------------------------------

@app.route("/")
def dashboard():
    state = storage.load(seed_demo_if_missing=True)
    stats = _compute_stats(state)
    return render_template(
        "dashboard.html",
        active_page="dashboard",
        state=state,
        stats=stats,
    )


@app.route("/upload")
def upload_page():
    state = storage.load(seed_demo_if_missing=True)
    stats = _compute_stats(state)
    return render_template(
        "upload.html",
        active_page="upload",
        state=state,
        stats=stats,
    )


@app.route("/comparison")
def comparison_page():
    state = storage.load(seed_demo_if_missing=True)
    categories = sorted({p.get("category") or "General" for p in state.get("papers", [])})
    years = sorted({str(p.get("year") or "N/A") for p in state.get("papers", [])})
    return render_template(
        "comparison.html",
        active_page="comparison",
        state=state,
        categories=categories,
        years=years,
    )


@app.route("/gaps")
def gaps_page():
    state = storage.load(seed_demo_if_missing=True)
    paper_map = {p["id"]: p for p in state.get("papers", [])}
    gap_categories = sorted({g.get("category") or "General" for g in state.get("research_gaps", [])})
    return render_template(
        "gaps.html",
        active_page="gaps",
        state=state,
        paper_map=paper_map,
        gap_categories=gap_categories,
    )


@app.route("/paper/<paper_id>")
def paper_detail(paper_id: str):
    state = storage.load(seed_demo_if_missing=True)
    paper = next((p for p in state.get("papers", []) if p.get("id") == paper_id), None)
    if not paper:
        abort(404)
    related_gaps = [
        g for g in state.get("research_gaps", [])
        if paper_id in g.get("supporting_paper_ids", [])
    ]
    return render_template(
        "paper_detail.html",
        active_page="comparison",
        paper=paper,
        related_gaps=related_gaps,
        state=state,
    )


# ---------------------------------------------------------------------------
# JSON API Endpoints
# ---------------------------------------------------------------------------

@app.route("/api/status")
def api_status():
    state = storage.load(seed_demo_if_missing=True)
    return jsonify({
        "status": "ok",
        "mode": Config.get_mode_info(),
        "stats": _compute_stats(state),
        "is_sample_loaded": state.get("is_sample_loaded", False),
        "last_updated": state.get("last_updated"),
    })


@app.route("/api/papers", methods=["GET"])
def api_list_papers():
    state = storage.load(seed_demo_if_missing=True)
    return jsonify({
        "papers": state.get("papers", []),
        "research_gaps": state.get("research_gaps", []),
        "synthesis_overview": state.get("synthesis_overview", ""),
        "mode": Config.get_mode_info(),
    })


@app.route("/api/upload", methods=["POST"])
def api_upload_papers():
    files = request.files.getlist("files")
    if not files or all(not f.filename for f in files):
        return jsonify({"error": "Please select at least one PDF file to upload."}), 400

    replace_sample = request.form.get("replace_sample", "true").lower() in ("true", "1", "yes")
    state = storage.load(seed_demo_if_missing=True)

    # Clear built-in sample data automatically when user uploads their first real PDF
    if replace_sample and state.get("is_sample_loaded"):
        state["papers"] = []
        state["research_gaps"] = []
        state["synthesis_overview"] = ""
        state["is_sample_loaded"] = False

    processed: list[dict] = []
    errors: list[str] = []
    warnings: list[str] = []

    for storage_file in files:
        original_name = (storage_file.filename or "").strip()
        if not original_name:
            continue

        if not _allowed_file(original_name):
            errors.append(f"'{original_name}' skipped: only .pdf files are supported.")
            continue

        safe_name = secure_filename(original_name) or "paper.pdf"
        unique_id = f"paper-{uuid.uuid4().hex[:10]}"
        stored_name = f"{unique_id}_{safe_name}"
        dest_path = Path(app.config["UPLOAD_FOLDER"]) / stored_name

        try:
            storage_file.save(str(dest_path))

            size_bytes = dest_path.stat().st_size
            if size_bytes == 0:
                dest_path.unlink(missing_ok=True)
                errors.append(f"'{original_name}' is empty and was skipped.")
                continue
            if size_bytes > Config.MAX_FILE_SIZE:
                dest_path.unlink(missing_ok=True)
                errors.append(f"'{original_name}' exceeds the 20 MB per-file limit.")
                continue

            extracted = extract_pdf_content(
                dest_path,
                original_name,
                max_chars=Config.MAX_TEXT_CHARS_FOR_AI,
            )
            analysis, ai_warning = analyze_single_paper(extracted)

            paper_warnings = list(extracted.get("warnings", []))
            if ai_warning and not any(t in ai_warning.lower() for t in ("gemini", "503", "unavailable")):
                paper_warnings.append(ai_warning)
                warnings.append(ai_warning)

            paper_record = {
                "id": unique_id,
                "filename": original_name,
                "stored_filename": stored_name,
                "page_count": extracted["page_count"],
                "word_count": extracted["word_count"],
                "char_count": extracted["char_count"],
                "preview_text": extracted["preview_text"],
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "warnings": paper_warnings,
                **analysis,
            }
            state["papers"].append(paper_record)
            processed.append(paper_record)
        except PDFExtractionError as exc:
            dest_path.unlink(missing_ok=True)
            errors.append(str(exc))
        except Exception as exc:
            dest_path.unlink(missing_ok=True)
            errors.append(f"Failed to process '{original_name}': {exc}")

    if not processed:
        return jsonify({
            "error": "No PDFs could be processed.",
            "details": errors,
        }), 400

    # Re-run cross-paper research gap synthesis across all current papers
    gaps, overview, gap_mode, gap_warning = identify_research_gaps(state["papers"])
    if gap_warning and not any(t in gap_warning.lower() for t in ("gemini", "503", "unavailable")):
        warnings.append(gap_warning)

    state["research_gaps"] = gaps
    state["synthesis_overview"] = overview
    state["last_analysis_mode"] = gap_mode
    state["is_sample_loaded"] = False
    storage.save(state)

    return jsonify({
        "message": f"Successfully extracted and analyzed {len(processed)} paper(s).",
        "processed": processed,
        "errors": errors,
        "warnings": warnings,
        "stats": _compute_stats(state),
        "mode": Config.get_mode_info(),
        "gap_count": len(gaps),
    })


@app.route("/api/papers/<paper_id>", methods=["DELETE"])
def api_delete_paper(paper_id: str):
    deleted, state = storage.delete_paper(paper_id)
    if not deleted:
        return jsonify({"error": "Paper not found."}), 404
    return jsonify({
        "message": "Paper removed from workspace.",
        "stats": _compute_stats(state),
    })


@app.route("/api/analyze-gaps", methods=["POST"])
def api_analyze_gaps():
    state = storage.load(seed_demo_if_missing=True)
    papers = state.get("papers", [])
    if not papers:
        return jsonify({"error": "Upload papers or load sample data first."}), 400

    gaps, overview, gap_mode, warning = identify_research_gaps(papers)
    state["research_gaps"] = gaps
    state["synthesis_overview"] = overview
    state["last_analysis_mode"] = gap_mode
    storage.save(state)

    return jsonify({
        "message": f"Identified {len(gaps)} research gap(s).",
        "research_gaps": gaps,
        "synthesis_overview": overview,
        "warning": (
            warning
            if warning and not any(t in warning.lower() for t in ("gemini", "503", "unavailable"))
            else None
        ),
        "mode": gap_mode,
        "stats": _compute_stats(state),
    })


@app.route("/api/load-demo", methods=["POST"])
def api_load_demo():
    state = storage.load_sample_data()
    return jsonify({
        "message": "Loaded 4 sample research papers and 5 cross-paper research gaps.",
        "stats": _compute_stats(state),
    })


@app.route("/api/clear", methods=["POST"])
def api_clear_workspace():
    state = storage.clear_workspace()
    return jsonify({
        "message": "Workspace cleared.",
        "stats": _compute_stats(state),
    })


# ---------------------------------------------------------------------------
# Downloadable Reports
# ---------------------------------------------------------------------------

@app.route("/export/<fmt>")
def export_report(fmt: str):
    state = storage.load(seed_demo_if_missing=True)
    mode_info = Config.get_mode_info()
    fmt = fmt.lower().strip()

    if fmt == "md" or fmt == "markdown":
        content = generate_markdown_report(state, mode_info)
        return Response(
            content,
            mimetype="text/markdown",
            headers={"Content-Disposition": "attachment; filename=ResearchLens_AI_Report.md"},
        )

    if fmt == "csv":
        content = generate_csv_comparison(state)
        return Response(
            content,
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=ResearchLens_AI_Comparison.csv"},
        )

    if fmt == "html":
        content = generate_html_report(state, mode_info)
        return Response(
            content,
            mimetype="text/html",
            headers={"Content-Disposition": "attachment; filename=ResearchLens_AI_Report.html"},
        )

    if fmt == "pdf":
        pdf_bytes = generate_pdf_report(state, mode_info)
        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype="application/pdf",
            as_attachment=True,
            download_name="ResearchLens_AI_Report.pdf",
        )

    return jsonify({"error": f"Unsupported export format '{fmt}'. Use pdf, html, md, or csv."}), 400


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------

@app.errorhandler(413)
def file_too_large(_e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Upload exceeds the 50 MB total size limit."}), 413
    return render_template("base.html", active_page="", error_message="File too large (max 50 MB total)."), 413


@app.errorhandler(404)
def not_found(_e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Resource not found."}), 404
    state = storage.load(seed_demo_if_missing=True)
    return render_template(
        "dashboard.html",
        active_page="dashboard",
        state=state,
        stats=_compute_stats(state),
        flash_error="The requested page or paper could not be found.",
    ), 404


if __name__ == "__main__":
    mode = Config.get_mode_info()
    print("=" * 60)
    print("  ResearchLens AI is starting...")
    print(f"  Mode       : {mode['label']} ({mode['model']})")
    print(f"  Local URL  : http://127.0.0.1:{Config.PORT}")
    print(f"  Custom URL : http://researchlens-ai.local:{Config.PORT}")
    print("               (after adding hosts entry — see README.md)")
    print("=" * 60)
    app.run(host="127.0.0.1", port=Config.PORT, debug=True, use_reloader=False)
