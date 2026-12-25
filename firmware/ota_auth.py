# Passes OTA_PASSWORD from include/secrets.h to the uploader.
import os
import re

Import("env")  # noqa: F821 (provided by PlatformIO)

path = os.path.join(env.subst("$PROJECT_DIR"), "include", "secrets.h")  # noqa: F821
if os.path.exists(path):
    with open(path) as f:
        m = re.search(r'^\s*#define\s+OTA_PASSWORD\s+"([^"]*)"', f.read(), re.M)
    if m:
        env.Append(UPLOAD_FLAGS=["--auth=" + m.group(1)])  # noqa: F821
