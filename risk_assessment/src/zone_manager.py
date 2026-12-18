import cv2
import numpy as np

def polygon_pixels(points, shape):
    h,w=shape[:2]
    if not points or len(points)<3: return None
    return np.array([[round(x*(w-1)),round(y*(h-1))] for x,y in points],dtype=np.int32).reshape((-1,1,2))

def inside(point, poly):
    return poly is not None and cv2.pointPolygonTest(poly,(float(point[0]),float(point[1])),False)>=0

def ground_point(obj):
    if all(k in obj for k in ("x1","y1","x2","y2")):
        return ((float(obj["x1"])+float(obj["x2"]))/2,float(obj["y2"]))
    if "cx" in obj and "cy" in obj: return (float(obj["cx"]),float(obj["cy"]))
    return None

def draw_zone(frame, points, color, label, alpha=.16):
    poly=polygon_pixels(points,frame.shape)
    if poly is None: return frame
    overlay=frame.copy()
    cv2.fillPoly(overlay,[poly],color)
    cv2.addWeighted(overlay,alpha,frame,1-alpha,0,frame)
    cv2.polylines(frame,[poly],True,color,2)
    x,y=poly[0][0]
    cv2.putText(frame,label,(int(x),max(20,int(y)-8)),cv2.FONT_HERSHEY_SIMPLEX,.55,color,2)
    return frame
