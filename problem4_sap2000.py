"""
Problem 4 - SAP2000 model built automatically through the SAP2000 API (OAPI).

Beam: fixed at x=0, 8 m span (2I) with 30 kN/m, roller at x=8,
2 m overhang to an internal hinge at x=10, 120 kN point load at x=12,
roller at x=14 (members right of x=8 use I).

Requirements (Windows):
  1. SAP2000 installed (v20 or newer, with the API registered - it is by default).
  2. Python 3 for Windows, then:   pip install comtypes
  3. Run:   python problem4_sap2000.py

The script opens SAP2000, builds and runs the model, saves it next to this
file as Problem4.sdb, prints reactions and moments, and leaves SAP2000 open
so you can show the BMD (Moment 3-3) and SFD (Shear 2-2) yourself.
"""
import os
import comtypes.client

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Problem4.sdb")

# ---------- start SAP2000 ----------
helper = comtypes.client.CreateObject("SAP2000v1.Helper")
helper = helper.QueryInterface(comtypes.gen.SAP2000v1.cHelper)
try:
    # attach to the SAP2000 window that is already open
    sap_object = helper.GetObject("CSI.SAP2000.API.SapObject")
    print("Attached to the open SAP2000 window.")
except Exception:
    sap_object = helper.CreateObjectProgID("CSI.SAP2000.API.SapObject")
    sap_object.ApplicationStart()
    print("No open SAP2000 found - started a new one.")
m = sap_object.SapModel
# NOTE: the next lines start a NEW blank model in that window -
# save anything you have open in SAP2000 before running this script.

m.InitializeNewModel(6)          # 6 = kN, m, C
m.File.NewBlank()

# 2D beam in the X-Z plane: UX, UZ, RY active
m.Analyze.SetActiveDOF([True, False, True, False, True, False])

# ---------- material and sections ----------
m.PropMaterial.SetMaterial("CONC", 2)                    # 2 = concrete
m.PropMaterial.SetMPIsotropic("CONC", 25e6, 0.2, 9.9e-6)  # E = 25 GPa (value does not affect forces)

m.PropFrame.SetRectangle("I", "CONC", 0.60, 0.25)        # depth t3, width t2
m.PropFrame.SetRectangle("2I", "CONC", 0.60, 0.25)
# modifiers: Area, As2, As3, Torsion, I22, I33, Mass, Weight
m.PropFrame.SetModifiers("I",  [1, 1, 1, 1, 1, 1, 0, 0])
m.PropFrame.SetModifiers("2I", [1, 1, 1, 1, 1, 2, 0, 0])  # I33 x 2, no self-weight

# ---------- joints ----------
joints = {"A": 0.0, "B": 8.0, "C": 10.0, "D": 12.0, "E": 14.0}
for name, x in joints.items():
    m.PointObj.AddCartesian(x, 0.0, 0.0, "", name)

# ---------- members ----------
members = [("AB", "A", "B", "2I"), ("BC", "B", "C", "I"),
           ("CD", "C", "D", "I"), ("DE", "D", "E", "I")]
for name, i, j, prop in members:
    m.FrameObj.AddByPoint(i, j, "", prop, name)

# ---------- supports ----------
m.PointObj.SetRestraint("A", [True] * 6)                                    # fixed
m.PointObj.SetRestraint("B", [False, False, True, False, False, False])     # roller
m.PointObj.SetRestraint("E", [False, False, True, False, False, False])     # roller

# ---------- internal hinge at C: release M3 at the START of member CD only ----------
release_i = [False, False, False, False, False, True]   # P, V2, V3, T, M2, M3
release_j = [False] * 6
m.FrameObj.SetReleases("CD", release_i, release_j, [0.0] * 6, [0.0] * 6)

# ---------- loads (DEAD pattern, self-weight off) ----------
m.LoadPatterns.SetSelfWTMultiplier("DEAD", 0)
m.FrameObj.SetLoadDistributed("AB", "DEAD", 1, 10, 0, 1, 30, 30)   # force, gravity, 30 kN/m full length
m.PointObj.SetLoadForce("D", "DEAD", [0, 0, -120, 0, 0, 0])         # 120 kN down

# more output stations so the max span moment is captured
for name, *_ in members:
    m.FrameObj.SetOutputStations(name, 1, 0.25, 2)

# ---------- save and run ----------
m.File.Save(MODEL_PATH)
m.Analyze.SetRunCaseFlag("MODAL", False)
m.Analyze.RunAnalysis()

# ---------- results ----------
r = m.Results
r.Setup.DeselectAllCasesAndCombosForOutput()
r.Setup.SetCaseSelectedForOutput("DEAD")

print("\nSUPPORT REACTIONS (DEAD)")
for j in ("A", "B", "E"):
    out = r.JointReact(j, 0, 0, [], [], [], [], [], [], [], [], [], [], [], [])
    f3, m2 = out[8][0], out[10][0]
    print(f"  {j}: Fz = {f3:8.2f} kN   My = {m2:8.2f} kN.m")

print("\nBENDING MOMENT M3 (DEAD)")
peak = (0.0, None)
for name, *_ in members:
    out = r.FrameForce(name, 0, 0, [], [], [], [], [], [], [], [], [], [], [], [], [])
    sta, v2, m3 = out[2], out[9], out[13]
    print(f"  {name}: start M3 = {m3[0]:8.2f}   end M3 = {m3[-1]:8.2f}   "
          f"start V2 = {v2[0]:8.2f}   end V2 = {v2[-1]:8.2f}")
    for s, mm in zip(sta, m3):
        if name == "AB" and abs(mm) > abs(peak[0]) and 0 < s < 8:
            peak = (mm, s)

print("\nEXPECTED (hand calculation):")
print("  Reactions: A = 127.5 kN up + 180 kN.m, B = 172.5 kN up, E = 60 kN up")
print("  Moments: A = -180, max span AB = +90.9 at x = 4.25 m, B = -120, hinge C = 0, D = +120, E = 0")
print("  (SAP may print signs reversed - compare the magnitudes)")
print(f"\nModel saved: {MODEL_PATH}")
print("SAP2000 stays open: Display > Show Forces/Stresses > Frames > Moment 3-3 / Shear 2-2.")
