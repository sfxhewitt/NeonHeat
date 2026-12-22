// Draft baker: BVH + occlusion, cavity, convex edge and rounded normals at arbitrary surface points.
// Used by --draft. The set shipped on 22 December 2026 was baked with this; bake.py is the Cycles version of the same maps.
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef struct { float lo[3], hi[3]; int a, n; } Node;  // n > 0: leaf (a = first tri), else children a, a + 1
static Node *B; static int nb; static int *ord; static const float *T_; static float *cen; static const int32_t *grp; static int want = -1;  // want >= 0: only triangles of that part
static void bounds(Node *q, int s, int e) {
  for (int k = 0; k < 3; k++) { q->lo[k] = 1e30f; q->hi[k] = -1e30f; }
  for (int i = s; i < e; i++) for (int v = 0; v < 3; v++) for (int k = 0; k < 3; k++) { float x = T_[ord[i] * 9 + v * 3 + k]; if (x < q->lo[k]) q->lo[k] = x; if (x > q->hi[k]) q->hi[k] = x; }
}
static void build(int ni, int s, int e) {
  Node *q = B + ni; bounds(q, s, e); if (e - s <= 4) { q->a = s; q->n = e - s; return; }
  float lo[3] = {1e30f, 1e30f, 1e30f}, hi[3] = {-1e30f, -1e30f, -1e30f}; for (int i = s; i < e; i++) for (int k = 0; k < 3; k++) { float x = cen[ord[i] * 3 + k]; if (x < lo[k]) lo[k] = x; if (x > hi[k]) hi[k] = x; }
  float best = 1e30f; int bax = -1, bsp = 0; enum { NB = 12 };
  for (int ax = 0; ax < 3; ax++) {
    float w = hi[ax] - lo[ax]; if (w < 1e-9f) continue; float bl[NB][6]; int cnt[NB] = {0}; for (int i = 0; i < NB; i++) { bl[i][0] = bl[i][1] = bl[i][2] = 1e30f; bl[i][3] = bl[i][4] = bl[i][5] = -1e30f; }
    for (int i = s; i < e; i++) { int b = (int)((cen[ord[i] * 3 + ax] - lo[ax]) / w * NB); if (b >= NB) b = NB - 1; cnt[b]++; for (int v = 0; v < 3; v++) for (int k = 0; k < 3; k++) { float x = T_[ord[i] * 9 + v * 3 + k]; if (x < bl[b][k]) bl[b][k] = x; if (x > bl[b][3 + k]) bl[b][3 + k] = x; } }
    float ra[NB]; int rc[NB]; float c[6] = {1e30f, 1e30f, 1e30f, -1e30f, -1e30f, -1e30f}; int n = 0;
#define GROW(j) for (int k = 0; k < 3; k++) { if (bl[j][k] < c[k]) c[k] = bl[j][k]; if (bl[j][3 + k] > c[3 + k]) c[3 + k] = bl[j][3 + k]; } n += cnt[j]
#define AREA (n ? (c[3]-c[0])*(c[4]-c[1]) + (c[4]-c[1])*(c[5]-c[2]) + (c[5]-c[2])*(c[3]-c[0]) : 0)
    for (int j = NB - 1; j > 0; j--) { GROW(j); ra[j] = AREA; rc[j] = n; }
    for (int k = 0; k < 3; k++) { c[k] = 1e30f; c[3 + k] = -1e30f; } n = 0;
    for (int j = 0; j < NB - 1; j++) { GROW(j); float cost = AREA * n + ra[j + 1] * rc[j + 1]; if (n && rc[j + 1] && cost < best) { best = cost; bax = ax; bsp = j; } }
  }
  int m;
  if (bax < 0) m = (s + e) / 2; else { float w = hi[bax] - lo[bax]; m = s; for (int i = s; i < e; i++) { int b = (int)((cen[ord[i] * 3 + bax] - lo[bax]) / w * NB); if (b >= NB) b = NB - 1; if (b <= bsp) { int t = ord[i]; ord[i] = ord[m]; ord[m++] = t; } } if (m == s || m == e) m = (s + e) / 2; }
  int l = nb; nb += 2; q->a = l; q->n = 0; build(l, s, m); build(l + 1, m, e);
}
void rays_init(const float *tri, int nt, const int32_t *g) {
  grp = g; free(B); free(ord); free(cen); T_ = tri; B = malloc(sizeof(Node) * (2 * nt + 2)); ord = malloc(sizeof(int) * nt); cen = malloc(sizeof(float) * 3 * nt);
  for (int i = 0; i < nt; i++) { ord[i] = i; for (int k = 0; k < 3; k++) cen[i * 3 + k] = (tri[i * 9 + k] + tri[i * 9 + 3 + k] + tri[i * 9 + 6 + k]) / 3; }
  nb = 1; build(0, 0, nt);
}
static int hit(const float *o, const float *d, float tmax, int any, float *tb, int *tri, float *bu, float *bv, void (*cb)(int, float, float, float)) {
  float id[3]; for (int k = 0; k < 3; k++) id[k] = 1.f / (fabsf(d[k]) > 1e-9f ? d[k] : (d[k] < 0 ? -1e-9f : 1e-9f));
  int st[64], sp = 0, got = 0; st[sp++] = 0; *tb = tmax;
  while (sp) {
    Node *q = B + st[--sp]; float t0 = 0, t1 = *tb;
    for (int k = 0; k < 3; k++) { float a = (q->lo[k] - o[k]) * id[k], b = (q->hi[k] - o[k]) * id[k]; if (a > b) { float t = a; a = b; b = t; } if (a > t0) t0 = a; if (b < t1) t1 = b; }
    if (t0 > t1) continue;
    if (!q->n) { st[sp++] = q->a; st[sp++] = q->a + 1; continue; }
    for (int i = q->a; i < q->a + q->n; i++) {
      if (want >= 0 && grp[ord[i]] != want) continue;
      const float *p = T_ + ord[i] * 9; float e1[3], e2[3], s[3], h[3], c[3]; for (int k = 0; k < 3; k++) { e1[k] = p[3 + k] - p[k]; e2[k] = p[6 + k] - p[k]; s[k] = o[k] - p[k]; }
      h[0] = d[1] * e2[2] - d[2] * e2[1]; h[1] = d[2] * e2[0] - d[0] * e2[2]; h[2] = d[0] * e2[1] - d[1] * e2[0]; float a = e1[0] * h[0] + e1[1] * h[1] + e1[2] * h[2]; if (fabsf(a) < 1e-16f) continue; float f = 1 / a, u = f * (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]); if (u < 0 || u > 1) continue;
      c[0] = s[1] * e1[2] - s[2] * e1[1]; c[1] = s[2] * e1[0] - s[0] * e1[2]; c[2] = s[0] * e1[1] - s[1] * e1[0]; float v = f * (d[0] * c[0] + d[1] * c[1] + d[2] * c[2]); if (v < 0 || u + v > 1) continue; float t = f * (e2[0] * c[0] + e2[1] * c[1] + e2[2] * c[2]);
      if (t > 0 && t < *tb) { if (cb) { cb(ord[i], t, u, v); continue; } *tb = t; *tri = ord[i]; *bu = u; *bv = v; got = 1; if (any) return 1; }
    }
  }
  return got;
}
static inline uint32_t rng(uint32_t *s) { uint32_t x = *s; x ^= x << 13; x ^= x >> 17; x ^= x << 5; return *s = x; }
static inline float rf(uint32_t *s) { return (rng(s) >> 8) * (1.f / 16777216.f); }
static void basis(const float *n, float *t, float *b) { float s = n[2] >= 0 ? 1.f : -1.f, a = -1.f / (s + n[2]), c = n[0] * n[1] * a; t[0] = 1 + s * n[0] * n[0] * a; t[1] = s * c; t[2] = -s * n[0]; b[0] = c; b[1] = s + n[1] * n[1] * a; b[2] = -n[1]; }
void rays_occ(const float *P, const float *N, const int32_t *own, int64_t n, int spp, float ao, float cav, float edge, float *oa, float *oc, float *oe) {
  for (int64_t i = 0; i < n; i++) {
    const float *p = P + i * 3, *nn = N + i * 3; float t[3], b[3]; basis(nn, t, b); uint32_t s = (uint32_t)(i * 2654435761u) ^ 0x9E3779B9u; if (!s) s = 1; rng(&s); rng(&s); float r0 = rf(&s), r1 = rf(&s); int A = 0, C = 0, E = 0;
    for (int k = 0; k < spp; k++) {
      float u = (k + rf(&s)) / spp, v = fmodf(r1 + k * .61803399f, 1.f), r = sqrtf(u), ph = 6.2831853f * (v + r0), x = r * cosf(ph), y = r * sinf(ph), z = sqrtf(1 - u > 0 ? 1 - u : 0); float d[3], o[3], tb, bu, bv; int tr;
      for (int q = 0; q < 3; q++) { d[q] = t[q] * x + b[q] * y + nn[q] * z; o[q] = p[q] + nn[q] * 1e-5f; }
      if (hit(o, d, ao, 0, &tb, &tr, &bu, &bv, 0)) { A++; if (tb < cav) C++; }
      for (int q = 0; q < 3; q++) { d[q] = t[q] * x + b[q] * y - nn[q] * z; o[q] = p[q] - nn[q] * 1e-5f; }
      want = own[i]; if (hit(o, d, edge, 1, &tb, &tr, &bu, &bv, 0)) E++; want = -1;   // wear follows a part's own edges, not what it rests on
    }
    oa[i] = 1 - (float)A / spp; oc[i] = 1 - (float)C / spp; oe[i] = (float)E / spp;
  }
}
static const float *Nn; static float acc[3], *cp, crad; static const float *cdir, *corg;
static void onhit(int tri, float t, float u, float v) {
  float q[3], d2 = 0; for (int k = 0; k < 3; k++) { q[k] = corg[k] + cdir[k] * t; d2 += (q[k] - cp[k]) * (q[k] - cp[k]); } if (d2 > crad * crad) return;
  const float *n = Nn + tri * 9; float m[3], l = 0; for (int k = 0; k < 3; k++) { m[k] = n[k] * (1 - u - v) + n[3 + k] * u + n[6 + k] * v; l += m[k] * m[k]; } l = 1 / sqrtf(l + 1e-20f); float w = 1 - d2 / (crad * crad); w *= w; for (int k = 0; k < 3; k++) acc[k] += m[k] * l * w;
}
void rays_round(const float *triN, const float *P, const float *N, int64_t n, int spp, float r, float *out) {
  Nn = triN; crad = r;
  for (int64_t i = 0; i < n; i++) {
    const float *nn = N + i * 3; float p[3] = {P[i * 3], P[i * 3 + 1], P[i * 3 + 2]}, ax[3][3]; memcpy(ax[2], nn, 12); basis(nn, ax[0], ax[1]); uint32_t s = (uint32_t)(i * 2654435761u) ^ 0x1234567u; if (!s) s = 1; rng(&s); acc[0] = nn[0] * .05f; acc[1] = nn[1] * .05f; acc[2] = nn[2] * .05f; cp = p; float r0 = rf(&s);
    for (int k = 0; k < spp; k++) { int a = k % 3; const float *w = ax[a], *u = ax[(a + 1) % 3], *v = ax[(a + 2) % 3]; float q = sqrtf((k + rf(&s)) / spp) * r, ph = 6.2831853f * (r0 + k * .61803399f), h = sqrtf(r * r - q * q > 0 ? r * r - q * q : 0) + 1e-6f, o[3], d[3], tb, bu, bv; int tr; for (int j = 0; j < 3; j++) { o[j] = p[j] + (u[j] * cosf(ph) + v[j] * sinf(ph)) * q + w[j] * h; d[j] = -w[j]; } corg = o; cdir = d; hit(o, d, 2 * h, 0, &tb, &tr, &bu, &bv, onhit); }
    float l = 1 / sqrtf(acc[0] * acc[0] + acc[1] * acc[1] + acc[2] * acc[2] + 1e-20f); for (int k = 0; k < 3; k++) out[i * 3 + k] = acc[k] * l;
  }
}
