// Two-layer grid router with rip-up and retry. route.py writes its input.
// Every connection is laid by A*. Crossing another net costs extra; whatever
// was crossed is ripped up and laid again, until nothing overlaps.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <deque>
#include <iostream>
#include <queue>
#include <random>
#include <string>
#include <vector>
using namespace std;

struct Shape { int net, layers; bool round; double x0, y0, x1, y1, clr; };   // round: x0,y0 centre, x1 radius
struct Pin { int net, layers; double x0, y0, x1, y1, maxW; };
struct Net { string name; double width; int kind; };                        // kind 1: each pin only needs a via to the ground layer
struct Seg { int l, a, b; double w; };                                      // cell indices
struct Via { int c; };

static double G, W, H, CLR, VIA, DRILL_CLR;
static int NX, NY, N;
static vector<Shape> shapes;
static vector<Pin> pins;
static vector<Net> nets;
static vector<vector<Seg>> segs;
static vector<vector<Via>> vias;
static vector<vector<vector<int>>> cells;   // per net, per layer
static vector<float> history_[2];
static const double M = 0.02;               // margin for rounding to the grid

static inline int id(int x, int y) { return y * NX + x; }

template <class F> static void stampDisc(double x, double y, double r, F f) {
  int x0 = max(0, (int)ceil((x - r) / G)), x1 = min(NX - 1, (int)floor((x + r) / G));
  int y0 = max(0, (int)ceil((y - r) / G)), y1 = min(NY - 1, (int)floor((y + r) / G));
  for (int j = y0; j <= y1; j++)
    for (int i = x0; i <= x1; i++) {
      double dx = i * G - x, dy = j * G - y;
      if (dx * dx + dy * dy < r * r) f(id(i, j));
    }
}
template <class F> static void stampRect(const Shape& s, double d, F f) {
  if (s.round) return stampDisc(s.x0, s.y0, s.x1 + d, f);
  int x0 = max(0, (int)ceil((s.x0 - d) / G)), x1 = min(NX - 1, (int)floor((s.x1 + d) / G));
  int y0 = max(0, (int)ceil((s.y0 - d) / G)), y1 = min(NY - 1, (int)floor((s.y1 + d) / G));
  for (int j = y0; j <= y1; j++)
    for (int i = x0; i <= x1; i++) {
      double dx = max(max(s.x0 - i * G, i * G - s.x1), 0.0), dy = max(max(s.y0 - j * G, j * G - s.y1), 0.0);
      if (dx * dx + dy * dy < d * d || d <= 0) f(id(i, j));
    }
}

struct Grid { vector<char> hard[2]; vector<short> soft[2]; };

// Where the centre of something of radius r may not go for this net
static void build(Grid& g, int net, double r) {
  for (int l = 0; l < 2; l++) g.hard[l].assign(N, 0), g.soft[l].assign(N, 0);
  for (auto& s : shapes) {
    bool own = s.net == net && s.net >= 0;
    if (own) continue;
    for (int l = 0; l < 2; l++)
      if (s.layers >> l & 1) stampRect(s, r + max(CLR, s.clr) + M, [&](int c) { g.hard[l][c] = 1; });
  }
  double e = 0.32 + r;
  for (int j = 0; j < NY; j++)
    for (int i = 0; i < NX; i++)
      if (i * G < e || i * G > W - e || j * G < e || j * G > H - e) g.hard[0][id(i, j)] = g.hard[1][id(i, j)] = 1;
  vector<int> mark(N, -1);
  for (int n = 0; n < (int)nets.size(); n++) {
    if (n == net) continue;
    for (int l = 0; l < 2; l++) {
      fill(mark.begin(), mark.end(), -1);
      auto put = [&](int c) { if (mark[c] < 0) mark[c] = 1, g.soft[l][c]++; };
      for (auto& s : segs[n])
        if (s.l == l) {
          int ax = s.a % NX, ay = s.a / NX, bx = s.b % NX, by = s.b / NX, k = max(abs(bx - ax), abs(by - ay));
          for (int t = 0; t <= k; t++) stampDisc((ax + (k ? (bx - ax) * t / k : 0)) * G, (ay + (k ? (by - ay) * t / k : 0)) * G, r + s.w / 2 + CLR + M, put);
        }
      for (auto& v : vias[n]) stampDisc((v.c % NX) * G, (v.c / NX) * G, r + VIA / 2 + CLR + M, put);
    }
  }
}

static vector<int> pinCells(const Pin& p, int l, double inset) {
  vector<int> out;
  if (!(p.layers >> l & 1)) return out;
  double cx = (p.x0 + p.x1) / 2, cy = (p.y0 + p.y1) / 2;
  double hx = max(0.0, (p.x1 - p.x0) / 2 - inset), hy = max(0.0, (p.y1 - p.y0) / 2 - inset);
  for (int j = (int)ceil((cy - hy) / G - 1e-6); j <= (int)floor((cy + hy) / G + 1e-6); j++)
    for (int i = (int)ceil((cx - hx) / G - 1e-6); i <= (int)floor((cx + hx) / G + 1e-6); i++)
      if (i >= 0 && j >= 0 && i < NX && j < NY) out.push_back(id(i, j));
  if (out.empty()) out.push_back(id((int)lround(cx / G), (int)lround(cy / G)));
  return out;
}

static double penalty = 6;

// Two holes of one net may share a spot, but not overlap
static bool roomForVia(int net, int c) {
  for (auto& v : vias[net]) {
    double d = hypot(v.c % NX - c % NX, v.c / NX - c / NX) * G;
    if (d > 0 && d < 0.65) return false;
  }
  return true;
}

// Joins src to dst (or, with dst empty, to the nearest place for a ground via)
static bool astar(int net, double w, const vector<pair<int, int>>& src, const vector<pair<int, int>>& dst, bool toVia, vector<pair<int, int>>& path) {
  static Grid g, v;
  build(g, net, w / 2);
  build(v, net, VIA / 2);
  vector<char> goal[2];
  int gx0 = NX, gx1 = 0, gy0 = NY, gy1 = 0;
  for (int l = 0; l < 2; l++) goal[l].assign(N, 0);
  for (auto& d : dst) {
    goal[d.first][d.second] = 1;
    int x = d.second % NX, y = d.second / NX;
    gx0 = min(gx0, x); gx1 = max(gx1, x); gy0 = min(gy0, y); gy1 = max(gy1, y);
  }
  auto h = [&](int c) {
    if (toVia) return 0.0;
    int x = c % NX, y = c / NX, dx = max(max(gx0 - x, x - gx1), 0), dy = max(max(gy0 - y, y - gy1), 0);
    return max(dx, dy) + 0.414 * min(dx, dy);
  };
  vector<float> best(2 * N, 1e18f);
  vector<int> from(2 * N, -1);
  typedef pair<double, int> E;
  priority_queue<E, vector<E>, greater<E>> q;
  for (auto& s : src) {
    int k = s.first * N + s.second;
    best[k] = 0;
    q.push({h(s.second), k});
  }
  auto viaCost = [&](int c) -> double {
    if (v.hard[0][c] || v.hard[1][c]) return -1;
    return 25 + penalty * 4 * (v.soft[0][c] + v.soft[1][c]) + history_[0][c] + history_[1][c];
  };
  vector<char> done(2 * N, 0);
  static const int DX[8] = {1, -1, 0, 0, 1, 1, -1, -1}, DY[8] = {0, 0, 1, -1, 1, -1, 1, -1};
  while (!q.empty()) {
    int k = q.top().second;
    q.pop();
    if (done[k]) continue;
    done[k] = 1;
    int l = k / N, c = k % N, x = c % NX, y = c / NX;
    if ((!toVia && goal[l][c]) || (toVia && viaCost(c) >= 0 && v.soft[0][c] + v.soft[1][c] == 0 && roomForVia(net, c))) {
      for (int t = k; t >= 0; t = from[t]) path.push_back({t / N, t % N});
      reverse(path.begin(), path.end());
      return true;
    }
    for (int d = 0; d < 8; d++) {
      int nx = x + DX[d], ny = y + DY[d];
      if (nx < 0 || ny < 0 || nx >= NX || ny >= NY) continue;
      int nc = id(nx, ny), nk = l * N + nc;
      if (done[nk] || (g.hard[l][nc] && !goal[l][nc])) continue;
      double step = (d < 4 ? 1 : 1.414) * (l ? 1.25 : 1) + penalty * g.soft[l][nc] + history_[l][nc];
      int p = from[k];
      if (p >= 0 && p / N == l) {
        int px = p % N % NX, py = p % N / NX;
        if (x - px != DX[d] || y - py != DY[d]) step += 0.6;
      }
      if (best[k] + step < best[nk] - 1e-6) best[nk] = best[k] + step, from[nk] = k, q.push({best[nk] + h(nc), nk});
    }
    if (!toVia) {
      double vc = viaCost(c);
      int nk = (1 - l) * N + c;
      if (vc >= 0 && !done[nk] && best[k] + vc < best[nk]) best[nk] = best[k] + vc, from[nk] = k, q.push({best[nk] + h(c), nk});
    }
  }
  return false;
}

static void lay(int net, double w, const vector<pair<int, int>>& p) {
  for (size_t i = 0; i + 1 < p.size();) {
    if (p[i].first != p[i + 1].first) { vias[net].push_back({p[i].second}); i++; continue; }
    size_t j = i + 1;
    int d = p[j].second - p[i].second;
    while (j + 1 < p.size() && p[j + 1].first == p[i].first && p[j + 1].second - p[j].second == d) j++;
    segs[net].push_back({p[i].first, p[i].second, p[j].second, w});
    i = j;
  }
}

static bool routeNet(int n) {
  segs[n].clear(); vias[n].clear();
  vector<int> mine;
  for (int i = 0; i < (int)pins.size(); i++) if (pins[i].net == n) mine.push_back(i);
  auto width = [&](const Pin& p) { return min(nets[n].width, p.maxW); };
  auto cellsOf = [&](const Pin& p) {
    vector<pair<int, int>> o;
    for (int l = 0; l < 2; l++) for (int c : pinCells(p, l, width(p) / 2 - 0.05)) o.push_back({l, c});
    return o;
  };
  bool ok = true;
  if (nets[n].kind == 1) {
    for (int i : mine) {
      vector<pair<int, int>> path;
      if (!astar(n, width(pins[i]), cellsOf(pins[i]), {}, true, path)) { ok = false; continue; }
      lay(n, width(pins[i]), path);
      int end = path.back().second;
      if (none_of(vias[n].begin(), vias[n].end(), [&](const Via& v) { return v.c == end; })) vias[n].push_back({end});
    }
    return ok;
  }
  // Wide pins first, so the thick part of the net is laid before thin branches
  stable_sort(mine.begin(), mine.end(), [&](int a, int b) { return width(pins[a]) > width(pins[b]); });
  vector<pair<int, int>> tree = cellsOf(pins[mine[0]]);
  vector<int> todo(mine.begin() + 1, mine.end());
  while (!todo.empty()) {
    size_t bi = 0; double bd = 1e18;
    for (size_t t = 0; t < todo.size(); t++) {
      const Pin& p = pins[todo[t]];
      double cx = (p.x0 + p.x1) / 2 / G, cy = (p.y0 + p.y1) / 2 / G, d = 1e18;
      for (auto& c : tree) d = min(d, hypot(c.second % NX - cx, c.second / NX - cy));
      if (width(p) < nets[n].width) d += 1e6;
      if (d < bd) bd = d, bi = t;
    }
    const Pin& p = pins[todo[bi]];
    auto dst = cellsOf(p);
    vector<pair<int, int>> path;
    if (astar(n, width(p), tree, dst, false, path)) {
      lay(n, width(p), path);
      tree.insert(tree.end(), path.begin(), path.end());
    } else ok = false;
    tree.insert(tree.end(), dst.begin(), dst.end());
    todo.erase(todo.begin() + bi);
  }
  return ok;
}

// Nets whose tracks are too close to net n
static vector<int> conflicts(int n) {
  vector<char> hit(nets.size(), 0);
  auto dist = [&](const Seg& a, const Seg& b) {
    auto pd = [&](double px, double py, const Seg& s) {
      double ax = s.a % NX, ay = s.a / NX, bx = s.b % NX, by = s.b / NX, vx = bx - ax, vy = by - ay, L = vx * vx + vy * vy;
      double t = L ? min(1.0, max(0.0, ((px - ax) * vx + (py - ay) * vy) / L)) : 0;
      return hypot(px - ax - t * vx, py - ay - t * vy);
    };
    auto side = [](double ax, double ay, double bx, double by, double cx, double cy) { return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax); };
    double ax = a.a % NX, ay = a.a / NX, bx = a.b % NX, by = a.b / NX, cx = b.a % NX, cy = b.a / NX, dx = b.b % NX, dy = b.b / NX;
    if (side(ax, ay, bx, by, cx, cy) * side(ax, ay, bx, by, dx, dy) < 0 && side(cx, cy, dx, dy, ax, ay) * side(cx, cy, dx, dy, bx, by) < 0) return 0.0;
    return G * min(min(pd(ax, ay, b), pd(bx, by, b)), min(pd(cx, cy, a), pd(dx, dy, a)));
  };
  auto all = [&](int m) {
    vector<Seg> s = segs[m];
    for (auto& v : vias[m]) s.push_back({-1, v.c, v.c, VIA});
    return s;
  };
  auto mine = all(n);
  for (int m = 0; m < (int)nets.size(); m++) {
    if (m == n) continue;
    for (auto& b : all(m)) {
      for (auto& a : mine)
        if ((a.l < 0 || b.l < 0 || a.l == b.l) && dist(a, b) < a.w / 2 + b.w / 2 + CLR - 1e-6) {
          hit[m] = 1;
          for (int l = 0; l < 2; l++) { history_[l][b.a] += 1.5f; history_[l][a.a] += 1.5f; }
        }
      if (hit[m]) break;
    }
  }
  vector<int> out;
  for (int m = 0; m < (int)nets.size(); m++) if (hit[m]) out.push_back(m);
  return out;
}

int main() {
  string k;
  while (cin >> k) {
    if (k == "grid") { cin >> G >> W >> H >> CLR >> VIA; NX = (int)lround(W / G) + 1; NY = (int)lround(H / G) + 1; N = NX * NY; }
    else if (k == "shape") { Shape s; int r; cin >> s.net >> s.layers >> r >> s.x0 >> s.y0 >> s.x1 >> s.y1 >> s.clr; s.round = r; shapes.push_back(s); }
    else if (k == "net") { Net n; cin >> n.name >> n.width >> n.kind; nets.push_back(n); }
    else if (k == "pin") { Pin p; cin >> p.net >> p.layers >> p.x0 >> p.y0 >> p.x1 >> p.y1 >> p.maxW; pins.push_back(p); }
  }
  segs.resize(nets.size()); vias.resize(nets.size());
  deque<int> q;
  vector<int> failed;
  mt19937 random(1);              // always the same sequence, so the board comes out the same
  for (int attempt = 0; attempt < 8; attempt++) {
    vector<int> order(nets.size());
    for (int i = 0; i < (int)order.size(); i++) order[i] = i;
    if (attempt) shuffle(order.begin() + 4, order.end() - 1, random);     // supplies and USB first, ground last
    q.assign(order.begin(), order.end());
    failed.clear();
    for (auto& s : segs) s.clear();
    for (auto& v : vias) v.clear();
    for (auto& h : history_) h.assign(N, 0);
    penalty = 6;
    int rounds = 0;
    while (!q.empty() && rounds < 350) {
      int n = q.front(); q.pop_front(); rounds++;
      if (rounds % 60 == 0) penalty *= 1.25;
      if (!routeNet(n)) { failed.push_back(n); cerr << "no way through for " << nets[n].name << "\n"; }
      for (int m : conflicts(n)) {
        segs[m].clear(); vias[m].clear();
        if (find(q.begin(), q.end(), m) == q.end()) q.push_back(m);
      }
    }
    cerr << "try " << attempt + 1 << ": " << rounds << " steps, " << q.size() << " left over, " << failed.size() << " blocked\n";
    if (q.empty() && failed.empty()) break;
  }
  for (int n = 0; n < (int)nets.size(); n++) {
    for (auto& s : segs[n]) printf("seg %d %d %.4f %.4f %.4f %.4f %.3f\n", n, s.l, s.a % NX * G, s.a / NX * G, s.b % NX * G, s.b / NX * G, s.w);
    for (auto& v : vias[n]) printf("via %d %.4f %.4f\n", n, v.c % NX * G, v.c / NX * G);
  }
  return q.empty() && failed.empty() ? 0 : 1;
}
