"""AI layer (F1, F3.4, F5.4).

Two modes, one interface:
  - LIVE  : ANTHROPIC_API_KEY set -> Claude generates outlines, lessons,
            answer drafts, and teacher-only voice-note feedback.
  - MOCK  : no key -> deterministic, structurally identical output derived
            from the uploaded document, so every product flow is demoable
            offline (and in CI) without spending a token.

Hard rule enforced here and in the routers: AI output is only ever shown
to teachers for approval/editing. Nothing AI-generated reaches a learner
without passing a teacher gate.
"""
import json
import re
import textwrap

from ..config import settings

SYSTEM_BUILDER = (
    "You are an instructional designer for Québécois French (fr-CA) courses. "
    "Always prefer authentic Québécois vocabulary and register, flagging "
    "standard-France variants where useful. Respond ONLY with valid JSON, "
    "no markdown fences, no commentary."
)


def enabled() -> bool:
    return bool(settings.anthropic_api_key)


def _claude(system: str, prompt: str, max_tokens: int = 4000) -> str:
    import anthropic
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    msg = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


def _parse_json(raw: str) -> dict:
    raw = re.sub(r"^```(json)?|```$", "", raw.strip(), flags=re.M).strip()
    return json.loads(raw)


# ---------------------------------------------------------------- outline
OUTLINE_PROMPT = """Source material (extracted from the teacher's PDF):
<source>
{source}
</source>

Teacher instructions: {instructions}

Design a course outline as JSON:
{{"title": str, "description": str,
  "modules": [{{"title": str, "est_minutes": int,
     "lessons": [{{"title": str, "type": "text|audio|quiz|speaking",
                   "est_minutes": int, "goal": str}}]}}]}}
Rules: 3-6 modules; each module ends with one quiz lesson; include at least
one speaking lesson per course; keep lessons 3-10 minutes each (micro-learning)."""


def generate_outline(source_text: str, instructions: str) -> dict:
    if enabled():
        raw = _claude(SYSTEM_BUILDER,
                      OUTLINE_PROMPT.format(source=source_text[:60_000],
                                            instructions=instructions))
        return _parse_json(raw)
    return _mock_outline(source_text, instructions)


# ---------------------------------------------------------------- lessons
LESSONS_PROMPT = """Course: {course_title}. Module: "{module_title}".
Source material excerpt:
<source>
{source}
</source>
Teacher instructions: {instructions}

Write full content for these lessons: {lesson_specs}

Return JSON: {{"lessons": [{{"title": str, "type": str, "est_minutes": int,
  "content": <see below>}}]}}
content by type:
- text:     {{"body": markdown_string_with_examples}}
- audio:    {{"body": short_intro, "transcript": dialogue_in_quebecois_french,
              "tts_note": "render with fr-CA voice"}}
- quiz:     {{"questions": [{{"q": str, "options": [str,str,str,str],
              "answer": int, "explain": str}}] }} (4-6 questions)
- speaking: {{"prompt": str, "model_answer": str}}
Vocabulary must be authentically Québécois; flag France-French variants inline
like: « char (QC) / voiture (FR) »."""


def generate_module_lessons(course_title: str, module: dict, source_text: str,
                            instructions: str) -> list[dict]:
    if enabled():
        specs = json.dumps(module["lessons"], ensure_ascii=False)
        raw = _claude(SYSTEM_BUILDER, LESSONS_PROMPT.format(
            course_title=course_title, module_title=module["title"],
            source=source_text[:40_000], instructions=instructions,
            lesson_specs=specs), max_tokens=8000)
        return _parse_json(raw)["lessons"]
    return _mock_lessons(module)


# ------------------------------------------------------- teacher assists
def draft_answer(question: str, course_title: str) -> str | None:
    """F5.4 — draft an answer FOR THE TEACHER to edit. None in mock mode."""
    if not enabled():
        return None
    return _claude(
        "You draft concise, friendly answers for a Québécois French teacher "
        "to review. Answer in French with English gloss where helpful. "
        "Plain text only.",
        f"Course: {course_title}\nLearner question: {question}\nDraft answer:")


def voice_feedback_notes(transcript: str) -> str | None:
    """F3.4 — pronunciation/grammar notes shown ONLY to the teacher."""
    if not enabled() or not transcript:
        return None
    return _claude(
        "You assist a Québécois French teacher reviewing a learner's spoken "
        "recording (transcript below). List likely pronunciation and grammar "
        "points to address, in brief bullet form. These notes are for the "
        "teacher only.",
        f"Learner transcript: {transcript}")


def transcribe(media_path: str) -> str | None:
    """STT hook. Wire to Whisper/GCP STT in prod; returns None in MVP so the
    voice loop still works — the teacher simply listens to the audio."""
    return None


# ------------------------------------------------------------- mock mode
def _split_source(source_text: str, n: int) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", source_text) if len(p.strip()) > 40]
    if not paras:
        paras = [source_text.strip() or "Contenu du cours à venir."]
    size = max(1, len(paras) // n)
    return ["\n\n".join(paras[i * size:(i + 1) * size]) or paras[-1] for i in range(n)]


def _mock_outline(source_text: str, instructions: str) -> dict:
    lines = [l.strip(" #•-\t") for l in source_text.splitlines()]
    headings = [l for l in lines if 3 < len(l) < 70 and not l.endswith(".")][:4]
    while len(headings) < 3:
        headings.append(f"Module {len(headings) + 1}")
    modules = []
    for h in headings[:4]:
        modules.append({
            "title": h.title(),
            "est_minutes": 18,
            "lessons": [
                {"title": f"Découverte — {h[:40]}", "type": "text", "est_minutes": 5,
                 "goal": "Introduire le vocabulaire clé"},
                {"title": "Écoute — dialogue québécois", "type": "audio", "est_minutes": 4,
                 "goal": "Compréhension orale"},
                {"title": "À toi de parler", "type": "speaking", "est_minutes": 3,
                 "goal": "Production orale"},
                {"title": "Quiz du module", "type": "quiz", "est_minutes": 6,
                 "goal": "Vérifier les acquis"},
            ],
        })
    return {
        "title": (instructions[:60].strip(" .") or "Nouveau cours") + " (brouillon IA)",
        "description": "Plan généré automatiquement à partir du PDF téléversé. "
                       "Mode démo hors-ligne — branchez une clé API pour la génération complète.",
        "modules": modules,
    }


def _mock_lessons(module: dict) -> list[dict]:
    out = []
    for spec in module["lessons"]:
        t = spec["type"]
        if t == "quiz":
            content = {"questions": [
                {"q": "Comment dit-on « voiture » au Québec ?",
                 "options": ["un char", "une bagnole", "un carrosse", "un buggy"],
                 "answer": 0, "explain": "« Char » est l'usage courant au Québec ; "
                                          "« voiture » (FR) reste compris."},
                {"q": "« Ma blonde » signifie…",
                 "options": ["ma bière", "ma copine", "ma sœur", "ma voisine"],
                 "answer": 1, "explain": "Au Québec, « ma blonde » = ma copine ; "
                                          "« mon chum » = mon copain."},
                {"q": "Que veut dire « c'est plate » ?",
                 "options": ["c'est plat (géométrie)", "c'est ennuyant",
                             "c'est délicieux", "c'est cher"],
                 "answer": 1, "explain": "« Plate » = ennuyant/dommage en français québécois."},
            ]}
        elif t == "audio":
            content = {"body": "Écoute le dialogue, puis réécoute avec la transcription.",
                       "transcript": "— Salut ! Ça va-tu ?\n— Ben oui, pis toi ?\n"
                                     "— Pas pire ! Fait frette à matin, hein ?\n"
                                     "— Mets-en ! J'ai pris mon char pour venir.",
                       "tts_note": "render with fr-CA voice"}
        elif t == "speaking":
            content = {"prompt": "Présente-toi en 30 secondes : ton nom, d'où tu viens, "
                                  "et pourquoi tu apprends le français québécois. "
                                  "Envoie ta réponse dans le fil vocal !",
                       "model_answer": "Salut ! Moi c'est …, je viens de …, pis "
                                        "j'apprends le québécois parce que …"}
        else:
            content = {"body": textwrap.dedent(f"""\
                ### {spec['title']}

                *{spec.get('goal', '')}*

                Vocabulaire clé (QC / FR) :

                | Québécois | France | Sens |
                |---|---|---|
                | un char | une voiture | a car |
                | une blonde / un chum | une copine / un copain | girlfriend / boyfriend |
                | c'est plate | c'est ennuyeux | it's boring / too bad |
                | frette | très froid | freezing cold |

                > **Mode démo** : contenu d'exemple. Avec une clé API, cette leçon est
                > générée à partir de votre PDF puis soumise à votre révision.""")}
        out.append({"title": spec["title"], "type": t,
                    "est_minutes": spec.get("est_minutes", 5), "content": content})
    return out


# ------------------------------------------------- modality audit (F1.4)
MODALITIES = ("text", "audio", "quiz", "speaking")


def modality_report(outline: dict) -> list[dict]:
    """Evidence-based multimodal coverage check (not 'learning styles')."""
    report = []
    for m in outline.get("modules", []):
        present = {l["type"] for l in m.get("lessons", [])}
        missing = [mod for mod in MODALITIES if mod not in present]
        report.append({"module": m["title"], "missing": missing})
    return report
