# Claude-Mem profile updates

Run `python3 -B -m unittest discover -s scripts` from the profile root.
`python3 -B scripts/cmem.py` previews the generated files locally.
`python3 -B scripts/publish.py` publishes through a pull request with the
signed-in GitHub CLI. The [GitHub Actions job](../.github/workflows/cmem.yml)
runs at 15:17 UTC with retries at 19:17 and 22:17 UTC. It uses the repository
token to open and merge a checked pull request. It never submits a review.
Only this repository needs Actions PR creation enabled. No custom token is
needed. A manual run on main follows the normal schedule unless you select the force option. If a PR remains open after a check fails, inspect it before retrying.

The update uses the previous snapshot and adds completed npm days since
January 1, 2026. It reads stars, forks and merged contributions from GitHub,
and counts unique all-language dates at number one in Star History. Missing
data stops publication. The website reads the same public cmem.json file.
The README text between the cmem comments and the two number badges are
generated. Edit their templates in cmem.py. Keep all other content outside
the comments. Scheduled retries skip an already published UTC date.
