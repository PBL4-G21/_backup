import cv2
import numpy as np

# --- CONFIGURATION ---
PROJECTOR_WIDTH = 1920
PROJECTOR_HEIGHT = 1080
TARGET_OVERLAP_WIDTH = 1280  # Updated to 1280px overlap

input_image = cv2.imread("test_picture.jpg")
if input_image is None:
    print("Error: Could not load image 'test_picture.jpg'!")
    exit()

img_height, img_width = input_image.shape[:2]
overlap_width = TARGET_OVERLAP_WIDTH

# Safety check if the image is too small for a 1280px overlap
if img_width <= overlap_width:
    overlap_width = img_width // 3
    print(f"Note: Image width ({img_width}px) is smaller than 1280px. Adjusting overlap to {overlap_width}px.")

half_width = img_width // 2
overlap_start = half_width - (overlap_width // 2)
right_feed = input_image[:, overlap_start:].copy()

# Create linear alpha gradient mask for edge blending
right_mask = np.ones((img_height, right_feed.shape[1]), dtype=np.float32)
for i in range(overlap_width):
    alpha = i / overlap_width
    if i < right_feed.shape[1]:
        right_mask[:, i] = alpha

right_mask_3ch = cv2.merge([right_mask, right_mask, right_mask])
blended_right = (right_feed.astype(np.float32) * right_mask_3ch).astype(np.uint8)

# Left-align for the Right Projector
def fit_left_aligned(feed, target_w, target_h):
    h, w = feed.shape[:2]
    canvas = np.zeros((target_h, target_w, 3), dtype=np.uint8)
    scale = target_h / h
    new_w = int(w * scale)
    resized = cv2.resize(feed, (new_w, target_h))
    
    if new_w <= target_w:
        canvas[:, :new_w] = resized
    else:
        canvas = cv2.resize(feed, (target_w, target_h))
    return canvas

final_right = fit_left_aligned(blended_right, PROJECTOR_WIDTH, PROJECTOR_HEIGHT)

window_name = "Right Projector"
cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
cv2.setWindowProperty(window_name, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
cv2.imshow(window_name, final_right)

print("Right projector feed running. Press any key to exit.")
cv2.waitKey(0)
cv2.destroyAllWindows()