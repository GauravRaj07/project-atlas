import time, math
import cv2, numpy as np
from segmenter_tracker import clean_mask, mask_geometry
from pipeline import VisionPipeline

def geometry_test():
    mask=np.zeros((240,320),np.uint8)
    rect=((160,120),(100,40),30)
    box=cv2.boxPoints(rect).astype(np.int32)
    cv2.fillPoly(mask,[box],255)
    g=mask_geometry(clean_mask(mask))
    assert abs(g["centroid_px"][0]-160)<2 and abs(g["centroid_px"][1]-120)<2, g
    assert abs(abs(g["orientation_deg"])-30)<3, g
    assert 3500<g["area_px"]<4500, g
    print("PASS geometry:",g)

def fps_test():
    frame=np.zeros((480,640,3),np.uint8)
    cv2.rectangle(frame,(192,144),(447,335),(0,0,255),-1)
    pipe=VisionPipeline("red square",offline=True)
    lat=[]
    for i in range(180):
        t=time.perf_counter()
        pipe.process_frame(frame,i/30,"red square")
        lat.append((time.perf_counter()-t)*1000)
    avg=sum(lat)/len(lat)
    p95=float(np.percentile(lat,95))
    print(f"FPS benchmark: avg latency={avg:.2f}ms, p95={p95:.2f}ms, throughput={1000/avg:.1f} FPS")
    assert 1000/avg>=15, "Average FPS below 15"



def absence_reacquisition_test():
    from segmenter_tracker import SegmenterTracker

    tracker = SegmenterTracker()
    frame = np.zeros((480,640,3),np.uint8)

    # Object initially visible: red rectangle.
    cv2.rectangle(frame,(220,170),(350,300),(0,0,255),-1)
    assert tracker.initialize(frame,[220,170,131,131])

    mask,geom,status,_ = tracker.process(frame,0.0)
    print("Initial:",status)
    assert status == "TRACKING"

    # Object disappears.
    blank = np.zeros_like(frame)
    states=[]
    for i in range(1,5):
        mask,geom,status,_ = tracker.process(blank,i/30)
        states.append(status)

    print("Absent states:",states)
    assert states[-1] == "LOST"
    assert geom is None or geom["area_px"] == 0

    # Object returns at a new position; simulate a fresh grounding result.
    returned = np.zeros_like(frame)
    cv2.rectangle(returned,(280,180),(410,310),(0,0,255),-1)
    assert tracker.initialize(returned,[280,180,131,131])
    print("After grounding:",tracker.status)
    assert tracker.status == "REACQUIRING"

    mask,geom,status,_ = tracker.process(returned,5/30)
    print("After reacquisition:",status)
    assert status == "TRACKING"
    assert geom is not None and geom["area_px"] > 0
    print("PASS absence and reacquisition")


if __name__=="__main__":
    geometry_test()
    absence_reacquisition_test()
    fps_test()
    print("Verification complete. Absence/reacquisition should also be checked on a test clip.")
