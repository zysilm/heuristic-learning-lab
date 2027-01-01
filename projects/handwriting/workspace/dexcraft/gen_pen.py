# Adapted from DexWriting (Apache-2.0) for HL Lab. Only the free ballpoint pen scene is included.
import os
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")

PEN_LEN = 0.140
PEN_HALF = PEN_LEN / 2
BODY_R = 0.0045
GRIP_R = 0.0042
GRIP_LEN = 0.030
CONE_LEN = 0.012
TIP_R = 0.0006
TIP_Z = -PEN_HALF
CONE_Z = TIP_Z + CONE_LEN              # cone base
GRIP_Z = CONE_Z + GRIP_LEN             # grip / body junction
CAP_Z = PEN_HALF - 0.006               # where the dome starts
