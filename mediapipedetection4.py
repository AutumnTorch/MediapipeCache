import cv2
import mediapipe as mp
import numpy as np
import json
import os
import sys
import random
import time
import RPi.GPIO as GPIO

BUTTON_PIN = 17

GPIO.setmode(GPIO.BCM)
GPIO.setup(BUTTON_PIN, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils

# Only use key upper-body landmarks
important_parts = [
    mp_pose.PoseLandmark.LEFT_SHOULDER.value,
    mp_pose.PoseLandmark.RIGHT_SHOULDER.value,
    mp_pose.PoseLandmark.LEFT_ELBOW.value,
    mp_pose.PoseLandmark.RIGHT_ELBOW.value,
    mp_pose.PoseLandmark.LEFT_WRIST.value,
    mp_pose.PoseLandmark.RIGHT_WRIST.value,
    mp_pose.PoseLandmark.LEFT_HIP.value,
    mp_pose.PoseLandmark.RIGHT_HIP.value,
]

def normalize_landmarks(landmarks):
    points = [(lm.x, lm.y) for i, lm in enumerate(landmarks) if i in important_parts]

    # Use shoulders and hips to define scale and origin
    l_sh = landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value]
    r_sh = landmarks[mp_pose.PoseLandmark.RIGHT_SHOULDER.value]
    l_hip = landmarks[mp_pose.PoseLandmark.LEFT_HIP.value]
    r_hip = landmarks[mp_pose.PoseLandmark.RIGHT_HIP.value]

    cx = (l_sh.x + r_sh.x + l_hip.x + r_hip.x) / 4
    cy = (l_sh.y + r_sh.y + l_hip.y + r_hip.y) / 4
    torso_len = np.linalg.norm(np.array([l_sh.x - l_hip.x, l_sh.y - l_hip.y]))

    normalized = [((x - cx) / torso_len, (y - cy) / torso_len) for x, y in points]
    return normalized

def compare_pose(current, reference, threshold=0.15):
    if len(current) != len(reference):
        return False
    diffs = [np.linalg.norm(np.array(a) - np.array(b)) for a, b in zip(current, reference)]
    return np.mean(diffs) < threshold

def save_pose(name, landmarks):
    norm = normalize_landmarks(landmarks)
    with open(f"pose_{name}.json", "w") as f:
        json.dump(norm, f)
    print(f"✅ Pose '{name}' saved!")

def load_pose(name):
    with open(f"pose_{name}.json", "r") as f:
        return json.load(f)

def create_pose_sequence(pose_names):
    """Create a randomized sequence ensuring disco 1 and disco 2 are always together and Dab is always last"""
    sequence = []
    remaining_poses = pose_names.copy()
    
    # Handle Dab pose specially - always last
    has_dab = "Dab" in remaining_poses
    if has_dab:
        remaining_poses.remove("Dab")
    
    # Handle disco poses specially
    has_disco1 = "Disco-1" in remaining_poses
    has_disco2 = "Disco-2" in remaining_poses
    
    if has_disco1 and has_disco2:
        remaining_poses.remove("Disco-1")
        remaining_poses.remove("Disco-2")
        disco_pair = ["Disco-1", "Disco-2"]
    elif has_disco1:
        remaining_poses.remove("Disco-1")
        disco_pair = ["Disco-1"]
    elif has_disco2:
        remaining_poses.remove("Disco-2")
        disco_pair = ["Disco-2"]
    else:
        disco_pair = []
    
    # Shuffle remaining poses
    random.shuffle(remaining_poses)
    
    # Insert disco pair at random position if it exists
    if disco_pair:
        if len(remaining_poses) == 0:
            sequence = disco_pair
        else:
            insert_pos = random.randint(0, len(remaining_poses))
            sequence = remaining_poses[:insert_pos] + disco_pair + remaining_poses[insert_pos:]
    else:
        sequence = remaining_poses
    
    # Add Dab at the end if it exists
    if has_dab:
        sequence.append("Dab")
    
    return sequence


def main():
    print("waiting for button signal")
    while GPIO.input(BUTTON_PIN) == GPIO.LOW:
    	time.sleep(0.05)
    print("starting now!!!")
    saved_poses = {}
    for file in os.listdir(SCRIPT_DIR):
        if file.startswith("pose_") and file.endswith(".json"):
            path = os.path.join(SCRIPT_DIR, file)
            with open(path, "r") as f:
                saved_poses[file[5:-5]] = json.load(f)
            print(f"Loaded pose: {file}")
    pose_names = list(saved_poses.keys())
    if not pose_names:
        print("No poses found.")
        return

    # Create randomized sequence with disco poses together and Dab last
    pose_sequence = create_pose_sequence(pose_names)
    sequence_index = 0
    
    target_pose_name = pose_sequence[sequence_index]
    print(f"Match this pose: {target_pose_name}")
    target_pose = saved_poses[target_pose_name]
    
    cap = cv2.VideoCapture(0)

    with mp_pose.Pose(min_detection_confidence=0.5,
                      min_tracking_confidence=0.5) as pose:
        last_pose = None
        pose_matched = False
        poses_completed = 0  # Counter for successful poses
        target_pose_name = pose_sequence[sequence_index]
        print(f"🎯 Match this pose: {target_pose_name}")
        target_pose = saved_poses[target_pose_name]

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            image = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            results = pose.process(rgb)
            image = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

            label = ""

            if results.pose_landmarks:
                lm = results.pose_landmarks.landmark
                norm_pose = normalize_landmarks(lm)

                # Try to match with saved poses
                label = None
                if compare_pose(norm_pose, target_pose):
                    label = target_pose_name
                    if not pose_matched:
                        poses_completed += 1  # Increment counter
                        print(f"✅ You matched: {label}! ({poses_completed}/{len(pose_sequence)})")
                        pose_matched = True
                        
                        time.sleep(1)  # Optional: give user a sec before next pose
                        
                        # Move to next pose in sequence (no reshuffling - each pose only once)
                        sequence_index += 1
                        if sequence_index >= len(pose_sequence):
                            print("🎉 You've completed all poses! Great job! 🎉")
                            time.sleep(1)

                            GPIO.cleanup()
			    sys.exit(0)
                        
                        target_pose_name = pose_sequence[sequence_index]
                        print(f"\n🎯 Match this pose: {target_pose_name}")
                        target_pose = saved_poses[target_pose_name]
                        pose_matched = False

            # No video window - running headless
            # Small delay to prevent excessive CPU usage
            time.sleep(0.01)

            # Check for keyboard input (works without window in some environments)
            key = cv2.waitKey(1) & 0xFF
            if key == ord('n'):
                if results.pose_landmarks:
                    pose_name = input("📝 Name this pose: ").strip()
                    save_pose(pose_name, results.pose_landmarks.landmark)
                    saved_poses[pose_name] = load_pose(pose_name)
            elif key == ord('q'):
                break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
