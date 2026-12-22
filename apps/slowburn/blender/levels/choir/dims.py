"""The Choir Loft in numbers. Blender axes, metres; the Runner walks towards +y.

    y -20.8  street doors           lobby     11 x 9    z 0 .. 3.9     mirrors east, cloakroom west
    y -10.6  mouth of the throat    throat   3.6 x 10.6 z 0 .. 3.1     ten light arches
    y   0    the Loft               hall      26 x 24   z 0 .. 8       gallery west, south, east at z 3.7
             dance floor 11 x 11, sunk two steps, centre (0, 11.1)
             bar under the east gallery, booths under the west one
             stage at the north end, deck z 0.9, a stair on either side of it up to the galleries
    y  -6.6 .. 0, z 3.7              VIP lounge, over the throat, looking north through glass
    y  24.35 .. 33                   backstage: drum of light, loading door west (exit)

    Way round: lobby > throat > floor > either stair > gallery and VIP > door at the north end of the east gallery >
    down the back stair > drum room > loading door. Crew passages under the galleries join floor and backstage once
    the gallery is won, so the last fight has a loop to run round.
    Clear lanes: floor 15 m north-south, 15 m west-east (booths to bar), backstage 11 m, void across the gallery 18 m.
"""
# hall
LX, LY, LH = 13.0, 24.0, 8.0
T = 0.35                                        # outer walls
# lobby and porch
BX, BY0, BY1, BH = 5.5, -19.6, -10.6, 3.9
PORCH = 1.2
# throat
TW, TH = 3.6, 3.1
# gallery: deck height, thickness, edge of the side galleries, edge of the south one
GZ, GT, GX, GY = 3.7, 0.25, 8.95, 3.4
UNDER = GZ - GT
# dance floor
DX, DY0, DY1, DZ = 5.5, 5.6, 16.6, -0.34
DC = (0.0, 11.1)
# stage
SX, SY, SZ = 7.0, 18.7, 0.9
# stairs beside the stage: 20 steps
STN, STR, STG = 20, 0.185, 0.28
ST0, ST1 = 7.1, 8.9                             # between these x
STY0 = 16.4
STY1 = STY0 + STN * STG                         # 22.0, then a landing to the north wall
COLS = (3.05, 8.4, 13.4, 18.4)                  # ribs overhead
COLS_W, COLS_E = (3.05, 9.35, 14.75), (3.05, 10.7)  # columns: between the booths, and one wide bay for the bar
CX = 9.22                                       # their distance from the axis
# VIP
VX, VY, VH = 7.0, -6.6, 3.25
# crew passages under the galleries
CREW = 17.2
# backstage
KY0, KY1, KH = LY + T, 33.0, 7.2
DRUM = (0.0, 28.9)
DRUM_R = 1.95
DOCK_Y, DOCK_W, DOCK_H = 29.4, 4.2, 3.7
