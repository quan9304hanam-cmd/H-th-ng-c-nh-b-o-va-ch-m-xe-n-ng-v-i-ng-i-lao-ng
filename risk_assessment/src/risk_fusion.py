def fuse_risks(static_result,dynamic_result):
    levels=[static_result["level"],dynamic_result["level"]]
    # RED is immediate; otherwise missing/invalid camera prevents declaring GREEN.
    if "RED" in levels: overall="RED"
    elif "FAULT" in levels: overall="FAULT"
    elif "YELLOW" in levels: overall="YELLOW"
    else: overall="GREEN"
    return {"level":overall,"static_level":static_result["level"],
            "dynamic_level":dynamic_result["level"],
            "reasons":static_result.get("reasons",[])+dynamic_result.get("reasons",[]),
            "static":static_result,"dynamic":dynamic_result}
