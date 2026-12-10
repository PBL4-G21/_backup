import cv2
import numpy as np

SCREEN_WIDTH = 1920
SCREEN_HEIGHT = 1080
OVERLAP_WIDTH = 1280

image = cv2.imread("test_picture.jpg")
if image is None:
    print("can't load test_picture.jpg")
    exit()

image_height, image_width = image.shape[:2]

# overlap can't be bigger than the image
if image_width <= OVERLAP_WIDTH:
    OVERLAP_WIDTH = image_width // 3

middle = image_width // 2


def make_screen(side):
    if side == "left":
        part = image[:, :middle + OVERLAP_WIDTH // 2]
        fade_mask = np.ones(part.shape[:2], dtype=np.float32)
        fade_mask[:, -OVERLAP_WIDTH:] = np.linspace(1.0, 0.0, OVERLAP_WIDTH)  # fade out on the right
    else:
        part = image[:, middle - OVERLAP_WIDTH // 2:]
        fade_mask = np.ones(part.shape[:2], dtype=np.float32)
        fade_mask[:, :OVERLAP_WIDTH] = np.linspace(0.0, 1.0, OVERLAP_WIDTH)  # fade in on the left

    # multiply each color channel by the mask
    faded_part = part.astype(np.float32)
    for channel in range(3):
        faded_part[:, :, channel] *= fade_mask
    faded_part = faded_part.astype(np.uint8)

    # scale to screen height
    new_width = int(faded_part.shape[1] * SCREEN_HEIGHT / faded_part.shape[0])
    resized_part = cv2.resize(faded_part, (new_width, SCREEN_HEIGHT))

    # if it's wider than the screen just stretch it to fit
    if new_width > SCREEN_WIDTH:
        return cv2.resize(resized_part, (SCREEN_WIDTH, SCREEN_HEIGHT))

    # black background, image goes toward the middle where the projectors meet
    screen = np.zeros((SCREEN_HEIGHT, SCREEN_WIDTH, 3), dtype=np.uint8)
    if side == "left":
        screen[:, SCREEN_WIDTH - new_width:] = resized_part
    else:
        screen[:, :new_width] = resized_part
    return screen


cv2.namedWindow("Left Projector", cv2.WINDOW_NORMAL)
cv2.namedWindow("Right Projector", cv2.WINDOW_NORMAL)
cv2.imshow("Left Projector", make_screen("left"))
cv2.imshow("Right Projector", make_screen("right"))

print("drag each window to its projector, then press f for fullscreen")
print("q to quit")

while True:
    key = cv2.waitKey(100)

    if key == ord("f"):
        cv2.setWindowProperty("Left Projector", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        cv2.setWindowProperty("Right Projector", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

    if key == ord("q"):
        break

cv2.destroyAllWindows()