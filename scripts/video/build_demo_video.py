#!/usr/bin/env python3
"""
Reproducible 1080p H.264 Demonstration Video Builder for TerraNexus AI (Milestone 3).

Generates:
  - docs/video/TerraNexus_AI_Milestone3_Demo_1080p.mp4 (1920x1080, 30 fps, H.264 + AAC, burned-in subtitles)
  - docs/video/TerraNexus_AI_Demo_Subtitles.srt (time-synced English SRT)

Uses 100% free local tools: edge-tts (neural English voice), Pillow (branded title/closing/callout slides),
Playwright 1080p dashboard screenshots, and ffmpeg. Zero paid media generation.
"""

from __future__ import annotations

import asyncio
import math
import subprocess
import textwrap
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
SHOTS_DIR = REPO_ROOT / "docs" / "screenshots"
VIDEO_DIR = REPO_ROOT / "docs" / "video"
WORK_DIR = Path("/tmp/terranexus_video_build")
VOICE = "en-US-AndrewNeural"

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def make_brand_slide(
    out_path: Path,
    eyebrow: str,
    title: str,
    subtitle: str,
    bullets: list[str],
    badge: str = "THE ELITES  •  TATWEER HACKATHON EDITION 2  •  ENVIRONMENT TRACK",
    footer: str = "Every drop matters. Every plant understood.",
    accent: tuple[int, int, int] = (52, 211, 153),
) -> Path:
    img = Image.new("RGB", (1920, 1080), (11, 31, 23))
    draw = ImageDraw.Draw(img)

    # Subtle vertical emerald gradient
    for y in range(1080):
        t = y / 1080.0
        r = int(11 + 10 * t)
        g = int(31 + 22 * t)
        b = int(23 + 16 * t)
        draw.line([(0, y), (1920, y)], fill=(r, g, b))

    # Accent top bar & subtle card frame
    draw.rectangle([(0, 0), (1920, 10)], fill=accent)
    draw.rounded_rectangle([(96, 86), (1824, 984)], radius=28, fill=(16, 46, 34), outline=(45, 110, 82), width=2)

    # Top badge pill
    draw.rounded_rectangle([(140, 130), (1050, 182)], radius=24, fill=(24, 69, 50), outline=accent, width=2)
    draw.text((168, 144), badge, fill=(220, 252, 231), font=_font(FONT_BOLD, 20))

    # Eyebrow
    draw.text((144, 224), eyebrow.upper(), fill=accent, font=_font(FONT_BOLD, 26))

    # Title
    y_cursor = 272
    for line in textwrap.wrap(title, width=36):
        draw.text((144, y_cursor), line, fill=(248, 250, 248), font=_font(FONT_BOLD, 62))
        y_cursor += 76

    # Subtitle
    y_cursor += 14
    for line in textwrap.wrap(subtitle, width=76):
        draw.text((144, y_cursor), line, fill=(167, 243, 208), font=_font(FONT_REG, 30))
        y_cursor += 42

    # Bullets
    y_cursor += 28
    for b in bullets:
        draw.ellipse([(148, y_cursor + 12), (164, y_cursor + 28)], fill=accent)
        wrapped = textwrap.wrap(b, width=72)
        for idx, line in enumerate(wrapped):
            draw.text((186, y_cursor), line, fill=(236, 253, 245), font=_font(FONT_REG, 28))
            y_cursor += 38 if idx < len(wrapped) - 1 else 48

    # Footer
    draw.line([(144, 902), (1776, 902)], fill=(45, 110, 82), width=2)
    draw.text((144, 922), "TerraNexus AI  •  Al Dhafra Agricultural Intelligence", fill=(148, 210, 189), font=_font(FONT_BOLD, 22))
    draw.text((1776, 922), footer, anchor="ra", fill=accent, font=_font(FONT_BOLD, 24))

    img.save(out_path)
    return out_path


def add_header_overlay(src_path: Path, out_path: Path, scene_tag: str, caption: str, badge_text: str | None = None, badge_color=(20, 83, 45)) -> Path:
    base = Image.open(src_path).convert("RGB").resize((1920, 1080), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Top sleek floating bar (semi-transparent dark forest)
    draw.rectangle([(0, 0), (1920, 62)], fill=(10, 28, 21, 225))
    draw.rectangle([(0, 62), (1920, 65)], fill=(52, 211, 153, 255))
    tag_font = _font(FONT_BOLD, 22)
    draw.text((34, 16), scene_tag, fill=(110, 231, 183, 255), font=tag_font)
    tag_bbox = draw.textbbox((34, 16), scene_tag, font=tag_font)
    cap_x = max(360, tag_bbox[2] + 28)
    draw.text((cap_x, 16), caption, fill=(248, 250, 248, 255), font=_font(FONT_REG, 21))
    if badge_text:
        draw.rounded_rectangle([(1340, 12), (1890, 50)], radius=16, fill=(*badge_color, 245))
        draw.text((1615, 20), badge_text, anchor="ma", fill=(255, 255, 255, 255), font=_font(FONT_BOLD, 18))

    out = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
    out.save(out_path)
    return out_path


SCENES = [
    {
        "id": "01_problem",
        "voice": (
            "Across Al Dhafra and the wider UAE, agriculture operates under extreme heat, high evaporative demand, and scarce freshwater. "
            "Farmers need clear, timely answers to three daily questions: when to irrigate, how crops are responding, and when environmental stress demands intervention. "
            "TerraNexus AI, built by Team The Elites, is a multimodal agricultural intelligence and predictive water-management platform guided by one principle: every drop matters, and every plant is understood. "
            "Following feedback from our academic supervisor, we pivoted our working core from mobile robotic soil sampling to scalable stationary sensing with TerraNode UNO, while preserving TerraScout robotics as a future extension."
        ),
        "visuals": ["title_intro", "01_farm_overview"],
    },
    {
        "id": "02_architecture",
        "voice": (
            "Rather than a basic soil-moisture gauge, TerraNexus AI integrates a complete end-to-end engineering pipeline. "
            "Stationary soil and climate sensors feed an Arduino Uno node over USB serial into a Python validation gateway, which updates a plant-level digital twin, fuses measurements with local CPU computer vision, solves constrained multi-zone water allocation with SciPy, and delivers bilingual farmer decision support. "
            "Crucially, the entire working core runs locally on a standard Windows laptop with zero paid cloud AI services."
        ),
        "visuals": ["02_architecture_1080p"],
    },
    {
        "id": "03_hardware_com6",
        "voice": (
            "Here we replay the genuine physical hardware session captured on our team leader's Windows laptop over COM6 at 115,200 baud. "
            "As clearly labeled across the interface, this is a recorded physical hardware session, never misrepresented as currently connected live USB. "
            "The original session logged 34 verified packets from device terranode-uno-01 with zero duplicates, zero parsing errors, and zero reconnects, recording 26.7 degrees Celsius, 64 percent relative humidity, raw soil ADC 613, and a calculated air VPD of 1.261 kilopascals. "
            "Because the soil probe was uncalibrated during this capture, the system honestly reports UNCALIBRATED instead of inventing a percentage, while supporting two-point dry and moist calibration saved to Uno EEPROM and SQLite."
        ),
        "visuals": ["03_hardware_com6_replay", "03b_hardware_raw_ndjson"],
    },
    {
        "id": "04_digital_twin",
        "voice": (
            "Within the Farm Digital Twin and Soil Laboratory, physical observations are bound directly to Zone B Tomatoes and Plant T-01. "
            "Operators inspect temperature, relative humidity, raw soil ADC, and Tetens air VPD alongside explicit data-source badges. "
            "Unmeasured channels such as electrical conductivity and pH are strictly displayed as unavailable, cleanly separating recorded physical data, calculated indicators, and simulated farm zones."
        ),
        "visuals": ["04_digital_twin", "04b_soil_lab"],
    },
    {
        "id": "05_ai_vision",
        "voice": (
            "On Live AI Vision, TerraNexus AI runs a real 8.8-megabyte MobileNetV2 ONNX model locally on CPU in roughly two milliseconds per leaf image, supporting both webcam capture and image upload. "
            "Running inference on a licensed field tomato leaf yields suspected classifications, confidence scores, and a Class Activation Map heatmap highlighting the leaf regions driving the prediction. "
            "Visual outputs are fused with environmental evidence and guarded by confidence and entropy rejection thresholds. Every result is framed as preliminary screening to support human inspection, never as a definitive agricultural diagnosis."
        ),
        "visuals": ["05_ai_vision_onnx_cam", "05b_ai_vision_fusion"],
    },
    {
        "id": "06_water_intelligence",
        "voice": (
            "On Water Intelligence, our constrained linear programming solver — built with SciPy HiGHS and aligned with FAO-56 crop coefficients and the UAE National Guideline for Efficient Irrigation — allocates limited daily water budgets across farm zones. "
            "Using a clearly labeled simulated calibrated scenario, the dashboard compares conventional fixed-schedule and unconstrained threshold refills against equal splits and priority-weighted optimization under identical assumptions. "
            "The optimizer eliminates over-application and lowers stress-weighted unmet demand within budget, while strictly presenting simulated proposals that require human approval rather than claiming unmeasured field water savings."
        ),
        "visuals": ["06_water_intelligence", "06b_water_comparison"],
    },
    {
        "id": "07_bilingual_assistant",
        "voice": (
            "Accessibility matters in the field. TerraNexus AI switches seamlessly between English and full Arabic right-to-left layouts, with both Farmer and Expert modes. "
            "Operators can ask the AI Agronomist about soil conditions, VPD stress, or irrigation decisions. "
            "Deterministic offline responses are grounded directly in application measurements and agricultural knowledge, cleanly separated from optional local Ollama or cloud language models."
        ),
        "visuals": ["07_assistant_en", "07b_assistant_ar_rtl"],
    },
    {
        "id": "08_research_validation",
        "voice": (
            "Scientific honesty is built directly into the Research and Validation dashboard. "
            "Judges can inspect all five compiled Arduino Uno sketches, nineteen passing backend tests, and full model provenance: our ONNX classifier is exported from the Apache-2.0 pretrained PlantVillage MobileNetV2 model, not trained from scratch by our team. "
            "While held-out PlantVillage accuracy reaches 99 percent at two milliseconds on CPU, our full audit across 744 in-the-wild PlantDoc field tomato images yields 30.1 percent accuracy and 0.21 macro F1, transparently quantifying lab-to-field domain shift and motivating our uncertainty rejection and human-approval safeguards."
        ),
        "visuals": ["08_research_validation", "08b_research_matrix"],
    },
    {
        "id": "09_scalability_business",
        "voice": (
            "Because each stationary TerraNode uses affordable off-the-shelf components, farms can scale monitoring across zones without heavy robotics maintenance. "
            "Business Intelligence separates measured session logs from projected scenarios, while our future roadmap — clearly separated from implemented Milestone 3 features — outlines solar-powered wireless nodes, gravimetrically calibrated VWC and EC probes, and human-approved drip-valve control alongside our preserved TerraScout X1 rover."
        ),
        "visuals": ["09_business_analytics", "roadmap_slide"],
    },
    {
        "id": "10_physical_proof_closing",
        "voice": (
            "Finally, we reserve this ending segment for our physical Arduino Uno bench recording captured on COM6. "
            "TerraNexus AI by Team The Elites — Tatweer Hackathon Environment Track. Every drop matters. Every plant understood."
        ),
        "visuals": ["physical_slot_slide", "closing_slide"],
    },
]


def ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        text=True,
    ).strip()
    return float(out)


def fmt_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h = ms // 3_600_000
    ms %= 3_600_000
    m = ms // 60_000
    ms %= 60_000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


async def synthesize_voice(text: str, mp3_path: Path) -> None:
    if mp3_path.exists() and mp3_path.stat().st_size > 4000:
        return
    voices = [VOICE, "en-US-GuyNeural", "en-GB-RyanNeural"]
    last_exc: Exception | None = None
    for attempt in range(5):
        v = voices[attempt % len(voices)]
        try:
            comm = edge_tts.Communicate(text, v, rate="+14%")
            await comm.save(str(mp3_path))
            if mp3_path.exists() and mp3_path.stat().st_size > 4000:
                await asyncio.sleep(0.8)
                return
        except Exception as exc:
            last_exc = exc
            await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"TTS failed after retries: {last_exc}")


def build_subtitles_for_scene(text: str, start_t: float, dur: float, idx_start: int) -> tuple[list[str], int]:
    # Split into natural ~12-word subtitle chunks proportioned by character length
    words = text.split()
    chunks = []
    cur: list[str] = []
    for w in words:
        cur.append(w)
        if len(cur) >= 13 or (len(cur) >= 7 and w.endswith((".", ",", ";", ":"))):
            chunks.append(" ".join(cur))
            cur = []
    if cur:
        chunks.append(" ".join(cur))

    total_chars = max(1, sum(len(c) for c in chunks))
    entries = []
    t = start_t
    idx = idx_start
    for c in chunks:
        c_dur = dur * (len(c) / total_chars)
        t_end = min(start_t + dur, t + c_dur)
        wrapped = "\n".join(textwrap.wrap(c, width=68))
        entries.append(f"{idx}\n{fmt_srt_time(t)} --> {fmt_srt_time(t_end)}\n{wrapped}\n")
        t = t_end
        idx += 1
    return entries, idx


async def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Generate branded custom slides + overlaid dashboard frames
    slides: dict[str, Path] = {}
    slides["title_intro"] = make_brand_slide(
        WORK_DIR / "title_intro.png",
        eyebrow="Milestone 3 Demonstration  •  Al Dhafra, UAE",
        title="TerraNexus AI",
        subtitle="Multimodal Agricultural Intelligence & Predictive Water-Management Platform",
        bullets=[
            "Addresses arid irrigation inefficiency, environmental stress & delayed crop health detection",
            "Adopted academic supervisor feedback: stationary TerraNode UNO sensing core + CPU AI",
            "Preserves TerraScout X1 robotics (/robot) as an optional future inspection module",
            "Runs 100% locally on a standard Windows laptop — zero paid cloud AI required",
        ],
    )
    slides["roadmap_slide"] = make_brand_slide(
        WORK_DIR / "roadmap_slide.png",
        eyebrow="Scalability & Future Roadmap (Not Yet Implemented)",
        title="From Single Bench Node to Multi-Zone Farm Mesh",
        subtitle="Affordable stationary nodes engineered for modular expansion across Al Dhafra farms",
        bullets=[
            "Phase 2 Roadmap: Solar-powered wireless (Wi-Fi / LoRaWAN) TerraNode deployment",
            "Phase 2 Roadmap: Gravimetrically calibrated VWC probes & soil EC salinity sensors",
            "Phase 3 Roadmap: Flow-metered drip valves with human-in-the-loop safety interlocks",
            "Preserved Extension: TerraScout X1 ESP32 + Android BLE rover ready for Dec 19+ trials",
        ],
        accent=(251, 191, 36),
    )
    slides["physical_slot_slide"] = make_brand_slide(
        WORK_DIR / "physical_slot_slide.png",
        eyebrow="Scene 10  •  Modular Physical Hardware Proof Slot",
        title="Insert Live Arduino Uno (COM6) Bench Footage Here",
        subtitle="Use scripts/video/append_physical_footage.py to append your Windows laptop clip in 1 command",
        bullets=[
            "Verified COM6 Hardware Session: terranode-uno-01 @ 115200 baud (Protocol 2.0-uno)",
            "34 packets received • 0 duplicates • 0 parse errors • 0 reconnects • 1.0 s freshness",
            "Observed physical measurements: 26.7°C • 64% RH • Soil Raw ADC 613 • VPD 1.261 kPa",
            "Command: python scripts/video/append_physical_footage.py --clip my_com6_recording.mp4",
        ],
        accent=(129, 140, 248),
    )
    slides["closing_slide"] = make_brand_slide(
        WORK_DIR / "closing_slide.png",
        eyebrow="Tatweer Hackathon Edition 2  •  Environment Track",
        title="TerraNexus AI",
        subtitle="Team The Elites  •  Every drop matters. Every plant understood.",
        bullets=[
            "Stationary TerraNode UNO (5/5 compiled) + PySerial Gateway + Recorded COM6 Replay",
            "Real CPU ONNX Tomato Vision + CAM Heatmaps + Audited PlantVillage & PlantDoc Metrics",
            "SciPy HiGHS Multi-Zone Water Optimizer (FAO-56 & UAE National Guideline aligned)",
            "Bilingual English / Arabic RTL Interface • 19/19 Backend Tests • 15/15 Next.js Routes",
        ],
    )

    overlays_meta = {
        "01_farm_overview": ("SCENE 1 • FARM OVERVIEW", "Al Dhafra Agricultural Intelligence Dashboard", "RECORDED COM6 REPLAY", (67, 56, 202)),
        "02_architecture_1080p": ("SCENE 2 • ARCHITECTURE", "Stationary Sensing → Gateway → Digital Twin → ONNX CV → SciPy → Farmer UI", "100% LOCAL CPU", (21, 128, 61)),
        "03_hardware_com6_replay": ("SCENE 3 • HARDWARE VERIFICATION", "Genuine COM6 Capture Replayed Through Validation Pipeline", "RECORDED SESSION — COM6", (67, 56, 202)),
        "03b_hardware_raw_ndjson": ("SCENE 3 • RAW SERIAL & CALIBRATION", "115200 Baud NDJSON Frames, BOOT ACK & Two-Point Calibration", "UNCALIBRATED = HONEST NULL", (67, 56, 202)),
        "04_digital_twin": ("SCENE 4 • FARM DIGITAL TWIN", "Zone B (Tomatoes) & Plant T-01 Bound to Recorded Physical Readings", "ZONE B • PLANT T-01", (21, 128, 61)),
        "04b_soil_lab": ("SCENE 4 • SOIL LABORATORY", "Raw ADC, Temp, RH, VPD & Explicit Unavailable EC/pH Channels", "NO FABRICATED EC/pH", (21, 128, 61)),
        "05_ai_vision_onnx_cam": ("SCENE 5 • CPU ONNX TOMATO VISION", "Real MobileNetV2 ONNX (~2 ms CPU) + CAM Explainability Heatmap", "PRELIMINARY SCREENING", (67, 56, 202)),
        "05b_ai_vision_fusion": ("SCENE 5 • MULTIMODAL EVIDENCE FUSION", "Combining Visual Leaf Inference with Environmental VPD & Soil Context", "UNCERTAINTY GUARDED", (67, 56, 202)),
        "06_water_intelligence": ("SCENE 6 • PREDICTIVE WATER INTELLIGENCE", "SciPy HiGHS Constrained Multi-Zone Allocation (FAO-56 & UAE Guideline)", "LABELED SIMULATION", (180, 83, 9)),
        "06b_water_comparison": ("SCENE 6 • STRATEGY COMPARISON", "Fixed & Threshold vs Equal & Optimal Allocation Under Identical Assumptions", "HUMAN APPROVAL REQUIRED", (180, 83, 9)),
        "07_assistant_en": ("SCENE 7 • AI AGRONOMIST (ENGLISH)", "Deterministic Offline Decision Support Grounded in App Readings", "OFFLINE + OPTIONAL LLM", (21, 128, 61)),
        "07b_assistant_ar_rtl": ("SCENE 7 • AI AGRONOMIST (ARABIC RTL)", "Full Bilingual English & Arabic Right-to-Left Farmer Experience", "العربية RTL", (21, 128, 61)),
        "08_research_validation": ("SCENE 8 • RESEARCH & VALIDATION", "5/5 Uno Firmware • 19/19 Tests • Apache-2.0 Pretrained Provenance", "TRANSPARENT AUDIT", (21, 128, 61)),
        "08b_research_matrix": ("SCENE 8 • PLANTVILLAGE & PLANTDOC AUDIT", "PlantVillage 99.0% vs PlantDoc Field 30.1% (n=744) Domain-Shift Disclosure", "ZERO FABRICATED METRICS", (21, 128, 61)),
        "09_business_analytics": ("SCENE 9 • BUSINESS INTELLIGENCE", "Measured Session Outcomes Separated From Projected Farm Economics", "HONEST SEPARATION", (180, 83, 9)),
    }
    for key, (tag, cap, badge, col) in overlays_meta.items():
        slides[key] = add_header_overlay(SHOTS_DIR / f"{key}.png", WORK_DIR / f"ov_{key}.png", tag, cap, badge, col)

    # 2. Synthesize voiceover per scene & build scene MP4 clips + SRT
    srt_entries: list[str] = []
    srt_idx = 1
    timeline_t = 0.0
    scene_clips: list[Path] = []
    scene_durations: list[float] = []

    for sc in SCENES:
        sid = sc["id"]
        audio_path = WORK_DIR / f"{sid}.mp3"
        await synthesize_voice(sc["voice"], audio_path)
        aud_dur = ffprobe_duration(audio_path)
        clip_dur = aud_dur + 0.6  # brief clean breathing room at scene end

        sub_lines, srt_idx = build_subtitles_for_scene(sc["voice"], timeline_t, aud_dur, srt_idx)
        srt_entries.extend(sub_lines)
        timeline_t += clip_dur

        vis_keys = sc["visuals"]
        per_vis = clip_dur / len(vis_keys)
        sub_clips = []
        for i, vk in enumerate(vis_keys):
            v_out = WORK_DIR / f"{sid}_v{i}.mp4"
            # Subtle, smooth 1080p still with gentle fade-in on transitions
            subprocess.check_call(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-loop", "1", "-i", str(slides[vk]),
                    "-t", f"{per_vis:.3f}",
                    "-vf", "scale=1920:1080,fps=30,format=yuv420p",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                    str(v_out),
                ]
            )
            sub_clips.append(v_out)

        # Concatenate visual sub-clips for this scene and mux with voiceover
        concat_txt = WORK_DIR / f"{sid}_concat.txt"
        concat_txt.write_text("\n".join(f"file '{p}'" for p in sub_clips), encoding="utf-8")
        sc_video = WORK_DIR / f"{sid}_full.mp4"
        subprocess.check_call(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-i", str(audio_path),
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-af", "apad=pad_dur=0.6",
                "-shortest",
                str(sc_video),
            ]
        )
        scene_clips.append(sc_video)
        scene_durations.append(clip_dur)
        print(f"Built scene {sid}: {clip_dur:.2f}s")

    # 3. Write SRT subtitles
    srt_path = VIDEO_DIR / "TerraNexus_AI_Demo_Subtitles.srt"
    srt_path.write_text("\n".join(srt_entries), encoding="utf-8")
    print(f"Wrote SRT -> {srt_path} ({srt_idx - 1} cues)")

    # 4. Concatenate all 10 scenes & burn in clean bottom subtitles
    all_concat = WORK_DIR / "all_scenes.txt"
    all_concat.write_text("\n".join(f"file '{p}'" for p in scene_clips), encoding="utf-8")
    raw_concat = WORK_DIR / "raw_concat.mp4"
    subprocess.check_call(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(all_concat),
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            str(raw_concat),
        ]
    )

    final_mp4 = VIDEO_DIR / "TerraNexus_AI_Milestone3_Demo_1080p.mp4"
    # Burn clean crisp subtitles with dark rounded-box readability
    sub_style = (
        "FontName=DejaVu Sans,FontSize=12,PrimaryColour=&H00FFFFFF,OutlineColour=&H000A1C15,"
        "BackColour=&HB40A1C15,BorderStyle=4,Outline=1,Shadow=0,MarginV=16,Alignment=2"
    )
    subprocess.check_call(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(raw_concat),
            "-vf", f"subtitles={srt_path}:force_style='{sub_style}'",
            "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "192k",
            str(final_mp4),
        ]
    )
    dur = ffprobe_duration(final_mp4)
    mb = final_mp4.stat().st_size / (1024 * 1024)
    print(f"FINAL VIDEO READY -> {final_mp4} ({dur:.1f}s, {mb:.2f} MB)")


if __name__ == "__main__":
    asyncio.run(main())
