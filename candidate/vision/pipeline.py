import time
import cv2
from grounder import VisionGrounder, AsyncGroundingWorker
from segmenter_tracker import SegmenterTracker

class VisionPipeline:
    def __init__(self, description, offline=False):
        self.description=description
        self.grounder=VisionGrounder()
        if offline:
            self.grounder.url=self.grounder.key=self.grounder.model=""
        self.worker=AsyncGroundingWorker(self.grounder)
        self.tracker=SegmenterTracker()
        self.frame_idx=0
        self.last_submit=0
        self.last_applied_sync=0
        self.prev_center=None
        self.prev_timestamp=None
        self.start=time.perf_counter()

    def process_frame(self, frame, timestamp, description):
        self.frame_idx += 1
        now=time.perf_counter()
        result,error,sync_time,busy=self.worker.latest()
        if result is None or (self.tracker.status=="LOST") or now-self.last_submit>2.0:
            if self.worker.submit(frame,description):
                self.last_submit=now
        if result is not None and sync_time != self.last_applied_sync:
            self.last_applied_sync = sync_time
            if result.get("present",True) and result.get("bbox"):
                self.tracker.initialize(frame,result["bbox"])
        elif result is not None and sync_time == self.last_applied_sync and result.get("present") is False:
            self.tracker.hsv_mean=None
            self.tracker.status="LOST"

        mask,geom,status,_=self.tracker.process(frame,timestamp)
        H,W=frame.shape[:2]
        elapsed=max(1e-6,time.perf_counter()-self.start)
        fps=self.frame_idx/elapsed
        if geom:
            cx,cy=geom["centroid_px"]
            dt=max(1e-6, timestamp-(self.prev_timestamp or timestamp-0.033))
            displacement=0.0 if self.prev_center is None else ((cx-self.prev_center[0])**2+(cy-self.prev_center[1])**2)**0.5
            self.prev_center=(cx,cy); self.prev_timestamp=timestamp
            velocity=displacement/dt
            area=geom["area_px"]
            geom.update({"centroid_norm":[cx/W,cy/H],
                "area_pct":100.0*area/(W*H),
                "displacement_px":displacement,"velocity_px_s":velocity})
        else:
            geom={"centroid_px":None,"centroid_norm":None,"bbox":None,
                  "orientation_deg":None,"area_px":0,"area_pct":0.0,
                  "displacement_px":0.0,"velocity_px_s":0.0}
        record={"frame_idx":self.frame_idx,"timestamp_ms":float(timestamp*1000),
            "status":status,**geom,"fps_instant":fps,
            "vlm_sync_age_ms":None if not sync_time else (time.time()-sync_time)*1000}
        overlay=frame.copy()
        if mask.any():
            colored=overlay.copy()
            colored[mask>0]=(0,255,0)
            overlay=cv2.addWeighted(overlay,0.65,colored,0.35,0)
            contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(overlay,contours,-1,(0,255,255),2)
            cx,cy=map(int,geom["centroid_px"])
            cv2.drawMarker(overlay,(cx,cy),(0,0,255),cv2.MARKER_CROSS,18,2)
            angle=geom["orientation_deg"]*3.14159265/180
            import math
            end=(int(cx+50*math.cos(angle)),int(cy+50*math.sin(angle)))
            cv2.arrowedLine(overlay,(cx,cy),end,(255,0,0),2)
        cv2.putText(overlay,f"{status} | FPS {fps:.1f}",(12,28),
                    cv2.FONT_HERSHEY_SIMPLEX,.7,(0,255,255),2)
        return {"record":record,"mask":mask,"overlay":overlay}
