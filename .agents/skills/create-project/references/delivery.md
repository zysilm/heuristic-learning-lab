# Project interfaces

Use freeze/nominal/ relative to the session work directory for the chosen submission. Define exactly how to load it in TASK.md. The platform saves that directory after each round. Keep supporting experiments and alternate submissions elsewhere.

Default to a compact self-contained single file when practical. Prefer task success before size unless the user specifies another tradeoff. Count actual file bytes including embedded weights and any task-specific dependencies. State allowed libraries and whether compression is allowed. Free-form delivery permits nested files, data and binaries. Respect explicit formats in either mode. Do not force Python or a policy API.

Optional prepare.py runs from the project root under the lab Python via ./hl setup <id>. Make it idempotent, verify downloads, respect licenses and ignore downloaded assets in Git. Document external prerequisites. Keep setup separate from session startup. A renderer runs with the user's permissions; only install trusted code.

For visual tasks provide visualization/render.py accepting absolute WORK_DIR and OUTPUT_DIR as positional arguments. Read existing numeric traces safely, tolerate partial data, publish MP4 atomically and exit. It runs repeatedly and once after research. Avoid importing untrusted policies or imposing dashboard logging on the researcher.

Consider what a user would vary to test a result. When useful, provide a standalone playground/ with a documented launch command that loads the chosen artifact and uses the real environment. Separate controls from evidence, distinguish out-of-distribution inputs, and support replaying the same case. If deferred, describe inputs, controls and a verification example in README.md. There is no built-in Playground launcher yet.
