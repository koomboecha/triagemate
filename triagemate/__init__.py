"""TriageMate — a GitHub issue triage agent built on the OpenMinion 0.1 Python SDK.

Given a public GitHub repository, TriageMate lists the newest open issues,
fetches their details, classifies each one (type / severity / area /
duplicate), and writes a Markdown triage brief — with a human approval step
before anything is written to disk.
"""

__version__ = "0.1.0"
