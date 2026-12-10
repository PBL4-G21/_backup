"""!
@package stitcher
@brief Two-projector image stitching and edge blending (PBL4 Group G2-1).

Processing order for one projector:
  1. ImageSource   – read the picture.
  2. Geometry      – work out the overlap and scale the picture to the combined canvas.
  3. BlendMask     – fade this projector's half inside the overlap.
  4. Keystone      – pre-warp the half so it lands as a rectangle on the wall.
  5. ProjectorWindow – show the result full-screen.

Pipeline ties these steps together.
"""
