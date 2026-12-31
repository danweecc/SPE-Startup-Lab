"""Keep the user-triggered check open across unassigned macOS jobs."""

import json
import os
import subprocess
import time

ATTEMPTS = 3


def api(path, payload=None):
    cmd = [
        "gh",
        "api",
        "-H",
        "X-GitHub-Api-Version: 2026-03-10",
        f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}",
    ]
    if payload is not None:
        cmd += ["--method", "POST", "--input", "-"]
    # A POST with a lost response may already have started work. Never replay it.
    for attempt in range(3):
        try:
            result = subprocess.run(
                cmd,
                input=json.dumps(payload) if payload is not None else None,
                capture_output=True,
                text=True,
                timeout=45,
                check=True,
            )
            return json.loads(result.stdout or "{}")
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            if payload is not None or attempt == 2:
                raise RuntimeError(
                    f"GitHub API request failed for {path}: {exc.stderr}"
                ) from exc
            time.sleep(5)


def allocation_failure(job, annotations):
    return (
        job["conclusion"] in ("cancelled", "failure", "timed_out")
        and not job.get("runner_id")
        and not job.get("runner_name")
        and job.get("steps") == []
        and any(
            "job was not acquired by runner" in a["message"].lower()
            for a in annotations
        )
    )


def qualify(request=api, sleep=time.sleep, report=print):
    # The separate worker runs under github-actions[bot] with contents:read only.
    worker = request(
        "actions/workflows/client-platform.yml/dispatches",
        {
            "ref": "main",
            "inputs": {
                "sha": os.environ["GITHUB_SHA"],
                "tag": os.environ.get("TAG", ""),
            },
        },
    )
    path = f"actions/runs/{worker['workflow_run_id']}"
    for attempt in range(1, ATTEMPTS + 1):
        url = f"{worker['html_url']}/attempts/{attempt}"
        report(f"[macOS attempt {attempt}/{ATTEMPTS}]({url})")
        while True:
            run = request(path)
            # A rerun can briefly return the preceding attempt's conclusion.
            if run["run_attempt"] >= attempt and run["status"] == "completed":
                break
            sleep(15)
        if run["conclusion"] == "success":
            report("macOS client qualification passed.")
            return
        if run["conclusion"] != "failure" or run["run_attempt"] != attempt:
            raise RuntimeError(f"macOS run ended with {run['conclusion']}. See {url}")
        (job,) = request(f"{path}/attempts/{attempt}/jobs")["jobs"]
        annotations = request(f"check-runs/{job['id']}/annotations")
        if not allocation_failure(job, annotations):
            raise RuntimeError(f"macOS qualification failed. See {url}")
        if attempt == ATTEMPTS:
            raise RuntimeError(f"No macOS runner after {ATTEMPTS} attempts. See {url}")
        delay = 30 * attempt
        report(f"No hosted runner was assigned. Retrying in {delay} seconds.")
        sleep(delay)
        request(f"{path}/rerun-failed-jobs", {})


def summary(message):
    print(message, flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as f:
        print(message, file=f)
        print(file=f)


if __name__ == "__main__":
    qualify(report=summary)
