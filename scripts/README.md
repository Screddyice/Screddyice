# Claude-Mem profile updates

Run `python3 -B -m unittest discover -s scripts` from the profile root.
`python3 -B scripts/cmem.py` previews the generated files locally.
`python3 -B scripts/publish.py` publishes through a pull request with the
signed-in GitHub CLI. Schedule a reviewed copy daily. It can run outside a
checkout and only reads data from the profile repository. No custom token is
needed. If a PR remains open after a check fails, inspect it before retrying.

The update uses the previous snapshot and adds completed npm days since
January 1, 2026. It reads stars, forks and merged contributions from GitHub,
and counts unique all-language dates at number one in Star History. Missing
data stops publication. The website reads the same public cmem.json file.
The README text between the cmem comments and the two number badges are
generated. Edit their templates in cmem.py. Keep all other content outside
the comments. An already-published UTC date is a no-op.
