import argparse, json, time
from pathlib import Path
import cv2
from pipeline import VisionPipeline

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--prompt",required=True)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--video")
    group.add_argument("--live",help="webcam index or directory of image frames")
    p.add_argument("--offline",action="store_true")
    p.add_argument("--preview",action="store_true")
    args=p.parse_args()
    out=Path("out"); out.mkdir(exist_ok=True)
    cap=None
    if args.video:
        cap=cv2.VideoCapture(args.video)
    elif args.live.isdigit():
        cap=cv2.VideoCapture(int(args.live))
    else:
        paths=sorted(Path(args.live).glob("*"))
        frames=[cv2.imread(str(x)) for x in paths]
        frames=[x for x in frames if x is not None]
        cap=None
    pipeline=VisionPipeline(args.prompt,args.offline)
    log=open(out/"tracks.jsonl","w",encoding="utf-8")
    writer=None
    idx=0
    try:
        while True:
            if cap is not None:
                ok,frame=cap.read()
                if not ok: break
                timestamp=cap.get(cv2.CAP_PROP_POS_MSEC)/1000
                if timestamp<=0: timestamp=time.time()
            else:
                if idx>=len(frames): break
                frame=frames[idx]; timestamp=idx/30
            result=pipeline.process_frame(frame,timestamp,args.prompt)
            log.write(json.dumps(result["record"])+"\n")
            if writer is None:
                h,w=frame.shape[:2]
                writer=cv2.VideoWriter(str(out/"annotated.mp4"),
                    cv2.VideoWriter_fourcc(*"mp4v"),30,(w,h))
            writer.write(result["overlay"])
            if args.preview:
                cv2.imshow("Prompt-driven vision",result["overlay"])
                if cv2.waitKey(1)&0xFF==ord("q"): break
            idx+=1
    finally:
        log.close()
        if cap is not None: cap.release()
        if writer is not None: writer.release()
        cv2.destroyAllWindows()
    print(f"Processed {idx} frames. Output: {out.resolve()}")

if __name__=="__main__":
    main()
