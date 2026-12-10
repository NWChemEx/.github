<!--
  ~ Copyright 2025 NWChemEx-Project
  ~
  ~ Licensed under the Apache License, Version 2.0 (the "License");
  ~ you may not use this file except in compliance with the License.
  ~ You may obtain a copy of the License at
  ~
  ~ http://www.apache.org/licenses/LICENSE-2.0
  ~
  ~ Unless required by applicable law or agreed to in writing, software
  ~ distributed under the License is distributed on an "AS IS" BASIS,
  ~ WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
  ~ See the License for the specific language governing permissions and
  ~ limitations under the License.
-->

# .github
GitHub Settings for the NWChemEx Organization

## Nightly Schedule

Each repository's `nightly.yaml` runs on its own slot below rather than a
shared time. The org's plan allows only five macOS jobs to run at once, and
a shared time had every repository queueing its macOS jobs together; the
longer a job queues, the more likely GitHub's short macOS arm64 pool cancels
it before it starts. Slots are 20 minutes apart (30 after Integrals, which
has the most macOS work), in dependency order, and off the hour, since
GitHub delays scheduled runs most at the top of each hour. GitHub starts
scheduled runs late under load, so treat these as the order and spacing of
the runs rather than their actual start times.

Give a new repository the next free slot, and pair its nightly with a
caller of `rerun_unacquired_jobs.yaml`, which re-runs a nightly whose only
failures are jobs that never got a runner.

| Repository    | Cron         | UTC   | CST   |
| ------------- | ------------ | ----- | ----- |
| Utilities     | `7 2 * * *`  | 02:07 | 20:07 |
| ParallelZone  | `27 2 * * *` | 02:27 | 20:27 |
| TensorWrapper | `47 2 * * *` | 02:47 | 20:47 |
| Chemist       | `7 3 * * *`  | 03:07 | 21:07 |
| PluginPlay    | `27 3 * * *` | 03:27 | 21:27 |
| SimDE         | `47 3 * * *` | 03:47 | 21:47 |
| ChemCache     | `7 4 * * *`  | 04:07 | 22:07 |
| Integrals     | `27 4 * * *` | 04:27 | 22:27 |
| SCF           | `57 4 * * *` | 04:57 | 22:57 |
| NUX           | `17 5 * * *` | 05:17 | 23:17 |
| CIFI          | `37 5 * * *` | 05:37 | 23:37 |
| FriendZone    | `57 5 * * *` | 05:57 | 23:57 |
| NWChemEx      | `17 6 * * *` | 06:17 | 00:17 |
