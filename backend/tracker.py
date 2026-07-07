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
    (162, 21), (21, 54), (54, 103), (103, 67), (67, 109), (109, 10),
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

DEFAULT_PARAMS = {
    "faceAngleX": 0.0, "faceAngleY": 0.0, "faceAngleZ": 0.0,
    "eyeLOpen": 1.0, "eyeROpen": 1.0, "mouthOpen": 0.0,
    "browLY": 0.0, "browRY": 0.0,
    "gazeX": 0.0, "gazeY": 0.0,
}

class FaceTracker:
    def __init__(self, smooth_alpha=0.6):
        base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
        options = vision.FaceLandmarkerOptions(
            base_options=base_options,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
            num_faces=1,
            running_mode=vision.RunningMode.IMAGE,
        )
        self.landmarker = vision.FaceLandmarker.create_from_options(options)
        self.smooth_alpha = smooth_alpha
        self.prev_params = dict(DEFAULT_PARAMS)

    def _smooth(self, key, val):
        prev = self.prev_params[key]
        return self.smooth_alpha * val + (1 - self.smooth_alpha) * prev

    def _extract_params(self, lm):

        nose_tip = lm(1)
        left_eye_outer = lm(33)
        right_eye_outer = lm(263)
        left_mouth = lm(61)
        right_mouth = lm(291)

        face_center_x = (left_eye_outer[0] + right_eye_outer[0]) / 2
        angle_x = self._smooth("faceAngleX", (nose_tip[0] - face_center_x) * 180)

        eye_mid_y = (left_eye_outer[1] + right_eye_outer[1]) / 2
        mouth_mid_y = (left_mouth[1] + right_mouth[1]) / 2
        eye_nose = nose_tip[1] - eye_mid_y
        nose_mouth = mouth_mid_y - nose_tip[1]
        ratio = nose_mouth / max(eye_nose, 0.005)
        angle_y = self._smooth("faceAngleY", (ratio - 1.1) * 60)

        angle_z = self._smooth("faceAngleZ", np.degrees(np.arctan2(
            right_eye_outer[1] - left_eye_outer[1],
            right_eye_outer[0] - left_eye_outer[0]
        )) * 2)

        def eye_open(top_idx, bottom_idx, ref_inner, ref_outer):
            top, bottom = lm(top_idx), lm(bottom_idx)
            return np.clip(np.linalg.norm(top - bottom) / max(np.linalg.norm(lm(ref_inner) - lm(ref_outer)), 0.001) * 3, 0, 1)

        eye_l = self._smooth("eyeLOpen", eye_open(159, 145, 33, 133))
        eye_r = self._smooth("eyeROpen", eye_open(386, 374, 362, 263))

        mouth_dist = np.linalg.norm(lm(13) - lm(14))
        mouth_ref = np.linalg.norm(lm(61) - lm(291))
        mouth = self._smooth("mouthOpen", np.clip(mouth_dist / max(mouth_ref, 0.001) * 4, 0, 1))

        brow_l = self._smooth("browLY", np.clip((lm(105)[1] - lm(159)[1]) * 5, -1, 1))
        brow_r = self._smooth("browRY", np.clip((lm(334)[1] - lm(386)[1]) * 5, -1, 1))

        gaze_x = self._smooth("gazeX", np.clip((lm(468)[0] - lm(473)[0]) * 3, -1, 1))
        gaze_y = self._smooth("gazeY", np.clip((lm(468)[1] - lm(473)[1]) * 3, -1, 1))

        self.prev_params.update({
            "faceAngleX": angle_x, "faceAngleY": angle_y, "faceAngleZ": angle_z,
            "eyeLOpen": eye_l, "eyeROpen": eye_r, "mouthOpen": mouth,
            "browLY": brow_l, "browRY": brow_r,
            "gazeX": gaze_x, "gazeY": gaze_y,
        })

    def process_frame(self, frame, return_display=False, display_frame=None):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        results = self.landmarker.detect(mp_image)

        if results.face_landmarks:
            h, w = frame.shape[:2]
            landmarks = results.face_landmarks[0]
            self._extract_params(lambda i: np.array([landmarks[i].x, landmarks[i].y, landmarks[i].z]))

            if return_display and display_frame is not None:
                for i, j in FACE_CONNECTIONS:
                    x1, y1 = int(landmarks[i].x * w), int(landmarks[i].y * h)
                    x2, y2 = int(landmarks[j].x * w), int(landmarks[j].y * h)
                    cv2.line(display_frame, (x1, y1), (x2, y2), (0, 255, 0), 1)
                for lm_pt in landmarks:
                    x, y = int(lm_pt.x * w), int(lm_pt.y * h)
                    cv2.circle(display_frame, (x, y), 1, (0, 255, 0), -1)

        params = dict(self.prev_params)

        if return_display:
            return params, display_frame if display_frame is not None else frame
        return params

    def release(self):
        self.landmarker.close()
