import RPi.GPIO as GPIO
import time

GPIO.setmode(GPIO.BCM)

BUTTON_PIN = 2

GPIO.setup(BUTTON_PIN, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

try:
	already_pressed = False
	while True:
		if GPIO.input(BUTTON_PIN) == GPIO.HIGH and not already_pressed:
			print("button pressed!")
			already_pressed = True
		elif GPIO.input(BUTTON_PIN) == GPIO.LOW:
			already_pressed = False
		time.sleep(0.01)
except KeyboardInterrupt:
	print("leaving")

finally:
	GPIO.cleanup()
