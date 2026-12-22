/* Visibility buffer: which triangle is in front at every pixel, and where on it. Perspective-correct weights, near clipping. */
#include <math.h>
#include <stdlib.h>
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#define MAX(a, b) ((a) > (b) ? (a) : (b))
typedef struct { float x, y, w; float b[3]; } V;

static void tri(const V *p, int id, int W, int H, float *z, int *ids, float *bar) {
  float ax = p[0].x, ay = p[0].y, bx = p[1].x, by = p[1].y, cx = p[2].x, cy = p[2].y;
  float area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
  if (fabsf(area) < 1e-9f) return;
  int x0 = MAX(0, (int)floorf(MIN(ax, MIN(bx, cx)))), x1 = MIN(W - 1, (int)ceilf(MAX(ax, MAX(bx, cx))));
  int y0 = MAX(0, (int)floorf(MIN(ay, MIN(by, cy)))), y1 = MIN(H - 1, (int)ceilf(MAX(ay, MAX(by, cy))));
  float ia = 1.0f / area, iw[3] = {1.0f / p[0].w, 1.0f / p[1].w, 1.0f / p[2].w};
  for (int y = y0; y <= y1; y++) {
    float py = y + 0.5f;
    for (int x = x0; x <= x1; x++) {
      float px = x + 0.5f;
      float w0 = ((bx - px) * (cy - py) - (by - py) * (cx - px)) * ia;
      float w1 = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) * ia;
      float w2 = 1.0f - w0 - w1;
      if (w0 < 0 || w1 < 0 || w2 < 0) continue;
      float q = w0 * iw[0] + w1 * iw[1] + w2 * iw[2];
      float d = 1.0f / q;
      int k = y * W + x;
      if (d >= z[k]) continue;
      z[k] = d; ids[k] = id;
      float a = w0 * iw[0] * d, b = w1 * iw[1] * d, c = w2 * iw[2] * d;
      for (int j = 0; j < 3; j++) bar[k * 3 + j] = a * p[0].b[j] + b * p[1].b[j] + c * p[2].b[j];
    }
  }
}

/* cam: camera-space points (x right, y up, w = depth along the axis), sx, sy: pixels per unit slope. cull: 1 = drop back faces */
void raster(int nt, const float *cam, const int *t, float sx, float sy, float near, int cull, int W, int H, float *z, int *ids, float *bar) {
  for (int i = 0; i < nt; i++) {
    const float *q[3] = {cam + 3 * t[3 * i], cam + 3 * t[3 * i + 1], cam + 3 * t[3 * i + 2]};
    if (q[0][2] < near && q[1][2] < near && q[2][2] < near) continue;
    V in[4]; int n = 0;
    for (int k = 0; k < 3; k++) {
      const float *a = q[k], *b = q[(k + 1) % 3];
      float da = a[2] - near, db = b[2] - near;
      if (da >= 0) { V v = {a[0], a[1], a[2], {0, 0, 0}}; v.b[k] = 1; in[n++] = v; }
      if ((da > 0 && db < 0) || (da < 0 && db > 0)) {
        float f = da / (da - db);
        V v = {a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, near, {0, 0, 0}};
        v.b[k] = 1 - f; v.b[(k + 1) % 3] = f; in[n++] = v;
      }
    }
    if (n < 3) continue;
    for (int k = 0; k < n; k++) { in[k].x = W * 0.5f + in[k].x / in[k].w * sx; in[k].y = H * 0.5f - in[k].y / in[k].w * sy; }
    if (cull) {
      float ar = (in[1].x - in[0].x) * (in[2].y - in[0].y) - (in[1].y - in[0].y) * (in[2].x - in[0].x);
      if (ar > 0) continue; /* y points down: front faces turn clockwise */
    }
    tri(in, i, W, H, z, ids, bar);
    if (n == 4) { V s[3] = {in[0], in[2], in[3]}; tri(s, i, W, H, z, ids, bar); }
  }
}
