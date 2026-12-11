import argparse

import uvicorn

p = argparse.ArgumentParser(description="ssir observatory: live and historical regime detection")
p.add_argument("--host", default="127.0.0.1")
p.add_argument("--port", type=int, default=8765)
a = p.parse_args()
uvicorn.run("ssir.observatory.server:app", host=a.host, port=a.port, log_level="warning")
