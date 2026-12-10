# Copyright 2026 NWChemEx-Project
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Re-run a workflow run whose only failures are jobs that never got a runner.

Run by the rerun_unacquired_jobs action after a workflow run completes.
GitHub's hosted macOS arm64 pool is short of capacity: a job can sit in the
queue and then be cancelled, without running a single step, with the
annotation "The job was not acquired by Runner of type hosted even after
multiple attempts". Re-running such a job usually gets a working machine
(actions/runner-images#15291), so this script does that automatically.

It only re-runs when EVERY unsuccessful job in the run failed that way. A
run with a real failure is left alone, both because a human has to look at
it anyway and because re-running it could turn a flaky test green and hide
it. Each re-run uses GitHub's "re-run failed jobs", so jobs that already
passed are not repeated.

A job counts as "never acquired" only if it was cancelled, has no runner
name, and carries the annotation above. Checking the annotation, not just
the missing runner, keeps a run someone cancelled by hand from being
re-run (its queued jobs also end up cancelled with no runner).

Inputs arrive as environment variables so nothing is interpolated into
source text:
  GH_REPO       -- owner/name of the repository that holds the run.
  RUN_ID        -- ID of the workflow run to inspect.
  MAX_ATTEMPTS  -- total attempts allowed for the run, counting the
                   original; no re-run is started once it is reached.
  RETRY_DELAY   -- minutes to wait before each re-run, to give the runner
                   pool time to recover.
  POLL_INTERVAL -- optional; seconds between status checks while a re-run
                   is in progress (default 60).
GH_TOKEN must hold a token with actions: write and checks: read on GH_REPO.
"""

import json
import os
import subprocess
import sys
import time

NOT_ACQUIRED = "was not acquired by Runner"
PASSING = ("success", "skipped", "neutral")


def gh_api(path, *args):
    """Call the GitHub REST API through the gh CLI and return parsed JSON."""
    result = subprocess.run(
        ["gh", "api", *args, path], capture_output=True, text=True
    )
    if result.returncode != 0:
        sys.exit(f"gh api {path} failed:\n{result.stderr}")
    return json.loads(result.stdout) if result.stdout.strip() else None


def get_run(repo, run_id):
    """Return the workflow run object for ``run_id``."""
    return gh_api(f"repos/{repo}/actions/runs/{run_id}")


def was_not_acquired(repo, job):
    """Whether ``job`` was cancelled before any runner picked it up."""
    if job["conclusion"] != "cancelled" or job.get("runner_name"):
        return False
    # A job's ID is also the ID of its check run, which holds the
    # annotations shown on the run's summary page.
    annotations = gh_api(
        f"repos/{repo}/check-runs/{job['id']}/annotations?per_page=100"
    )
    return any(NOT_ACQUIRED in a.get("message", "") for a in annotations)


def classify_jobs(repo, run_id):
    """Split the latest attempt's unsuccessful jobs by why they failed.

    Returns two lists of job names: jobs that never acquired a runner, and
    jobs that failed for any other reason. ``filter=latest`` returns every
    job of the most recent attempt, including the ones carried over from
    earlier attempts, so this always describes the run as it stands.
    """
    jobs = gh_api(
        f"repos/{repo}/actions/runs/{run_id}/jobs?filter=latest&per_page=100"
    )["jobs"]
    unacquired, other = [], []
    for job in jobs:
        if job["conclusion"] in PASSING:
            continue
        if was_not_acquired(repo, job):
            unacquired.append(job["name"])
        else:
            other.append(job["name"])
    return unacquired, other


def wait_for_attempt(repo, run_id, attempt, poll_interval):
    """Block until attempt number ``attempt`` of the run has completed."""
    while True:
        run = get_run(repo, run_id)
        if run["run_attempt"] >= attempt and run["status"] == "completed":
            return
        time.sleep(poll_interval)


def main():
    repo = os.environ["GH_REPO"]
    run_id = os.environ["RUN_ID"]
    max_attempts = int(os.environ["MAX_ATTEMPTS"])
    retry_delay = float(os.environ["RETRY_DELAY"])
    poll_interval = int(os.environ.get("POLL_INTERVAL", "60"))

    while True:
        run = get_run(repo, run_id)
        attempt = run["run_attempt"]
        url = run["html_url"]

        if run["status"] != "completed":
            # Someone (or another copy of this workflow) already re-ran it.
            print(f"Attempt {attempt} of {url} is still in progress.")
            return
        if run["conclusion"] != "failure":
            print(
                f"Attempt {attempt} of {url} concluded "
                f"'{run['conclusion']}'; nothing to re-run."
            )
            return

        unacquired, other = classify_jobs(repo, run_id)
        if other:
            print(
                f"Attempt {attempt} of {url} has failures that are not "
                "runner-acquisition failures; leaving it for a human:"
            )
            print("\n".join(f"  {name}" for name in other))
            return
        if not unacquired:
            print(
                f"Attempt {attempt} of {url} failed, but no job is "
                "marked as never acquiring a runner; not re-running."
            )
            return

        print(f"Attempt {attempt} of {url}: these jobs never got a runner:")
        print("\n".join(f"  {name}" for name in unacquired))
        if attempt >= max_attempts:
            print(
                f"::warning::Jobs in {url} still had no runner after "
                f"{attempt} attempts; giving up."
            )
            return

        print(
            f"Waiting {retry_delay:g} minutes, then re-running the "
            f"failed jobs as attempt {attempt + 1}.",
            flush=True,
        )
        time.sleep(retry_delay * 60)
        gh_api(
            f"repos/{repo}/actions/runs/{run_id}/rerun-failed-jobs",
            "--method",
            "POST",
        )
        print(
            f"::notice::Re-ran the failed jobs of {url} as attempt "
            f"{attempt + 1}.",
            flush=True,
        )
        wait_for_attempt(repo, run_id, attempt + 1, poll_interval)


if __name__ == "__main__":
    main()
