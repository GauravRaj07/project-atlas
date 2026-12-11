import cv2
import numpy as np

def clean_mask(mask):
    mask = (mask > 0).astype(np.uint8) * 255
    kernel = np.ones((3,3), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
    if count <= 1:
        return np.zeros_like(mask)
    idx = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    out = np.zeros_like(mask)
    out[labels == idx] = 255
    return out

def mask_geometry(mask):
    ys, xs = np.where(mask > 0)
    if len(xs) < 5:
        return None
    x, y = int(xs.min()), int(ys.min())
    w, h = int(xs.max()-x+1), int(ys.max()-y+1)
    cx, cy = float(xs.mean()), float(ys.mean())
    points = np.column_stack((xs, ys)).astype(np.float32)
    mean, eigenvectors, eigenvalues = cv2.PCACompute2(points, mean=np.empty((0)))
    theta = float(np.degrees(np.arctan2(eigenvectors[0,1], eigenvectors[0,0])))
    return {"centroid_px":[cx,cy], "bbox":[x,y,w,h],
            "orientation_deg":theta, "area_px":int(len(xs))}

class SegmenterTracker:
    def __init__(self):
        self.bbox = None
        self.center = None
        self.hsv_mean = None
        self.misses = 0
        self.previous_center = None
        self.previous_time = None
        self.status = "LOST"

    def initialize(self, frame, bbox):
        H, W = frame.shape[:2]
        x,y,w,h = map(int, bbox)
        x=max(0,x); y=max(0,y); w=min(W-x,max(1,w)); h=min(H-y,max(1,h))
        roi = frame[y:y+h, x:x+w]
        if roi.size == 0:
            return False
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        self.hsv_mean = np.median(hsv.reshape(-1,3), axis=0)
        self.bbox = (x,y,w,h)
        self.center = (x+w/2,y+h/2)
        self.misses = 0
        self.status = "REACQUIRING"
        return True

    def process(self, frame, timestamp):
        H,W = frame.shape[:2]
        if self.hsv_mean is None:
            self.status = "LOST"
            return np.zeros((H,W),np.uint8), None, self.status, 0.0

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        # Adaptive color likelihood around the grounded ROI's median HSV.
        dh = cv2.absdiff(hsv[:,:,0], np.full(hsv[:,:,0].shape, int(self.hsv_mean[0]), dtype=np.uint8))
        ds = cv2.absdiff(hsv[:,:,1], np.full(hsv[:,:,1].shape, int(self.hsv_mean[1]), dtype=np.uint8))
        dv = cv2.absdiff(hsv[:,:,2], np.full(hsv[:,:,2].shape, int(self.hsv_mean[2]), dtype=np.uint8))
        mask = ((dh < 12) & (ds < 75) & (dv < 75)).astype(np.uint8)*255

        # Select the component nearest the predicted location, not simply any pixel.
        count, labels, stats, centers = cv2.connectedComponentsWithStats(mask,8)
        chosen = None
        if count > 1:
            px,py = self.center
            candidates=[]
            for i in range(1,count):
                area=stats[i,cv2.CC_STAT_AREA]
                if area < 30:
                    continue
                cx,cy=centers[i]
                distance=np.hypot(cx-px,cy-py)
                candidates.append((distance + 0.015*area, i))
            if candidates:
                _, chosen=min(candidates)
        if chosen is None:
            self.misses += 1
            if self.misses >= 3:
                self.status = "LOST"
            else:
                self.status = "REACQUIRING"
            return np.zeros((H,W),np.uint8), None, self.status, 0.0

        raw=(labels==chosen).astype(np.uint8)*255
        cleaned=clean_mask(raw)
        geom=mask_geometry(cleaned)
        if geom is None:
            self.misses += 1
            self.status = "LOST" if self.misses>=3 else "REACQUIRING"
            return np.zeros((H,W),np.uint8), None, self.status, 0.0

        cx,cy=geom["centroid_px"]
        # Reject large jumps to avoid mask teleportation.
        if self.center is not None and np.hypot(cx-self.center[0],cy-self.center[1]) > max(100, 0.35*max(H,W)):
            self.misses += 1
            self.status = "LOST" if self.misses>=3 else "REACQUIRING"
            return np.zeros((H,W),np.uint8), None, self.status, 0.0

        self.previous_center=self.center
        self.center=(cx,cy)
        x,y,w,h=geom["bbox"]
        self.bbox=(x,y,w,h)
        self.misses=0
        self.status="TRACKING"
        return cleaned, geom, self.status, 1.0
