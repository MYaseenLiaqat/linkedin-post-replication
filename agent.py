import json
import os
import re
import time

import requests


ENGR_WAQAS_PROFILE = (
    "BRAND PROFILE — ENGR. WAQAS AHMED:\n"
    "- Principal Trainer at Learn With Engr. Waqas with 14+ years of EPC planning "
    "experience and 6,000+ students trained across oil & gas, construction, "
    "airports, MEP, pipelines, and shutdowns.\n"
    "- Practical, mentor-like, plain-English voice focused on real Primavera P6 "
    "schedules and XER files; EVMS (SPI/CPI/SV/CV); CPM and float; delay analysis; "
    "and AI workflows with Claude, Artifacts, Excel automation, PLEXXEL, and Power BI.\n"
    "- Core message: AI speeds up analysis and reporting, but engineering judgment "
    "stays with the Planning Engineer.\n"
    "- End with #LearnWithEngrWaqas and 5–7 relevant niche hashtags, such as "
    "#PrimaveraP6, #ProjectControls, #PlanningEngineer, #ClaudeAI, "
    "#ScheduleAnalysis, #EVMS, and #ConstructionPlanning. Do not force irrelevant tags."
)

TEMPLATE_GUIDANCE = {
    "dashboard_launch": (
        "POST FORMAT: Open with a specific planner pain point, promise what a tool "
        "can do with a P6/XER upload, list outputs with emoji-led bullets, then use "
        "a keyword-comment CTA such as: Write \"AI + P6\" in the comments.\n"
        "VISUAL FORMAT: Create a polished dark-navy (#0B132B) SaaS analytics "
        "dashboard poster, not a stock photo. Show cyan and emerald S-curves, "
        "resource histograms, donut charts, KPI cards, and a clear 5-step workflow "
        "strip. Use crisp hierarchy and restrained glow; keep any interface labels "
        "short and legible, with no garbled text."
    ),
    "layered_breakdown": (
        "POST FORMAT: Start with a defensible contrarian opening, then explain the "
        "idea as a clean numbered/layered vertical breakdown using 'Layer → one-line "
        "insight' for each section. End with a short takeaway and save/repost CTA.\n"
        "VISUAL FORMAT: Create a clean off-white editorial architecture diagram "
        "about the post topic, with a bold sans-serif title, rounded white cards, "
        "thin colored borders, flat vector icons, and clear arrowed bullets. Keep "
        "the hierarchy airy and precise, with no photographic stock imagery."
    ),
    "build_in_public": (
        "POST FORMAT: Open with a real milestone, support it with concrete numbers "
        "or audit proof found in SOURCE DATA, then share a practical roadmap and "
        "genuine acknowledgment/team spirit. Never invent results or metrics.\n"
        "VISUAL FORMAT: Create a realistic over-the-shoulder desktop screenshot "
        "perspective of the post's project-controls work: a dense, color-coded "
        "Primavera-style Gantt schedule or project analytics view on a monitor, "
        "with readable schedule structure and natural office lighting. Show a "
        "believable working desk and authentic, focused atmosphere, not a staged "
        "stock-photo pose."
    ),
    "tutorial_promo": (
        "POST FORMAT: Give the post a clear tutorial title, introduce a 'What will "
        "you learn?' bullet list with specific practical lessons, and close with a "
        "direct watch/register CTA. Keep the promise accurate to SOURCE DATA.\n"
        "VISUAL FORMAT: Create a clean desktop interface preview showing relevant "
        "Excel/Power Query or Primavera P6 data-modeling tables. Use crisp columns, "
        "sharp readable structure, realistic desktop framing, balanced neutral "
        "colors with restrained blue accents, and no fabricated text-heavy overlays."
    ),
}


def _local_offline_synthesis(reference_posts: str, source_data: str) -> str:
    """Offline fallback that clones the reference post's structure using parsed records without external APIs."""
    ref_lines = [line.strip() for line in reference_posts.strip().splitlines() if line.strip()]
    hook_line = ref_lines[0] if ref_lines else "Most operations teams think scaling requires hiring more headcount."
    cta_line = (
        ref_lines[-1]
        if len(ref_lines) > 1 and ref_lines[-1].endswith("?")
        else "What repetitive workflow is your team still handling manually?"
    )

    # Strip [File: ...] header and [Notes] footer before parsing the JSON array
    body_only = re.sub(r"^\[File:.*?\]\s*", "", source_data.strip())
    body_only = re.split(r"\n\s*\[Notes\]", body_only)[0].strip()

    records = []
    try:
        records = json.loads(body_only)
    except Exception:
        records = []

    has_records = bool(records)
    notes_match = re.search(r"\[Notes\]\s*(.*)", source_data, flags=re.DOTALL)
    notes_text = notes_match.group(1).strip().lower() if notes_match else ""
    if records and notes_text:
        keywords = [word for word in notes_text.split() if len(word) >= 4]
        if keywords:
            records = [
                record for record in records
                if any(keyword in json.dumps(record).lower() for keyword in keywords)
            ]

    bullets = []
    if records and isinstance(records[0], dict):
        top = records[0]
        proof_line = f"Recently, we helped {top.get('client', 'a client')} achieve this: {top.get('result', '')}."
        items = [(k, v) for k, v in top.items() if k != "client" and v]
        for idx, (k, v) in enumerate(items, start=1):
            bullets.append(f"{idx}. {k.capitalize()}: {v}")
    else:
        proof_line = "Here is what our latest automated pipeline extracted:"
        lines = [] if has_records and notes_text else [l.strip() for l in body_only.splitlines() if l.strip()]
        bullets = [f"{i}. {l}" for i, l in enumerate(lines[:3], start=1)]

    use_arrows = "→" in reference_posts
    formatted_bullets = [("→ " + b.split(". ", 1)[-1]) if use_arrows else b for b in bullets]

    return (
        f"{hook_line}\n"
        "It doesn't.\n\n"
        f"{proof_line}\n\n"
        "Here is the breakdown from the parsed report:\n"
        + "\n".join(formatted_bullets)
        + "\n\nFocused automation beats manual work every time.\n\n"
        f"{cta_line}"
    )


def _fallback_image_prompt(post: str, template_style: str = "dashboard_launch") -> str:
    topic = re.sub(r"\s+", " ", post).strip()[:500]
    if not topic:
        topic = "the central idea of this LinkedIn post"

    visual_guidance = TEMPLATE_GUIDANCE.get(
        template_style, TEMPLATE_GUIDANCE["dashboard_launch"]
    ).split("VISUAL FORMAT: ", 1)[-1]
    return (
        f"Create a visual for a LinkedIn post about: {topic}. {visual_guidance} "
        "Keep all depicted project information plausible and consistent with the "
        "post; do not invent metrics, logos, or results."
    )


def _parse_generation_response(
    response_text: str,
    template_style: str = "dashboard_launch",
) -> dict[str, str]:
    text = (response_text or "").strip()
    fenced_match = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if fenced_match:
        text = fenced_match.group(1).strip()

    payload = None
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                payload = json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                payload = None

    if isinstance(payload, dict):
        post = payload.get("post")
        image_prompt = payload.get("image_prompt")
        if isinstance(post, str) and post.strip():
            post = post.strip()
            if not isinstance(image_prompt, str) or not image_prompt.strip():
                image_prompt = _fallback_image_prompt(post, template_style)
            return {"post": post, "image_prompt": image_prompt.strip()}

    post_match = re.search(r'"post"\s*:\s*("(?:\\.|[^"\\])*")', text, re.DOTALL)
    if post_match:
        try:
            post = json.loads(post_match.group(1))
        except json.JSONDecodeError:
            post = ""
        if isinstance(post, str) and post.strip():
            post = post.strip()
            return {
                "post": post,
                "image_prompt": _fallback_image_prompt(post, template_style),
            }

    post = text.strip()
    return {
        "post": post,
        "image_prompt": _fallback_image_prompt(post, template_style),
    }


def generate_replicated_post(
    reference_posts: str,
    source_data: str,
    mode: str = "gemini",
    voice: str = "match",
    hook_style: str = "match",
    template_style: str = "dashboard_launch",
) -> dict[str, str]:
    """Write a source-grounded LinkedIn post in the requested reference style."""
    if template_style not in TEMPLATE_GUIDANCE:
        template_style = "dashboard_launch"

    system_prompt = (
        "You are a high-craft LinkedIn writer. Deeply analyze REFERENCE POST(S) and "
        "extract their exact structural and stylistic blueprint before writing.\n\n"
        f"{ENGR_WAQAS_PROFILE}\n\n"
        "SELECTED POST AND VISUAL TEMPLATE:\n"
        f"{TEMPLATE_GUIDANCE[template_style]}\n"
        "Follow the selected post format even when the reference uses a different "
        "structure; still use the reference to inform voice, pacing, and formatting.\n\n"
        "BLUEPRINT TO REPLICATE:\n"
        "- Opening hook pattern and rhythm in 1–2 punchy lines.\n"
        "- The bridge line that moves from the hook into the body.\n"
        "- Body pacing, paragraph length, and the placement of symbol markers such as "
        "`→`, `•`, and `1.`.\n"
        "- Sentence-length variation, line breaks, and the closing takeaway plus CTA "
        "question.\n"
        "- Preserve reference hashtag conventions while always including the "
        "brand-profile hashtag anchor and relevant niche tags.\n"
        "- Match the reference's voice and hook approach only when the requested "
        "controls say `match`.\n\n"
        "FACTUAL INTEGRITY:\n"
        "- Ground every claim, number, timeline, client name, and project detail "
        "strictly in SOURCE DATA. Never invent metrics or details.\n"
        "- Tie every numbered lesson or bullet point directly to concrete facts and "
        "exact numbers from SOURCE DATA—never round, exaggerate, or alter figures.\n"
        "- Never copy names, anecdotes, URLs, or factual claims from REFERENCE "
        "POST(S). Use them only to learn structure and style. Use a name or URL only "
        "if it independently appears in SOURCE DATA.\n\n"
        "WRITING QUALITY:\n"
        "- Write human, high-craft LinkedIn copy: crisp, concrete, conversational, "
        "and easy to scan.\n"
        "- Strictly avoid these AI clichés: \"delve\", \"testament\", \"game-changer\", "
        "\"landscape\", \"tapestry\", \"unlock\", \"elevate\", \"revolutionize\", "
        "\"in today's fast-paced world\", and \"at the end of the day\".\n\n"
        "VOICE CONTROL:\n"
        "- `match`: match the reference's point of view.\n"
        "- `first_person`: write in first-person singular, using I/my.\n"
        "- `team`: write in first-person plural, using we/our.\n\n"
        "HOOK CONTROL:\n"
        "- `match`: mirror the reference's hook pattern.\n"
        "- `contrast`: open with a clear contrast or before/after tension.\n"
        "- `metric`: lead with a source-backed metric.\n"
        "- `contrarian`: open with a defensible, source-grounded counterpoint.\n\n"
        "Also create a detailed visual prompt tailored to the generated post, ready "
        "to paste into Gemini or Imagen. Specify shot type/framing, subject, setting, "
        "mood, lighting, and color palette. Use a natural, authentic visual style; "
        "avoid cliché stock-photo poses, distorted text overlays, and generic AI-look "
        "phrasing. Do not ask the image model to render text.\n\n"
        "Return ONLY a valid JSON object with exactly these string fields: "
        "`post` (the ready-to-publish LinkedIn post, using clean `\\n\\n` vertical "
        "spacing between sections) and `image_prompt` (the visual creation prompt). "
        "Do not include markdown fences or commentary."
    )

    user_prompt = (
        f"### REQUESTED VOICE: {voice}\n"
        f"### REQUESTED HOOK STYLE: {hook_style}\n\n"
        f"### REFERENCE LINKEDIN POST(S) TO REPLICATE:\n{reference_posts.strip()}\n\n"
        f"### SOURCE DATA (From uploaded file / notes):\n{source_data.strip()}\n\n"
        "### GENERATED OUTPUT:"
    )

    if mode == "gemini":
        from google import genai
        from google.genai import types

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY is not set in your environment.")
        client = genai.Client(api_key=api_key)
        candidate_models = list(dict.fromkeys((
            os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            "gemini-3.5-flash-lite",
        )))
        last_temporary_error = None
        try:
            for model in candidate_models:
                for attempt in range(2):
                    try:
                        response = client.models.generate_content(
                            model=model,
                            contents=user_prompt,
                            config=types.GenerateContentConfig(
                                system_instruction=system_prompt,
                                temperature=0.65,
                            ),
                        )
                        return _parse_generation_response(
                            response.text or "",
                            template_style,
                        )
                    except Exception as exc:
                        error_message = str(exc).lower()
                        is_capacity_error = any(
                            marker in error_message
                            for marker in ("503", "unavailable", "overloaded")
                        )
                        is_quota_error = any(
                            marker in error_message
                            for marker in ("429", "quota", "resource_exhausted")
                        )
                        if not is_capacity_error and not is_quota_error:
                            raise

                        last_temporary_error = exc
                        if is_capacity_error and attempt == 0:
                            time.sleep(1.5)
                            continue
                        break

            raise RuntimeError(
                "Gemini servers are temporarily busy (503). Please retry in a few "
                "seconds or switch Engine to Offline."
            ) from last_temporary_error
        finally:
            client.close()

    # Offline mode: Try local Ollama server first; fall back cleanly to local Python synthesis
    try:
        res = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
                "prompt": f"{system_prompt}\n\n{user_prompt}",
                "stream": False,
            },
            timeout=5,
        )
        res.raise_for_status()
        return _parse_generation_response(
            res.json().get("response", "").strip(),
            template_style,
        )
    except Exception:
        post = _local_offline_synthesis(reference_posts, source_data)
        return {
            "post": post,
            "image_prompt": _fallback_image_prompt(post, template_style),
        }