"""The Runner's proportions: a slim fit-body made of posed primitives (never exported, only for fitting and collision),
the rig with its coat chains, and the DESIGN POSE.

Garments are drawn and simulated in the design pose (arms down and forward, elbows bent: the middle of everything the
game does with them) and then skinned backwards into the T-pose. The folds are therefore right where the player looks.
"""
import numpy as np

from common import sdf
from common.mesh import curve
from common.rig import Rig, Clips, qmul, qrot, qmat, blend

CORE = Rig.load()
B = CORE.index
H = CORE.head

# coat chains: angle from the front (degrees, towards the character's left) -> refined by the skirt build
CHAIN_Y = (0.95, 0.785, 0.62)      # shorter sails than the first cut: tips sit just below the knee
CHAIN_ANGLE = {'fl': 44, 'fr': -44, 'sl': 92, 'sr': -92, 'bl': 140, 'br': -140, 'bc': 180}
CHAIN_ORDER = ['fl', 'fr', 'sl', 'sr', 'bl', 'br', 'bc']


def mirror_q(q):
    return q * np.array([1, -1, -1, 1.0])


def design_pose(arm=0.46):
    """Core-bone local rotations of the design pose: torso and legs as in the T-pose, both arms half way between hanging
    and aiming (taken from the right arm of the real clips, mirrored to the left)."""
    cl = Clips()
    a, b = cl.pose('Idle_Loop', u=0), cl.pose('Pistol_Aim_Neutral', u=0)
    m = blend(a, b, arm)[1]
    q = np.zeros((22, 4))
    q[:, 3] = 1
    for r, l in (('uarm_r', 'uarm_l'), ('farm_r', 'farm_l'), ('hand_r', 'hand_l'), ('clav_r', 'clav_l')):
        v = m[B[r]]
        q[B[r]] = v
        q[B[l]] = mirror_q(v)
    # keep the elbows clear of the body
    return H[0].copy(), q


class Pose:
    """World transforms of the core rig in one pose, with helpers to move points between bind pose and here."""

    def __init__(self, hips, local, rig=CORE):
        self.rig = rig
        self.p, self.q = rig.fk(hips, local)
        self.R = qmat(self.q)

    def bone(self, name, pts):
        """Bind-pose points rigidly attached to one bone -> posed."""
        i = self.rig.index[name]
        return (np.asarray(pts, float) - self.rig.head[i]) @ self.R[i].T + self.p[i]

    def bone_dir(self, name, d):
        return np.asarray(d, float) @ self.R[self.rig.index[name]].T

    def unbone(self, name, pts):
        i = self.rig.index[name]
        return (np.asarray(pts, float) - self.p[i]) @ self.R[i] + self.rig.head[i]

    def joint(self, name):
        return self.p[self.rig.index[name]]


REST = Pose(*CORE.rest())
DESIGN = Pose(*design_pose())


def fit_body(pose, grow=0.0, arms=True, legs=True, head=True, hands=False):
    """Smooth union of anatomical primitives in the given pose."""
    fs = []
    g = grow

    def cap(bone, a, b, ra, rb, squash=None):
        a, b = pose.bone(bone, [a, b])
        fs.append(sdf.cone(a, b, ra + g, rb + g, squash, up=pose.bone_dir(bone, (0, 0, 1))))

    def ell(bone, c, r):
        i = pose.rig.index[bone]
        fs.append(sdf.ellipsoid(pose.bone(bone, c), np.asarray(r) + g, pose.R[i].T))
    ell('spine3', (0, 1.335, -0.020), (0.150, 0.150, 0.108))
    ell('spine2', (0, 1.19, 0.004), (0.127, 0.15, 0.096))
    ell('spine1', (0, 1.07, 0.004), (0.121, 0.13, 0.094))
    ell('hips', (0, 0.955, -0.010), (0.132, 0.110, 0.100))
    cap('spine3', (-0.12, 1.445, -0.055), (0.12, 1.445, -0.055), 0.050, 0.050)
    cap('neck', (0, 1.46, -0.022), (0, 1.60, 0.0), 0.055, 0.053)
    if head:
        ell('head', (0, 1.705, 0.004), (0.080, 0.120, 0.100))
    for s, x in (('l', 1), ('r', -1)):
        if arms:
            cap('uarm_' + s, (x * 0.192, 1.4408, -0.0654), (x * 0.4663, 1.4408, -0.0701), 0.053, 0.041)
            cap('farm_' + s, (x * 0.4663, 1.4408, -0.0701), (x * 0.7389, 1.4408, -0.0654), 0.043, 0.029)
            if hands:
                cap('hand_' + s, (x * 0.7389, 1.4408, -0.0654), (x * 0.82, 1.4408, -0.0654), 0.034, 0.044)
        if legs:
            cap('thigh_' + s, (x * 0.089, 0.900, -0.004), (x * 0.089, 0.5318, 0.004), 0.0735, 0.0475)
            ell('thigh_' + s, (x * 0.070, 0.885, -0.052), (0.072, 0.080, 0.070))
            cap('calf_' + s, (x * 0.089, 0.5318, 0.002), (x * 0.089, 0.1037, -0.0358), 0.0475, 0.034)
            ell('calf_' + s, (x * 0.090, 0.390, -0.028), (0.0475, 0.110, 0.0520))
    return sdf.union(*fs, k=0.035)


# ---------------------------------------------------------------- the coat's design surface (torso and sleeves, design pose)
# half width, front depth, back depth, squareness by height. Cropped, fitted, cinched at the belt, easy across the back.
_w = curve([(0.90, .160), (0.95, .149), (1.00, .1345), (1.03, .1315), (1.07, .1360), (1.13, .1465), (1.20, .1595), (1.28, .1710), (1.35, .1755), (1.41, .1690), (1.45, .1550), (1.48, .1370), (1.505, .1150), (1.53, .0950), (1.56, .0860), (1.60, .0840)])
_f = curve([(0.90, .126), (0.95, .117), (1.00, .1045), (1.03, .1025), (1.07, .1070), (1.13, .1160), (1.20, .1225), (1.28, .1250), (1.35, .1195), (1.41, .1030), (1.45, .0860), (1.48, .0740), (1.505, .0675), (1.53, .0660), (1.60, .0660)])
_b = curve([(0.90, -.150), (0.95, -.135), (1.00, -.1160), (1.03, -.1120), (1.07, -.1165), (1.13, -.1290), (1.20, -.1460), (1.28, -.1615), (1.35, -.1680), (1.41, -.1610), (1.45, -.1490), (1.48, -.1345), (1.505, -.1230), (1.53, -.1150), (1.60, -.1110)])
_n = curve([(0.90, 2.15), (1.03, 2.2), (1.20, 2.4), (1.35, 2.6), (1.45, 2.4), (1.52, 2.0)])


def torso_field(p, grow=0.0):
    """Super-elliptic cross-sections by height. Not a true distance, but smooth and close to one near the surface."""
    y = p[:, 1]
    w, f, b, n = _w(y) + grow, _f(y) + grow, _b(y) - grow, _n(y)
    zc = 0.5 * (f + b)
    d = 0.5 * (f - b)
    q = (np.abs(p[:, 0] / w) ** n + np.abs((p[:, 2] - zc) / d) ** n) ** (1 / n)
    return (q - 1) * np.minimum(w, d)


SLEEVE_R = curve([(-0.10, .028), (0.0, .0350), (0.06, .0510), (0.12, .0630), (0.18, .0660), (0.24, .0640), (0.30, .0615), (0.38, .0560), (0.47, .0510), (0.56, .0480)])


def arm_path(pose, s, n=80):
    """Shoulder -> elbow -> wrist, with a soft elbow. Returns points and arc length (0 at the shoulder joint)."""
    a, e, w = pose.joint('uarm_' + s), pose.joint('farm_' + s), pose.joint('hand_' + s)
    t = np.linspace(-0.12, 1, n)
    L1, L2 = np.linalg.norm(e - a), np.linalg.norm(w - e)
    d1, d2 = (e - a) / L1, (w - e) / L2
    L = L1 + L2
    s_ = t * L
    P = np.where((s_ < L1)[:, None], a + d1 * s_[:, None], e + d2 * (s_ - L1)[:, None])
    # round the corner a little so the sleeve does not kink
    r = 0.05
    m = np.abs(s_ - L1) < r
    u = (s_[m] - (L1 - r)) / (2 * r)
    p0, p1, p2 = e - d1 * r, e, e + d2 * r
    P[m] = ((1 - u) ** 2)[:, None] * p0 + (2 * u * (1 - u))[:, None] * p1 + (u ** 2)[:, None] * p2
    return P, s_


def sleeve_field(pose, s, grow=0.0):
    P, sl = arm_path(pose, s, 40)
    R = SLEEVE_R(sl) + grow
    from scipy.spatial import cKDTree

    def f(p):
        a, b = P[:-1], P[1:]
        ab = b - a
        L2 = np.sum(ab * ab, 1)
        q = p[:, None] - a[None]
        t = np.clip(np.einsum('nki,ki->nk', q, ab) / L2, 0, 1)
        d = np.linalg.norm(q - t[..., None] * ab[None], axis=2) - (R[:-1] + (R[1:] - R[:-1]) * t)
        return sdf.smin(d.min(1), np.partition(d, 1, axis=1)[:, 1], 0.004)
    return f


def coat_field(pose=DESIGN, grow=0.0, k=0.05):
    sl, sr = sleeve_field(pose, 'l', grow), sleeve_field(pose, 'r', grow)
    # the yoke: a soft slope from the neck to the point of the shoulder, so the sleeve head does not puff up
    yk = []
    for s, x in (('l', 1), ('r', -1)):
        j = pose.joint('uarm_' + s)
        yk.append(sdf.cone((x * 0.070, 1.470, -0.046), j + np.array([-x * 0.012, 0.004, -0.004]), 0.061 + grow, 0.034 + grow))
    yoke = sdf.union(*yk, k=0.02)

    def f(p):
        d = sdf.smin(torso_field(p, grow), yoke(p), 0.045)
        return sdf.smin(sdf.smin(d, sl(p), k), sr(p), k)
    return f
