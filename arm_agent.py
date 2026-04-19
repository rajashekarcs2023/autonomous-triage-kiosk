import json
import socket
import subprocess
import threading
import time

HOST = "127.0.0.1"
PORT = 8765

ROBOT_TYPE = "so101_follower"
ROBOT_PORT = "/dev/tty.usbmodem5AE60848871"
ROBOT_ID = "my_awesome_follower_arm"

ACTION_CATALOG = {
    "GREETING":            ("rajv24/kiosk_motions",    7, "Wave hello to the patient"),
    "PRESENT_PULSE_OX":    ("rajv24/pick_drop_right", 37, "Pick up pulse oximeter and present"),
    "PRESENT_THERMOMETER": ("rajv24/kiosk_motions",    4, "Pick up thermometer and present"),
    "PRESENT_BP":          ("rajv24/kiosk_motions",   12, "Pick up BP cuff and present"),
    "HAND_RED_TOKEN":      ("rajv24/kiosk_motions",    8, "Hand red (critical) triage token"),
    "HAND_YELLOW_TOKEN":   ("rajv24/kiosk_motions",    1, "Hand yellow (urgent) triage token"),
    "HAND_GREEN_TOKEN":    ("rajv24/kiosk_motions",    2, "Hand green (non-urgent) triage token"),
}

REPLAY_TIMEOUT_S = 90
arm_lock = threading.Lock()

def replay_episode(repo_id: str, episode: int) -> tuple[bool, str]:
    cmd = [
        "lerobot-replay",
        f"--robot.type={ROBOT_TYPE}",
        f"--robot.port={ROBOT_PORT}",
        f"--robot.id={ROBOT_ID}",
        f"--dataset.repo_id={repo_id}",
        f"--dataset.episode={episode}",
        "--play_sounds=false",
    ]
    print(f"[ARM AGENT] Running: {' '.join(cmd)}")
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=REPLAY_TIMEOUT_S)
        if proc.returncode != 0:
            tail = (proc.stderr or "")[-500:]
            return False, f"replay exited {proc.returncode}: {tail}"
        return True, "replay completed"
    except subprocess.TimeoutExpired:
        return False, "replay timed out"
    except Exception as e:
        return False, f"exception: {e}"

def run_robot_macro(action: str, payload: dict) -> dict:
    print(f"\n[ARM AGENT] Received action: {action}")
    print(f"[ARM AGENT] Payload: {json.dumps(payload, indent=2)}")

    if action not in ACTION_CATALOG:
        return {"status": "error", "action": action,
                "message": f"Unknown action '{action}'. Known: {list(ACTION_CATALOG)}"}

    repo_id, episode, desc = ACTION_CATALOG[action]
    print(f"[ARM AGENT] -> {desc}  (replay {repo_id} ep {episode})")

    with arm_lock:
        ok, msg = replay_episode(repo_id, episode)

    return {
        "status": "completed" if ok else "failed",
        "action": action,
        "episode": episode,
        "dataset": repo_id,
        "message": msg,
    }

def handle_client(conn, addr):
    print(f"[ARM AGENT] Connection from {addr}")
    buffer = ""
    try:
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            buffer += chunk.decode("utf-8")

            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                if not line.strip():
                    continue

                data = json.loads(line)
                action = data.get("action", "UNKNOWN")
                payload = data.get("payload", {})

                result = run_robot_macro(action, payload)
                conn.sendall((json.dumps(result) + "\n").encode("utf-8"))
    except Exception as e:
        print(f"[ARM AGENT] Error: {e}")
    finally:
        conn.close()
        print(f"[ARM AGENT] Disconnected {addr}")

def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((HOST, PORT))
    server.listen(5)
    print(f"[ARM AGENT] Listening on {HOST}:{PORT}")

    try:
        while True:
            conn, addr = server.accept()
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
    finally:
        server.close()

if __name__ == "__main__":
    main()