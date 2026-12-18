import json, time
from pathlib import Path
from camera_risk import assess_camera
from risk_fusion import fuse_risks

class TwoCameraRiskAssessment:
    def __init__(self,config_dir="configs",class_names=None,max_frame_age_s=1.0):
        self.class_names=class_names
        self.max_frame_age_s=float(max_frame_age_s)
        self.configs={}
        for cam in ("static","dynamic"):
            with open(Path(config_dir)/f"{cam}_camera.json",encoding="utf-8") as f:
                self.configs[cam]=json.load(f)

    def _one(self,cam,objects,frame,timestamp,now):
        if frame is None or timestamp is None:
            return {"camera":cam,"level":"FAULT","reasons":[f"{cam}: frame/timestamp missing"]}
        age=now-float(timestamp)
        if age>self.max_frame_age_s or age<-.5:
            return {"camera":cam,"level":"FAULT","reasons":[f"{cam}: stale/invalid frame timestamp"]}
        return assess_camera(cam,objects,frame.shape,self.configs[cam],self.class_names)

    def evaluate(self,static_objects,static_frame,dynamic_objects,dynamic_frame,
                 static_timestamp=None,dynamic_timestamp=None,now=None):
        now=time.time() if now is None else float(now)
        s=self._one("static",static_objects,static_frame,static_timestamp,now)
        d=self._one("dynamic",dynamic_objects,dynamic_frame,dynamic_timestamp,now)
        out=fuse_risks(s,d)
        out["timestamp"]=now
        return out

    @staticmethod
    def draw(frame,result,config):
        import cv2
        from zone_manager import draw_zone
        if frame is None: return None
        frame=frame.copy()
        frame=draw_zone(frame,config.get("warning_zone",[]),(0,200,255),"WARNING")
        frame=draw_zone(frame,config.get("danger_zone",[]),(0,0,255),"DANGER")
        level=result.get("level","FAULT")
        color={"GREEN":(0,180,0),"YELLOW":(0,200,255),"RED":(0,0,255),"FAULT":(128,128,128)}[level]
        cv2.putText(frame,f'{result.get("camera","CAMERA")}: {level}',(20,35),
                    cv2.FONT_HERSHEY_SIMPLEX,.9,color,2)
        return frame
