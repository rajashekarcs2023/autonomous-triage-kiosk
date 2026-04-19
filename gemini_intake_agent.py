"""
Gemini Live + Google ADK implementation of the Autonomous Triage Kiosk
intake agent.

Architecture
------------
- Uses Google's Agent Development Kit (ADK) to compose two agents:
    1. `intake_agent`   — conducts the voice conversation with the patient
                           using Gemini Live's bidirectional audio streaming.
    2. `triage_agent`   — reasons over the collected intake and decides
                           CRITICAL / URGENT / NON_URGENT, which vitals to
                           present, and which colored token to hand out.
- Tools are Python functions wrapped by ADK's FunctionTool. When the model
  calls a tool, we forward the corresponding action to `arm_agent.py` over
  the same TCP JSON protocol used by the rule-based intake_agent.py.
- Gemini Live handles ASR + TTS end-to-end, so there's no SpeechRecognition /
  macOS `say` in this version.

Env vars required:
    GOOGLE_API_KEY   — Gemini API key
    ARM_HOST         — default 127.0.0.1
    ARM_PORT         — default 8765
    ARDUINO_PORT     — default /dev/tty.usbmodem23519517562
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
import time
from dataclasses import dataclass, field
from typing import Any, Optional

import serial
from google import genai
from google.genai import types as genai_types
from google.adk.agents import Agent, SequentialAgent
from google.adk.tools import FunctionTool
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

ARM_HOST = os.getenv("ARM_HOST", "127.0.0.1")
ARM_PORT = int(os.getenv("ARM_PORT", "8765"))
ARDUINO_PORT = os.getenv("ARDUINO_PORT", "/dev/tty.usbmodem23519517562")
ARDUINO_BAUD = 9600

GEMINI_LIVE_MODEL = "gemini-2.0-flash-exp"
GEMINI_REASONING_MODEL = "gemini-2.5-pro"

SESSION_COOLDOWN_SECONDS = 5


# ---------------------------------------------------------------------------
# Session state shared across the agent tree
# ---------------------------------------------------------------------------

@dataclass
class IntakeState:
    reason: str = ""
    symptoms: str = ""
    duration: str = ""
    triage: str = ""
    vitals: list[str] = field(default_factory=list)
    token_action: str = ""
    started_at: float = 0.0
    finished_at: float = 0.0


state = IntakeState()


# ---------------------------------------------------------------------------
# Arm agent bridge
# ---------------------------------------------------------------------------

def _send_to_arm(action: str, payload: dict[str, Any] | None = None, timeout: int = 120) -> dict[str, Any]:
    """Forward an action to the arm_agent.py TCP server and await its JSON reply."""
    payload = payload or {}
    msg = {"action": action, "payload": payload}
    try:
        with socket.create_connection((ARM_HOST, ARM_PORT), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall((json.dumps(msg) + "\n").encode("utf-8"))
            raw = sock.recv(4096).decode("utf-8").strip()
            return json.loads(raw) if raw else {"status": "unknown"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


# ---------------------------------------------------------------------------
# Tool implementations — the surface the LLM is allowed to call
# ---------------------------------------------------------------------------

def greet_patient() -> dict[str, Any]:
    """Wave hello at the patient. Use this exactly once at the start of every session."""
    return _send_to_arm("GREETING")


def record_intake(reason: str, symptoms: str, duration: str) -> dict[str, Any]:
    """Record the patient's reason for visit, their symptoms, and how long they've had them."""
    state.reason = reason.strip()
    state.symptoms = symptoms.strip()
    state.duration = duration.strip()
    return {"status": "recorded", "reason": reason, "symptoms": symptoms, "duration": duration}


def present_thermometer() -> dict[str, Any]:
    """Pick up the thermometer and extend it toward the patient for a temperature reading."""
    state.vitals.append("thermometer")
    return _send_to_arm("PRESENT_THERMOMETER")


def present_pulse_oximeter() -> dict[str, Any]:
    """Pick up the pulse oximeter and present it for a SpO2 / heart-rate reading."""
    state.vitals.append("pulse_oximeter")
    return _send_to_arm("PRESENT_PULSE_OX")


def present_bp_cuff() -> dict[str, Any]:
    """Pick up the blood pressure cuff and present it for a BP reading."""
    state.vitals.append("bp_cuff")
    return _send_to_arm("PRESENT_BP")


def hand_token(color: str) -> dict[str, Any]:
    """Hand the patient a colored priority token.

    Args:
        color: one of "red" (critical), "yellow" (urgent), or "green" (non-urgent).
    """
    color = color.strip().lower()
    action_map = {
        "red": "HAND_RED_TOKEN",
        "yellow": "HAND_YELLOW_TOKEN",
        "green": "HAND_GREEN_TOKEN",
    }
    if color not in action_map:
        return {"status": "error", "message": f"unknown token color {color!r}"}
    state.token_action = action_map[color]
    state.triage = {"red": "CRITICAL", "yellow": "URGENT", "green": "NON_URGENT"}[color]
    return _send_to_arm(action_map[color])


# ---------------------------------------------------------------------------
# ADK agent definitions
# ---------------------------------------------------------------------------

INTAKE_SYSTEM_PROMPT = """\
You are the voice of an autonomous medical triage kiosk.

Workflow:
1. Call `greet_patient()` to wave hello to the patient.
2. In a warm but efficient tone, introduce yourself and ask three questions,
   one at a time, waiting for a full spoken answer before moving on:
     a. What brings you in today?
     b. Can you briefly describe your symptoms?
     c. How long have you had these symptoms?
3. Call `record_intake(reason, symptoms, duration)` with the answers.
4. Hand off to the triage agent (do NOT classify or present vitals yourself).

Guidelines:
- Speak as if to a real patient who may be anxious — calm, concrete, short sentences.
- Never diagnose. Never give medical advice. You only collect information.
- If the patient mentions anything resembling chest pain, difficulty breathing,
  loss of consciousness, or severe bleeding, still finish all three questions
  but say: "I'm flagging this as high priority."
"""

TRIAGE_SYSTEM_PROMPT = """\
You are the triage decision engine of an autonomous medical kiosk.

Given the patient's reason, symptoms, and duration, you must:
1. Decide a triage tier: CRITICAL, URGENT, or NON_URGENT.
     - CRITICAL: any life-threatening indicator (chest pain, can't breathe,
       unconsciousness, stroke signs, severe bleeding, heart attack language).
     - URGENT: fever, dizziness, shortness of breath, severe pain, vomiting,
       broken bones, migraines.
     - NON_URGENT: mild or routine complaints with no red flags.
2. Present the relevant vitals. Combine as needed:
     - Fever / chills / flu language   → `present_thermometer`
     - Cardiac / respiratory / oxygen  → `present_pulse_oximeter`
     - Headache / hypertension / BP    → `present_bp_cuff`
     - If unsure or multi-system, present thermometer + pulse oximeter.
3. Hand the patient the matching token via `hand_token(color)`:
     CRITICAL → "red", URGENT → "yellow", NON_URGENT → "green".
4. Speak a short, reassuring closing line.

Never diagnose. Never prescribe. Keep decisions auditable.
"""


intake_tools = [
    FunctionTool(func=greet_patient),
    FunctionTool(func=record_intake),
]

triage_tools = [
    FunctionTool(func=present_thermometer),
    FunctionTool(func=present_pulse_oximeter),
    FunctionTool(func=present_bp_cuff),
    FunctionTool(func=hand_token),
]


intake_agent = Agent(
    name="intake_agent",
    model=GEMINI_LIVE_MODEL,
    description="Conducts the voice intake conversation with the patient over Gemini Live.",
    instruction=INTAKE_SYSTEM_PROMPT,
    tools=intake_tools,
)

triage_agent = Agent(
    name="triage_agent",
    model=GEMINI_REASONING_MODEL,
    description="Classifies triage tier, selects vitals, and hands out a token.",
    instruction=TRIAGE_SYSTEM_PROMPT,
    tools=triage_tools,
)

kiosk_agent = SequentialAgent(
    name="kiosk_agent",
    description="Full kiosk pipeline: voice intake -> triage decision -> motion.",
    sub_agents=[intake_agent, triage_agent],
)


# ---------------------------------------------------------------------------
# Gemini Live audio session
# ---------------------------------------------------------------------------

LIVE_CONFIG = genai_types.LiveConnectConfig(
    response_modalities=["AUDIO"],
    speech_config=genai_types.SpeechConfig(
        voice_config=genai_types.VoiceConfig(
            prebuilt_voice_config=genai_types.PrebuiltVoiceConfig(voice_name="Aoede"),
        ),
    ),
    system_instruction=genai_types.Content(parts=[genai_types.Part(text=INTAKE_SYSTEM_PROMPT)]),
)


async def run_live_intake_session():
    """Open a bidirectional Gemini Live audio session for the intake conversation.

    This streams the patient's microphone audio to Gemini and plays back Gemini's
    spoken responses in real time. Tool calls made by the model are dispatched
    to the tool functions above, and their JSON results are sent back to the
    model mid-stream.
    """
    client = genai.Client(http_options={"api_version": "v1beta"})

    async with client.aio.live.connect(model=GEMINI_LIVE_MODEL, config=LIVE_CONFIG) as session:
        # Kick off the session by asking Gemini to greet the patient.
        await session.send(
            input="A patient has just arrived at the kiosk. Greet them and begin intake.",
            end_of_turn=True,
        )

        async for response in session.receive():
            # Play back audio chunks
            if response.data:
                _play_audio_chunk(response.data)

            # Dispatch any tool calls the model makes
            if response.tool_call:
                for call in response.tool_call.function_calls:
                    result = _dispatch_tool_call(call.name, dict(call.args or {}))
                    await session.send_tool_response(
                        function_responses=[
                            genai_types.FunctionResponse(
                                id=call.id,
                                name=call.name,
                                response=result,
                            )
                        ]
                    )

            if response.server_content and response.server_content.turn_complete:
                # Intake finished — break so we can hand control to the triage agent.
                if state.reason and state.symptoms and state.duration:
                    break


def _play_audio_chunk(pcm_chunk: bytes) -> None:
    """Placeholder: push a PCM audio chunk to the speaker."""
    # A real implementation streams this into sounddevice / pyaudio at 24 kHz.
    pass


def _dispatch_tool_call(name: str, args: dict[str, Any]) -> dict[str, Any]:
    mapping = {
        "greet_patient": greet_patient,
        "record_intake": record_intake,
        "present_thermometer": present_thermometer,
        "present_pulse_oximeter": present_pulse_oximeter,
        "present_bp_cuff": present_bp_cuff,
        "hand_token": hand_token,
    }
    fn = mapping.get(name)
    if fn is None:
        return {"status": "error", "message": f"unknown tool {name!r}"}
    return fn(**args)


async def run_triage_decision():
    """After the live intake, invoke the triage agent synchronously via ADK's Runner."""
    session_service = InMemorySessionService()
    runner = Runner(
        app_name="autonomous-triage-kiosk",
        agent=triage_agent,
        session_service=session_service,
    )

    user_msg = (
        f"Reason: {state.reason}\n"
        f"Symptoms: {state.symptoms}\n"
        f"Duration: {state.duration}\n\n"
        "Decide triage, present the right vitals, and hand the matching token."
    )

    session = await session_service.create_session(app_name="autonomous-triage-kiosk", user_id="patient")
    async for event in runner.run_async(session_id=session.id, user_id="patient", new_message=user_msg):
        if event.is_final_response():
            print(f"[triage_agent] {event.content.parts[0].text}")


# ---------------------------------------------------------------------------
# Presence loop — identical to intake_agent.py
# ---------------------------------------------------------------------------

def wait_for_patient() -> None:
    """Block until the Arduino emits PERSON_NEAR."""
    print(f"[kiosk] Connecting to Arduino on {ARDUINO_PORT} ...")
    ser = serial.Serial(ARDUINO_PORT, ARDUINO_BAUD, timeout=1)
    time.sleep(2)  # let the Arduino reboot after port open
    print("[kiosk] Waiting for PERSON_NEAR ...")
    try:
        while True:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            if line == "PERSON_NEAR":
                return
    finally:
        ser.close()


async def main_loop():
    last_session_end = 0.0
    while True:
        wait_for_patient()
        if time.time() - last_session_end < SESSION_COOLDOWN_SECONDS:
            continue

        state.__init__()  # reset
        state.started_at = time.time()
        print("[kiosk] Patient detected — starting Gemini Live intake.")
        try:
            await run_live_intake_session()
            await run_triage_decision()
        except Exception as e:
            print(f"[kiosk] Session aborted: {e}")

        state.finished_at = time.time()
        last_session_end = state.finished_at
        print(
            f"[kiosk] Session complete in {state.finished_at - state.started_at:.1f}s "
            f"(triage={state.triage}, vitals={state.vitals}, token={state.token_action})."
        )


if __name__ == "__main__":
    if not os.getenv("GOOGLE_API_KEY"):
        raise SystemExit("GOOGLE_API_KEY is not set. Export your Gemini API key and retry.")
    asyncio.run(main_loop())
