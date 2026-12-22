/* Advection and vorticity confinement for bake_fluid.py (called through ctypes). Arrays are float32 [z][y][x], periodic.
 * gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC fluid.c -o libfluid.so */
#include <math.h>
#include <stddef.h>

static inline int wrap(int a, int n) { a %= n; return a < 0 ? a + n : a; }

/* Semi-Lagrangian step: out(x) = f(x - s * vel). Velocities are in cells per step. Optionally keeps the local min and max. */
static void sl(const float *f, const float *u, const float *v, const float *w, float s, float *o, float *mn, float *mx, int nx, int ny, int nz) {
  const ptrdiff_t ny_ = nx, nz_ = (ptrdiff_t)nx * ny;
#pragma omp parallel for schedule(static)
  for (int z = 0; z < nz; z++)
    for (int y = 0; y < ny; y++)
      for (int x = 0; x < nx; x++) {
        const ptrdiff_t i = z * nz_ + y * ny_ + x;
        const float px = x - s * u[i], py = y - s * v[i], pz = z - s * w[i];
        const float fx0 = floorf(px), fy0 = floorf(py), fz0 = floorf(pz);
        const float a = px - fx0, b = py - fy0, c = pz - fz0;
        const int x0 = wrap((int)fx0, nx), y0 = wrap((int)fy0, ny), z0 = wrap((int)fz0, nz);
        const int x1 = x0 + 1 == nx ? 0 : x0 + 1, y1 = y0 + 1 == ny ? 0 : y0 + 1, z1 = z0 + 1 == nz ? 0 : z0 + 1;
        const float *p00 = f + z0 * nz_ + y0 * ny_, *p01 = f + z0 * nz_ + y1 * ny_, *p10 = f + z1 * nz_ + y0 * ny_, *p11 = f + z1 * nz_ + y1 * ny_;
        const float q0 = p00[x0], q1 = p00[x1], q2 = p01[x0], q3 = p01[x1], q4 = p10[x0], q5 = p10[x1], q6 = p11[x0], q7 = p11[x1];
        const float e0 = q0 + a * (q1 - q0), e1 = q2 + a * (q3 - q2), e2 = q4 + a * (q5 - q4), e3 = q6 + a * (q7 - q6);
        const float g0 = e0 + b * (e1 - e0), g1 = e2 + b * (e3 - e2);
        o[i] = g0 + c * (g1 - g0);
        if (mn) {
          float lo = fminf(fminf(fminf(q0, q1), fminf(q2, q3)), fminf(fminf(q4, q5), fminf(q6, q7)));
          float hi = fmaxf(fmaxf(fmaxf(q0, q1), fmaxf(q2, q3)), fmaxf(fmaxf(q4, q5), fmaxf(q6, q7)));
          mn[i] = lo; mx[i] = hi;
        }
      }
}

/* MacCormack with a limiter: second order, keeps the curls. t1..t3 are scratch. */
void advect(const float *f, const float *u, const float *v, const float *w, float *o, float *t1, float *t2, float *t3, int nx, int ny, int nz) {
  const ptrdiff_t n = (ptrdiff_t)nx * ny * nz;
  sl(f, u, v, w, 1.0f, o, t2, t3, nx, ny, nz);
  sl(o, u, v, w, -1.0f, t1, 0, 0, nx, ny, nz);
#pragma omp parallel for schedule(static)
  for (ptrdiff_t i = 0; i < n; i++) {
    const float r = o[i] + 0.5f * (f[i] - t1[i]);
    o[i] = r < t2[i] ? t2[i] : r > t3[i] ? t3[i] : r;
  }
}

/* Vorticity confinement: v += eps * (N x omega), N = grad|omega| / |grad|omega||. cx..cz, m are scratch. */
void confine(float *u, float *v, float *w, float *cx, float *cy, float *cz, float *m, float eps, int nx, int ny, int nz) {
  const ptrdiff_t sy = nx, sz = (ptrdiff_t)nx * ny;
#define AT(f, X, Y, Z) f[(ptrdiff_t)(Z) * sz + (ptrdiff_t)(Y) * sy + (X)]
#pragma omp parallel for schedule(static)
  for (int z = 0; z < nz; z++) {
    const int zp = z + 1 == nz ? 0 : z + 1, zm = z == 0 ? nz - 1 : z - 1;
    for (int y = 0; y < ny; y++) {
      const int yp = y + 1 == ny ? 0 : y + 1, ym = y == 0 ? ny - 1 : y - 1;
      for (int x = 0; x < nx; x++) {
        const int xp = x + 1 == nx ? 0 : x + 1, xm = x == 0 ? nx - 1 : x - 1;
        const float a = 0.5f * (AT(w, x, yp, z) - AT(w, x, ym, z) - AT(v, x, y, zp) + AT(v, x, y, zm));
        const float b = 0.5f * (AT(u, x, y, zp) - AT(u, x, y, zm) - AT(w, xp, y, z) + AT(w, xm, y, z));
        const float c = 0.5f * (AT(v, xp, y, z) - AT(v, xm, y, z) - AT(u, x, yp, z) + AT(u, x, ym, z));
        AT(cx, x, y, z) = a; AT(cy, x, y, z) = b; AT(cz, x, y, z) = c;
        AT(m, x, y, z) = sqrtf(a * a + b * b + c * c);
      }
    }
  }
#pragma omp parallel for schedule(static)
  for (int z = 0; z < nz; z++) {
    const int zp = z + 1 == nz ? 0 : z + 1, zm = z == 0 ? nz - 1 : z - 1;
    for (int y = 0; y < ny; y++) {
      const int yp = y + 1 == ny ? 0 : y + 1, ym = y == 0 ? ny - 1 : y - 1;
      for (int x = 0; x < nx; x++) {
        const int xp = x + 1 == nx ? 0 : x + 1, xm = x == 0 ? nx - 1 : x - 1;
        float gx = AT(m, xp, y, z) - AT(m, xm, y, z), gy = AT(m, x, yp, z) - AT(m, x, ym, z), gz = AT(m, x, y, zp) - AT(m, x, y, zm);
        const float l = 1.0f / (sqrtf(gx * gx + gy * gy + gz * gz) + 1e-5f);
        gx *= l; gy *= l; gz *= l;
        const float a = AT(cx, x, y, z), b = AT(cy, x, y, z), c = AT(cz, x, y, z);
        AT(u, x, y, z) += eps * (gy * c - gz * b);
        AT(v, x, y, z) += eps * (gz * a - gx * c);
        AT(w, x, y, z) += eps * (gx * b - gy * a);
      }
    }
  }
}
