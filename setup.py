from __future__ import annotations

from setuptools import find_packages, setup


setup(
    name="see-workbench",
    version="0.2.0",
    description="File-driven semi-automatic development loop workbench.",
    packages=find_packages(include=["see", "see.*"]),
    entry_points={
        "console_scripts": [
            "see=see.cli:main",
        ],
    },
    python_requires=">=3.10",
)
