"""
=====================================================
 5-Finger Independent LED Control — Python Client
 Index  finger → D13  (bit 0)
 Middle finger → D12  (bit 1)
 Ring   finger → D14  (bit 2)
 Pinky  finger → D26  (bit 3)
 Thumb          → D25  (bit 4)
 Multiple fingers = multiple LEDs on simultaneously
=====================================================
 pip install opencv-python mediapipe requests
=====================================================
"""

import cv2
import mediapipe as mp
import requests
import time
import threading

# -------------------------------------------------------
ESP32_IP  = "10.32.128.212"   # <-- your ESP32 IP
ESP32_URL = f"http://{ESP32_IP}"
# -------------------------------------------------------

DEBOUNCE_DELAY = 0.25
PROCESS_EVERY  = 2
BUFFER_SIZE    = 4

mp_hands   = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.65,
    min_tracking_confidence=0.6,
    model_complexity=0
)

# LED metadata — order matches bit position (bit0 to bit4)
LED_META = [
    {"label": "INDEX",  "pin": "D13", "color": (50,  220, 50)},
    {"label": "MIDDLE", "pin": "D12", "color": (50,  180, 255)},
    {"label": "RING",   "pin": "D14", "color": (200, 80,  255)},
    {"label": "PINKY",  "pin": "D27", "color": (255, 160, 0)},
    {"label": "THUMB",  "pin": "D26", "color": (0,   220, 220)},
]

# -------------------------------------------------------
# Async HTTP send
# -------------------------------------------------------
def send_mask(mask: int):
    def _send():
        try:
            resp = requests.get(f"{ESP32_URL}/set?mask={mask}", timeout=1.5)
            print(f"[Python] mask={mask} ({bin(mask)}) → {resp.text}")
        except Exception as e:
            print(f"[Python] HTTP error: {e}")
    threading.Thread(target=_send, daemon=True).start()

# -------------------------------------------------------
# Detect all 5 fingers individually
# Returns tuple of 5 bools: (thumb, index, middle, ring, pinky)
# Reordered to match LED order: (index, middle, ring, pinky, thumb)
# -------------------------------------------------------
def get_finger_states(landmarks, handedness: str) -> tuple:
    # (tip_idx, pip_idx) for each finger
    # Thumb uses x-axis, rest use y-axis
    index_up  = landmarks[8].y  < landmarks[6].y
    middle_up = landmarks[12].y < landmarks[10].y
    ring_up   = landmarks[16].y < landmarks[14].y
    pinky_up  = landmarks[20].y < landmarks[18].y

    # Thumb — compare x depending on hand side
    if handedness == "Right":
        thumb_up = landmarks[4].x < landmarks[3].x
    else:
        thumb_up = landmarks[4].x > landmarks[3].x

    # Order: index, middle, ring, pinky, thumb → maps to D13,D12,D14,D26,D25
    return (index_up, middle_up, ring_up, pinky_up, thumb_up)

# -------------------------------------------------------
# Main
# -------------------------------------------------------
def main():
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[Python] ERROR: Cannot open webcam.")
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    print(f"[Python] ESP32: {ESP32_IP}")
    print("[Python] Index=D13 | Middle=D12 | Ring=D14 | Pinky=D27 | Thumb=D26")
    print("[Python] Multiple fingers = multiple LEDs | Q = quit\n")

    last_mask     = -1
    last_cmd_time = 0
    mask_buffer   = []
    frame_count   = 0
    last_hand_lm  = None
    finger_states = (False,) * 5
    handedness    = "Right"

    WHITE = (255, 255, 255)
    DARK  = (30, 30, 30)
    GRAY  = (150, 150, 150)

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame = cv2.flip(frame, 1)
        h, w  = frame.shape[:2]
        frame_count += 1

        if frame_count % PROCESS_EVERY == 0:
            small = cv2.resize(frame, (320, 240))
            rgb   = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            result = hands.process(rgb)
            rgb.flags.writeable = True

            last_hand_lm  = None
            finger_states = (False,) * 5

            if result.multi_hand_landmarks and result.multi_handedness:
                hand_lm    = result.multi_hand_landmarks[0]
                handedness = result.multi_handedness[0].classification[0].label
                last_hand_lm  = hand_lm
                finger_states = get_finger_states(hand_lm.landmark, handedness)

            # Build 5-bit mask
            mask = sum(int(s) << i for i, s in enumerate(finger_states))

            mask_buffer.append(mask)
            if len(mask_buffer) > BUFFER_SIZE:
                mask_buffer.pop(0)
            stable_mask = max(set(mask_buffer), key=mask_buffer.count)

            now = time.time()
            if stable_mask != last_mask and (now - last_cmd_time) > DEBOUNCE_DELAY:
                send_mask(stable_mask)
                last_mask     = stable_mask
                last_cmd_time = now

        # Draw landmarks
        if last_hand_lm:
            mp_drawing.draw_landmarks(
                frame, last_hand_lm, mp_hands.HAND_CONNECTIONS,
                mp_drawing.DrawingSpec(color=(0, 255, 0),   thickness=2, circle_radius=4),
                mp_drawing.DrawingSpec(color=(255, 255, 0), thickness=2)
            )

        # ---- HUD ----
        # Top bar
        cv2.rectangle(frame, (0, 0), (w, 55), DARK, -1)
        cv2.putText(frame, "5-Finger LED Control", (15, 38),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, WHITE, 2, cv2.LINE_AA)

        # 5 finger status boxes
        box_w = w // 5 - 6
        for i, (state, meta) in enumerate(zip(finger_states, LED_META)):
            x  = 3 + i * (box_w + 6)
            y  = 62
            bh = 70
            bg = meta["color"] if state else (50, 50, 50)
            cv2.rectangle(frame, (x, y), (x + box_w, y + bh), bg, -1)
            cv2.rectangle(frame, (x, y), (x + box_w, y + bh), WHITE, 1)
            cv2.putText(frame, meta["label"],
                        (x + 6, y + 24),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.48, WHITE, 1, cv2.LINE_AA)
            cv2.putText(frame, meta["pin"],
                        (x + 6, y + 44),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.48, WHITE, 1, cv2.LINE_AA)
            cv2.putText(frame, "ON" if state else "OFF",
                        (x + 6, y + 63),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, WHITE, 2, cv2.LINE_AA)

        cv2.putText(frame, f"ESP32: {ESP32_IP}  |  Q = quit",
                    (15, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.5, GRAY, 1, cv2.LINE_AA)

        cv2.imshow("5-Finger LED Control", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    send_mask(0)
    cap.release()
    cv2.destroyAllWindows()
    hands.close()
    print("[Python] Done.")

if __name__ == "__main__":
    main()
