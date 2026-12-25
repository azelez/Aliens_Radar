#pragma once
// DFRobot C4001 (SEN0609 / SEN0610) text output parser. No Arduino dependency.
// Format taken from DFRobot's library:
//   $DFDMD,<targets>,<?>,<range m>,<speed m/s>,<energy>,...*   ranging mode
//   $DFHPD,<present>,...*                                      presence mode (no range)
#include <math.h>
#include <stdlib.h>
#include <string.h>

#include "ld2410.h"

class C4001Parser {
 public:
  enum Event { NONE, TEXT, PRESENCE, TARGET, NO_TARGET };

  float rangeM = 0, speed = 0;
  float energy = 0;

  Event feed(char ch) {
    if (ch == '$') n_ = 0;
    if (ch == '\r' || ch == '\n' || ch == '*') {
      line_[n_] = 0;
      bool any = n_ > 0;
      n_ = 0;
      return any ? parse() : NONE;
    }
    if (ch < 32 || ch > 126 || n_ >= sizeof(line_) - 1) {
      n_ = 0;  // noise or wrong baud rate
      return NONE;
    }
    line_[n_++] = ch;
    return NONE;
  }

 private:
  char line_[100];
  size_t n_ = 0;

  Event parse() {
    if (!strncmp(line_, "$DFHPD,", 7)) return PRESENCE;
    if (strncmp(line_, "$DFDMD,", 7)) return line_[0] == '$' ? NONE : TEXT;
    const char* f[6] = {line_};
    int count = 1;
    for (const char* p = line_; *p && count < 6; p++)
      if (*p == ',') f[count++] = p + 1;
    if (atoi(f[1]) == 0) return NO_TARGET;
    if (count < 6) return NONE;
    float r = atof(f[3]);
    if (!(r > 0 && r < 30)) return NONE;
    rangeM = r;
    speed = atof(f[4]);
    energy = fmaxf(atof(f[5]), 0);
    return TARGET;
  }
};
