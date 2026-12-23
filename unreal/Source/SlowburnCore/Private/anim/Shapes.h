#pragma once
// Body shapes away from upright: the dive in any direction, sliding on the ground, and getting up. One rule covers every
// direction: the body faces the aim, then tips over towards the travel. Tip a body that faces its travel and it lies
// belly down; facing away, on its back; side on, on its shoulder. The shapes in content/anim.json are blended by how much
// of each a direction holds.

#include "anim/Tuning.h"

namespace sb {

/// Shares of the four directions in a travel direction seen from the body (radians, + = left).
Weights weigh(Real relative);
/// Shape of the dive at progress t (0..1).
Shape diveShape(const DiveTuning& tune, Real t, const Weights& w);
/// Lying shape, `since` seconds after touch-down (the lower legs whip up and settle).
Shape landShape(const LandTuning& tune, Real since, const Weights& w);
/// Leg angles (degrees) to parent-relative rotations of thigh, calf, foot and toe, both sides.
void legPose(const Shape& shape, Quat* local);
/// Tip by `degrees` towards the horizontal heading `heading`.
Quat tipTurn(Real heading, Real degrees);
/// Smooth curve through (times, values) at u; flat at the end.
Real curveThrough(const std::vector<double>& times, const std::vector<double>& values, Real u);

}  // namespace sb
