"""Play a full round through the public HTTP API with three simple clients."""
import json
import sys
from urllib.request import Request, urlopen

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"


def call(path, data=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(base + path, data=None if data is None else json.dumps(data).encode(), headers=headers)
    with urlopen(request, timeout=10) as response:
        return json.load(response)


first = call("/rooms", {})
path = "/rooms/" + first["room"]
players = [first, call(path + "/join", {}), call(path + "/join", {})]
state = call(path + "/state", token=first["token"])
while state["phase"] != "finished":
    seat = state["turn"]
    token = players[seat]["token"]
    state = call(path + "/state", token=token)
    action = max(state["legal_actions"], key=lambda a: a.get("bid", len(a.get("cards", []))))
    state = call(path + "/act", action, token)
    print(seat, action)
print("winner", state["winner"], "landlord", state["landlord"], "scores", state["scores"])
