from setuptools import setup, find_packages

setup(
    name="bronze_to_silver_log_check",
    version="0.1.0",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
)
