import os
import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

MODEL_PATH = os.path.join(os.path.dirname(__file__), 'face_landmarker.task')

FACE_CONNECTIONS = [
    (10, 338), (338, 297), (297, 332), (332, 284), (284, 251),
    (251, 389), (389, 356), (356, 454), (454, 323), (323, 361),
    (361, 288), (288, 397), (397, 365), (365, 379), (379, 378),
    (378, 400), (400, 377), (377, 152), (152, 148), (148, 176),
    (176, 149), (149, 150), (150, 136), (136, 172), (172, 58),
    (58, 132), (132, 93), (93, 234), (234, 127), (127, 162),
    (162, 21), (21, 54), (54, 103), (103, 67), (67, 109),
    (109, 10),
    (9, 151), (151, 108), (108, 69), (69, 104), (104, 68),
    (68, 71), (71, 139), (139, 34), (34, 227),
    (137, 177), (177, 215), (215, 138), (138, 135), (135, 169),
    (169, 170), (170, 140), (140, 171), (171, 56),
    (126, 217), (217, 36), (36, 142), (142, 203), (203, 49),
    (49, 20), (20, 61), (61, 40), (40, 118), (118, 120),
    (120, 47), (47, 100), (100, 45), (45, 4), (4, 275),
    (275, 210), (210, 211), (211, 32), (32, 375),
    (33, 7), (7, 163), (163, 144), (144, 145), (145, 153),
    (153, 154), (154, 155), (155, 133),
    (246, 161), (161, 160), (160, 159), (159, 158), (158, 157),
    (157, 173), (173, 133),
    (362, 382), (382, 381), (381, 380), (380, 374), (374, 373),
    (373, 390), (390, 249), (249, 263),
    (466, 388), (388, 387), (387, 386), (386, 385), (385, 384),
    (384, 398), (398, 466),
]

class FaceTracker:
    def __init__(self):
        base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
        options = vision.FaceLandmarkerOptions(
            base_options=base_options,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
            num_faces=1,
            running_mode=vision.RunningMode.IMAGE,
        )
        self.landmarker = vision.FaceLandmarker.create_from_options(options)
        self.prev_params = {}

    def _smooth(self, key, val, alpha=0.6):
        if key in self.prev_params:
            return alpha * val + (1 - alpha) * self.prev_params[key]
        return val

    def process_frame(self, frame, return_display=False, display_frame=None):
        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        results = self.landmarker.detect(mp_image)

        params = {
            "faceAngleX": 0.0,
            "faceAngleY": 0.0,
            "faceAngleZ": 0.0,
            "eyeLOpen": 1.0,
            "eyeROpen": 1.0,
            "mouthOpen": 0.0,
            "browLY": 0.0,
            "browRY": 0.0,
            "gazeX": 0.0,
            "gazeY": 0.0,
        }

        if results.face_landmarks:
            landmarks = results.face_landmarks[0]

            def lm(i):
                return np.array([landmarks[i].x, landmarks[i].y, landmarks[i].z])

            nose_tip = lm(1)
            chin = lm(152)
            left_eye_outer = lm(33)
            right_eye_outer = lm(263)

            face_center_x = (left_eye_outer[0] + right_eye_outer[0]) / 2
            params["faceAngleX"] = self._smooth("faceAngleX", (nose_tip[0] - face_center_x) * 100)

            face_center_y = (nose_tip[1] + chin[1]) / 2
            params["faceAngleY"] = self._smooth("faceAngleY", (nose_tip[1] - face_center_y) * -80)

            eye_line_angle = np.degrees(np.arctan2(
                right_eye_outer[1] - left_eye_outer[1],
                right_eye_outer[0] - left_eye_outer[0]
            ))
            params["faceAngleZ"] = self._smooth("faceAngleZ", eye_line_angle * 2)

            left_eye_top = lm(159)
            left_eye_bottom = lm(145)
            left_eye_dist = np.linalg.norm(left_eye_top - left_eye_bottom)
            left_eye_ref = np.linalg.norm(lm(33) - lm(133))
            params["eyeLOpen"] = self._smooth("eyeLOpen", np.clip(left_eye_dist / left_eye_ref * 3, 0, 1))

            right_eye_top = lm(386)
            right_eye_bottom = lm(374)
            right_eye_dist = np.linalg.norm(right_eye_top - right_eye_bottom)
            right_eye_ref = np.linalg.norm(lm(362) - lm(263))
            params["eyeROpen"] = self._smooth("eyeROpen", np.clip(right_eye_dist / right_eye_ref * 3, 0, 1))

            mouth_top = lm(13)
            mouth_bottom = lm(14)
            mouth_dist = np.linalg.norm(mouth_top - mouth_bottom)
            mouth_ref = np.linalg.norm(lm(61) - lm(291))
            params["mouthOpen"] = self._smooth("mouthOpen", np.clip(mouth_dist / mouth_ref * 4, 0, 1))

            left_brow = lm(105)
            left_eye_up = lm(159)
            params["browLY"] = self._smooth("browLY", np.clip((left_brow[1] - left_eye_up[1]) * 5, -1, 1))

            right_brow = lm(334)
            right_eye_up = lm(386)
            params["browRY"] = self._smooth("browRY", np.clip((right_brow[1] - right_eye_up[1]) * 5, -1, 1))

            left_iris = lm(468)
            left_eye_center = lm(473)
            params["gazeX"] = self._smooth("gazeX", np.clip((left_iris[0] - left_eye_center[0]) * 3, -1, 1))
            params["gazeY"] = self._smooth("gazeY", np.clip((left_iris[1] - left_eye_center[1]) * 3, -1, 1))

            if return_display and display_frame is not None:
                for (i, j) in FACE_CONNECTIONS:
                    x1, y1 = int(landmarks[i].x * w), int(landmarks[i].y * h)
                    x2, y2 = int(landmarks[j].x * w), int(landmarks[j].y * h)
                    cv2.line(display_frame, (x1, y1), (x2, y2), (0, 255, 0), 1)

                for landmark in landmarks:
                    x, y = int(landmark.x * w), int(landmark.y * h)
                    cv2.circle(display_frame, (x, y), 1, (0, 255, 0), -1)

        self.prev_params = params.copy()

        if return_display:
            return params, display_frame if display_frame is not None else frame
        return params

    def release(self):
        self.landmarker.close()
