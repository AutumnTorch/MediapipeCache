import cv2

for i in range(5):
	cap = cv2.VideoCapture(i)
	if cap.isOpened():
		print(f"camera found at index {i}")
		cap.release()
	else:
		print(f"no camera at index {i}")
