/* A drawn motion clip in plain C: a glowing tunnel that moves with the beat. Change scene() to make your own.
   gcc -O3 -march=native -ffast-math -fopenmp scene.c -o scene -lm      ./scene WIDTH HEIGHT FPS SECONDS BPM > raw rgb24 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#define PI 3.14159265f
typedef struct { float r, g, b; } C3;
static float clampf(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
static float hash2(int a, int b) { unsigned h = a * 374761393u + b * 668265263u; h = (h ^ (h >> 13)) * 1274126177u; return ((h ^ (h >> 16)) & 0xffffff) / 16777216.f; }
static float noise(float x, float y) {
  float fx = floorf(x), fy = floorf(y); int i = (int)fx, j = (int)fy; x -= fx; y -= fy; x = x * x * (3 - 2 * x); y = y * y * (3 - 2 * y);
  float a = hash2(i, j), b = hash2(i + 1, j), c = hash2(i, j + 1), d = hash2(i + 1, j + 1); return a + (b - a) * x + (c - a) * y + (a - b - c + d) * x * y; }

/* x and y run from -1 to 1 on the short side, t is seconds, beat is 1 on the beat and fades to 0. */
static C3 scene(float x, float y, float t, float beat) {
  x += .12f * sinf(t * .9f); y += .10f * cosf(t * .7f);
  float r = sqrtf(x * x + y * y) + 1e-3f, a = atan2f(y, x), z = .8f / r + t * 1.4f;
  float ca = cosf(a) * 2, sa = sinf(a) * 2, n = noise(ca + z * .7f + 40, sa + z * .5f + 40);
  float rings = powf(.5f + .5f * cosf(z * 5 + n * 6), 6), fog = clampf(r * 1.5f), k = rings * fog * (.7f + .5f * beat);
  float mix = .5f + .5f * sinf(z * .4f + n * 2);
  C3 c = { .02f + k * (.1f + .9f * mix), .02f + k * (.75f - .4f * mix), .05f + k * (.95f - .25f * mix) };
  float core = expf(-r * (9 - 3 * beat)); c.r += core; c.g += core * .9f; c.b += core * .8f; return c; }

int main(int argc, char **v) {
  if (argc < 6) { fprintf(stderr, "scene WIDTH HEIGHT FPS SECONDS BPM\n"); return 1; }
  int W = atoi(v[1]), H = atoi(v[2]), fps = atoi(v[3]), n = (int)(atof(v[4]) * fps); float bpm = atof(v[5]), s = 2.f / (W < H ? W : H);
#ifdef _WIN32
  _setmode(_fileno(stdout), _O_BINARY);
#endif
  unsigned char *o = malloc((size_t)W * H * 3); if (!o) return 1;
  for (int f = 0; f < n; f++) {
    float t = (float)f / fps, p = t * bpm / 60, beat = expf(-(p - floorf(p)) * 5);
#pragma omp parallel for schedule(dynamic, 16)
    for (int j = 0; j < H; j++) for (int i = 0; i < W; i++) {
      C3 c = scene((i + .5f - W * .5f) * s, (H * .5f - j - .5f) * s, t, beat); unsigned char *q = o + 3 * ((size_t)j * W + i);
      float vig = 1 - .25f * powf(fabsf(2.f * i / W - 1), 3) - .2f * powf(fabsf(2.f * j / H - 1), 3), ch[3] = { c.r, c.g, c.b };
      for (int k = 0; k < 3; k++) q[k] = (unsigned char)(255 * powf(clampf(1 - expf(-1.5f * ch[k] * vig)), .8f)); }
    if (fwrite(o, 3, (size_t)W * H, stdout) != (size_t)W * H) return 1; }
  free(o); return 0; }
