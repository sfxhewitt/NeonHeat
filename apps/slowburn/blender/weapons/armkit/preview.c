// Quick software look-dev: perspective raster + GGX with a few soft lights, mip-mapped textures, AO. No shadows or bounces.
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define DOT(a, b) ((a)[0] * (b)[0] + (a)[1] * (b)[1] + (a)[2] * (b)[2])
static inline void nrmz(float *v) { float l = 1.f / sqrtf(DOT(v, v) + 1e-20f); v[0] *= l; v[1] *= l; v[2] *= l; }
static inline float cl(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
// tex: mip chain of float rgb, level sizes S, S/2 ...; off = float offset per level
static void tex(const float *t, const int64_t *off, int S, int lv, float u, float v, float *o) {
  int s = S >> lv; if (s < 1) s = 1; const float *p = t + off[lv]; float x = u * s - .5f, y = v * s - .5f; int ix = (int)floorf(x), iy = (int)floorf(y); float fx = x - ix, fy = y - iy;
  int x0 = ix < 0 ? 0 : ix >= s ? s - 1 : ix, x1 = ix + 1 < 0 ? 0 : ix + 1 >= s ? s - 1 : ix + 1, y0 = iy < 0 ? 0 : iy >= s ? s - 1 : iy, y1 = iy + 1 < 0 ? 0 : iy + 1 >= s ? s - 1 : iy + 1;
  const float *a = p + (y0 * s + x0) * 3, *b = p + (y0 * s + x1) * 3, *c = p + (y1 * s + x0) * 3, *d = p + (y1 * s + x1) * 3;
  for (int k = 0; k < 3; k++) o[k] = (a[k] * (1 - fx) + b[k] * fx) * (1 - fy) + (c[k] * (1 - fx) + d[k] * fx) * fy;
}
// P,N: nt*9 world, U: nt*6 (v down). cam: eye3 right3 up3 fwd3 tanx tany. lights: n * (dir3 col3 size1). env: sky3 ground3 horizon3
void preview(const float *P, const float *N, const float *U, const int32_t *mid, int nt, const float *cam, int W, int H, const float *const *al, const float *const *nr, const float *const *mk, const int64_t *off, int S, int levels,
             const float *lights, int nl, const float *env, float emit, float *out, float *zb) {
  int32_t *id = malloc(sizeof(int32_t) * W * H); float *B = malloc(sizeof(float) * W * H * 2);
  for (int i = 0; i < W * H; i++) { id[i] = -1; zb[i] = 1e30f; }
  const float *E = cam, *R = cam + 3, *Up = cam + 6, *F = cam + 9; float tx = cam[12], ty = cam[13];
  for (int t = 0; t < nt; t++) {
    float X[3], Y[3], Z[3]; int bad = 0;
    for (int k = 0; k < 3; k++) { float d[3] = {P[t * 9 + k * 3] - E[0], P[t * 9 + k * 3 + 1] - E[1], P[t * 9 + k * 3 + 2] - E[2]}; Z[k] = DOT(d, F); if (Z[k] < .01f) bad = 1; X[k] = (DOT(d, R) / (Z[k] * tx) * .5f + .5f) * W; Y[k] = (.5f - DOT(d, Up) / (Z[k] * ty) * .5f) * H; }
    if (bad) continue;
    float ar = (X[1] - X[0]) * (Y[2] - Y[0]) - (Y[1] - Y[0]) * (X[2] - X[0]); if (ar >= -1e-7f) continue;  // back faces culled (y down)
    int x0 = (int)fmaxf(0, floorf(fminf(X[0], fminf(X[1], X[2])))), x1 = (int)fminf(W - 1, ceilf(fmaxf(X[0], fmaxf(X[1], X[2])))), y0 = (int)fmaxf(0, floorf(fminf(Y[0], fminf(Y[1], Y[2])))), y1 = (int)fminf(H - 1, ceilf(fmaxf(Y[0], fmaxf(Y[1], Y[2]))));
    float ia = 1.f / ar;
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
      float px = x + .5f, py = y + .5f, a = ((X[1] - px) * (Y[2] - py) - (Y[1] - py) * (X[2] - px)) * ia, b = ((X[2] - px) * (Y[0] - py) - (Y[2] - py) * (X[0] - px)) * ia, c = 1 - a - b;
      if (a < 0 || b < 0 || c < 0) continue;
      float iz = a / Z[0] + b / Z[1] + c / Z[2], z = 1 / iz; int k = y * W + x;
      if (z < zb[k]) { zb[k] = z; id[k] = t; B[k * 2] = b / Z[1] * z; B[k * 2 + 1] = c / Z[2] * z; }
    }
  }
  for (int i = 0; i < W * H; i++) {
    if (id[i] < 0) continue;
    int t = id[i], m = mid[t]; float b = B[i * 2], c = B[i * 2 + 1], a = 1 - b - c; const float *p = P + t * 9, *n = N + t * 9, *u = U + t * 6; float pos[3], nn[3], uv[2];
    for (int k = 0; k < 3; k++) { pos[k] = a * p[k] + b * p[3 + k] + c * p[6 + k]; nn[k] = a * n[k] + b * n[3 + k] + c * n[6 + k]; }
    nrmz(nn); uv[0] = a * u[0] + b * u[2] + c * u[4]; uv[1] = a * u[1] + b * u[3] + c * u[5];
    float e1[3], e2[3]; for (int k = 0; k < 3; k++) { e1[k] = p[3 + k] - p[k]; e2[k] = p[6 + k] - p[k]; }
    float du1 = u[2] - u[0], dv1 = u[3] - u[1], du2 = u[4] - u[0], dv2 = u[5] - u[1], det = du1 * dv2 - du2 * dv1, T[3], Bt[3];
    float id_ = fabsf(det) > 1e-14f ? 1 / det : 0; for (int k = 0; k < 3; k++) { T[k] = (e1[k] * dv2 - e2[k] * dv1) * id_; Bt[k] = (e2[k] * du1 - e1[k] * du2) * id_; }
    float mpu = sqrtf(DOT(T, T)) + 1e-9f;                     // metres per uv unit
    float V[3] = {E[0] - pos[0], E[1] - pos[1], E[2] - pos[2]}; float dist = sqrtf(DOT(V, V)); nrmz(V);
    float fp = zb[i] * 2 * ty / H / mpu * S; float lod = cl(log2f(fp + 1e-9f), 0, levels - 1.01f); int l0 = (int)lod; float lf = lod - l0;
    float A[3], Q[3], M[3], q[3]; tex(al[m], off, S, l0, uv[0], uv[1], A); tex(al[m], off, S, l0 + 1, uv[0], uv[1], q); for (int k = 0; k < 3; k++) A[k] += (q[k] - A[k]) * lf;
    tex(nr[m], off, S, l0, uv[0], uv[1], Q); tex(nr[m], off, S, l0 + 1, uv[0], uv[1], q); for (int k = 0; k < 3; k++) Q[k] += (q[k] - Q[k]) * lf;
    tex(mk[m], off, S, l0, uv[0], uv[1], M); tex(mk[m], off, S, l0 + 1, uv[0], uv[1], q); for (int k = 0; k < 3; k++) M[k] += (q[k] - M[k]) * lf;
    float d = DOT(T, nn); for (int k = 0; k < 3; k++) T[k] -= nn[k] * d; nrmz(T); d = DOT(Bt, nn); for (int k = 0; k < 3; k++) Bt[k] -= nn[k] * d; nrmz(Bt);
    float nx = Q[0] * 2 - 1, ny = -(Q[1] * 2 - 1), nz = sqrtf(fmaxf(0, 1 - nx * nx - ny * ny)), nd[3];   // green is up in the image, v runs down
    for (int k = 0; k < 3; k++) nd[k] = T[k] * nx + Bt[k] * ny + nn[k] * nz; nrmz(nd);
    float rough = cl(Q[2], .045f, 1), metal = M[0], ao = M[2], NV = fmaxf(1e-3f, DOT(nd, V)); float f0[3], kd[3], col[3] = {0, 0, 0};
    for (int k = 0; k < 3; k++) { f0[k] = .04f + (A[k] - .04f) * metal; kd[k] = A[k] * (1 - metal); }
    for (int j = 0; j < nl; j++) {
      const float *L = lights + j * 7; float ld[3] = {L[0] - pos[0], L[1] - pos[1], L[2] - pos[2]}; float d2 = DOT(ld, ld), dl = sqrtf(d2); nrmz(ld); float sz = L[6] / dl;
      float NL = DOT(nd, ld), w = cl((NL + sz * .35f) / (1 + sz * .35f), 0, 1); if (w <= 0) continue;
      float h[3] = {ld[0] + V[0], ld[1] + V[1], ld[2] + V[2]}; nrmz(h); float al2 = rough * rough, ax = cl(al2 + sz * .33f, 0, 1), NH = fmaxf(0, DOT(nd, h)), VH = fmaxf(0, DOT(V, h)); float a2 = ax * ax, dn = NH * NH * (a2 - 1) + 1, D = a2 / (3.14159f * dn * dn) * (al2 / ax) * (al2 / ax);
      float kk = (rough + 1) * (rough + 1) / 8, G = 1 / ((NV * (1 - kk) + kk) * (fmaxf(NL, .0f) * (1 - kk) + kk) * 4 + 1e-5f), fr = powf(1 - VH, 5); D = fminf(D, 60.f);
      for (int k = 0; k < 3; k++) { float Fk = f0[k] + (1 - f0[k]) * fr; col[k] += L[3 + k] / d2 * w * (kd[k] / 3.14159f * (1 - fr) + D * G * Fk) * (.55f + .45f * ao); }
    }
    float r[3], rv = 2 * DOT(nd, V); for (int k = 0; k < 3; k++) r[k] = nd[k] * rv - V[k];
    float fr = powf(1 - NV, 5) * (1 - rough * .7f); float up = r[1], hz = expf(-up * up / (.02f + rough * .5f)), s = cl(.5f + .5f * up / (.25f + rough), 0, 1), dn_ = .5f + .5f * nd[1];
    for (int k = 0; k < 3; k++) {
      float spec = env[3 + k] + (env[k] - env[3 + k]) * s + env[6 + k] * hz * (1 - rough * .6f), dif = env[3 + k] + (env[k] - env[3 + k]) * dn_;
      for (int j = 0; j < nl; j++) { const float *L = lights + j * 7; float ld[3] = {L[0] - pos[0], L[1] - pos[1], L[2] - pos[2]}; float d2 = DOT(ld, ld); nrmz(ld); dif += L[3 + k] / d2 * .012f * (1 + DOT(nd, ld)); }
      col[k] += ao * (kd[k] * dif + (f0[k] + (1 - f0[k]) * fr) * spec); col[k] += A[k] * M[1] * emit; out[i * 3 + k] = col[k];
    }
  }
  free(id); free(B);
}
