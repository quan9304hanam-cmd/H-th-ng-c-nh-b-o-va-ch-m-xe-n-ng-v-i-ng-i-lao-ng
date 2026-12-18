from zone_manager import polygon_pixels, inside, ground_point

PERSON={"person","pedestrian","worker","human"}
FORKLIFT={"forklift","lift_truck","lifttruck"}

def get_name(obj,names=None):
    n=str(obj.get("class_name",obj.get("name",""))).strip().lower()
    if n: return n
    cid=obj.get("class_id")
    if names is not None and cid is not None:
        try: return str(names[int(cid)]).strip().lower()
        except (KeyError,IndexError,TypeError,ValueError): pass
    return "unknown"

def assess_camera(camera,objects,frame_shape,config,names=None):
    warn=polygon_pixels(config.get("warning_zone",[]),frame_shape)
    danger=polygon_pixels(config.get("danger_zone",[]),frame_shape)
    hazard={str(x).lower() for x in config.get("hazard_classes",["person"])}
    result={"camera":camera,"level":"GREEN","reasons":[],
            "objects_in_warning":[],"objects_in_danger":[],
            "forklift_detected":False,"observed_classes":[]}
    for obj in objects or []:
        name=get_name(obj,names)
        if name not in result["observed_classes"]: result["observed_classes"].append(name)
        if name in FORKLIFT: result["forklift_detected"]=True
        if name not in hazard: continue
        pt=ground_point(obj)
        if pt is None: continue
        item={"track_id":obj.get("track_id"),"class_name":name,
              "confidence":float(obj.get("confidence",0.0)),
              "point":[float(pt[0]),float(pt[1])]}
        if inside(pt,danger): result["objects_in_danger"].append(item)
        elif inside(pt,warn): result["objects_in_warning"].append(item)
    if result["objects_in_danger"]:
        result["level"]="RED"
        result["reasons"].append(f"{camera}: hazard object inside danger zone")
    elif result["objects_in_warning"]:
        result["level"]="YELLOW"
        result["reasons"].append(f"{camera}: hazard object inside warning zone")
    elif warn is None or danger is None:
        result["level"]="FAULT"
        result["reasons"].append(f"{camera}: warning/danger polygons not configured")
    return result
