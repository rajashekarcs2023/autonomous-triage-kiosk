import json
import serial
import socket
import subprocess
import threading
import time

ARDUINO_PORT = "/dev/tty.usbmodem23519517562"
BAUD = 9600

ARM_HOST = "127.0.0.1"
ARM_PORT = 8765

try:
    import speech_recognition as sr
    _recognizer = sr.Recognizer()
    _mic = sr.Microphone()
    with _mic as _src:
        _recognizer.adjust_for_ambient_noise(_src, duration=0.5)
    VOICE_INPUT = True
    print("[INTAKE AGENT] Voice input enabled.")
except Exception as _e:
    VOICE_INPUT = False
    print(f"[INTAKE AGENT] Voice input unavailable ({_e}); falling back to keyboard.")

last_presence_state = "PERSON_GONE"
session_active = False
awaiting_departure = False
last_session_end = 0
SESSION_COOLDOWN_SECONDS = 5

def speak(text: str):
    print(f"\nAssistant: {text}")
    subprocess.run(["say", text])

def listen(prompt: str = "Patient: ", retries: int = 2) -> str:
    if not VOICE_INPUT:
        return input(prompt).strip()

    for attempt in range(retries + 1):
        try:
            with _mic as source:
                print(f"{prompt}[listening...]")
                audio = _recognizer.listen(source, timeout=8, phrase_time_limit=15)
            text = _recognizer.recognize_google(audio)
            print(f"{prompt}{text}")
            return text.strip()
        except sr.WaitTimeoutError:
            if attempt < retries:
                speak("I didn't catch that. Could you repeat?")
                continue
            return ""
        except sr.UnknownValueError:
            if attempt < retries:
                speak("Sorry, I didn't understand. Please say it again.")
                continue
            return ""
        except Exception as e:
            print(f"[INTAKE AGENT] Speech error: {e}")
            return input(prompt).strip()
    return ""

CRITICAL_KEYWORDS = [
    "chest pain", "can't breathe", "cant breathe", "cannot breathe",
    "unconscious", "stroke", "heart attack", "collapse",
    "severe bleeding", "bleeding heavily", "blue lips", "numb",
    "emergency", "passed out",
]

URGENT_KEYWORDS = [
    "fever", "high temperature", "dizzy", "dizziness",
    "shortness of breath", "short of breath", "breathing",
    "vomit", "vomiting", "severe pain", "fainted", "fainting",
    "broken", "fracture", "migraine",
]

def classify_triage(reason: str, symptoms: str, duration: str) -> str:
    text = f"{reason} {symptoms} {duration}".lower()
    if any(w in text for w in CRITICAL_KEYWORDS):
        return "CRITICAL"
    if any(w in text for w in URGENT_KEYWORDS):
        return "URGENT"
    return "NON_URGENT"

def select_vitals(reason: str, symptoms: str, duration: str) -> list:
    text = f"{reason} {symptoms} {duration}".lower()
    vitals = []

    if any(w in text for w in ["fever", "hot", "chills", "temperature", "cold", "flu"]):
        vitals.append("PRESENT_THERMOMETER")

    if any(w in text for w in ["dizzy", "breath", "breathing", "heart", "pulse",
                               "weak", "fatigue", "faint", "oxygen", "chest"]):
        vitals.append("PRESENT_PULSE_OX")

    if any(w in text for w in ["headache", "pressure", "hypertension",
                               "blood pressure", "migraine"]):
        vitals.append("PRESENT_BP")

    if not vitals:
        vitals = ["PRESENT_THERMOMETER", "PRESENT_PULSE_OX"]

    return vitals

TRIAGE_TO_TOKEN = {
    "CRITICAL":   "HAND_RED_TOKEN",
    "URGENT":     "HAND_YELLOW_TOKEN",
    "NON_URGENT": "HAND_GREEN_TOKEN",
}

VITAL_NARRATION = {
    "PRESENT_THERMOMETER": "I will now present a thermometer for your temperature.",
    "PRESENT_PULSE_OX":    "I will now present a pulse oximeter for a heart rate and oxygen reading.",
    "PRESENT_BP":          "I will now present a blood pressure cuff.",
}

TRIAGE_NARRATION = {
    "CRITICAL":   "Based on your symptoms, you need immediate medical attention. I am giving you a red priority token. Please proceed to the emergency area right away.",
    "URGENT":     "Based on your symptoms, you require prompt care. Here is a yellow priority token. Please wait to be called by a nurse.",
    "NON_URGENT": "Based on your symptoms, your case is non-urgent. Here is a green token. Please take a seat and you will be seen shortly.",
}

def send_to_arm_agent(action: str, payload: dict, timeout: int = 120):
    msg = {"action": action, "payload": payload}
    try:
        with socket.create_connection((ARM_HOST, ARM_PORT), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall((json.dumps(msg) + "\n").encode("utf-8"))
            response = sock.recv(4096).decode("utf-8").strip()
            if response:
                print(f"[INTAKE AGENT] Arm -> {response}")
    except Exception as e:
        print(f"[INTAKE AGENT] Arm agent error for {action}: {e}")

def send_to_arm_agent_async(action: str, payload: dict):
    t = threading.Thread(target=send_to_arm_agent, args=(action, payload), daemon=True)
    t.start()
    return t

def run_intake():
    global session_active, last_session_end, awaiting_departure
    session_active = True

    # 1. Greeting wave (fired in parallel with greeting speech)
    send_to_arm_agent_async("GREETING", {})

    # 2. Intake Q&A
    speak("Hello. I am your intake assistant. What brings you here today?")
    reason = listen("Patient: ")

    speak("Can you briefly describe your symptoms?")
    symptoms = listen("Patient: ")

    speak("How long have you had these symptoms?")
    duration = listen("Patient: ")

    # 3. Decision
    triage = classify_triage(reason, symptoms, duration)
    vitals = select_vitals(reason, symptoms, duration)
    token_action = TRIAGE_TO_TOKEN[triage]

    summary = {
        "reason": reason,
        "symptoms": symptoms,
        "duration": duration,
        "triage": triage,
        "vitals": vitals,
        "token": token_action,
    }
    print(f"\n[INTAKE AGENT] Summary: {json.dumps(summary, indent=2)}")

    # 4. Vitals presentation (one at a time)
    speak("Thank you. I will now take a few vital readings.")
    for vital in vitals:
        speak(VITAL_NARRATION[vital])
        send_to_arm_agent(vital, summary)

    # 5. Triage token handoff
    speak(TRIAGE_NARRATION[triage])
    send_to_arm_agent(token_action, summary)

    speak("Thank you for visiting. You may step away now.")

    session_active = False
    awaiting_departure = True
    last_session_end = time.time()

def main():
    global last_presence_state, session_active, last_session_end, awaiting_departure

    print(f"[INTAKE AGENT] Connecting to Arduino on {ARDUINO_PORT} ...")
    ser = serial.Serial(ARDUINO_PORT, BAUD, timeout=1)
    time.sleep(2)

    print("[INTAKE AGENT] Waiting for presence events...")

    while True:
        try:
            line = ser.readline().decode(errors="ignore").strip()
            if not line:
                continue

            print(f"[INTAKE AGENT] Arduino says: {line}")

            if line == "PERSON_NEAR":
                if last_presence_state != "PERSON_NEAR":
                    last_presence_state = "PERSON_NEAR"

                    cooldown_ok = (time.time() - last_session_end) > SESSION_COOLDOWN_SECONDS
                    if not session_active and not awaiting_departure and cooldown_ok:
                        run_intake()

            elif line == "PERSON_GONE":
                last_presence_state = "PERSON_GONE"
                awaiting_departure = False

        except KeyboardInterrupt:
            print("\n[INTAKE AGENT] Stopping.")
            break
        except Exception as e:
            print(f"[INTAKE AGENT] Error: {e}")
            time.sleep(1)

if __name__ == "__main__":
    main()