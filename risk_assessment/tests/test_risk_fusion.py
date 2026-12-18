from risk_fusion import fuse_risks
def r(x): return {"level":x,"reasons":[]}
def test_red(): assert fuse_risks(r("RED"),r("FAULT"))["level"]=="RED"
def test_fault(): assert fuse_risks(r("GREEN"),r("FAULT"))["level"]=="FAULT"
def test_yellow(): assert fuse_risks(r("GREEN"),r("YELLOW"))["level"]=="YELLOW"
def test_green(): assert fuse_risks(r("GREEN"),r("GREEN"))["level"]=="GREEN"
