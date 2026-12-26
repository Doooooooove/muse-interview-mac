"""Submit one reference-based Muse video and safely resume by job ID."""

import hashlib
import json
import os
import time
import tomllib
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse

work = Path("local")
url = "http://127.0.0.1:47821/v1/"


def api(route, data=None):
    if key := os.getenv("MUSE_API_KEY"):
        headers = {"Authorization": "Bearer " + key}
    else:
        config = Path.home() / ".codex/config.toml"
        headers = tomllib.loads(config.read_text())["mcp_servers"]["muse4ai"][
            "http_headers"
        ].copy()
    if isinstance(data, bytes):
        headers["Content-Type"] = "image/png"
    elif data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    with urlopen(Request(url + route, data, headers), timeout=65) as response:
        return json.load(response)


def main():
    status = api("status")
    prompt = (work / "prompt.txt").read_text().strip()
    image = Path("host.png").read_bytes()
    if not prompt or not image.startswith(b"\x89PNG"):
        raise SystemExit("请检查台词和 PNG 参考图。")
    request_id = "mac-" + hashlib.sha256(image + prompt.encode()).hexdigest()[:32]
    path = work / (request_id + ".json")
    state = json.loads(path.read_text()) if path.exists() else {}
    if "job" not in state:
        if not status["accounts"]["ready"]:
            raise SystemExit("请先在 Muse4AI → Accounts 检查登录和可用额度。")
        if "ref" not in state:
            state["ref"] = api("references", image)["reference_id"]
            path.write_text(json.dumps(state))
        payload = dict(
            kind="video",
            reference_id=state["ref"],
            prompt=prompt,
            request_id=request_id,
        )
        state["job"] = api("jobs", payload)["jobs"][0]["id"]
        path.write_text(json.dumps(state))
    print("任务", state["job"], flush=True)
    while True:
        job = api("jobs/" + state["job"])
        print(job["state"], flush=True)
        if job["status"] not in ("queued", "running"):
            break
        time.sleep(10)
    if job["status"] != "succeeded" or not job["outputs"]:
        raise SystemExit(
            f"{job.get('error')} 请检查 Muse 原会话是否有延迟附件，不自动重发。"
        )
    output = work / (state["job"] + ".mp4")
    if not output.exists():
        link = job["outputs"][0]["download_url"]
        if urlparse(link).hostname not in ("localhost", "127.0.0.1"):
            raise SystemExit("下载地址不是本机 Muse4AI，请在应用内查看。")
        with urlopen(link, timeout=240) as response:
            data = response.read()
        if data[4:8] != b"ftyp":
            raise SystemExit("附件格式无法识别，请在 Muse 中检查。")
        output.write_bytes(data)
    print(output)


if __name__ == "__main__":
    main()
