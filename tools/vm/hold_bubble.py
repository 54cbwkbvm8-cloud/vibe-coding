import argparse, sys, time
p = argparse.ArgumentParser()
p.add_argument("--pid", type=int, required=True)
p.add_argument("--token", default=None)
p.add_argument("--seconds", type=float, default=25)
p.add_argument("--src", default=r"C:\Users\LOCAL_USER\work\merged\app\src")
a = p.parse_args()
sys.path.insert(0, a.src)
from ai_quiz_overlay.services.pet_bridge.client import PetBridgeClient
d = time.monotonic() + 20
c = PetBridgeClient(expected_pid=a.pid)
while True:
    try:
        c.connect(timeout_ms=1000); break
    except OSError:
        if time.monotonic() > d: raise
        time.sleep(0.5)
c.handshake(token=a.token)
c.call("bubble.show", {"blocks": [{"type": "p", "text": "气泡可见性测试"}, {"type": "p", "text": "第二行文字"}], "theme": "light"})
print("SHOWN", flush=True)
time.sleep(a.seconds)
c.close()
