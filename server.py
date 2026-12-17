from dotenv import load_dotenv
load_dotenv()
from typing import Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from parser import fetch_linkedin_post, parse_file
from agent import generate_replicated_post

app = FastAPI(title="LinkedIn Post Replication Agent")


@app.get("/")
def index():
    return FileResponse("index.html")


@app.post("/api/generate")
async def generate(
    reference_posts: str = Form(""),
    mode: str = Form("gemini"),
    notes: str = Form(""),
    reference_url: str = Form(""),
    voice: str = Form("match"),
    hook_style: str = Form("match"),
    template_style: str = Form("dashboard_launch"),
    file: Optional[UploadFile] = File(None),
):
    if not reference_url.strip() and not reference_posts.strip():
        raise HTTPException(
            status_code=400,
            detail="Enter reference post text or provide a LinkedIn post URL.",
        )

    parts = []
    reference_text = reference_posts.strip()
    if reference_url.strip():
        try:
            fetched_post = fetch_linkedin_post(reference_url.strip())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        reference_text = (
            f"{reference_text}\n\n---\n\n{fetched_post}"
            if reference_text
            else fetched_post
        )
        parts.append(f"[Reference URL: {reference_url.strip()}]\n{fetched_post}")

    if file and file.filename:
        raw_bytes = await file.read()
        if raw_bytes:
            parsed = parse_file(file.filename, raw_bytes)
            parts.append(f"[File: {file.filename}]\n{parsed}")

    if notes.strip():
        parts.append(f"[Notes]\n{notes.strip()}")

    if not parts:
        raise HTTPException(status_code=400, detail="Upload a file or enter notes to generate a post.")

    combined_source = "\n\n".join(parts)

    try:
        generated = generate_replicated_post(
            reference_posts=reference_text,
            source_data=combined_source,
            mode=mode,
            voice=voice,
            hook_style=hook_style,
            template_style=template_style,
        )
        return {
            "parsed_data": combined_source,
            "post": generated["post"],
            "generated_post": generated["post"],
            "image_prompt": generated["image_prompt"],
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))